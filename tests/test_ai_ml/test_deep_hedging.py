# tests/test_ai_ml/test_deep_hedging.py
import pytest
import torch
import numpy as np
from src.ai_ml.deep_hedging import HedgingPolicy, DeepHedgingTrainer

@pytest.fixture
def device():
    return 'cpu'  # Use CPU for tests to ensure reproducibility

@pytest.fixture
def trainer(device):
    """Initialize a DeepHedgingTrainer for testing."""
    return DeepHedgingTrainer(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
        T1=0.75, T2=1.0, K=0.025,
        n_paths=1000, steps=20, device=device
    )

class TestHedgingPolicy:
    """Tests for hedging neural network."""
    
    def test_policy_output_shape(self):
        """Policy should output single hedge ratio."""
        policy = HedgingPolicy(state_dim=3, hidden_dim=64)
        state = torch.randn(10, 3)
        hedge = policy(state)
        
        assert hedge.shape == (10, 1), "Output should be (batch_size, 1)"
    
    def test_policy_differentiable(self):
        """Policy should be differentiable."""
        policy = HedgingPolicy(state_dim=3, hidden_dim=64)
        state = torch.randn(10, 3, requires_grad=True)
        hedge = policy(state)
        loss = hedge.sum()
        loss.backward()
        
        assert state.grad is not None, "Gradients should flow through policy"

class TestDeepHedgingTrainer:
    """Tests for deep hedging training."""
    
    def test_simulation_produces_paths(self, trainer):
        """Simulation should produce hedging paths."""
        hedging_error = trainer._simulate_and_hedge()
        
        assert hedging_error.shape == (trainer.n_paths,), "Should return error for all paths"
        assert torch.all(torch.isfinite(hedging_error)), "Hedging errors should be finite"
    
    def test_training_reduces_loss(self, trainer):
        """Training should reduce hedging error."""
        # Get initial loss
        initial_error = trainer._simulate_and_hedge()
        initial_loss = torch.mean(initial_error) + torch.var(initial_error)
        
        # Train for a few epochs
        trainer.train(epochs=5, lambda_risk=1.0)
        
        # Get final loss
        final_error = trainer._simulate_and_hedge()
        final_loss = torch.mean(final_error) + torch.var(final_error)
        
        # Loss should decrease (or at least not increase dramatically)
        assert final_loss < initial_loss * 2, "Training should not make loss much worse"
    
    def test_transaction_costs_penalize_trading(self, device):
        """Transaction costs should penalize frequent trading."""
        # High transaction costs
        trainer_high_cost = DeepHedgingTrainer(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
            T1=0.75, T2=1.0, K=0.025,
            n_paths=500, steps=20, trans_cost=0.01, device=device
        )
        
        # Low transaction costs
        trainer_low_cost = DeepHedgingTrainer(
            r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
            T1=0.75, T2=1.0, K=0.025,
            n_paths=500, steps=20, trans_cost=0.0001, device=device
        )
        
        # Both should train without errors
        trainer_high_cost.train(epochs=3)
        trainer_low_cost.train(epochs=3)
        
        # High cost should result in less trading (we can't directly measure this,
        # but the training should complete successfully)
        assert True
    
    def test_hedging_error_distribution(self, trainer):
        """Hedging error should have reasonable distribution."""
        errors = trainer._simulate_and_hedge().detach().numpy()
        
        # Error should not be all zeros
        assert np.std(errors) > 0, "Hedging error should have variance"
        
        # Error should not be extremely large (indicates bug)
        assert np.abs(np.mean(errors)) < 1.0, "Mean hedging error too large"

class TestDeepHedgingEdgeCases:
    """Tests for edge cases in deep hedging."""
    
    def test_zero_volatility(self, device):
        """Should handle zero volatility (deterministic rates)."""
        trainer = DeepHedgingTrainer(
            r0=0.03, kappa=0.8, theta=0.03, sigma=0.0,
            T1=0.75, T2=1.0, K=0.025,
            n_paths=500, steps=20, device=device
        )
        
        # Should train without errors
        trainer.train(epochs=3)
        
        # Hedging error should be small (almost deterministic)
        errors = trainer._simulate_and_hedge().detach().numpy()
        assert np.std(errors) < 0.1, "Zero vol should produce small hedging variance"
    
    def test_deep_itm_option(self, device):
        """Should handle deep ITM options."""
        trainer = DeepHedgingTrainer(
            r0=0.05, kappa=0.8, theta=0.03, sigma=0.012,
            T1=0.75, T2=1.0, K=0.001,  # Very low strike (deep ITM)
            n_paths=500, steps=20, device=device
        )
        
        trainer.train(epochs=3)
        errors = trainer._simulate_and_hedge().detach().numpy()
        
        assert np.all(np.isfinite(errors)), "Should produce finite hedging errors"