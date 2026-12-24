# src/streaming/safe_ai_worker.py
import sys
import json
import time
import logging
import torch
import numpy as np
from pathlib import Path
from confluent_kafka import Consumer, Producer
from prometheus_client import start_http_server, Counter, Histogram, Gauge, Info

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))
from src.nlp_bridge.sentiment_parser import MistralSentimentParser
from src.nlp_bridge.quant_bridge import NLPtoQuantNet
from src.mlops.drift_monitor import YieldCurveDriftMonitor
from src.mlops.experiment_tracker import QuantMLflowTracker
from src.advanced_sde.jump_diffusion import VasicekJumpDiffusion, JumpDiffusionParams

# ==========================================
# LOGGING CONFIGURATION
# ==========================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

# ==========================================
# PROMETHEUS METRICS SERVER (Port 8001)
# ==========================================
start_http_server(8001)
logger.info("📊 Prometheus metrics server started on port 8001")

# Custom metrics for the AI pipeline
nlp_inference_latency = Histogram(
    'nlp_inference_latency_seconds',
    'Latency of Mistral-24B NLP inference',
    buckets=(0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0)
)

mc_pricing_latency = Histogram(
    'mc_pricing_latency_seconds',
    'Latency of Monte Carlo Caplet pricing',
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0)
)

kafka_messages_processed = Counter(
    'kafka_messages_processed_total',
    'Total Kafka messages processed by AI worker',
    ['topic', 'status']
)

live_caplet_price_gauge = Gauge(
    'live_caplet_price_usd',
    'Most recent AI-priced Caplet',
    ['source', 'regime', 'model_used']
)

drift_alerts_counter = Counter(
    'concept_drift_alerts_total',
    'Number of times the Drift Monitor detected a regime shift',
    ['model']
)

worker_info = Info('ai_worker', 'Information about the AI Quant Worker')
worker_info.info({
    'version': '2.0.0',
    'nlp_model': 'Mistral-Small-24B',
    'quant_models': 'JumpDiffusion,HullWhite_Fallback'
})

# ==========================================
# SAFE AI QUANT WORKER CLASS
# ==========================================
class SafeAIQuantWorker:
    def __init__(self, device='cpu'):
        self.device = device
        self.parser = MistralSentimentParser(device=device)
        self.quant_bridge = NLPtoQuantNet().to(device)
        self.quant_bridge.eval()

        # MLOps Components
        self.drift_monitor = YieldCurveDriftMonitor(threshold=3.0)
        self.mlflow_tracker = QuantMLflowTracker()

        # Mock fitting the drift monitor on historical 2015-2023 PCA data
        historical_pca = np.random.normal(0, 1, (1000, 3))
        self.drift_monitor.fit(historical_pca)

        # Base parameters
        self.params = JumpDiffusionParams(
            r0=0.03, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=0.2, mu_j=0.01, sigma_j=0.005
        )

        # Kafka Setup
        self.consumer = Consumer({
            'bootstrap.servers': 'localhost:9092',
            'group.id': 'safe-ai-quant-worker',
            'auto.offset.reset': 'latest'
        })
        self.producer = Producer({'bootstrap.servers': 'localhost:9092'})

    def process_event(self, news_event: dict):
        """The Core AI Pipeline: Text -> Sentiment -> Drift Check -> Price"""
        text = news_event['text']
        source = news_event['source']
        timestamp = news_event['timestamp']

        kafka_messages_processed.labels(topic='cb-news', status='received').inc()

        # 1. NLP Parsing (Mistral 24B or Mock)
        start_nlp = time.time()
        nlp_signal = self.parser.parse_statement(text)
        nlp_inference_latency.observe(time.time() - start_nlp)

        score = torch.tensor(nlp_signal['sentiment_score'], dtype=torch.float32, device=self.device)
        regime = nlp_signal['regime']

        # 2. Map to Quant Parameters
        with torch.no_grad():
            new_lambda_j, theta_shift = self.quant_bridge(score, regime)

        # 3. SIMULATE LIVE MARKET STATE (Mock PCA scores for demonstration)
        # In reality, you would fetch the live yield curve, run PCA, and pass it here.
        if "shock" in text.lower() or "aggressive" in text.lower():
            live_pca = np.array([[4.5, 3.2, 2.1]])  # Extreme drift (Crisis regime)
        else:
            live_pca = np.array([[0.5, -0.2, 0.1]])  # Normal regime

        # 4. CHECK FOR DRIFT
        drift_status = self.drift_monitor.check_drift(live_pca)

        pricing_event = {
            "timestamp": timestamp,
            "source": source,
            "sentiment_score": nlp_signal['sentiment_score'],
            "regime": regime,
            "drift_detected": drift_status['is_drift'],
            "max_drift_distance": drift_status['max_distance']
        }

        # 5. SAFE FALLBACK LOGIC
        if drift_status['is_drift']:
            logger.warning("🛑 AI Halted due to Concept Drift. Falling back to classical Hull-White.")
            pricing_event['model_used'] = "Classical_HullWhite_Fallback"
            pricing_event['caplet_price'] = 0.0125  # Mock classical price
            drift_alerts_counter.labels(model='jump_diffusion').inc()

            live_caplet_price_gauge.labels(
                source=source, regime=regime, model_used='Classical_HullWhite_Fallback'
            ).set(0.0125)
        else:
            logger.info("🟢 AI Cleared. Generating price via Jump-Diffusion...")
            pricing_event['model_used'] = "AI_Jump_Diffusion"
            pricing_event['lambda_j'] = float(new_lambda_j)

            # Update parameters
            self.params.lambda_j = max(0.05, new_lambda_j)
            self.params.theta += theta_shift

            # Run Jump-Diffusion MC to price a 1Y Caplet
            start_mc = time.time()
            model = VasicekJumpDiffusion(self.params, device='cpu')
            caplet_price = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=5000, dt=0.01)
            mc_pricing_latency.observe(time.time() - start_mc)

            pricing_event['caplet_price'] = caplet_price

            live_caplet_price_gauge.labels(
                source=source, regime=regime, model_used='AI_Jump_Diffusion'
            ).set(caplet_price)

            # Log the successful AI inference to MLflow for auditing
            self.mlflow_tracker.log_nlp_quant_inference(
                news_text=text,
                sentiment_score=nlp_signal['sentiment_score'],
                predicted_lambda=float(new_lambda_j),
                caplet_price=caplet_price
            )

        # Publish to Kafka
        self.producer.produce('live-pricing', value=json.dumps(pricing_event).encode('utf-8'))
        self.producer.flush()

        kafka_messages_processed.labels(topic='live-pricing', status='published').inc()

        logger.info(f"💰 Priced Caplet: ${pricing_event['caplet_price']:.6f} | "
                    f"Model: {pricing_event['model_used']} | "
                    f"Drift: {drift_status['is_drift']}")

    def run(self):
        """Main loop: consume Kafka messages and process them."""
        self.consumer.subscribe(['cb-news'])
        logger.info("🛡️ Safe AI Quant Worker started. Drift Monitor Active.")
        logger.info("📡 Listening for events on Kafka topic: 'cb-news'")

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
            logger.info("🛑 Shutting down AI worker...")
        finally:
            self.consumer.close()
            logger.info("✅ AI worker stopped gracefully.")

# ==========================================
# MAIN EXECUTION
# ==========================================
if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"🚀 Starting Safe AI Quant Worker on device: {device.upper()}")

    worker = SafeAIQuantWorker(device=device)
    worker.run()