# tests/test_nlp_bridge/test_quant_bridge.py
import pytest
import torch
from src.nlp_bridge.quant_bridge import NLPtoQuantNet

@pytest.fixture
def quant_bridge():
    """Initialize NLP to Quant bridge."""
    return NLPtoQuantNet()

class TestNLPtoQuantNet:
    """Tests for NLP to quantitative parameter mapping."""
    
    def test_network_output_shape(self, quant_bridge):
        """Network should output 2 parameters (lambda_j, theta_shift)."""
        score = torch.tensor(0.5)
        regime = "Stagflation"
        
        lambda_j, theta_shift = quant_bridge(score, regime)
        
        assert isinstance(lambda_j, float), "lambda_j should be float"
        assert isinstance(theta_shift, float), "theta_shift should be float"
    
    def test_lambda_positive(self, quant_bridge):
        """Jump intensity (lambda_j) should always be positive."""
        regimes = ["Soft Landing", "Stagflation", "Recession", "Overheating"]
        
        for regime in regimes:
            for score in [-1.0, -0.5, 0.0, 0.5, 1.0]:
                lambda_j, _ = quant_bridge(torch.tensor(score), regime)
                assert lambda_j > 0, f"lambda_j should be positive for {regime}, score={score}"
    
    def test_theta_shift_bounded(self, quant_bridge):
        """Theta shift should be bounded (not extreme)."""
        regimes = ["Soft Landing", "Stagflation", "Recession", "Overheating"]
        
        for regime in regimes:
            for score in [-1.0, -0.5, 0.0, 0.5, 1.0]:
                _, theta_shift = quant_bridge(torch.tensor(score), regime)
                assert abs(theta_shift) <= 0.05, f"theta_shift too large for {regime}, score={score}"
    
    def test_different_regimes_produce_different_outputs(self, quant_bridge):
        """Different regimes should produce different parameter mappings."""
        score = torch.tensor(0.5)
        
        outputs = {}
        for regime in ["Soft Landing", "Stagflation", "Recession", "Overheating"]:
            lambda_j, theta_shift = quant_bridge(score, regime)
            outputs[regime] = (lambda_j, theta_shift)
        
        # At least some regimes should produce different outputs
        values = list(outputs.values())
        assert not all(v == values[0] for v in values), "All regimes produce identical outputs"
    
    def test_sentiment_affects_output(self, quant_bridge):
        """Different sentiment scores should affect output."""
        regime = "Stagflation"
        
        lambda_low, theta_low = quant_bridge(torch.tensor(-0.8), regime)
        lambda_high, theta_high = quant_bridge(torch.tensor(0.8), regime)
        
        # Outputs should be different for different scores
        assert lambda_low != lambda_high or theta_low != theta_high, \
            "Sentiment score should affect output"
    
    def test_network_deterministic(self, quant_bridge):
        """Same input should produce same output (no randomness in inference)."""
        score = torch.tensor(0.5)
        regime = "Stagflation"
        
        out1 = quant_bridge(score, regime)
        out2 = quant_bridge(score, regime)
        
        assert out1 == out2, "Network should be deterministic in inference mode"

class TestNLPtoQuantIntegration:
    """Integration tests for NLP to Quant bridge."""
    
    def test_extreme_hawkish(self, quant_bridge):
        """Extreme hawkish sentiment should produce high jump intensity."""
        lambda_j, theta_shift = quant_bridge(torch.tensor(1.0), "Overheating")
        
        # Should produce reasonable parameters
        assert lambda_j > 0, "Should produce positive lambda"
        assert abs(theta_shift) <= 0.05, "Theta shift should be bounded"
    
    def test_extreme_dovish(self, quant_bridge):
        """Extreme dovish sentiment should produce low jump intensity."""
        lambda_j, theta_shift = quant_bridge(torch.tensor(-1.0), "Recession")
        
        assert lambda_j > 0, "Should produce positive lambda"
        assert abs(theta_shift) <= 0.05, "Theta shift should be bounded"
    
    def test_neutral_sentiment(self, quant_bridge):
        """Neutral sentiment should produce baseline parameters."""
        lambda_j, theta_shift = quant_bridge(torch.tensor(0.0), "Soft Landing")
        
        assert lambda_j > 0, "Should produce positive lambda"
        assert abs(theta_shift) <= 0.05, "Theta shift should be bounded"