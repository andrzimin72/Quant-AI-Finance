import torch
import numpy as np
import matplotlib.pyplot as plt
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

class XVAEngine:
    """
    Calculates Expected Exposure (EE) and Credit Valuation Adjustment (CVA) 
    for an Interest Rate Swap using PyTorch-accelerated Monte Carlo.
    """
    def __init__(self, r0, kappa, theta, sigma, device='cpu'):
        self.r0 = r0
        self.kappa = kappa
        self.theta = theta
        self.sigma = sigma
        self.device = device

    def simulate_market_paths(self, T, dt, n_paths):
        """Outer Loop: Simulates future short rate paths (Market Risk)."""
        steps = int(T / dt)
        r = torch.zeros(n_paths, steps + 1, device=self.device)
        r[:, 0] = self.r0
        
        dW = torch.randn(n_paths, steps, device=self.device) * np.sqrt(dt)
        
        # Vectorized Euler-Maruyama
        for i in range(steps):
            r[:, i+1] = r[:, i] + self.kappa * (self.theta - r[:, i]) * dt + self.sigma * dW[:, i]
        return r

    def vasicek_zcb(self, r_t, t, T):
        """Analytical Vasicek ZCB P(t, T) conditional on r(t)."""
        tau = T - t
        B = (1.0 - torch.exp(-self.kappa * tau)) / self.kappa
        A = (self.theta - self.sigma**2 / (2.0 * self.kappa**2)) * (B - tau) - (self.sigma**2 * B**2) / (4.0 * self.kappa)
        return torch.exp(A - B * r_t)

    def calculate_swap_mtm(self, r_paths, t_monitor, swap_maturity, fixed_rate, notional=1000000):
        """
        Inner Loop (Analytical): Calculates the Mark-to-Market of a Payer IRS 
        at a future time t_monitor, given the simulated short rates r(t_monitor).
        """
        r_t = r_paths[:, int(t_monitor / (r_paths.shape[1]-1) * (r_paths.shape[1]-1))] # Extract r(t)
        
        # Actually, let's extract the exact column index for t_monitor
        # Assuming dt is uniform, we can just pass the column index. 
        # For simplicity in this function, we assume r_t is passed directly.
        
        # Float Leg PV (Assuming t_monitor is a reset date)
        # PV_Float = P(t, t) - P(t, T_end) = 1.0 - P(t, T_end)
        P_float_end = self.vasicek_zcb(r_t, t_monitor, swap_maturity)
        pv_float = 1.0 - P_float_end
        
        # Fixed Leg PV (Annual payments for simplicity)
        pv_fixed = 0.0
        for year in np.arange(t_monitor + 1, swap_maturity + 0.1, 1.0):
            P_fixed = self.vasicek_zcb(r_t, t_monitor, year)
            pv_fixed += fixed_rate * P_fixed
            
        # MtM = Notional * (PV_Float - PV_Fixed)
        mtm = notional * (pv_float - pv_fixed)
        return mtm

    def calculate_ee_and_cva(self, r_paths, dt, monitoring_times, hazard_rate, recovery_rate):
        """
        Calculates Expected Exposure (EE) and CVA.
        """
        n_paths = r_paths.shape[0]
        ee_profile = []
        
        logger.info("🔄 Calculating Expected Exposure (Inner Analytical Loop)...")
        for t in monitoring_times:
            col_idx = int(t / dt)
            r_t = r_paths[:, col_idx]
            
            # 1. Calculate MtM for all paths at time t
            mtm_paths = self.calculate_swap_mtm(r_t, t, swap_maturity=5.0, fixed_rate=0.03)
            
            # 2. Expected Exposure = Mean of Positive MtMs
            ee = torch.mean(torch.relu(mtm_paths)).item()
            ee_profile.append(ee)
            
        ee_profile = np.array(ee_profile)
        
        # 3. Calculate CVA
        # CVA = (1 - R) * sum( EE(t_i) * Delta_PD(t_i) * DF(0, t_i) )
        logger.info("📊 Calculating Credit Valuation Adjustment (CVA)...")
        cva = 0.0
        pd_prev = 0.0
        
        for i, t in enumerate(monitoring_times):
            # Survival Probability: S(t) = exp(-hazard * t)
            # Cumulative PD: PD(t) = 1 - S(t)
            pd_curr = 1.0 - np.exp(-hazard_rate * t)
            delta_pd = pd_curr - pd_prev
            
            # Discount Factor (using initial Vasicek curve)
            df = self.vasicek_zcb(torch.tensor(self.r0, device=self.device), 0.0, t).item()
            
            cva += (1.0 - recovery_rate) * ee_profile[i] * delta_pd * df
            pd_prev = pd_curr
            
        return ee_profile, cva

# ==========================================
# EXECUTION & VISUALIZATION
# ==========================================
if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"🚀 Running XVA Engine on: {device.upper()}")
    
    # 1. Market & Credit Parameters
    r0, kappa, theta, sigma = 0.03, 0.8, 0.03, 0.01
    hazard_rate = 0.015  # 1.5% annual probability of default
    recovery_rate = 0.40 # 40% recovery if default occurs
    
    # 2. Initialize Engine & Simulate Outer Paths (10,000 paths, 5 Years, Monthly steps)
    engine = XVAEngine(r0, kappa, theta, sigma, device=device)
    T, dt, n_paths = 5.0, 1/12, 10000
    
    logger.info(f"Simulating {n_paths} market paths...")
    r_paths = engine.simulate_market_paths(T, dt, n_paths)
    
    # 3. Define Monitoring Times (End of Year 1, 2, 3, 4)
    monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
    
    # 4. Calculate EE and CVA
    ee_profile, cva = engine.calculate_ee_and_cva(
        r_paths, dt, monitoring_times, hazard_rate, recovery_rate
    )
    
    logger.info(f"\n✅ RISK METRICS:")
    logger.info(f"Counterparty Hazard Rate: {hazard_rate:.2%}")
    logger.info(f"Recovery Rate: {recovery_rate:.0%}")
    logger.info(f"Credit Valuation Adjustment (CVA): ${cva:,.2f}")
    
    # 5. Plot the Famous "Exposure Hump"
    plt.figure(figsize=(10, 6))
    plt.plot(monitoring_times, ee_profile, marker='o', linewidth=2, color='darkred', label='Expected Exposure (EE)')
    plt.fill_between(monitoring_times, ee_profile, color='red', alpha=0.2)
    
    plt.title("Counterparty Credit Risk: Expected Exposure Profile", fontsize=14)
    plt.xlabel("Time (Years)")
    plt.ylabel("Expected Exposure ($)")
    plt.axhline(0, color='black', linestyle='-', linewidth=1)
    plt.grid(True, alpha=0.3)
    plt.legend()
    
    # Add CVA annotation
    plt.text(2.5, max(ee_profile)*0.8, f"CVA = ${cva:,.2f}", fontsize=12, 
             bbox=dict(facecolor='white', alpha=0.8, edgecolor='none'))
    
    plt.tight_layout()
    plt.show()