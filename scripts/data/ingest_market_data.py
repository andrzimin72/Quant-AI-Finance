#!/usr/bin/env python3
"""
ingest_market_data.py — Fetch market data from FRED/ECB and store in database.

Usage:
    python scripts/data/ingest_market_data.py [--currency USD|EUR] [--date YYYY-MM-DD]
"""

import argparse
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s'
)
logger = logging.getLogger(__name__)


def fetch_fred_data(api_key: str) -> dict:
    """Fetch USD market data from FRED."""
    try:
        from fredapi import Fred
        fred = Fred(api_key=api_key)
        
        logger.info("Fetching FRED data...")
        
        # Fed Funds Rate (overnight)
        dff = fred.get_series('DFF', observation_start='2020-01-01')
        
        # Treasury yields
        treasury_1y = fred.get_series('DGS1')
        treasury_2y = fred.get_series('DGS2')
        treasury_5y = fred.get_series('DGS5')
        treasury_10y = fred.get_series('DGS10')
        treasury_30y = fred.get_series('DGS30')
        
        return {
            'source': 'FRED',
            'currency': 'USD',
            'timestamp': datetime.utcnow(),
            'overnight_rate': float(dff.iloc[-1]) if len(dff) > 0 else None,
            'yields': {
                1: float(treasury_1y.iloc[-1]) if len(treasury_1y) > 0 else None,
                2: float(treasury_2y.iloc[-1]) if len(treasury_2y) > 0 else None,
                5: float(treasury_5y.iloc[-1]) if len(treasury_5y) > 0 else None,
                10: float(treasury_10y.iloc[-1]) if len(treasury_10y) > 0 else None,
                30: float(treasury_30y.iloc[-1]) if len(treasury_30y) > 0 else None,
            }
        }
    except Exception as e:
        logger.error(f"Failed to fetch FRED data: {e}")
        return None


def fetch_ecb_data() -> dict:
    """Fetch EUR market data from ECB."""
    try:
        from src.data.ecb_data import ECBMarketData
        ecb = ECBMarketData()
        data = ecb.get_eur_curves()
        
        return {
            'source': 'ECB',
            'currency': 'EUR',
            'timestamp': datetime.utcnow(),
            'ois': data['ois'],
            'swap': data['swap'],
        }
    except Exception as e:
        logger.error(f"Failed to fetch ECB data: {e}")
        return None


def store_in_database(data: dict) -> bool:
    """Store fetched data in PostgreSQL."""
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from src.db.models import MarketSnapshot, OISRate, SwapRate
        from uuid import uuid4
        
        database_url = os.getenv(
            "DATABASE_URL",
            "postgresql://quantai:quantai_dev_password@localhost:5432/quantai_db"
        )
        
        engine = create_engine(database_url)
        Session = sessionmaker(bind=engine)
        
        with Session() as session:
            # Create snapshot
            snapshot = MarketSnapshot(
                snapshot_id=uuid4(),
                timestamp=data['timestamp'],
                currency=data['currency'],
                source=data['source'],
                status='VALID'
            )
            session.add(snapshot)
            session.flush()
            
            # Store rates based on source
            if data['source'] == 'ECB':
                for rate_data in data.get('ois', []):
                    ois = OISRate(
                        rate_id=uuid4(),
                        snapshot_id=snapshot.snapshot_id,
                        maturity=rate_data['maturity'],
                        rate=rate_data['rate'],
                        curve_type='ESTR'
                    )
                    session.add(ois)
                
                for rate_data in data.get('swap', []):
                    swap = SwapRate(
                        rate_id=uuid4(),
                        snapshot_id=snapshot.snapshot_id,
                        maturity=rate_data['maturity'],
                        rate=rate_data['rate'],
                        frequency=2
                    )
                    session.add(swap)
            
            session.commit()
            logger.info(f"✅ Stored snapshot {snapshot.snapshot_id}")
            return True
            
    except Exception as e:
        logger.error(f"Failed to store data: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Ingest market data")
    parser.add_argument("--currency", choices=["USD", "EUR", "ALL"], default="ALL")
    parser.add_argument("--date", type=str, help="Specific date (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    
    logger.info(f"📊 Market data ingestion — {args.currency}")
    
    if args.currency in ["USD", "ALL"]:
        api_key = os.getenv("FRED_API_KEY")
        if api_key:
            data = fetch_fred_data(api_key)
            if data and not args.dry_run:
                store_in_database(data)
        else:
            logger.warning("FRED_API_KEY not set, skipping USD data")
    
    if args.currency in ["EUR", "ALL"]:
        data = fetch_ecb_data()
        if data and not args.dry_run:
            store_in_database(data)
    
    logger.info("✅ Ingestion complete")


if __name__ == "__main__":
    main()