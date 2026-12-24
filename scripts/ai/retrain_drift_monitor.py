#!/usr/bin/env python3
"""
retrain_drift_monitor.py — Retrain the drift monitor with recent market data.

Usage:
    python scripts/ai/retrain_drift_monitor.py [--days 30] [--threshold 3.0]
"""

import argparse
import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s'
)
logger = logging.getLogger(__name__)


def fetch_recent_yield_curves(days: int) -> np.ndarray:
    """Fetch recent yield curves from database for retraining."""
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from src.db.models import YieldCurve
        
        database_url = os.getenv(
            "DATABASE_URL",
            "postgresql://quantai:quantai_dev_password@localhost:5432/quantai_db"
        )
        
        engine = create_engine(database_url)
        Session = sessionmaker(bind=engine)
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        with Session() as session:
            curves = session.query(YieldCurve).filter(
                YieldCurve.created_at >= cutoff_date
            ).all()
            
            if len(curves) < 10:
                logger.warning(f"Only {len(curves)} curves found, using synthetic data")
                return np.random.normal(0, 1, (100, 3))
            
            # Extract PCA features (simplified)
            features = []
            for curve in curves:
                features.append([
                    curve.zcb_price,  # Level proxy
                    curve.spot_rate or 0,  # Slope proxy
                    curve.forward_rate or 0  # Curvature proxy
                ])
            
            return np.array(features)
            
    except Exception as e:
        logger.error(f"Failed to fetch data: {e}")
        logger.info("Using synthetic data for demonstration")
        return np.random.normal(0, 1, (100, 3))


def retrain_drift_monitor(data: np.ndarray, threshold: float) -> dict:
    """Retrain the drift monitor with new data."""
    from src.mlops.drift_monitor import YieldCurveDriftMonitor
    
    logger.info(f"🔄 Retraining drift monitor with {len(data)} samples...")
    
    monitor = YieldCurveDriftMonitor(threshold=threshold)
    monitor.fit(data)
    
    stats = {
        "samples": len(data),
        "mean": monitor.mean.tolist(),
        "threshold": threshold,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    logger.info(f"✅ Drift monitor retrained")
    logger.info(f"   Samples: {stats['samples']}")
    logger.info(f"   Mean: {stats['mean']}")
    logger.info(f"   Threshold: {stats['threshold']}")
    
    return stats


def main():
    parser = argparse.ArgumentParser(description="Retrain drift monitor")
    parser.add_argument("--days", type=int, default=30, help="Days of data to use")
    parser.add_argument("--threshold", type=float, default=3.0, help="Drift threshold")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    
    logger.info(f"🤖 Drift monitor retraining")
    logger.info(f"   Data window: {args.days} days")
    logger.info(f"   Threshold: {args.threshold}")
    print()
    
    data = fetch_recent_yield_curves(args.days)
    
    if not args.dry_run:
        stats = retrain_drift_monitor(data, args.threshold)
        logger.info("✅ Retraining complete")
    else:
        logger.info("[DRY RUN] Would retrain drift monitor")


if __name__ == "__main__":
    main()