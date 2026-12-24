# src/cache/pricing_cache.py
"""
Redis-based caching decorator for expensive quantitative computations.
Includes hit/miss tracking for observability.
"""

import os
import redis
import json
import hashlib
import logging
import functools
import time
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

# ==========================================
# REDIS CONNECTION (with graceful fallback)
# ==========================================
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

try:
    redis_client = redis.from_url(
        REDIS_URL,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        retry_on_timeout=True
    )
    redis_client.ping()
    REDIS_AVAILABLE = True
    logger.info(f"✅ Redis connected: {REDIS_URL}")
except Exception as e:
    logger.warning(f"⚠️ Redis unavailable ({e}). Caching disabled.")
    REDIS_AVAILABLE = False
    redis_client = None


# ==========================================
# CACHE METRICS (stored in Redis)
# ==========================================
CACHE_HIT_KEY = "quantai:metrics:cache_hits"
CACHE_MISS_KEY = "quantai:metrics:cache_misses"
CACHE_LATENCY_KEY = "quantai:metrics:cache_latency"
CACHE_ACCESS_LOG = "quantai:metrics:access_log"


def cache_pricing(ttl_seconds: int = 3600, namespace: str = "pricing"):
    """
    Decorator that caches function results in Redis with hit/miss tracking.
    
    :param ttl_seconds: Time-to-live for cached result (default: 1 hour)
    :param namespace: Cache namespace for grouping (default: "pricing")
    
    Usage:
        @cache_pricing(ttl_seconds=1800, namespace="sabr")
        def calibrate_sabr(...):
            # expensive computation
            return result
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if not REDIS_AVAILABLE:
                return func(*args, **kwargs)
            
            cache_key = _make_cache_key(func.__name__, args, kwargs, namespace)
            start_time = time.time()
            
            # Try to get from cache
            try:
                cached = redis_client.get(cache_key)
                if cached is not None:
                    latency = (time.time() - start_time) * 1000
                    _record_hit(func.__name__, latency)
                    logger.debug(f"🎯 Cache HIT: {func.__name__} ({latency:.2f}ms)")
                    return json.loads(cached)
            except redis.RedisError as e:
                logger.warning(f"Cache read error: {e}")
            
            # Compute the result
            logger.debug(f"💻 Cache MISS: {func.__name__} (computing...)")
            result = func(*args, **kwargs)
            compute_time = (time.time() - start_time) * 1000
            
            # Store in cache
            try:
                serialized = json.dumps(_serialize_result(result))
                redis_client.setex(cache_key, ttl_seconds, serialized)
                _record_miss(func.__name__, compute_time)
                logger.debug(f"💾 Cached: {func.__name__} (TTL={ttl_seconds}s, compute={compute_time:.2f}ms)")
            except redis.RedisError as e:
                logger.warning(f"Cache write error: {e}")
            
            return result
        return wrapper
    return decorator


def _make_cache_key(func_name: str, args: tuple, kwargs: dict, namespace: str) -> str:
    """Creates a deterministic cache key from function arguments."""
    key_data = {
        'func': func_name,
        'args': [_serialize_arg(a) for a in args],
        'kwargs': {k: _serialize_arg(v) for k, v in sorted(kwargs.items())}
    }
    key_string = json.dumps(key_data, sort_keys=True, default=str)
    key_hash = hashlib.sha256(key_string.encode()).hexdigest()[:16]
    return f"quantai:{namespace}:{func_name}:{key_hash}"


def _serialize_arg(arg: Any) -> Any:
    """Converts various argument types to JSON-serializable form."""
    import numpy as np
    if isinstance(arg, np.ndarray):
        return {"__type__": "ndarray", "data": arg.tolist()}
    if isinstance(arg, (np.floating, np.integer)):
        return float(arg)
    if hasattr(arg, 'item') and callable(arg.item):  # torch tensors
        return arg.item()
    if isinstance(arg, (list, tuple)):
        return [_serialize_arg(v) for v in arg]
    if isinstance(arg, dict):
        return {k: _serialize_arg(v) for k, v in arg.items()}
    return arg


def _serialize_result(result: Any) -> Any:
    """Serializes function result for JSON storage."""
    return _serialize_arg(result)


def _record_hit(func_name: str, latency_ms: float):
    """Records a cache hit in Redis metrics."""
    try:
        redis_client.incr(f"{CACHE_HIT_KEY}:{func_name}")
        redis_client.incr(CACHE_HIT_KEY)
        redis_client.lpush(CACHE_ACCESS_LOG, json.dumps({
            "timestamp": time.time(),
            "function": func_name,
            "status": "HIT",
            "latency_ms": round(latency_ms, 2)
        }))
        redis_client.ltrim(CACHE_ACCESS_LOG, 0, 999)  # Keep last 1000 entries
    except redis.RedisError:
        pass


def _record_miss(func_name: str, compute_time_ms: float):
    """Records a cache miss in Redis metrics."""
    try:
        redis_client.incr(f"{CACHE_MISS_KEY}:{func_name}")
        redis_client.incr(CACHE_MISS_KEY)
        redis_client.lpush(CACHE_ACCESS_LOG, json.dumps({
            "timestamp": time.time(),
            "function": func_name,
            "status": "MISS",
            "compute_time_ms": round(compute_time_ms, 2)
        }))
        redis_client.ltrim(CACHE_ACCESS_LOG, 0, 999)
    except redis.RedisError:
        pass


def cache_stats() -> dict:
    """Returns comprehensive Redis cache statistics."""
    if not REDIS_AVAILABLE:
        return {"available": False, "error": "Redis not connected"}
    
    try:
        info = redis_client.info()
        
        # Get all quantai keys
        keys = redis_client.keys("quantai:pricing:*")
        
        # Get hit/miss counts
        total_hits = int(redis_client.get(CACHE_HIT_KEY) or 0)
        total_misses = int(redis_client.get(CACHE_MISS_KEY) or 0)
        total_requests = total_hits + total_misses
        hit_rate = (total_hits / total_requests * 100) if total_requests > 0 else 0.0
        
        # Per-function stats
        function_stats = {}
        for key in redis_client.keys(f"{CACHE_HIT_KEY}:*"):
            func_name = key.split(":")[-1]
            hits = int(redis_client.get(key) or 0)
            misses = int(redis_client.get(f"{CACHE_MISS_KEY}:{func_name}") or 0)
            func_total = hits + misses
            function_stats[func_name] = {
                "hits": hits,
                "misses": misses,
                "total": func_total,
                "hit_rate": round(hits / func_total * 100, 2) if func_total > 0 else 0.0
            }
        
        # Recent access log
        recent_access = []
        raw_log = redis_client.lrange(CACHE_ACCESS_LOG, 0, 19)
        for entry in raw_log:
            try:
                recent_access.append(json.loads(entry))
            except json.JSONDecodeError:
                continue
        
        # Memory stats
        memory_info = {
            "used_memory_human": info.get("used_memory_human", "N/A"),
            "used_memory_peak_human": info.get("used_memory_peak_human", "N/A"),
            "mem_fragmentation_ratio": info.get("mem_fragmentation_ratio", 0),
        }
        
        return {
            "available": True,
            "total_keys": info.get("db0", {}).get("keys", 0),
            "quantai_keys": len(keys),
            "total_hits": total_hits,
            "total_misses": total_misses,
            "total_requests": total_requests,
            "hit_rate": round(hit_rate, 2),
            "function_stats": function_stats,
            "recent_access": recent_access,
            "memory": memory_info,
            "connected_clients": info.get("connected_clients", 0),
            "uptime_seconds": info.get("uptime_in_seconds", 0),
        }
    except redis.RedisError as e:
        return {"available": False, "error": str(e)}


def clear_cache(pattern: str = "quantai:pricing:*") -> int:
    """Clears all cached pricing results matching a pattern."""
    if not REDIS_AVAILABLE:
        return 0
    try:
        keys = redis_client.keys(pattern)
        if keys:
            return redis_client.delete(*keys)
        return 0
    except redis.RedisError as e:
        logger.error(f"Failed to clear cache: {e}")
        return 0


def reset_metrics() -> bool:
    """Resets all cache metrics (hits, misses, access log)."""
    if not REDIS_AVAILABLE:
        return False
    try:
        keys_to_delete = (
            redis_client.keys(f"{CACHE_HIT_KEY}*") +
            redis_client.keys(f"{CACHE_MISS_KEY}*") +
            [CACHE_ACCESS_LOG]
        )
        if keys_to_delete:
            redis_client.delete(*keys_to_delete)
        return True
    except redis.RedisError:
        return False


def get_cached_keys_info() -> list:
    """Returns information about currently cached keys."""
    if not REDIS_AVAILABLE:
        return []
    try:
        keys = redis_client.keys("quantai:pricing:*")
        result = []
        for key in keys[:50]:  # Limit to 50 for performance
            ttl = redis_client.ttl(key)
            result.append({
                "key": key,
                "ttl_seconds": ttl,
                "size_bytes": len(redis_client.get(key) or "")
            })
        return result
    except redis.RedisError:
        return []