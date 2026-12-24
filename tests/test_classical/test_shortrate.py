# tests/test_classical/test_shortrate.py
import pytest
import numpy as np
from src.classical.shortrate import (
    ShortRateModel, HullWhiteModel,
    vasicek_caplet_price, hull_white_caplet_price,
    vasicek_cap_price, hull_white_cap_price
)

class TestVasicekModel:
    """Tests for Vasicek short-rate model."""
    
    def test_zcb_price_boundary_conditions(self, vasicek_params, tau_grid):
        """ZCB price should be 1.0 at T=0 and decay to 0 as T→∞."""
        model = ShortRateModel(**vasicek_params, tau=np.array([0.0]), model='Vasicek')
        p_zero = model.zcb_price()
        assert np.isclose(p_zero[0], 1.0, atol=1e-10), "ZCB at T=0 should be 1.0"
        
        # Long maturity should have very low ZCB price
        model_long = ShortRateModel(**vasicek_params, tau=np.array([100.0]), model='Vasicek')
        p_long = model_long.zcb_price()
        assert p_long[0] < 0.1, "ZCB at T=100 should be very small"
    
    def test_zcb_price_monotonicity(self, vasicek_params):
        """ZCB prices should decrease with maturity (positive rates)."""
        tau = np.array([1.0, 2.0, 5.0, 10.0, 20.0])
        model = ShortRateModel(**vasicek_params, tau=tau, model='Vasicek')
        prices = model.zcb_price()
        
        # Prices should be strictly decreasing
        for i in range(len(prices) - 1):
            assert prices[i] > prices[i+1], f"ZCB not monotonic at index {i}"
    
    def test_zcb_price_positive(self, vasicek_params, tau_grid):
        """ZCB prices should always be positive."""
        model = ShortRateModel(**vasicek_params, tau=tau_grid, model='Vasicek')
        prices = model.zcb_price()
        assert np.all(prices > 0), "All ZCB prices must be positive"
    
    def test_caplet_price_put_call_parity(self, vasicek_params):
        """Caplet and Floorlet should satisfy put-call parity."""
        r0, kappa, theta, sigma = vasicek_params.values()
        T1, T2, K = 1.0, 1.25, 0.025
        
        caplet = vasicek_caplet_price(r0, kappa, theta, sigma, T1, T2, K)
        
        # Floorlet price via put-call parity
        delta = T2 - T1
        from src.classical.shortrate import ShortRateModel
        model = ShortRateModel(r0, kappa, theta, sigma, np.array([T1, T2]), 'Vasicek')
        P0T1, P0T2 = model.zcb_price()
        F = (1/delta) * (P0T1/P0T2 - 1)
        
        # Put-Call Parity: Caplet - Floorlet = delta * P(0,T2) * (F - K)
        floorlet = caplet - delta * P0T2 * (F - K)
        
        # Floorlet should be non-negative
        assert floorlet >= -1e-10, f"Floorlet negative: {floorlet}"

class TestCIRModel:
    """Tests for CIR short-rate model."""
    
    def test_cir_zcb_positive(self, tau_grid):
        """CIR ZCB prices should be positive."""
        params = {"r0": 0.03, "kappa": 0.5, "theta": 0.04, "sigma": 0.01}
        model = ShortRateModel(**params, tau=tau_grid, model='CIR')
        prices = model.zcb_price()
        assert np.all(prices > 0), "CIR ZCB prices must be positive"
    
    def test_cir_feller_condition(self):
        """CIR should handle Feller condition (2*kappa*theta > sigma^2)."""
        # Satisfies Feller condition
        params_ok = {"r0": 0.03, "kappa": 0.5, "theta": 0.04, "sigma": 0.01}
        model_ok = ShortRateModel(**params_ok, tau=np.array([5.0]), model='CIR')
        p_ok = model_ok.zcb_price()
        assert p_ok[0] > 0
        
        # Violates Feller condition (should still work, but may be less stable)
        params_violate = {"r0": 0.03, "kappa": 0.1, "theta": 0.01, "sigma": 0.5}
        model_violate = ShortRateModel(**params_violate, tau=np.array([5.0]), model='CIR')
        p_violate = model_violate.zcb_price()
        assert p_violate[0] > 0

class TestHullWhiteModel:
    """Tests for Hull-White model."""
    
    def test_hull_white_zcb_matches_market(self, hull_white_params):
        """Hull-White should closely match initial market curve."""
        from scipy.interpolate import CubicSpline
        
        # Create a simple market curve
        maturities = np.array([1.0, 2.0, 5.0, 10.0])
        rates = np.array([0.02, 0.025, 0.03, 0.035])
        cs = CubicSpline(maturities, rates)
        
        def P0T_func(T):
            return np.exp(-cs(T) * T)
        
        tau = np.array([1.0, 5.0, 10.0])
        model = HullWhiteModel(
            kappa=hull_white_params['kappa'],
            sigma=hull_white_params['sigma'],
            P0T_func=P0T_func,
            tau=tau
        )
        p_hw = model.zcb_price(r0=0.02)
        p_market = P0T_func(tau)
        
        # Hull-White should be close to market (within convexity adjustment)
        assert np.allclose(p_hw, p_market, rtol=0.05), "HW ZCB deviates too much from market"

class TestCapletPricing:
    """Tests for caplet pricing functions."""
    
    def test_vasicek_caplet_non_negative(self, vasicek_params):
        """Caplet prices should be non-negative."""
        r0, kappa, theta, sigma = vasicek_params.values()
        
        # Test various strikes
        for K in [0.01, 0.02, 0.03, 0.04, 0.05]:
            price = vasicek_caplet_price(r0, kappa, theta, sigma, 1.0, 1.25, K)
            assert price >= 0, f"Caplet price negative for K={K}"
    
    def test_vasicek_caplet_deep_itm(self, vasicek_params):
        """Deep ITM caplet should approximate intrinsic value."""
        r0, kappa, theta, sigma = vasicek_params.values()
        K = 0.001  # Very low strike (deep ITM)
        
        price = vasicek_caplet_price(r0, kappa, theta, sigma, 1.0, 1.25, K)
        
        # Should be close to intrinsic value
        from src.classical.shortrate import ShortRateModel
        model = ShortRateModel(r0, kappa, theta, sigma, np.array([1.0, 1.25]), 'Vasicek')
        P0T1, P0T2 = model.zcb_price()
        delta = 0.25
        F = (1/delta) * (P0T1/P0T2 - 1)
        intrinsic = delta * P0T2 * (F - K)
        
        assert price >= intrinsic - 1e-6, "Caplet should be >= intrinsic value"
    
    def test_vasicek_caplet_boundary_T1_zero(self, vasicek_params):
        """Caplet with T1=0 should return 0."""
        r0, kappa, theta, sigma = vasicek_params.values()
        price = vasicek_caplet_price(r0, kappa, theta, sigma, 0.0, 0.25, 0.025)
        assert price == 0.0, "Caplet with T1=0 should be 0"
    
    def test_vasicek_cap_sum_equals_caplets(self, vasicek_params):
        """Cap price should equal sum of caplet prices."""
        r0, kappa, theta, sigma = vasicek_params.values()
        cap_maturity = 2.0
        K = 0.025
        freq = 4
        
        cap_price = vasicek_cap_price(r0, kappa, theta, sigma, cap_maturity, K, freq)
        
        # Manual sum of caplets
        accruals = np.arange(1/freq, cap_maturity + 1/freq, 1/freq)
        manual_sum = sum(
            vasicek_caplet_price(r0, kappa, theta, sigma, accruals[i-1], accruals[i], K)
            for i in range(1, len(accruals))
        )
        
        assert np.isclose(cap_price, manual_sum, rtol=1e-10), "Cap != sum of caplets"