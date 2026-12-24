import torch
import numpy as np
import time

# ==========================================
# PYTORCH VASICEK CAPLET PRICER & GREEKS
# ==========================================
def vasicek_caplet_mc(r0, kappa, theta, sigma, T1, T2, K, 
                      n_paths=100000, dt=0.01, device='cpu'):
    """
    Prices a Caplet using Vasicek MC and keeps the graph intact for Autodiff.
    """
    steps = int(T2 / dt)
    tau = T2 - T1
    delta = tau # Assuming caplet tenor matches the step for simplicity, or use specific tenor
    
    # 1. Initialize Paths
    r = torch.zeros(n_paths, steps + 1, device=device, dtype=torch.float32)
    r[:, 0] = r0
    
    # Generate random shocks (Standard Normal)
    # Note: We don't need gradients for the random shocks (dW), just the parameters.
    dW = torch.randn(n_paths, steps, device=device, dtype=torch.float32) * np.sqrt(dt)
    
    # 2. Euler-Maruyama Simulation (The "Forward Pass")
    for i in range(steps):
        # dr = kappa * (theta - r) * dt + sigma * dW
        r[:, i+1] = r[:, i] + kappa * (theta - r[:, i]) * dt + sigma * dW[:, i]
        
    # 3. Extract Rate at T1
    idx_T1 = int(T1 / dt)
    r_T1 = r[:, idx_T1]
    
    # 4. Analytical Vasicek ZCB P(T1, T2) conditional on r(T1)
    # These formulas are fully differentiable with respect to kappa, theta, and sigma!
    B = (1.0 - torch.exp(-kappa * tau)) / kappa
    A = (theta - (sigma**2) / (2.0 * kappa**2)) * (B - tau) - (sigma**2 * B**2) / (4.0 * kappa)
    
    P_T1_T2 = torch.exp(A - B * r_T1)
    
    # 5. Calculate Forward Rate and Payoff
    L_T1_T2 = (1.0 / P_T1_T2 - 1.0) / tau
    
    # CRITICAL: Use torch.relu instead of max() to keep the computation graph unbroken!
    payoff_T2 = tau * torch.relu(L_T1_T2 - K)
    
    # 6. Discounting (Using the integral of the simulated short rate)
    # Approximate integral using Riemann sum
    integral_r = torch.sum(r[:, :-1], dim=1) * dt
    discount = torch.exp(-integral_r)
    
    # 7. Final Price (Expectation)
    price = torch.mean(discount * payoff_T2)
    
    return price

# ==========================================
# EXECUTION & AUTODIFF GREEKS
# ==========================================
if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    print(f"🚀 Running on: {device.upper()}")
    
    # 1. Define Parameters as PyTorch Tensors with requires_grad=True
    # This tells PyTorch to track operations on these variables for Autodiff
    r0    = torch.tensor(0.020, dtype=torch.float32, device=device, requires_grad=True)
    kappa = torch.tensor(0.800, dtype=torch.float32, device=device, requires_grad=True)
    theta = torch.tensor(0.030, dtype=torch.float32, device=device, requires_grad=True)
    sigma = torch.tensor(0.012, dtype=torch.float32, device=device, requires_grad=True)
    
    # Option Parameters
    T1, T2, K = 1.0, 1.25, 0.025
    
    # 2. Price the Caplet (Forward Pass)
    start_time = time.time()
    price = vasicek_caplet_mc(r0, kappa, theta, sigma, T1, T2, K, n_paths=200000, dt=0.01, device=device)
    
    # 3. Calculate Greeks via Backward Pass (Autodiff)
    # We calculate Vega first, then Delta, then Gamma.
    
    # VEGA: d(Price)/d(Sigma)
    vega = torch.autograd.grad(price, sigma, retain_graph=True)[0]
    
    # DELTA: d(Price)/d(r0)
    # We MUST use create_graph=True because we want to calculate Gamma (2nd derivative) later!
    delta = torch.autograd.grad(price, r0, create_graph=True, retain_graph=True)[0]
    
    # GAMMA: d^2(Price)/d(r0)^2  -> This is just the derivative of Delta with respect to r0!
    gamma = torch.autograd.grad(delta, r0, retain_graph=True)[0]
    
    inference_time = (time.time() - start_time) * 1000
    
    # 4. Print Results
    print("\n" + "="*45)
    print("🎯 AUTODIFF MONTE CARLO RESULTS")
    print("="*45)
    print(f"Caplet Price       : {price.item():.6f}")
    print(f"Delta (dP/dr0)     : {delta.item():.6f}")
    print(f"Gamma (d^2P/dr0^2) : {gamma.item():.6f}")
    print(f"Vega  (dP/dSigma)  : {vega.item():.6f}")
    print(f"⚡ Total Time      : {inference_time:.2f} ms (200k paths + ALL Greeks)")
    print("="*45)