import torch
import numpy as np
import matplotlib.pyplot as plt
import logging
from dataclasses import dataclass

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class JumpDiffusionParams:
    r0: float
    kappa: float
    theta: float
    sigma: float
    lambda_j: float   # Jump intensity (Poisson rate)
    mu_j: float       # Mean jump size
    sigma_j: float    # Standard deviation of jump size

class VasicekJumpDiffusion:
    """
    Vasicek model augmented with a Compound Poisson Jump Process.
    dr_t = kappa*(theta - r_t)dt + sigma*dW_t + dJ_t
    """
    def __init__(self, params: JumpDiffusionParams, device: str = 'cpu'):
        self.p = params
        self.device = device
        # Convert parameters to PyTorch tensors
        self.tensors = {k: torch.tensor(v, dtype=torch.float32, device=device) 
                        for k, v in vars(params).items()}

    def simulate(self, T: float, dt: float, n_paths: int) -> torch.Tensor:
        """Simulates short rate paths using Euler-Maruyama with Exact Jump Integration."""
        steps = int(T / dt)
        r = torch.zeros(n_paths, steps + 1, device=self.device)
        r[:, 0] = self.tensors['r0']
        
        # Pre-generate random shocks
        dW = torch.randn(n_paths, steps, device=self.device) * np.sqrt(dt)
        
        # Poisson arrivals: Probability of jump in dt is lambda * dt
        poisson_rate = torch.full((n_paths, steps), self.p.lambda_j * dt, device=self.device)
        dN = torch.poisson(poisson_rate) 
        
        # Jump sizes (Normal distribution)
        J = torch.randn(n_paths, steps, device=self.device) * self.p.sigma_j + self.p.mu_j
        
        # Simulation Loop
        for i in range(steps):
            jump_component = J[:, i] * dN[:, i]
            r[:, i+1] = (r[:, i] 
                         + self.tensors['kappa'] * (self.tensors['theta'] - r[:, i]) * dt 
                         + self.tensors['sigma'] * dW[:, i] 
                         + jump_component)
        return r

    def price_caplet_mc(self, T1: float, T2: float, K: float, 
                        n_paths: int = 100000, dt: float = 0.01) -> float:
        """
        Prices a Caplet using pure Monte Carlo. 
        (Analytical formulas break down when jumps are introduced).
        """
        steps = int(T2 / dt)
        tau = T2 - T1
        idx_T1 = int(T1 / dt)
        
        # 1. Simulate full paths from 0 to T2
        r_paths = self.simulate(T2, dt, n_paths)
        
        # 2. Calculate Discount Factor P(0, T2) via integral of r
        integral_0_T2 = torch.sum(r_paths[:, :-1], dim=1) * dt
        P_0_T2 = torch.exp(-integral_0_T2)
        
        # 3. Calculate Forward Rate P(T1, T2) via integral of r from T1 to T2
        integral_T1_T2 = torch.sum(r_paths[:, idx_T1:-1], dim=1) * dt
        P_T1_T2 = torch.exp(-integral_T1_T2)
        
        # 4. Calculate Simple Forward Rate and Payoff
        L_T1_T2 = (1.0 / P_T1_T2 - 1.0) / tau
        payoff_T2 = tau * torch.relu(L_T1_T2 - K)
        
        # 5. Present Value
        pv_paths = P_0_T2 * payoff_T2
        return torch.mean(pv_paths).item()

if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"Running on device: {device.upper()}")
    
    # Parameters: Base Vasicek + Jump component (e.g., sudden 50bps rate hikes)
    params = JumpDiffusionParams(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
        lambda_j=0.5,   # 50% chance of a jump per year
        mu_j=0.02,      # Jumps are positive (rate hikes), avg 200bps
        sigma_j=0.005   # Jump size uncertainty
    )
    
    model = VasicekJumpDiffusion(params, device=device)
    
    # 1. Simulate and Plot Paths
    logger.info("Simulating paths...")
    paths = model.simulate(T=10.0, dt=0.01, n_paths=1000).cpu().numpy()
    t = np.linspace(0, 10, paths.shape[1])
    
    plt.figure(figsize=(10, 5))
    for i in range(50):
        plt.plot(t, paths[i], color='red', alpha=0.3)
    plt.title("Vasicek Jump-Diffusion Paths (Sudden Rate Hikes)")
    plt.xlabel("Time (Years)"); plt.ylabel("Short Rate")
    plt.grid(True); plt.tight_layout(); plt.show()
    
    # 2. Price a Caplet
    logger.info("Pricing 1Y Caplet (T1=0.75, T2=1.0, K=2.5%) via MC...")
    price = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=200000, dt=0.01)
    logger.info(f"Caplet Price: {price:.6f}")