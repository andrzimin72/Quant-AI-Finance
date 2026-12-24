# tests/test_advanced_sde/test_sabr.py
import pytest
import torch
import numpy as np
from src.advanced_sde.sabr_calibration import sabr_black_volatility, SABRCalibrator

class TestSABRModel:
    """Tests for SABR stochastic volatility model."""
    
    def test_sabr_vol_positive(self):
        """SABR implied volatility should always be positive."""
        F = torch.tensor(0.03)
        K = torch.tensor([0.01, 0.02, 0.03, 0.04, 0.05])
        T = 5.0
        alpha, beta, rho, nu = 0.05, 0.5, -0.3, 0.4
        
        vols = sabr_black_volatility(F, K, T, 
                                     torch.tensor(alpha), torch.tensor(beta),
                                     torch.tensor(rho), torch.tensor(nu))
        
        assert torch.all(vols > 0), "All SABR vols must be positive"
    
    def test_sabr_atm_smile(self):
        """ATM vol should be close to alpha parameter."""
        F = torch.tensor(0.03)
        K = torch.tensor([0.03])  # ATM
        T = 1.0
        alpha = 0.05
        beta, rho, nu = 0.5, 0.0, 0.0  # Simplified case
        
        vol = sabr_black_volatility(F, K, T,
                                    torch.tensor(alpha), torch.tensor(beta),
                                    torch.tensor(rho), torch.tensor(nu))
        
        # ATM vol should be close to alpha (with some correction terms)
        assert abs(vol.item() - alpha) < 0.02, "ATM vol deviates too much from alpha"
    
    def test_sabr_calibration_convergence(self):
        """SABR calibration should converge to reasonable parameters."""
        F = 0.03
        T = 5.0
        strikes = np.linspace(0.01, 0.05, 10)
        
        # Generate synthetic market vols
        true_alpha, true_beta, true_rho, true_nu = 0.04, 0.5, -0.3, 0.4
        K_tensor = torch.tensor(strikes, dtype=torch.float32)
        F_tensor = torch.tensor(F, dtype=torch.float32)
        
        market_vols = sabr_black_volatility(
            F_tensor, K_tensor, T,
            torch.tensor(true_alpha), torch.tensor(true_beta),
            torch.tensor(true_rho), torch.tensor(true_nu)
        ).numpy()
        
        # Calibrate
        calibrator = SABRCalibrator(F=F, T=T, device='cpu')
        alpha, beta, rho, nu = calibrator.calibrate(strikes, market_vols, epochs=200)
        
        # Calibrated params should be close to true params
        assert abs(alpha.item() - true_alpha) < 0.01, "Alpha calibration error too large"
        assert abs(beta.item() - true_beta) < 0.1, "Beta calibration error too large"
    
    def test_sabr_no_nan(self):
        """SABR should not produce NaN for edge cases."""
        F = torch.tensor(0.03)
        K = torch.tensor([0.001, 0.03, 0.1])  # Extreme strikes
        T = 10.0
        alpha, beta, rho, nu = 0.05, 0.5, -0.9, 0.8
        
        vols = sabr_black_volatility(F, K, T,
                                     torch.tensor(alpha), torch.tensor(beta),
                                     torch.tensor(rho), torch.tensor(nu))
        
        assert not torch.any(torch.isnan(vols)), "SABR produced NaN"
        assert not torch.any(torch.isinf(vols)), "SABR produced Inf"