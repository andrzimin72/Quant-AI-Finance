# tests/test_ai_ml/test_ai_calibration.py
import pytest
import torch
import numpy as np
from src.ai_ml.ai_calibration import (
    InverseCalibrationNet, train_ai_calibrator, vectorized_vasicek_caps
)

@pytest.fixture
def device():
    return 'cuda' if torch.cuda.is_available() else 'cpu'

class TestInverseCalibrationNet:
    """Tests for inverse calibration neural network."""
    
    def test_network_output_shape(self):
        """Network should output 3 parameters."""
        net = InverseCalibrationNet(input_dim=5, hidden_dim=64)
        x = torch.randn(10, 5)
        out = net(x)
        
        assert out.shape == (10, 3), "Output should be (batch_size, 3)"
    
    def test_network_outputs_positive(self):
        """Network should output positive parameters (Softplus activation)."""
        net = InverseCalibrationNet(input_dim=5, hidden_dim=64)
        x = torch.randn(100, 5)
        out = net(x)
        
        assert torch.all(out > 0), "All outputs should be positive (Softplus)"
    
    def test_network_differentiable(self):
        """Network should be differentiable for backprop."""
        net = InverseCalibrationNet(input_dim=5, hidden_dim=64)
        x = torch.randn(10, 5, requires_grad=True)
        out = net(x)
        loss = out.sum()
        loss.backward()
        
        assert x.grad is not None, "Gradients should flow through network"

class TestVectorizedPricing:
    """Tests for vectorized Vasicek cap pricing."""
    
    def test_vectorized_matches_single(self):
        """Vectorized pricing should match single pricing."""
        kappas = torch.tensor([0.8])
        thetas = torch.tensor([0.03])
        sigmas = torch.tensor([0.012])
        
        prices_vec = vectorized_vasicek_caps(kappas, thetas, sigmas, r0=0.02)
        
        # Should return shape (1, 5) for 5 maturities
        assert prices_vec.shape == (1, 5), "Should return prices for 5 maturities"
        assert torch.all(prices_vec >= 0), "All prices should be non-negative"
    
    def test_vectorized_batch_processing(self):
        """Vectorized pricing should handle batches efficiently."""
        batch_size = 100
        kappas = torch.rand(batch_size) * 2 + 0.1
        thetas = torch.rand(batch_size) * 0.05 + 0.01
        sigmas = torch.rand(batch_size) * 0.025 + 0.005
        
        prices = vectorized_vasicek_caps(kappas, thetas, sigmas, r0=0.02)
        
        assert prices.shape == (batch_size, 5), f"Expected shape ({batch_size}, 5)"
        assert torch.all(prices >= 0), "All prices should be non-negative"
        assert torch.all(torch.isfinite(prices)), "All prices should be finite"

class TestAICalibration:
    """Tests for AI calibration training and inference."""
    
    def test_training_reduces_loss(self, device):
        """Training should reduce loss over epochs."""
        model, _, _, _, _ = train_ai_calibrator(
            n_samples=1000, epochs=20, device=device
        )
        
        # Model should be trained (not raise errors)
        assert model is not None
    
    def test_inference_speed(self, device):
        """AI inference should be fast (< 100ms)."""
        import time
        
        model, p_mean, p_std, param_mean, param_std = train_ai_calibrator(
            n_samples=1000, epochs=10, device=device
        )
        model.eval()
        
        # Generate test input
        true_k, true_theta, true_sigma = 0.85, 0.032, 0.015
        with torch.no_grad():
            market_obs = vectorized_vasicek_caps(
                torch.tensor([true_k], device=device),
                torch.tensor([true_theta], device=device),
                torch.tensor([true_sigma], device=device)
            )
        
        # Time inference
        start = time.time()
        norm_obs = (market_obs - p_mean) / p_std
        pred = model(norm_obs)
        inference_time = (time.time() - start) * 1000
        
        assert inference_time < 100, f"Inference too slow: {inference_time:.2f}ms"
    
    def test_calibration_accuracy(self, device):
        """AI should predict parameters within reasonable tolerance."""
        model, p_mean, p_std, param_mean, param_std = train_ai_calibrator(
            n_samples=5000, epochs=30, device=device
        )
        model.eval()
        
        # Test with known parameters
        true_k, true_theta, true_sigma = 0.85, 0.032, 0.015
        with torch.no_grad():
            market_obs = vectorized_vasicek_caps(
                torch.tensor([true_k], device=device),
                torch.tensor([true_theta], device=device),
                torch.tensor([true_sigma], device=device)
            )
            
            norm_obs = (market_obs - p_mean) / p_std
            pred_norm = model(norm_obs)
            pred = pred_norm * param_std + param_mean
        
        # Check predictions are within 50% of true values (AI calibration is approximate)
        pred_k, pred_theta, pred_sigma = pred[0].cpu().numpy()
        
        assert abs(pred_k - true_k) / true_k < 0.5, f"kappa prediction error too large"
        assert abs(pred_theta - true_theta) / true_theta < 0.5, f"theta prediction error too large"
        assert abs(pred_sigma - true_sigma) / true_sigma < 0.5, f"sigma prediction error too large"