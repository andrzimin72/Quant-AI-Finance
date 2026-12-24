# tests/test_risk/test_xva.py
import pytest
import numpy as np
from src.risk.xva_engine import XVAEngine

class TestXVAEngine:
    """Tests for Counterparty Credit Risk (XVA) calculations."""
    
    def test_expected_exposure_non_negative(self):
        """Expected Exposure should always be non-negative."""
        engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
        
        r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=1000)
        monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
        
        ee_profile, cva = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=0.015, recovery_rate=0.40
        )
        
        assert np.all(ee_profile >= 0), "EE must be non-negative"
    
    def test_cva_non_negative(self):
        """CVA should be non-negative."""
        engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
        
        r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=1000)
        monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
        
        ee_profile, cva = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=0.015, recovery_rate=0.40
        )
        
        assert cva >= 0, "CVA must be non-negative"
    
    def test_cva_increases_with_hazard_rate(self):
        """CVA should increase with higher hazard rate (default probability)."""
        engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
        
        r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=1000)
        monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
        
        _, cva_low = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=0.005, recovery_rate=0.40
        )
        
        _, cva_high = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=0.05, recovery_rate=0.40
        )
        
        assert cva_high > cva_low, "CVA should increase with hazard rate"
    
    def test_exposure_hump_shape(self):
        """EE profile should have a 'hump' shape (peak in middle, zero at endpoints)."""
        engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
        
        r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=2000)
        monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
        
        ee_profile, _ = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=0.015, recovery_rate=0.40
        )
        
        # EE should peak somewhere in the middle
        max_idx = np.argmax(ee_profile)
        assert 0 < max_idx < len(ee_profile) - 1, "EE should peak in the middle"