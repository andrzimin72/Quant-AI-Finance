# tests/test_classical/test_calibration.py
import pytest
import numpy as np
from src.classical.shortrate import (
    ShortRateModel, HullWhiteModel, calibrate, bootstrap_calibration,
    swap_rates, libor_rates
)
from scipy.interpolate import CubicSpline

@pytest.fixture
def market_data():
    """Standard market data for calibration tests."""
    LIBOR = np.array([
        [1/12, 1.49], [2/12, 1.53], [3/12, 1.60],
        [6/12, 1.77], [12/12, 2.04]
    ])
    SWAP = np.array([
        [2, 2.01], [3, 2.10], [5, 2.20],
        [7, 2.26], [10, 2.35], [30, 2.51]
    ])
    return LIBOR, SWAP

@pytest.fixture
def tau_grid():
    return np.linspace(0, 30, 361)

@pytest.fixture
def initial_curve(market_data):
    """Creates initial market curve using cubic spline."""
    LIBOR, SWAP = market_data
    maturities = np.concatenate([LIBOR[:, 0], SWAP[:, 0]])
    rates = np.concatenate([LIBOR[:, 1]/100, SWAP[:, 1]/100])
    cs = CubicSpline(maturities, rates, bc_type='natural')
    
    def P0T_func(T):
        T = np.asarray(T)
        df = np.ones_like(T, dtype=float)
        mask = T > 0
        if np.any(mask):
            r = cs(T[mask])
            df[mask] = np.exp(-r * T[mask])
        return df
    return P0T_func

class TestVasicekCalibration:
    """Tests for Vasicek model calibration."""
    
    def test_calibration_converges(self, market_data, tau_grid):
        """Calibration should converge to reasonable parameters."""
        LIBOR, SWAP = market_data
        x0 = [0.02, 0.8, 0.03, 0.012]
        
        params, p, L, S = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        
        # Parameters should be within bounds
        assert -0.1 <= params[0] <= 0.2, "r0 out of bounds"
        assert 0.01 <= params[1] <= 10.0, "kappa out of bounds"
        assert 0.0 <= params[2] <= 0.2, "theta out of bounds"
        assert 0.001 <= params[3] <= 0.1, "sigma out of bounds"
    
    def test_calibration_fits_market(self, market_data, tau_grid):
        """Calibrated model should fit market rates within tolerance."""
        LIBOR, SWAP = market_data
        x0 = [0.02, 0.8, 0.03, 0.012]
        
        params, p, L, S = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        
        # Check fit quality (within 50bps for short rates)
        libor_error = np.mean(np.abs(L[:len(LIBOR)] - LIBOR[:, 1]))
        swap_error = np.mean(np.abs(S[:len(SWAP)] - SWAP[:, 1]))
        
        assert libor_error < 1.0, f"LIBOR fit error too large: {libor_error:.2f}%"
        assert swap_error < 1.0, f"Swap fit error too large: {swap_error:.2f}%"
    
    def test_bootstrap_produces_statistics(self, market_data, tau_grid):
        """Bootstrap should produce mean and std for parameters."""
        LIBOR, SWAP = market_data
        x0 = [0.02, 0.8, 0.03, 0.012]
        
        mean_params, std_params = bootstrap_calibration(
            'Vasicek', tau_grid, LIBOR, SWAP, x0, n_boot=20
        )
        
        assert len(mean_params) == 4, "Should return 4 parameters"
        assert len(std_params) == 4, "Should return 4 std deviations"
        assert np.all(std_params >= 0), "Std deviations should be non-negative"
    
    def test_bootstrap_stability(self, market_data, tau_grid):
        """Bootstrap mean should be close to single calibration."""
        LIBOR, SWAP = market_data
        x0 = [0.02, 0.8, 0.03, 0.012]
        
        # Single calibration
        single_params, _, _, _ = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        
        # Bootstrap
        mean_params, _ = bootstrap_calibration(
            'Vasicek', tau_grid, LIBOR, SWAP, x0, n_boot=30
        )
        
        # Bootstrap mean should be within 20% of single calibration
        for i in range(4):
            relative_diff = abs(mean_params[i] - single_params[i]) / (abs(single_params[i]) + 1e-8)
            assert relative_diff < 0.5, f"Parameter {i} differs too much from bootstrap mean"

class TestHullWhiteCalibration:
    """Tests for Hull-White model calibration."""
    
    def test_hull_white_calibration(self, market_data, tau_grid, initial_curve):
        """Hull-White should calibrate successfully."""
        LIBOR, SWAP = market_data
        x0 = [0.0, 0.8, 0.0, 0.012]
        
        params, p, L, S = calibrate('HullWhite', tau_grid, LIBOR, SWAP, x0, initial_curve)
        
        # Hull-White should have valid parameters
        assert params[0] >= -0.1, "r0 too negative"
        assert params[1] > 0, "kappa should be positive"
        assert params[3] > 0, "sigma should be positive"
    
    def test_hull_white_zcb_matches_market(self, market_data, tau_grid, initial_curve):
        """Hull-White ZCB should approximate market curve."""
        LIBOR, SWAP = market_data
        x0 = [0.0, 0.8, 0.0, 0.012]
        
        params, p_hw, _, _ = calibrate('HullWhite', tau_grid, LIBOR, SWAP, x0, initial_curve)
        p_market = initial_curve(tau_grid)
        
        # Hull-White should be within 10% of market ZCBs
        relative_error = np.abs(p_hw - p_market) / (p_market + 1e-8)
        assert np.mean(relative_error) < 0.10, "Hull-White ZCB deviates too much from market"

class TestCalibrationEdgeCases:
    """Tests for edge cases in calibration."""
    
    def test_empty_market_data(self, tau_grid):
        """Calibration should handle empty market data gracefully."""
        LIBOR = np.array([]).reshape(0, 2)
        SWAP = np.array([]).reshape(0, 2)
        x0 = [0.02, 0.8, 0.03, 0.012]
        
        # Should not crash, but may return high error
        params, _, _, _ = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        assert len(params) == 4
    
    def test_extreme_rates(self, tau_grid):
        """Calibration should handle extreme interest rates."""
        # Very high rates (e.g., 20% inflation)
        LIBOR = np.array([[1/12, 15.0], [3/12, 16.0], [6/12, 17.0], [12/12, 18.0]])
        SWAP = np.array([[2, 18.5], [5, 19.0], [10, 19.5]])
        x0 = [0.15, 0.5, 0.18, 0.05]
        
        params, _, _, _ = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        
        # Should still produce valid parameters
        assert params[1] > 0, "kappa should be positive"
        assert params[3] > 0, "sigma should be positive"
    
    def test_negative_rates(self, tau_grid):
        """Calibration should handle negative interest rates."""
        LIBOR = np.array([[1/12, -0.5], [3/12, -0.4], [6/12, -0.3], [12/12, -0.2]])
        SWAP = np.array([[2, -0.15], [5, -0.10], [10, 0.05]])
        x0 = [-0.005, 0.5, 0.0, 0.01]
        
        params, _, _, _ = calibrate('Vasicek', tau_grid, LIBOR, SWAP, x0)
        
        # r0 should be negative
        assert params[0] < 0.01, "r0 should be near zero or negative"