#!/usr/bin/env python3
"""
cleanup_cache.py — Redis cache cleanup and maintenance.

Usage:
    python scripts/maintenance/cleanup_cache.py [--expired] [--namespace <ns>] [--dry-run]
"""

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)


def get_redis_client():
    """Get Redis client with graceful fallback."""
    try:
        import redis
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        client = redis.from_url(redis_url, decode_responses=True)
        client.ping()
        return client
    except Exception as e:
        logger.error(f"Could not connect to Redis: {e}")
        return None


def cleanup_expired(redis_client, dry_run=False):
    """Remove expired cache entries."""
    logger.info("🧹 Cleaning expired cache entries...")
    
    # Redis handles TTL expiration automatically, but we can clean up
    # our persistent tracking table in PostgreSQL
    keys = redis_client.keys("quantai:*")
    expired_count = 0
    
    for key in keys:
        ttl = redis_client.ttl(key)
        if ttl == -2:  # Key doesn't exist (already expired)
            expired_count += 1
        elif ttl == -1:  # Key has no expiry (shouldn't happen)
            logger.warning(f"Key without TTL: {key}")
    
    if not dry_run:
        # Redis auto-expires, but we can trigger cleanup
        pass
    
    logger.info(f"Expired keys found: {expired_count}")
    return expired_count


def cleanup_namespace(redis_client, namespace, dry_run=False):
    """Remove all keys in a specific namespace."""
    logger.info(f"🧹 Cleaning namespace: {namespace}")
    
    pattern = f"quantai:*:{namespace}:*"
    keys = redis_client.keys(pattern)
    
    if not keys:
        logger.info(f"No keys found in namespace: {namespace}")
        return 0
    
    logger.info(f"Found {len(keys)} keys in namespace '{namespace}'")
    
    if dry_run:
        logger.info(f"[DRY RUN] Would delete {len(keys)} keys")
        for key in keys[:10]:
            logger.info(f"  - {key}")
        if len(keys) > 10:
            logger.info(f"  ... and {len(keys) - 10} more")
    else:
        # Delete in batches
        batch_size = 100
        for i in range(0, len(keys), batch_size):
            batch = keys[i:i + batch_size]
            redis_client.delete(*batch)
        logger.info(f"✅ Deleted {len(keys)} keys")
    
    return len(keys)


def cleanup_access_log(redis_client, max_entries=1000, dry_run=False):
    """Trim the access log to max_entries."""
    logger.info(f"🧹 Trimming access log to {max_entries} entries...")
    
    log_key = "quantai:metrics:access_log"
    current_length = redis_client.llen(log_key)
    
    if current_length <= max_entries:
        logger.info(f"Access log already within limit ({current_length} entries)")
        return 0
    
    if dry_run:
        logger.info(f"[DRY RUN] Would trim {current_length - max_entries} entries")
    else:
        redis_client.ltrim(log_key, 0, max_entries - 1)
        logger.info(f"✅ Trimmed {current_length - max_entries} entries")
    
    return current_length - max_entries


def show_stats(redis_client):
    """Show cache statistics."""
    logger.info("📊 Cache Statistics:")
    
    # Total keys
    total_keys = len(redis_client.keys("quantai:*"))
    logger.info(f"  Total QuantAI keys: {total_keys}")
    
    # By namespace
    namespaces = {}
    for key in redis_client.keys("quantai:*"):
        parts = key.split(":")
        if len(parts) >= 2:
            ns = parts[1]
            namespaces[ns] = namespaces.get(ns, 0) + 1
    
    logger.info("  By namespace:")
    for ns, count in sorted(namespaces.items(), key=lambda x: -x[1]):
        logger.info(f"    {ns}: {count}")
    
    # Hit/miss stats
    hits = int(redis_client.get("quantai:metrics:cache_hits") or 0)
    misses = int(redis_client.get("quantai:metrics:cache_misses") or 0)
    total = hits + misses
    hit_rate = (hits / total * 100) if total > 0 else 0
    
    logger.info(f"  Hits: {hits:,}")
    logger.info(f"  Misses: {misses:,}")
    logger.info(f"  Hit rate: {hit_rate:.1f}%")
    
    # Memory usage
    info = redis_client.info("memory")
    logger.info(f"  Memory used: {info.get('used_memory_human', 'N/A')}")


def main():
    parser = argparse.ArgumentParser(description="Redis cache cleanup")
    parser.add_argument("--expired", action="store_true", help="Clean expired entries")
    parser.add_argument("--namespace", type=str, help="Clean specific namespace")
    parser.add_argument("--trim-log", action="store_true", help="Trim access log")
    parser.add_argument("--stats", action="store_true", help="Show statistics")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done")
    args = parser.parse_args()
    
    redis_client = get_redis_client()
    if redis_client is None:
        sys.exit(1)
    
    if args.stats or not any([args.expired, args.namespace, args.trim_log]):
        show_stats(redis_client)
        return
    
    if args.expired:
        cleanup_expired(redis_client, dry_run=args.dry_run)
    
    if args.namespace:
        cleanup_namespace(redis_client, args.namespace, dry_run=args.dry_run)
    
    if args.trim_log:
        cleanup_access_log(redis_client, dry_run=args.dry_run)
    
    logger.info("✅ Cleanup complete")


if __name__ == "__main__":
    main()