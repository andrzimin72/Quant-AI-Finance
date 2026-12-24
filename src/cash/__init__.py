# src/cache/__init__.py
"""
Redis-based caching layer for the QuantAI Finance Engine.
Provides transparent caching for expensive quantitative computations.
"""

from .pricing_cache import (
    cache_pricing,
    cache_stats,
    clear_cache,
    redis_client,
    REDIS_AVAILABLE
)

__all__ = [
    "cache_pricing",
    "cache_stats", 
    "clear_cache",
    "redis_client",
    "REDIS_AVAILABLE"
]