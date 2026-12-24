# tests/test_cache/test_pricing_cache.py
"""
Comprehensive tests for the Redis caching layer.
"""

import pytest
import time
import json
import numpy as np
from unittest.mock import patch, MagicMock

# Import cache module
from src.cache import pricing_cache
from src.cache.pricing_cache import (
    cache_pricing,
    cache_stats,
    clear_cache,
    reset_metrics,
    get_cached_keys_info,
    _make_cache_key,
    _serialize_arg,
    REDIS_AVAILABLE
)


# ==========================================
# FIXTURES
# ==========================================
@pytest.fixture
def mock_redis():
    """Mock Redis client for testing without a real Redis server."""
    mock_client = MagicMock()
    mock_client.ping.return_value = True
    mock_client.get.return_value = None
    mock_client.setex.return_value = True
    mock_client.keys.return_value = []
    mock_client.info.return_value = {
        "db0": {"keys": 0},
        "used_memory_human": "1M",
        "used_memory_peak_human": "2M",
        "mem_fragmentation_ratio": 1.0,
        "connected_clients": 1,
        "uptime_in_seconds": 3600
    }
    mock_client.incr.return_value = 1
    mock_client.lpush.return_value = 1
    mock_client.ltrim.return_value = True
    mock_client.lrange.return_value = []
    mock_client.delete.return_value = 0
    mock_client.ttl.return_value = 3600
    
    with patch.object(pricing_cache, 'redis_client', mock_client):
        with patch.object(pricing_cache, 'REDIS_AVAILABLE', True):
            yield mock_client


@pytest.fixture
def sample_function():
    """A sample expensive function for testing."""
    call_count = {"count": 0}
    
    @cache_pricing(ttl_seconds=60, namespace="test")
    def expensive_computation(x, y, multiplier=1):
        call_count["count"] += 1
        time.sleep(0.1)  # Simulate expensive computation
        return {"result": (x + y) * multiplier}
    
    expensive_computation.call_count = call_count
    return expensive_computation


# ==========================================
# UNIT TESTS: Serialization
# ==========================================
class TestSerialization:
    """Tests for argument and result serialization."""
    
    def test_serialize_numpy_array(self):
        """Should serialize numpy arrays correctly."""
        arr = np.array([1.0, 2.0, 3.0])
        result = _serialize_arg(arr)
        assert result["__type__"] == "ndarray"
        assert result["data"] == [1.0, 2.0, 3.0]
    
    def test_serialize_numpy_scalar(self):
        """Should serialize numpy scalars to Python floats."""
        val = np.float64(3.14)
        result = _serialize_arg(val)
        assert isinstance(result, float)
        assert result == 3.14
    
    def test_serialize_nested_structures(self):
        """Should handle nested dicts and lists."""
        data = {"a": np.array([1, 2]), "b": [np.float32(3.0), {"c": np.int64(4)}]}
        result = _serialize_arg(data)
        assert result["a"]["__type__"] == "ndarray"
        assert result["b"][0] == 3.0
        assert result["b"][1]["c"] == 4
    
    def test_serialize_primitives(self):
        """Should pass through primitives unchanged."""
        assert _serialize_arg(42) == 42
        assert _serialize_arg("hello") == "hello"
        assert _serialize_arg(3.14) == 3.14
        assert _serialize_arg(None) is None


class TestCacheKeyGeneration:
    """Tests for deterministic cache key generation."""
    
    def test_same_args_same_key(self):
        """Identical arguments should produce identical keys."""
        key1 = _make_cache_key("func", (1, 2), {"a": 3}, "test")
        key2 = _make_cache_key("func", (1, 2), {"a": 3}, "test")
        assert key1 == key2
    
    def test_different_args_different_key(self):
        """Different arguments should produce different keys."""
        key1 = _make_cache_key("func", (1, 2), {}, "test")
        key2 = _make_cache_key("func", (1, 3), {}, "test")
        assert key1 != key2
    
    def test_kwarg_order_doesnt_matter(self):
        """Kwarg order should not affect the key."""
        key1 = _make_cache_key("func", (), {"a": 1, "b": 2}, "test")
        key2 = _make_cache_key("func", (), {"b": 2, "a": 1}, "test")
        assert key1 == key2
    
    def test_namespace_affects_key(self):
        """Different namespaces should produce different keys."""
        key1 = _make_cache_key("func", (1,), {}, "ns1")
        key2 = _make_cache_key("func", (1,), {}, "ns2")
        assert key1 != key2
    
    def test_key_format(self):
        """Cache key should follow expected format."""
        key = _make_cache_key("my_func", (1,), {}, "pricing")
        assert key.startswith("quantai:pricing:my_func:")
        assert len(key.split(":")) == 4


# ==========================================
# UNIT TESTS: Cache Decorator
# ==========================================
class TestCacheDecorator:
    """Tests for the cache_pricing decorator."""
    
    def test_cache_miss_computes_result(self, mock_redis, sample_function):
        """Cache miss should compute and return result."""
        result = sample_function(1, 2, multiplier=3)
        assert result == {"result": 9}
        assert sample_function.call_count["count"] == 1
    
    def test_cache_hit_returns_cached(self, mock_redis, sample_function):
        """Cache hit should return cached result without recomputing."""
        # First call (miss)
        result1 = sample_function(1, 2)
        assert sample_function.call_count["count"] == 1
        
        # Set up mock to return cached value
        cached_value = json.dumps({"result": 3})
        mock_redis.get.return_value = cached_value
        
        # Second call (hit)
        result2 = sample_function(1, 2)
        assert result2 == {"result": 3}
        assert sample_function.call_count["count"] == 1  # Not recomputed
    
    def test_cache_records_metrics(self, mock_redis, sample_function):
        """Cache should record hit/miss metrics."""
        # Miss
        sample_function(1, 2)
        assert mock_redis.incr.called
        
        # Verify metrics were incremented
        incr_calls = [call for call in mock_redis.incr.call_args_list]
        assert len(incr_calls) >= 2  # At least miss counter + function-specific
    
    def test_cache_handles_redis_failure_gracefully(self, sample_function):
        """Should fall back to computation if Redis fails."""
        with patch.object(pricing_cache, 'REDIS_AVAILABLE', False):
            result = sample_function(1, 2)
            assert result == {"result": 3}
            assert sample_function.call_count["count"] == 1
    
    def test_cache_stores_with_ttl(self, mock_redis, sample_function):
        """Should store results with specified TTL."""
        sample_function(1, 2)
        
        # Verify setex was called with correct TTL
        setex_calls = [call for call in mock_redis.setex.call_args_list]
        assert len(setex_calls) == 1
        key, ttl, value = setex_calls[0][0]
        assert ttl == 60  # Our test TTL
        assert "quantai:test:" in key


# ==========================================
# UNIT TESTS: Cache Statistics
# ==========================================
class TestCacheStats:
    """Tests for cache statistics functions."""
    
    def test_stats_when_unavailable(self):
        """Should return unavailable status when Redis is down."""
        with patch.object(pricing_cache, 'REDIS_AVAILABLE', False):
            stats = cache_stats()
            assert stats["available"] is False
    
    def test_stats_returns_comprehensive_info(self, mock_redis):
        """Should return comprehensive statistics."""
        mock_redis.get.side_effect = lambda key: {
            "quantai:metrics:cache_hits": "10",
            "quantai:metrics:cache_misses": "5",
        }.get(key, None)
        mock_redis.keys.side_effect = lambda pattern: {
            "quantai:pricing:*": ["key1", "key2", "key3"],
            "quantai:metrics:cache_hits:*": ["quantai:metrics:cache_hits:func1"],
            "quantai:metrics:cache_misses:*": [],
        }.get(pattern, [])
        
        stats = cache_stats()
        
        assert stats["available"] is True
        assert "total_hits" in stats
        assert "total_misses" in stats
        assert "hit_rate" in stats
        assert "function_stats" in stats
        assert "memory" in stats
    
    def test_hit_rate_calculation(self, mock_redis):
        """Hit rate should be calculated correctly."""
        mock_redis.get.side_effect = lambda key: {
            "quantai:metrics:cache_hits": "80",
            "quantai:metrics:cache_misses": "20",
        }.get(key, None)
        mock_redis.keys.return_value = []
        
        stats = cache_stats()
        assert stats["hit_rate"] == 80.0


class TestCacheManagement:
    """Tests for cache management functions."""
    
    def test_clear_cache(self, mock_redis):
        """Should clear all matching keys."""
        mock_redis.keys.return_value = ["key1", "key2", "key3"]
        mock_redis.delete.return_value = 3
        
        deleted = clear_cache()
        
        assert deleted == 3
        mock_redis.delete.assert_called_once()
    
    def test_clear_cache_empty(self, mock_redis):
        """Should handle empty cache gracefully."""
        mock_redis.keys.return_value = []
        
        deleted = clear_cache()
        assert deleted == 0
    
    def test_reset_metrics(self, mock_redis):
        """Should reset all metric keys."""
        mock_redis.keys.side_effect = lambda pattern: {
            "quantai:metrics:cache_hits*": ["h1", "h2"],
            "quantai:metrics:cache_misses*": ["m1"],
        }.get(pattern, [])
        
        result = reset_metrics()
        assert result is True
    
    def test_get_cached_keys_info(self, mock_redis):
        """Should return info about cached keys."""
        mock_redis.keys.return_value = ["key1", "key2"]
        mock_redis.ttl.return_value = 3600
        mock_redis.get.return_value = "x" * 100
        
        info = get_cached_keys_info()
        
        assert len(info) == 2
        assert all("key" in item for item in info)
        assert all("ttl_seconds" in item for item in info)
        assert all("size_bytes" in item for item in info)


# ==========================================
# INTEGRATION TESTS
# ==========================================
class TestCacheIntegration:
    """Integration tests with real quant functions."""
    
    def test_cache_numpy_arrays(self, mock_redis):
        """Should correctly cache functions with numpy array arguments."""
        @cache_pricing(ttl_seconds=60, namespace="test")
        def array_func(arr):
            return {"sum": float(np.sum(arr))}
        
        arr = np.array([1.0, 2.0, 3.0])
        result = array_func(arr)
        
        assert result["sum"] == 6.0
    
    def test_cache_complex_results(self, mock_redis):
        """Should correctly cache complex nested results."""
        @cache_pricing(ttl_seconds=60, namespace="test")
        def complex_func():
            return {
                "prices": [1.0, 2.0, 3.0],
                "metadata": {"model": "vasicek", "version": 1},
                "array": np.array([1, 2, 3])
            }
        
        result = complex_func()
        assert result["prices"] == [1.0, 2.0, 3.0]
        assert result["metadata"]["model"] == "vasicek"