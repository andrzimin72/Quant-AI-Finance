import torch
import numpy as np
import pandas as pd
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# ==========================================
# PART 1: POST-2008 DUAL-CURVE BOOTSTRAPPER
# ==========================================
class DualCurveBootstrapper:
    """
    Bootstraps an OIS Discount Curve and a Forward Projection Curve.
    """
    def __init__(self, ois_rates: np.ndarray, swap_rates: np.ndarray, freq: int = 4):
        """
        :param ois_rates: Array of [[maturity, rate], ...] (e.g., SOFR)
        :param swap_rates: Array of [[maturity, rate], ...] (e.g., 3M IRS)
        :param freq: Payment frequency of the swap (e.g., 4 for quarterly)
        """
        self.ois_mats = ois_rates[:, 0]
        self.ois_rates = ois_rates[:, 1] / 100.0  # Convert to decimal
        self.swap_mats = swap_rates[:, 0]
        self.swap_rates = swap_rates[:, 1] / 100.0
        self.freq = freq
        self.delta = 1.0 / freq

        # Bootstrap curves
        self.P_OIS = self._bootstrap_ois()
        self.P_FWD = self._bootstrap_forward()

    def _bootstrap_ois(self) -> np.ndarray:
        """OIS curve using continuous compounding: P = exp(-r * T)"""
        return np.exp(-self.ois_rates * self.ois_mats)

    def _bootstrap_forward(self) -> np.ndarray:
        """
        Bootstraps the Forward Curve using Swap rates and OIS discount factors.
        Standard multi-curve logic: PV(Floating) = PV(Fixed)
        """
        P_FWD = np.ones(len(self.swap_mats) + 1) # P_FWD(0) = 1.0
        P_FWD[0] = 1.0
        
        for i, T in enumerate(self.swap_mats):
            # Generate accrual dates for this swap
            accruals = np.arange(self.delta, T + 1e-9, self.delta)
            
            # PV of Fixed Leg (discounted by OIS)
            P_OIS_accruals = np.interp(accruals, self.ois_mats, self.P_OIS)
            pv_fixed = self.swap_rates[i] * np.sum(self.delta * P_OIS_accruals)
            
            # PV of Floating Leg up to previous step
            pv_float_prev = 0.0
            if i > 0:
                prev_accruals = np.arange(self.delta, self.swap_mats[i-1] + 1e-9, self.delta)
                prev_P_OIS = np.interp(prev_accruals, self.ois_mats, self.P_OIS)
                # We already solved these, so we just need the current forward rate
                # Actually, simpler: use the par swap equation to isolate the last forward rate
                
            # To isolate the last forward rate F_n:
            # PV_float = sum_{j=1}^{n-1} (...) + P_OIS(T_n) * delta * F_n
            # We know PV_float must equal PV_fixed.
            
            # Let's calculate the PV of the known previous floating legs
            pv_known_float = 0.0
            for j in range(i):
                T_prev = self.swap_mats[j-1] if j > 0 else 0.0
                T_curr = self.swap_mats[j]
                # Forward rate from our already bootstrapped P_FWD
                F_j = (P_FWD[j] / P_FWD[j+1] - 1) / self.delta
                P_OIS_j = np.interp(T_curr, self.ois_mats, self.P_OIS)
                pv_known_float += P_OIS_j * self.delta * F_j
                
            # Solve for the current forward rate F_i
            P_OIS_T = np.interp(T, self.ois_mats, self.P_OIS)
            F_i = (pv_fixed - pv_known_float) / (P_OIS_T * self.delta)
            
            # Update Forward Curve Discount Factor
            P_FWD[i+1] = P_FWD[i] / (1 + self.delta * F_i)
            
        return P_FWD

    def get_ois_df(self, T: float) -> float:
        """Interpolate OIS Discount Factor"""
        return np.interp(T, self.ois_mats, self.P_OIS)


# ==========================================
# PART 2: PYTORCH VASICEK MC & AUTODIFF PRICER
# ==========================================
class TorchVasicekPricer:
    """
    GPU-Accelerated Vasicek Monte Carlo Pricer with Automatic Differentiation.
    """
    def __init__(self, r0: float, kappa: float, theta: float, sigma: float, device='cpu'):
        # We set requires_grad=True for parameters we want to calculate Greeks for!
        self.r0 = torch.tensor(r0, dtype=torch.float32, device=device)
        self.kappa = torch.tensor(kappa, dtype=torch.float32, device=device, requires_grad=True)
        self.theta = torch.tensor(theta, dtype=torch.float32, device=device, requires_grad=True)
        self.sigma = torch.tensor(sigma, dtype=torch.float32, device=device, requires_grad=True)
        self.device = device

    def price_caplet_multicurve(self, T1: float, T2: float, K: float, 
                                P_OIS_T2: float, n_paths: int = 100000, dt: float = 0.01):
        """
        Prices a Caplet using the Multi-Curve Framework:
        1. Simulate short rate to project the Forward Rate at T1.
        2. Calculate Payoff at T2.
        3. Discount using the OIS Curve (NOT the simulated short rate integral).
        """
        steps = int(T2 / dt)
        tau = T2 - T1
        
        # 1. Vectorized Monte Carlo Simulation (Euler-Maruyama)
        r = torch.zeros(n_paths, steps + 1, device=self.device)
        r[:, 0] = self.r0
        
        # Generate all random shocks at once (Massive GPU speedup)
        dW = torch.randn(n_paths, steps, device=self.device) * np.sqrt(dt)
        
        for i in range(steps):
            # Vasicek SDE: dr = kappa*(theta - r)dt + sigma*dW
            r[:, i+1] = r[:, i] + self.kappa * (self.theta - r[:, i]) * dt + self.sigma * dW[:, i]
            
        # Get rate at T1
        r_T1 = r[:, int(T1 / dt)]
        
        # 2. Analytical Zero-Coupon Bond P(T1, T2) conditional on r(T1)
        B = (1 - torch.exp(-self.kappa * tau)) / self.kappa
        A = (self.theta - self.sigma**2 / (2 * self.kappa**2)) * (B - tau) - (self.sigma**2 * B**2) / (4 * self.kappa)
        P_T1_T2 = torch.exp(A - B * r_T1)
        
        # 3. Project Forward Rate & Calculate Payoff at T2
        L_T1_T2 = (1 / P_T1_T2 - 1) / tau
        
        # CRITICAL: Use torch.relu instead of max() to keep the computation graph intact for Autodiff!
        payoff_T2 = tau * torch.relu(L_T1_T2 - K)
        
        # 4. MULTI-CURVE DISCOUNTING: Use OIS curve, not the simulated paths!
        price = P_OIS_T2 * torch.mean(payoff_T2)
        
        return price


# ==========================================
# EXECUTION & AUTODIFF GREEKS
# ==========================================
if __name__ == "__main__":
    # 1. Market Data (Mock Post-2008 Data)
    # OIS (SOFR) is generally lower than IRS (3M Term SOFR) due to credit/liquidity spread
    ois_data = np.array([[0.25, 1.50], [0.50, 1.60], [1.0, 1.75], [2.0, 1.90], [5.0, 2.10], [10.0, 2.30]])
    swap_data = np.array([[1.0, 2.00], [2.0, 2.15], [3.0, 2.25], [5.0, 2.40], [10.0, 2.60]])
    
    logger.info("Bootstrapping Dual-Curve Framework...")
    curves = DualCurveBootstrapper(ois_data, swap_data, freq=4)
    
    # 2. Initialize PyTorch Pricer
    # Assume Vasicek is calibrated to the Forward Curve dynamics
    r0, kappa, theta, sigma = 0.022, 0.8, 0.03, 0.012
    pricer = TorchVasicekPricer(r0, kappa, theta, sigma, device='cpu') # Change to 'cuda' if you have a GPU!
    
    # 3. Price a 1-Year Caplet (T1=1.0, T2=1.25), Strike = 2.5%
    T1, T2, K = 1.0, 1.25, 0.025
    
    # Get the OIS discount factor for T2 from our bootstrapped curve
    P_OIS_T2 = curves.get_ois_df(T2)
    
    logger.info(f"Pricing Caplet (T1={T1}, T2={T2}, K={K}) using PyTorch MC & OIS Discounting...")
    price = pricer.price_caplet_multicurve(T1, T2, K, P_OIS_T2, n_paths=200000, dt=0.01)
    
    logger.info(f"--- RESULTS ---")
    logger.info(f"Caplet Price: {price.item():.6f}")
    
    # 4. THE MAGIC OF PYTORCH: Automatic Differentiation for Greeks!
    # We don't need to re-run the simulation to find sensitivities. We just call .backward()!
    logger.info("Calculating Exact Greeks via Autodiff...")
    
    # Calculate Vega (Sensitivity to Sigma)
    grad_sigma = torch.autograd.grad(price, pricer.sigma, retain_graph=True)[0]
    
    # Calculate Rho/Theta sensitivity (Sensitivity to Theta)
    grad_theta = torch.autograd.grad(price, pricer.theta, retain_graph=True)[0]
    
    # Calculate Mean Reversion sensitivity (Sensitivity to Kappa)
    grad_kappa = torch.autograd.grad(price, pricer.kappa)[0]
    
    logger.info(f"Vega (dPrice/dSigma):   {grad_sigma.item():.6f}")
    logger.info(f"dPrice/dTheta:          {grad_theta.item():.6f}")
    logger.info(f"dPrice/dKappa:          {grad_kappa.item():.6f}")