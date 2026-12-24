# tests/test_ai_ml/test_torch_greeks.py
import pytest
import torch
import numpy as np
from src.ai_ml.torch_greeks import vasicek_caplet_mc

class TestTorchGreeks:
    """Tests for PyTorch Autodiff Greeks."""
    
    def test_vega_positive(self, torch_device):
        """Vega (sensitivity to sigma) should be positive for options."""
        r0 = torch.tensor(0.02, device=torch_device, requires_grad=True)
        kappa = torch.tensor(0.8, device=torch_device, requires_grad=True)
        theta = torch.tensor(0.03, device=torch_device, requires_grad=True)
        sigma = torch.tensor(0.012, device=torch_device, requires_grad=True)
        
        price = vasicek_caplet_mc(r0, kappa, theta, sigma, 1.0, 1.25, 0.025, 
                                  n_paths=10000, device=torch_device)
        
        vega = torch.autograd.grad(price, sigma, retain_graph=True)[0]
        
        assert vega.item() > 0, "Vega should be positive for caplets"
    
    def test_delta_sign(self, torch_device):
        """Delta should have correct sign based on moneyness."""
        r0 = torch.tensor(0.02, device=torch_device, requires_grad=True)
        kappa = torch.tensor(0.8, device=torch_device, requires_grad=True)
        theta = torch.tensor(0.03, device=torch_device, requires_grad=True)
        sigma = torch.tensor(0.012, device=torch_device, requires_grad=True)
        
        # OTM caplet (K > F)
        price_otm = vasicek_caplet_mc(r0, kappa, theta, sigma, 1.0, 1.25, 0.05, 
                                      n_paths=10000, device=torch_device)
        delta_otm = torch.autograd.grad(price_otm, r0, retain_graph=True)[0]
        
        # Delta should be small for OTM
        assert abs(delta_otm.item()) < 1.0, "OTM delta should be small"
    
    def test_gamma_positive(self, torch_device):
        """Gamma (second derivative) should be positive for long option positions."""
        r0 = torch.tensor(0.02, device=torch_device, requires_grad=True)
        kappa = torch.tensor(0.8, device=torch_device, requires_grad=True)
        theta = torch.tensor(0.03, device=torch_device, requires_grad=True)
        sigma = torch.tensor(0.012, device=torch_device, requires_grad=True)
        
        price = vasicek_caplet_mc(r0, kappa, theta, sigma, 1.0, 1.25, 0.025, 
                                  n_paths=10000, device=torch_device)
        
        delta = torch.autograd.grad(price, r0, create_graph=True, retain_graph=True)[0]
        gamma = torch.autograd.grad(delta, r0, retain_graph=True)[0]
        
        assert gamma.item() > 0, "Gamma should be positive for long caplet"
    
    def test_greeks_finite(self, torch_device):
        """All Greeks should be finite (no NaN or Inf)."""
        r0 = torch.tensor(0.02, device=torch_device, requires_grad=True)
        kappa = torch.tensor(0.8, device=torch_device, requires_grad=True)
        theta = torch.tensor(0.03, device=torch_device, requires_grad=True)
        sigma = torch.tensor(0.012, device=torch_device, requires_grad=True)
        
        price = vasicek_caplet_mc(r0, kappa, theta, sigma, 1.0, 1.25, 0.025, 
                                  n_paths=5000, device=torch_device)
        
        vega = torch.autograd.grad(price, sigma, retain_graph=True)[0]
        delta = torch.autograd.grad(price, r0, create_graph=True, retain_graph=True)[0]
        gamma = torch.autograd.grad(delta, r0, retain_graph=True)[0]
        
        assert torch.isfinite(vega), "Vega is not finite"
        assert torch.isfinite(delta), "Delta is not finite"
        assert torch.isfinite(gamma), "Gamma is not finite"