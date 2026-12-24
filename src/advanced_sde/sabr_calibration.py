import torch
import numpy as np
import matplotlib.pyplot as plt
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# ==========================================
# 1. HAGAN'S SABR IMPLIED VOLATILITY FORMULA
# ==========================================
def sabr_black_volatility(F: torch.Tensor, K: torch.Tensor, T: float, 
                          alpha: torch.Tensor, beta: torch.Tensor, 
                          rho: torch.Tensor, nu: torch.Tensor) -> torch.Tensor:
    """
    Calculates the Black implied volatility using the Hagan SABR expansion.
    Fully vectorized and differentiable in PyTorch.
    """
    # Safe-guards to prevent NaNs (log of zero, division by zero)
    eps = 1e-6
    F = torch.clamp(F, min=eps)
    K = torch.clamp(K, min=eps)
    alpha = torch.clamp(alpha, min=eps)
    
    log_FK = torch.log(F / K)
    FK_mid = (F * K).pow(1.0 - beta)
    
    # 1. Calculate z and x(z)
    z = (nu / alpha) * FK_mid.pow(0.5) * log_FK
    sqrt_term = torch.sqrt(1.0 - 2.0 * rho * z + z**2 + eps)
    x_z = torch.log((sqrt_term + z - rho) / (1.0 - rho + eps) + eps)
    
    # Ratio z / x(z). Handle the ATM case (K -> F) where z -> 0 and x(z) -> 0
    ratio = torch.where(torch.abs(z) < 1e-4, torch.ones_like(z), z / (x_z + eps))
    
    # 2. Prefactor (A)
    denom_A = FK_mid.pow(0.5) * (1.0 + ((1.0 - beta)**2 / 24.0) * log_FK**2 
                                 + ((1.0 - beta)**4 / 1920.0) * log_FK**4)
    A = alpha / denom_A
    
    # 3. Correction Terms (C)
    term1 = ((1.0 - beta)**2 / 24.0) * (alpha**2 / FK_mid)
    term2 = (rho * beta * nu * alpha) / (4.0 * FK_mid.pow(0.5) + eps)
    term3 = (2.0 - 3.0 * rho**2) / 24.0 * nu**2
    C = 1.0 + (term1 + term2 + term3) * T
    
    # Final Black Volatility
    sigma_B = A * ratio * C
    return torch.clamp(sigma_B, min=eps) # Ensure vol is strictly positive

# ==========================================
# 2. PYTORCH CALIBRATION ENGINE
# ==========================================
class SABRCalibrator:
    def __init__(self, F: float, T: float, device='cpu'):
        self.F = torch.tensor(F, dtype=torch.float32, device=device)
        self.T = T
        self.device = device
        
        # Initialize SABR parameters as PyTorch Parameters (requires_grad=True)
        # alpha (initial vol), beta (elasticity), rho (correlation), nu (vol of vol)
        self.alpha = torch.nn.Parameter(torch.tensor(0.05, device=device))
        self.beta = torch.nn.Parameter(torch.tensor(0.5, device=device))  # Often fixed to 0.5 for rates
        self.rho = torch.nn.Parameter(torch.tensor(-0.2, device=device))
        self.nu = torch.nn.Parameter(torch.tensor(0.3, device=device))
        
        self.optimizer = torch.optim.Adam([self.alpha, self.beta, self.rho, self.nu], lr=0.05)

    def calibrate(self, strikes: np.ndarray, market_vols: np.ndarray, epochs=1000):
        K_tensor = torch.tensor(strikes, dtype=torch.float32, device=self.device)
        mkt_vols_tensor = torch.tensor(market_vols, dtype=torch.float32, device=self.device)
        
        logger.info("🚀 Starting SABR Calibration via Gradient Descent...")
        for epoch in range(epochs):
            self.optimizer.zero_grad()
            
            # Hard constraints via clamping during forward pass
            alpha_c = torch.clamp(self.alpha, 0.001, 0.5)
            beta_c = torch.clamp(self.beta, 0.0, 1.0)
            rho_c = torch.clamp(self.rho, -0.99, 0.99)
            nu_c = torch.clamp(self.nu, 0.001, 2.0)
            
            # Calculate model vols
            model_vols = sabr_black_volatility(self.F, K_tensor, self.T, 
                                               alpha_c, beta_c, rho_c, nu_c)
            
            # Mean Squared Error Loss
            loss = torch.mean((model_vols - mkt_vols_tensor)**2)
            loss.backward()
            self.optimizer.step()
            
            if (epoch + 1) % 200 == 0:
                logger.info(f"Epoch {epoch+1:04d} | Loss: {loss.item():.8f} | "
                            f"Alpha: {alpha_c.item():.4f} | Beta: {beta_c.item():.4f} | "
                            f"Rho: {rho_c.item():.4f} | Nu: {nu_c.item():.4f}")
                
        return alpha_c.detach(), beta_c.detach(), rho_c.detach(), nu_c.detach()

# ==========================================
# 3. EXECUTION & VISUALIZATION
# ==========================================
if __name__ == "__main__":
    device = 'cpu'
    
    # 1. Generate Synthetic "Market" Data (A typical interest rate smile)
    F = 0.03  # 3% Forward Rate
    T = 5.0   # 5 Year Expiry
    
    # True underlying market parameters
    true_alpha, true_beta, true_rho, true_nu = 0.04, 0.5, -0.3, 0.4
    
    # Create a range of strikes (from 1% to 5%)
    strikes = np.linspace(0.01, 0.05, 20)
    
    # Calculate "Market" implied vols (adding a tiny bit of noise)
    K_true = torch.tensor(strikes, dtype=torch.float32)
    F_true = torch.tensor(F, dtype=torch.float32)
    market_vols = sabr_black_volatility(F_true, K_true, T, 
                                        torch.tensor(true_alpha), torch.tensor(true_beta), 
                                        torch.tensor(true_rho), torch.tensor(true_nu))
    market_vols_np = market_vols.numpy() + np.random.normal(0, 0.0005, len(strikes)) # Add noise
    
    logger.info(f"Forward Rate: {F:.2%} | Expiry: {T}Y")
    
    # 2. Calibrate the AI Model
    calibrator = SABRCalibrator(F=F, T=T, device=device)
    cal_alpha, cal_beta, cal_rho, cal_nu = calibrator.calibrate(strikes, market_vols_np, epochs=1000)
    
    # 3. Plot the Results
    model_vols_final = sabr_black_volatility(F_true, K_true, T, 
                                             cal_alpha, cal_beta, cal_rho, cal_nu).numpy()
    
    plt.figure(figsize=(10, 6))
    plt.scatter(strikes * 100, market_vols_np * 100, color='black', marker='o', label='Market Data (Noisy)')
    plt.plot(strikes * 100, model_vols_final * 100, color='red', linestyle='--', linewidth=2, label='SABR Calibrated Smile')
    
    plt.title(f"SABR Volatility Smile Calibration (F={F:.1%}, T={T}Y)")
    plt.xlabel("Strike (%)")
    plt.ylabel("Black Implied Volatility (%)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()
    
    logger.info("✅ Calibration Complete!")
    logger.info(f"Calibrated Parameters -> Alpha: {cal_alpha.item():.4f} | Beta: {cal_beta.item():.4f} | Rho: {cal_rho.item():.4f} | Nu: {cal_nu.item():.4f}")