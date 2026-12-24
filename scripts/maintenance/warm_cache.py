#!/usr/bin/env python3
"""
warm_cache.py — Pre-warm the cache with common pricing scenarios.

Usage:
    python scripts/maintenance/warm_cache.py [--scenarios <n>]
"""

import argparse
import logging
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s'
)
logger = logging.getLogger(__name__)


COMMON_SCENARIOS = [
    # (instrument, params)
    ("bermudan", {"r0": 0.03, "kappa": 0.1, "theta": 0.03, "sigma": 0.01,
                  "option_maturity": 5.0, "swap_tenor": 5.0}),
    ("bermudan", {"r0": 0.04, "kappa": 0.15, "theta": 0.04, "sigma": 0.012,
                  "option_maturity": 10.0, "swap_tenor": 10.0}),
    ("sabr", {"F": 0.03, "T": 5.0,
              "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
              "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]}),
    ("sabr", {"F": 0.04, "T": 10.0,
              "strikes": [0.02, 0.03, 0.04, 0.05, 0.06],
              "market_vols": [0.28, 0.24, 0.22, 0.23, 0.25]}),
]


def warm_cache(api_url, scenarios):
    """Warm cache by executing common pricing scenarios."""
    import requests
    
    logger.info(f"🔥 Warming cache with {len(scenarios)} scenarios...")
    logger.info(f"API: {api_url}")
    print()
    
    start_time = time.time()
    success_count = 0
    total_time = 0
    
    for i, (instrument, params) in enumerate(scenarios, 1):
        endpoint = f"{api_url}/api/v1/"
        
        if instrument == "bermudan":
            endpoint += "pricing/bermudan"
        elif instrument == "sabr":
            endpoint += "calibrate/sabr"
        else:
            logger.warning(f"Unknown instrument: {instrument}")
            continue
        
        try:
            req_start = time.time()
            response = requests.post(endpoint, json=params, timeout=60)
            req_time = (time.time() - req_start) * 1000
            total_time += req_time
            
            if response.status_code == 200:
                logger.info(f"  [{i}/{len(scenarios)}] ✓ {instrument}: {req_time:.0f}ms")
                success_count += 1
            else:
                logger.warning(f"  [{i}/{len(scenarios)}] ✗ {instrument}: HTTP {response.status_code}")
        except Exception as e:
            logger.error(f"  [{i}/{len(scenarios)}] ✗ {instrument}: {e}")
    
    elapsed = time.time() - start_time
    
    print()
    logger.info("=" * 60)
    logger.info(f"✅ Cache warming complete")
    logger.info(f"   Scenarios: {success_count}/{len(scenarios)} successful")
    logger.info(f"   Total time: {elapsed:.2f}s")
    logger.info(f"   Avg per scenario: {total_time / max(len(scenarios), 1):.0f}ms")


def main():
    parser = argparse.ArgumentParser(description="Warm the pricing cache")
    parser.add_argument("--api-url", default=os.getenv("API_URL", "http://localhost:8000"))
    parser.add_argument("--scenarios", type=int, default=len(COMMON_SCENARIOS))
    args = parser.parse_args()
    
    scenarios = COMMON_SCENARIOS[:args.scenarios]
    warm_cache(args.api_url, scenarios)


if __name__ == "__main__":
    main()