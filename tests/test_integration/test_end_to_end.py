# tests/test_integration/test_end_to_end.py
import pytest
import numpy as np
import torch
from fastapi.testclient import TestClient
from api.main import app

@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)

class TestEndToEndPipeline:
    """End-to-end integration tests."""
    
    def test_full_pricing_pipeline(self, client):
        """Test complete pipeline: market data -> calibration -> pricing."""
        # 1. Fetch market data
        response = client.get("/api/v1/market/live?currency=USD")
        assert response.status_code == 200
        market_data = response.json()
        
        # 2. Calibrate SABR
        sabr_payload = {
            "F": 0.03,
            "T": 5.0,
            "strikes": [0.01, 0.02, 0.03, 0.04, 0.05],
            "market_vols": [0.25, 0.22, 0.20, 0.21, 0.23]
        }
        response = client.post("/api/v1/calibrate/sabr", json=sabr_payload)
        assert response.status_code == 200
        sabr_params = response.json()
        
        # 3. Price Bermudan
        bermudan_payload = {
            "r0": 0.03,
            "kappa": 0.1,
            "theta": 0.03,
            "sigma": 0.01,
            "option_maturity": 5.0,
            "swap_tenor": 5.0,
            "fixed_rate": 0.03,
            "notional": 1000000.0
        }
        response = client.post("/api/v1/pricing/bermudan", json=bermudan_payload)
        assert response.status_code == 200
        bermudan_result = response.json()
        
        # 4. Calculate XVA
        xva_payload = {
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
        response = client.post("/api/v1/risk/xva", json=xva_payload)
        assert response.status_code == 200
        xva_result = response.json()
        
        # Verify all results are valid
        assert 'alpha' in sabr_params
        assert bermudan_result['bermudan_price_per_unit'] >= 0
        assert xva_result['cva_usd'] >= 0
    
    def test_multi_currency_support(self, client):
        """Test that system supports multiple currencies."""
        # USD
        response_usd = client.get("/api/v1/market/live?currency=USD")
        assert response_usd.status_code == 200
        
        # EUR
        response_eur = client.get("/api/v1/market/live?currency=EUR")
        assert response_eur.status_code == 200
        
        # Both should return valid data
        usd_data = response_usd.json()
        eur_data = response_eur.json()
        
        assert 'ois' in usd_data and 'swap' in usd_data
        assert 'ois' in eur_data and 'swap' in eur_data
    
    def test_metrics_endpoint_integration(self, client):
        """Test that metrics are properly exposed."""
        # Make some API calls to generate metrics
        client.get("/api/v1/market/live?currency=USD")
        client.post("/api/v1/pricing/bermudan", json={
            "r0": 0.03, "kappa": 0.1, "theta": 0.03, "sigma": 0.01,
            "option_maturity": 5.0, "swap_tenor": 5.0
        })
        
        # Check metrics endpoint
        response = client.get("/metrics")
        assert response.status_code == 200
        
        metrics_text = response.text
        assert "bermudan_pricings_total" in metrics_text
        assert "system_cpu_usage_percent" in metrics_text

class TestAIIntegration:
    """Tests for AI component integration."""
    
    def test_ai_calibration_integration(self):
        """Test AI calibration module integration."""
        from src.ai_ml.ai_calibration import train_ai_calibrator, vectorized_vasicek_caps
        
        device = 'cpu'
        
        # Train model
        model, p_mean, p_std, param_mean, param_std = train_ai_calibrator(
            n_samples=500, epochs=10, device=device
        )
        
        # Test inference
        true_params = torch.tensor([[0.8, 0.03, 0.012]], device=device)
        with torch.no_grad():
            prices = vectorized_vasicek_caps(
                true_params[:, 0], true_params[:, 1], true_params[:, 2]
            )
            
            norm_prices = (prices - p_mean) / p_std
            pred_norm = model(norm_prices)
            pred_params = pred_norm * param_std + param_mean
        
        # Should produce valid predictions
        assert pred_params.shape == (1, 3)
        assert torch.all(pred_params > 0)
    
    def test_deep_hedging_integration(self):
        """Test deep hedging module integration."""
        from src.ai_ml.deep_hedging import DeepHedgingTrainer
        
        trainer = DeepHedgingTrainer(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
            T1=0.75, T2=1.0, K=0.025,
            n_paths=500, steps=20, device='cpu'
        )
        
        # Train
        policy = trainer.train(epochs=5)
        
        # Should produce valid policy
        assert policy is not None
        
        # Test inference
        state = torch.tensor([[0.5, 0.025, 0.0]])
        hedge = policy(state)
        assert hedge.shape == (1, 1)

class TestPerformanceIntegration:
    """Performance and scalability tests."""
    
    def test_api_response_time(self, client):
        """API endpoints should respond within reasonable time."""
        import time
        
        # Market data
        start = time.time()
        client.get("/api/v1/market/live?currency=USD")
        market_time = time.time() - start
        
        # Bermudan pricing
        start = time.time()
        client.post("/api/v1/pricing/bermudan", json={
            "r0": 0.03, "kappa": 0.1, "theta": 0.03, "sigma": 0.01,
            "option_maturity": 5.0, "swap_tenor": 5.0
        })
        pricing_time = time.time() - start
        
        # Should be reasonably fast
        assert market_time < 2.0, f"Market data too slow: {market_time:.2f}s"
        assert pricing_time < 5.0, f"Pricing too slow: {pricing_time:.2f}s"
    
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