import time
import json
import logging
from confluent_kafka import Producer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Simulated live feed of Central Bank announcements
NEWS_FEED = [
    {"timestamp": "08:30:01", "source": "FED", "text": "Inflation remains elevated. We will maintain a restrictive stance."},
    {"timestamp": "09:15:22", "source": "ECB", "text": "The eurozone economy is showing signs of moderating growth. Rate cuts may be considered."},
    {"timestamp": "10:00:05", "source": "FED", "text": "URGENT: Unexpected supply shock. We are forced to hike rates aggressively by 75bps."},
    {"timestamp": "11:30:45", "source": "BOE", "text": "Labor market is cooling. We adopt a dovish pivot to support employment."}
]

def delivery_report(err, msg):
    if err is not None:
        logger.error(f'Message delivery failed: {err}')

def run_producer():
    # Configure Kafka Producer
    producer = Producer({'bootstrap.servers': 'localhost:9092'})
    topic = 'cb-news'
    
    logger.info(f"🚀 Starting News Producer. Publishing to topic: '{topic}'")
    
    for event in NEWS_FEED:
        # Serialize to JSON
        message = json.dumps(event).encode('utf-8')
        
        # Asynchronously produce to Kafka
        producer.produce(topic, value=message, callback=delivery_report)
        producer.flush()
        
        logger.info(f"📰 Published: [{event['source']}] {event['text'][:50]}...")
        
        # Simulate real-time delay between news drops
        time.sleep(5) 
        
    logger.info("✅ News feed simulation complete.")

if __name__ == "__main__":
    run_producer()