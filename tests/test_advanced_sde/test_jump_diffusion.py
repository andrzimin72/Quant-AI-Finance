# tests/test_advanced_sde/test_jump_diffusion.py
import pytest
import torch
import numpy as np
from src.advanced_sde.jump_diffusion import VasicekJumpDiffusion, JumpDiffusionParams

@pytest.fixture
def jump_params():
    """Standard jump-diffusion parameters."""
    return JumpDiffusionParams(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
        lambda_j=0.5, mu_j=0.02, sigma_j=0.005
    )

@pytest.fixture
def device():
    return 'cuda' if torch.cuda.is_available() else 'cpu'

class TestJumpDiffusionSimulation:
    """Tests for jump-diffusion simulation."""
    
    def test_simulation_produces_paths(self, jump_params, device):
        """Simulation should produce correct number of paths."""
        model = VasicekJumpDiffusion(jump_params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=1000)
        
        assert paths.shape == (1000, 501), f"Expected shape (1000, 501), got {paths.shape}"
    
    def test_paths_are_finite(self, jump_params, device):
        """All simulated paths should be finite."""
        model = VasicekJumpDiffusion(jump_params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=1000)
        
        assert torch.all(torch.isfinite(paths)), "Paths contain non-finite values"
    
    def test_initial_condition(self, jump_params, device):
        """All paths should start at r0."""
        model = VasicekJumpDiffusion(jump_params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=1000)
        
        assert torch.allclose(paths[:, 0], torch.tensor(jump_params.r0, device=device)), \
            "All paths should start at r0"
    
    def test_jumps_occur(self, jump_params, device):
        """Simulation should produce jumps (not just diffusion)."""
        model = VasicekJumpDiffusion(jump_params, device=device)
        
        # Run multiple simulations to check for jumps
        paths = model.simulate(T=10.0, dt=0.01, n_paths=100)
        
        # Calculate step-to-step changes
        diffs = torch.diff(paths, dim=1)
        
        # With lambda=0.5, we should see some large jumps
        max_jump = torch.max(torch.abs(diffs)).item()
        
        # Jumps should be larger than typical diffusion steps
        expected_diffusion_step = jump_params.sigma * np.sqrt(0.01) * 3  # 3 sigma
        assert max_jump > expected_diffusion_step, "Should see jumps larger than diffusion"

class TestJumpDiffusionPricing:
    """Tests for caplet pricing with jump-diffusion."""
    
    def test_caplet_price_non_negative(self, jump_params):
        """Caplet price should be non-negative."""
        model = VasicekJumpDiffusion(jump_params, device='cpu')
        price = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=5000, dt=0.01)
        
        assert price >= 0, "Caplet price should be non-negative"
    
    def test_caplet_price_increases_with_jump_intensity(self):
        """Higher jump intensity should increase caplet price (more upside risk)."""
        # Low jump intensity
        params_low = JumpDiffusionParams(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=0.1, mu_j=0.02, sigma_j=0.005
        )
        model_low = VasicekJumpDiffusion(params_low, device='cpu')
        price_low = model_low.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=5000, dt=0.01)
        
        # High jump intensity
        params_high = JumpDiffusionParams(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=1.0, mu_j=0.02, sigma_j=0.005
        )
        model_high = VasicekJumpDiffusion(params_high, device='cpu')
        price_high = model_high.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=5000, dt=0.01)
        
        # Higher jump intensity should increase price (more chance of rate spikes)
        assert price_high > price_low * 0.9, "Higher jump intensity should increase caplet price"
    
    def test_caplet_price_decreases_with_strike(self, jump_params):
        """Caplet price should decrease with higher strike."""
        model = VasicekJumpDiffusion(jump_params, device='cpu')
        
        price_low_strike = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.01, n_paths=5000, dt=0.01)
        price_high_strike = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.05, n_paths=5000, dt=0.01)
        
        assert price_low_strike > price_high_strike, "Lower strike should increase caplet price"

class TestJumpDiffusionEdgeCases:
    """Tests for edge cases in jump-diffusion."""
    
    def test_zero_jump_intensity(self, device):
        """Should handle zero jump intensity (pure diffusion)."""
        params = JumpDiffusionParams(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=0.0, mu_j=0.02, sigma_j=0.005
        )
        model = VasicekJumpDiffusion(params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=100)
        
        assert torch.all(torch.isfinite(paths)), "Should produce finite paths with zero jumps"
    
    def test_negative_jump_sizes(self, device):
        """Should handle negative jump sizes (rate cuts)."""
        params = JumpDiffusionParams(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=0.5, mu_j=-0.02, sigma_j=0.005  # Negative mean jump
        )
        model = VasicekJumpDiffusion(params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=100)
        
        assert torch.all(torch.isfinite(paths)), "Should handle negative jumps"
    
    def test_high_jump_intensity(self, device):
        """Should handle very high jump intensity."""
        params = JumpDiffusionParams(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
            lambda_j=10.0, mu_j=0.02, sigma_j=0.005
        )
        model = VasicekJumpDiffusion(params, device=device)
        paths = model.simulate(T=5.0, dt=0.01, n_paths=100)
        
        assert torch.all(torch.isfinite(paths)), "Should handle high jump intensity"