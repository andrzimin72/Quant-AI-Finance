#!/usr/bin/env python3
"""
cleanup_mlflow.py — Clean up old MLflow runs and artifacts.

Usage:
    python scripts/ai/cleanup_mlflow.py [--days 90] [--dry-run]
"""

import argparse
import logging
import os
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s'
)
logger = logging.getLogger(__name__)


def cleanup_mlflow_artifacts(days: int, dry_run: bool = False) -> dict:
    """Clean up old MLflow artifacts."""
    mlruns_dir = PROJECT_ROOT / "mlruns"
    
    if not mlruns_dir.exists():
        logger.warning("MLflow directory not found")
        return {"deleted": 0, "freed_mb": 0}
    
    cutoff_date = datetime.utcnow() - timedelta(days=days)
    deleted_count = 0
    freed_bytes = 0
    
    logger.info(f"🧹 Cleaning MLflow artifacts older than {days} days...")
    
    for experiment_dir in mlruns_dir.iterdir():
        if not experiment_dir.is_dir():
            continue
        
        for run_dir in experiment_dir.iterdir():
            if not run_dir.is_dir() or run_dir.name == "meta.yaml":
                continue
            
            # Check modification time
            mtime = datetime.fromtimestamp(run_dir.stat().st_mtime)
            if mtime < cutoff_date:
                size = sum(f.stat().st_size for f in run_dir.rglob('*') if f.is_file())
                
                if dry_run:
                    logger.info(f"  [DRY RUN] Would delete: {run_dir} ({size / 1e6:.1f}MB)")
                else:
                    shutil.rmtree(run_dir)
                    logger.info(f"  ✓ Deleted: {run_dir} ({size / 1e6:.1f}MB)")
                
                deleted_count += 1
                freed_bytes += size
    
    return {
        "deleted": deleted_count,
        "freed_mb": freed_bytes / 1e6
    }


def main():
    parser = argparse.ArgumentParser(description="Clean up MLflow artifacts")
    parser.add_argument("--days", type=int, default=90, help="Delete runs older than N days")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    
    logger.info(f"🤖 MLflow cleanup")
    logger.info(f"   Retention: {args.days} days")
    print()
    
    stats = cleanup_mlflow_artifacts(args.days, dry_run=args.dry_run)
    
    print()
    logger.info("=" * 60)
    logger.info(f"✅ Cleanup complete")
    logger.info(f"   Deleted: {stats['deleted']} runs")
    logger.info(f"   Freed: {stats['freed_mb']:.1f} MB")


if __name__ == "__main__":
    main()