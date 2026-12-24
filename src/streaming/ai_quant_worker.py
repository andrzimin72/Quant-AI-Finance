import sys
import json
import logging
import torch
import numpy as np
from pathlib import Path
from confluent_kafka import Consumer, Producer

sys.path.append(str(Path(__file__).resolve().parent.parent))
from src.nlp_bridge.sentiment_parser import MistralSentimentParser
from src.nlp_bridge.quant_bridge import NLPtoQuantNet
from src.advanced_sde.jump_diffusion import VasicekJumpDiffusion, JumpDiffusionParams

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AIQuantWorker:
    def __init__(self, device='cpu'):
        self.device = device
        self.parser = MistralSentimentParser(device=device)
        self.quant_bridge = NLPtoQuantNet().to(device)
        self.quant_bridge.eval()
        
        # Base parameters
        self.params = JumpDiffusionParams(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, 
                                          lambda_j=0.2, mu_j=0.01, sigma_j=0.005)
        
        # Kafka Setup
        self.consumer = Consumer({
            'bootstrap.servers': 'localhost:9092',
            'group.id': 'ai-quant-worker-group',
            'auto.offset.reset': 'latest'
        })
        self.producer = Producer({'bootstrap.servers': 'localhost:9092'})

    def process_event(self, news_event: dict):
        """The Core AI Pipeline: Text -> Sentiment -> SDE -> Price"""
        text = news_event['text']
        source = news_event['source']
        
        # 1. NLP Parsing (Mistral 24B or Mock)
        nlp_signal = self.parser.parse_statement(text)
        score = torch.tensor(nlp_signal['sentiment_score'], dtype=torch.float32, device=self.device)
        regime = nlp_signal['regime']
        
        # 2. Map to Quant Parameters
        with torch.no_grad():
            new_lambda_j, theta_shift = self.quant_bridge(score, regime)
            
        self.params.lambda_j = max(0.05, new_lambda_j)
        self.params.theta += theta_shift
        
        # 3. Run Jump-Diffusion MC to price a 1Y Caplet
        model = VasicekJumpDiffusion(self.params, device='cpu')
        caplet_price = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=5000, dt=0.01)
        
        # 4. Publish to Live Pricing Topic
        pricing_event = {
            "timestamp": news_event['timestamp'],
            "source": source,
            "sentiment_score": nlp_signal['sentiment_score'],
            "regime": regime,
            "lambda_j": self.params.lambda_j,
            "caplet_price": caplet_price
        }
        
        self.producer.produce('live-pricing', value=json.dumps(pricing_event).encode('utf-8'))
        self.producer.flush()
        
        logger.info(f"💰 Priced Caplet: ${caplet_price:.6f} | λ: {self.params.lambda_j:.3f} | Sentiment: {nlp_signal['sentiment_score']:.2f}")

    def run(self):
        self.consumer.subscribe(['cb-news'])
        logger.info("🧠 AI Quant Worker started. Listening for Central Bank events...")
        
        try:
            while True:
                msg = self.consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    logger.error(f"Consumer error: {msg.error()}")
                    continue
                
                # Deserialize and process
                event = json.loads(msg.value().decode('utf-8'))
                self.process_event(event)
                
        except KeyboardInterrupt:
            logger.info("Shutting down worker...")
        finally:
            self.consumer.close()

if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    worker = AIQuantWorker(device=device)
    worker.run()