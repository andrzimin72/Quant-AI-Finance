# tests/test_modern/test_trinomial_tree.py
import pytest
import numpy as np
from src.modern.trinomial_tree import HullWhiteTrinomialTree

@pytest.fixture
def tree_params():
    """Standard Hull-White parameters for tree."""
    return {
        "r0": 0.03,
        "kappa": 0.1,
        "theta": 0.03,
        "sigma": 0.01,
        "T": 5.0,
        "n_steps": 50
    }

@pytest.fixture
def swap_cashflows():
    """Mock swap cash flows for Bermudan pricing."""
    cf_times = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    cf_amounts = np.array([0.03, 0.03, 0.03, 0.03, 1.03])
    exercise_times = np.array([1.0, 2.0, 3.0, 4.0])
    return exercise_times, cf_amounts, cf_times

class TestTrinomialTreeConstruction:
    """Tests for trinomial tree construction."""
    
    def test_tree_builds_successfully(self, tree_params):
        """Tree should build without errors."""
        tree = HullWhiteTrinomialTree(**tree_params)
        assert tree.rates.shape[0] == tree_params['n_steps'] + 1
    
    def test_tree_rates_are_finite(self, tree_params):
        """All rates in tree should be finite."""
        tree = HullWhiteTrinomialTree(**tree_params)
        assert np.all(np.isfinite(tree.rates)), "Tree contains non-finite rates"
    
    def test_tree_probabilities_sum_to_one(self, tree_params):
        """Transition probabilities should sum to 1 at each node."""
        tree = HullWhiteTrinomialTree(**tree_params)
        
        # Check a sample of nodes
        for i in range(0, tree.n_steps, 10):
            for j in range(-2, 3):
                idx = tree.max_nodes + j
                prob_sum = tree.pu[i, idx] + tree.pm[i, idx] + tree.pd[i, idx]
                
                # Allow small numerical error
                if prob_sum > 0:  # Only check active nodes
                    assert abs(prob_sum - 1.0) < 0.01, f"Probabilities don't sum to 1 at step {i}, node {j}"
    
    def test_tree_probabilities_non_negative(self, tree_params):
        """All transition probabilities should be non-negative."""
        tree = HullWhiteTrinomialTree(**tree_params)
        
        assert np.all(tree.pu >= 0), "Negative up probabilities"
        assert np.all(tree.pm >= 0), "Negative middle probabilities"
        assert np.all(tree.pd >= 0), "Negative down probabilities"

class TestBermudanPricing:
    """Tests for Bermudan swaption pricing."""
    
    def test_bermudan_price_non_negative(self, tree_params, swap_cashflows):
        """Bermudan price should be non-negative."""
        tree = HullWhiteTrinomialTree(**tree_params)
        ex_times, cf_amounts, cf_times = swap_cashflows
        
        price = tree.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=1.0)
        
        assert price >= 0, "Bermudan price should be non-negative"
    
    def test_bermudan_greater_than_european(self, tree_params, swap_cashflows):
        """Bermudan should be >= European (early exercise premium)."""
        tree = HullWhiteTrinomialTree(**tree_params)
        ex_times, cf_amounts, cf_times = swap_cashflows
        
        # Bermudan (multiple exercise dates)
        bermudan_price = tree.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=1.0)
        
        # European (only last exercise date)
        european_price = tree.price_bermudan_swaption(
            np.array([ex_times[-1]]), cf_amounts, cf_times, strike_npv=1.0
        )
        
        # Bermudan should be >= European (with small tolerance for numerical error)
        assert bermudan_price >= european_price - 1e-6, "Bermudan should be >= European"
    
    def test_bermudan_increases_with_volatility(self, swap_cashflows):
        """Bermudan price should increase with higher volatility."""
        ex_times, cf_amounts, cf_times = swap_cashflows
        
        # Low volatility
        tree_low_vol = HullWhiteTrinomialTree(r0=0.03, kappa=0.1, theta=0.03, sigma=0.005, T=5.0, n_steps=50)
        price_low = tree_low_vol.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=1.0)
        
        # High volatility
        tree_high_vol = HullWhiteTrinomialTree(r0=0.03, kappa=0.1, theta=0.03, sigma=0.02, T=5.0, n_steps=50)
        price_high = tree_high_vol.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=1.0)
        
        assert price_high > price_low, "Higher vol should increase Bermudan price"
    
    def test_bermudan_decreases_with_strike(self, tree_params, swap_cashflows):
        """Bermudan price should decrease with higher strike."""
        tree = HullWhiteTrinomialTree(**tree_params)
        ex_times, cf_amounts, cf_times = swap_cashflows
        
        # Low strike (ITM)
        price_low_strike = tree.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=0.95)
        
        # High strike (OTM)
        price_high_strike = tree.price_bermudan_swaption(ex_times, cf_amounts, cf_times, strike_npv=1.05)
        
        assert price_low_strike > price_high_strike, "Lower strike should increase Bermudan price"

class TestTreeEdgeCases:
    """Tests for edge cases in trinomial tree."""
    
    def test_zero_volatility(self):
        """Tree should handle zero volatility (deterministic rates)."""
        tree = HullWhiteTrinomialTree(r0=0.03, kappa=0.1, theta=0.03, sigma=0.0, T=5.0, n_steps=50)
        
        # Should still build tree
        assert tree.rates.shape[0] == 51
        
        # All paths should converge to same rate
        final_rates = tree.rates[-1, :]
        non_zero_rates = final_rates[final_rates != 0]
        if len(non_zero_rates) > 0:
            assert np.std(non_zero_rates) < 0.01, "Zero vol should produce deterministic rates"
    
    def test_high_mean_reversion(self):
        """Tree should handle high mean reversion (kappa)."""
        tree = HullWhiteTrinomialTree(r0=0.03, kappa=5.0, theta=0.03, sigma=0.01, T=5.0, n_steps=50)
        
        # Should build successfully
        assert np.all(np.isfinite(tree.rates))
    
    def test_short_maturity(self):
        """Tree should handle very short maturity."""
        tree = HullWhiteTrinomialTree(r0=0.03, kappa=0.1, theta=0.03, sigma=0.01, T=0.1, n_steps=10)
        
        assert tree.rates.shape[0] == 11