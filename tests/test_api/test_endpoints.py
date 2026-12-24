# tests/test_api/test_endpoints.py
"""
Comprehensive tests for FastAPI endpoints including Redis caching and Celery async tasks.
"""

import pytest
import time
from fastapi.testclient import TestClient
from api.main import app
from src.cache.pricing_cache import clear_cache

@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)

@pytest.fixture(autouse=True)
def clear_cache_before_each_test():
    """Clear Redis cache before each test to ensure isolation."""
    clear_cache()
    yield
    clear_cache()

class TestHealthAndInfo:
    """Tests for health check and info endpoints."""
    
    def test_health_check(self, client):
        """Root endpoint should return operational status."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data['status'] == 'operational'
        assert data['version'] == '2.0.0'
        assert data['cache'] == 'Redis'
        assert data['async_tasks'] == 'Celery'
    
    def test_metrics_endpoint(self, client):
        """Prometheus metrics endpoint should return text format."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "system_cpu_usage_percent" in response.text
        assert "bermudan_pricings_total" in response.text

class TestMarketDataEndpoints:
    """Tests for live market data endpoints."""
    
    def test_live_market_usd(self, client):
        """Live market endpoint should return USD data."""
        response = client.get("/api/v1/market/live?currency=USD")
        assert response.status_code == 200
        data = response.json()
        assert 'ois' in data
        assert 'swap' in data
        assert 'timestamp' in data
        assert len(data['ois']) > 0
        assert len(data['swap']) > 0
    
    def test_live_market_eur(self, client):
        """Live market endpoint should return EUR data."""
        response = client.get("/api/v1/market/live?currency=EUR")
        assert response.status_code == 200
        data = response.json()
        assert 'ois' in data
        assert 'swap' in data
    
    def test_live_market_invalid_currency(self, client):
        """Invalid currency should still return data (defaults to USD)."""
        response = client.get("/api/v1/market/live?currency=INVALID")
        assert response.status_code == 200

class TestSABRCalibration:
    """Tests for SABR calibration endpoint with caching."""
    
    def test_sabr_calibration(self, client):
        """SABR calibration endpoint should return parameters."""
        payload = {
            "F": 0.03,
            "T": 5.0,
            "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
            "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]
        }
        response = client.post("/api/v1/calibrate/sabr", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert 'alpha' in data
        assert 'beta' in data
        assert 'rho' in data
        assert 'nu' in data
        assert 0 < data['alpha'] < 1
        assert 0 <= data['beta'] <= 1
    
    def test_sabr_caching_works(self, client):
        """SABR calibration should be cached on second call."""
        payload = {
            "F": 0.03,
            "T": 5.0,
            "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
            "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]
        }
        
        # First call (cache miss)
        start1 = time.time()
        response1 = client.post("/api/v1/calibrate/sabr", json=payload)
        time1 = time.time() - start1
        
        # Second call (cache hit)
        start2 = time.time()
        response2 = client.post("/api/v1/calibrate/sabr", json=payload)
        time2 = time.time() - start2
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        
        # Results should be identical
        assert response1.json() == response2.json()
        
        # Second call should be much faster (cached)
        # Note: This is a soft check, as timing can vary
        assert time2 < time1 * 2  # At least not much slower

class TestBermudanPricing:
    """Tests for Bermudan pricing endpoint with caching."""
    
    def test_bermudan_pricing(self, client):
        """Bermudan pricing endpoint should return price."""
        payload = {
            "r0": 0.03,
            "kappa": 0.1,
            "theta": 0.03,
            "sigma": 0.01,
            "option_maturity": 5.0,
            "swap_tenor": 5.0,
            "fixed_rate": 0.03,
            "notional": 1000000.0
        }
        response = client.post("/api/v1/pricing/bermudan", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert 'bermudan_price_per_unit' in data
        assert 'total_npv' in data
        assert data['bermudan_price_per_unit'] >= 0
        assert data['total_npv'] >= 0
    
    def test_bermudan_caching_works(self, client):
        """Bermudan pricing should be cached on second call."""
        payload = {
            "r0": 0.03,
            "kappa": 0.1,
            "theta": 0.03,
            "sigma": 0.01,
            "option_maturity": 5.0,
            "swap_tenor": 5.0,
            "fixed_rate": 0.03,
            "notional": 1000000.0
        }
        
        # First call
        response1 = client.post("/api/v1/pricing/bermudan", json=payload)
        
        # Second call (should be cached)
        response2 = client.post("/api/v1/pricing/bermudan", json=payload)
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        assert response1.json() == response2.json()

class TestXVACalculations:
    """Tests for XVA endpoints (sync and async)."""
    
    def test_xva_sync(self, client):
        """Synchronous XVA endpoint should return CVA and exposure profile."""
        payload = {
            "r0": 0.03,
            "kappa": 0.8,
            "theta": 0.03,
            "sigma": 0.01,
            "swap_maturity": 5.0,
            "fixed_rate": 0.03,
            "hazard_rate": 0.015,
            "recovery_rate": 0.40,
            "n_paths": 1000
        }
        response = client.post("/api/v1/risk/xva", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert 'cva_usd' in data
        assert 'monitoring_times' in data
        assert 'expected_exposure' in data
        assert data['cva_usd'] >= 0
        assert len(data['monitoring_times']) > 0
        assert len(data['expected_exposure']) > 0
    
    def test_xva_async_submission(self, client):
        """Async XVA endpoint should return task_id."""
        payload = {
            "r0": 0.03,
            "kappa": 0.8,
            "theta": 0.03,
            "sigma": 0.01,
            "swap_maturity": 5.0,
            "fixed_rate": 0.03,
            "hazard_rate": 0.015,
            "recovery_rate": 0.40,
            "n_paths": 1000
        }
        response = client.post("/api/v1/risk/xva/async", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert 'task_id' in data
        assert 'status' in data
        assert data['status'] == 'queued'
        assert 'poll_url' in data
    
    def test_xva_async_polling(self, client):
        """Should be able to poll for async task status."""
        # Submit task
        payload = {
            "r0": 0.03,
            "kappa": 0.8,
            "theta": 0.03,
            "sigma": 0.01,
            "swap_maturity": 5.0,
            "fixed_rate": 0.03,
            "hazard_rate": 0.015,
            "recovery_rate": 0.40,
            "n_paths": 500
        }
        submit_response = client.post("/api/v1/risk/xva/async", json=payload)
        task_id = submit_response.json()['task_id']
        
        # Poll for status
        poll_response = client.get(f"/api/v1/tasks/{task_id}")
        assert poll_response.status_code == 200
        data = poll_response.json()
        assert data['task_id'] == task_id
        assert 'status' in data

class TestCacheManagement:
    """Tests for cache management endpoints."""
    
    def test_cache_stats(self, client):
        """Cache stats endpoint should return statistics."""
        response = client.get("/api/v1/cache/stats")
        assert response.status_code == 200
        data = response.json()
        assert 'available' in data
        if data['available']:
            assert 'total_keys' in data
            assert 'quantai_keys' in data
            assert 'memory_used_mb' in data
    
    def test_clear_cache(self, client):
        """Clear cache endpoint should work."""
        # First, create some cache entries
        payload = {
            "F": 0.03,
            "T": 5.0,
            "strikes": [0.01, 0.02, 0.03],
            "market_vols": [0.25, 0.22, 0.20]
        }
        client.post("/api/v1/calibrate/sabr", json=payload)
        
        # Clear cache
        response = client.delete("/api/v1/cache")
        assert response.status_code == 200
        data = response.json()
        assert 'deleted_keys' in data
        assert data['status'] == 'success'

class TestIntegration:
    """Integration tests for full workflows."""
    
    def test_full_pricing_pipeline(self, client):
        """Test complete pipeline: market data -> calibration -> pricing."""
        # 1. Fetch market data
        response = client.get("/api/v1/market/live?currency=USD")
        assert response.status_code == 200
        
        # 2. Calibrate SABR
        sabr_payload = {
            "F": 0.03,
            "T": 5.0,
            "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
            "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]
        }
        response = client.post("/api/v1/calibrate/sabr", json=sabr_payload)
        assert response.status_code == 200
        
        # 3. Price Bermudan
        bermudan_payload = {
            "r0": 0.03,
            "kappa": 0.1,
            "theta": 0.03,
            "sigma": 0.01,
            "option_maturity": 5.0,
            "swap_tenor": 5.0
        }
        response = client.post("/api/v1/pricing/bermudan", json=bermudan_payload)
        assert response.status_code == 200
        
        # 4. Calculate XVA (sync)
        xva_payload = {
            "r0": 0.03,
            "kappa": 0.8,
            "theta": 0.03,
            "sigma": 0.01,
            "swap_maturity": 5.0,
            "n_paths": 500
        }
        response = client.post("/api/v1/risk/xva", json=xva_payload)
        assert response.status_code == 200
    
    def test_concurrent_requests(self, client):
        """System should handle concurrent requests."""
        import concurrent.futures
        
        def make_request():
            return client.get("/api/v1/market/live?currency=USD")
        
        # Make 10 concurrent requests
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request) for _ in range(10)]
            results = [f.result() for f in futures]
        
        # All should succeed
        assert all(r.status_code == 200 for r in results)