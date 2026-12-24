# src/middleware/rate_limit.py
"""
Rate limiting middleware for FastAPI using slowapi with Redis backend.
"""

import logging
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.requests import Request

logger = logging.getLogger(__name__)


def create_limiter() -> Limiter:
    """
    Creates a rate limiter with Redis backend for distributed rate limiting.
    
    Falls back to in-memory limiter if Redis is unavailable.
    """
    try:
        import redis
        redis_client = redis.from_url(
            "redis://localhost:6379/2",  # Use DB 2 for rate limiting
            decode_responses=True,
            socket_connect_timeout=2
        )
        redis_client.ping()
        
        limiter = Limiter(
            key_func=get_remote_address,
            storage_uri="redis://localhost:6379/2",
            strategy="fixed-window",
            default_limits=["100/minute"]
        )
        logger.info("✅ Rate limiter using Redis backend (distributed)")
    except Exception as e:
        logger.warning(f"⚠️ Redis unavailable for rate limiting ({e}), using memory backend")
        limiter = Limiter(
            key_func=get_remote_address,
            strategy="fixed-window",
            default_limits=["100/minute"]
        )
    
    return limiter


def get_client_key(request: Request) -> str:
    """
    Custom key function for rate limiting.
    Uses API key if present, otherwise falls back to IP address.
    """
    # Check for API key in headers
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return f"apikey:{api_key}"
    
    # Fall back to IP address
    return get_remote_address(request)


# Rate limit tiers for different endpoints
RATE_LIMITS = {
    # Public endpoints - more restrictive
    "market_data": "60/minute",
    
    # Computation endpoints - moderate
    "pricing": "30/minute",
    "calibration": "20/minute",
    
    # Heavy computation - restrictive
    "xva_sync": "10/minute",
    "xva_async": "50/minute",  # Async is OK, just limit submissions
    
    # Admin endpoints - permissive
    "cache": "120/minute",
    "health": "300/minute",
}