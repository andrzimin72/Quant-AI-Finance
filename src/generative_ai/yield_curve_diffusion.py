import torch
import torch.nn as nn
import numpy as np
import matplotlib.pyplot as plt
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

# ==========================================
# 1. THE DENOISER NETWORK (MLP with Time Embeddings)
# ==========================================
class SinusoidalTimeEmbedding(nn.Module):
    """Embeds the diffusion timestep into a high-dimensional space."""
    def __init__(self, dim):
        super().__init__()
        self.dim = dim

    def forward(self, time):
        device = time.device
        half_dim = self.dim // 2
        emb = np.log(10000) / (half_dim - 1)
        emb = torch.exp(torch.arange(half_dim, device=device) * -emb)
        emb = time[:, None] * emb[None, :]
        return torch.cat([torch.sin(emb), torch.cos(emb)], dim=-1)

class YieldCurveDenoiser(nn.Module):
    """
    Predicts the noise added to the PCA scores.
    Input: Noisy PCA scores (3D) + Time Embedding
    Output: Predicted Noise (3D)
    """
    def __init__(self, pca_dim=3, time_dim=32, hidden_dim=128):
        super().__init__()
        self.time_mlp = nn.Sequential(
            SinusoidalTimeEmbedding(time_dim),
            nn.Linear(time_dim, hidden_dim),
            nn.SiLU()
        )
        self.net = nn.Sequential(
            nn.Linear(pca_dim + hidden_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, pca_dim)
        )

    def forward(self, x_t, t):
        t_emb = self.time_mlp(t)
        x_combined = torch.cat([x_t, t_emb], dim=-1)
        return self.net(x_combined)

# ==========================================
# 2. THE DIFFUSION ENGINE (DDPM)
# ==========================================
class YieldCurveDiffusion:
    def __init__(self, pca_dim=3, n_steps=200, device='cpu'):
        self.device = device
        self.n_steps = n_steps
        self.pca_dim = pca_dim
        
        # Define the noise schedule (Linear Beta schedule)
        betas = torch.linspace(1e-4, 0.02, n_steps, device=device)
        alphas = 1.0 - betas
        self.alpha_cumprod = torch.cumprod(alphas, dim=0)
        
        # Initialize the Denoiser Neural Network
        self.model = YieldCurveDenoiser(pca_dim=pca_dim).to(device)
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=1e-3)

    def forward_process(self, x_0, t):
        """Adds Gaussian noise to the data based on timestep t."""
        noise = torch.randn_like(x_0, device=self.device)
        sqrt_alpha = torch.sqrt(self.alpha_cumprod[t])[:, None]
        sqrt_one_minus_alpha = torch.sqrt(1.0 - self.alpha_cumprod[t])[:, None]
        
        x_t = sqrt_alpha * x_0 + sqrt_one_minus_alpha * noise
        return x_t, noise

    def train_step(self, batch):
        """Single training step: predict the noise."""
        self.optimizer.zero_grad()
        t = torch.randint(0, self.n_steps, (batch.shape[0],), device=self.device).long()
        
        x_t, noise = self.forward_process(batch, t)
        predicted_noise = self.model(x_t, t)
        
        loss = nn.functional.mse_loss(predicted_noise, noise)
        loss.backward()
        self.optimizer.step()
        return loss.item()

    @torch.no_grad()
    def generate_scenarios(self, n_scenarios=1000):
        """
        The "Dreaming" Phase: Starts from pure noise and iteratively denoises 
        to generate realistic yield curve PCA scores.
        """
        self.model.eval()
        # Start from pure Gaussian noise
        x = torch.randn(n_scenarios, self.pca_dim, device=self.device)
        
        # Iterative Reverse Diffusion
        for i in reversed(range(self.n_steps)):
            t = torch.full((n_scenarios,), i, device=self.device, dtype=torch.long)
            predicted_noise = self.model(x, t)
            
            alpha = 1.0 - (torch.linspace(1e-4, 0.02, self.n_steps, device=self.device))[i]
            alpha_cum = self.alpha_cumprod[i]
            beta = 1.0 - alpha
            
            if i > 0:
                noise = torch.randn_like(x, device=self.device)
            else:
                noise = 0.0
                
            # Denoising step equation
            x = (1.0 / torch.sqrt(alpha)) * (x - (beta / torch.sqrt(1.0 - alpha_cum)) * predicted_noise) + torch.sqrt(beta) * noise
            
        self.model.train()
        return x.cpu().numpy()

# ==========================================
# 3. EXECUTION & VISUALIZATION
# ==========================================
if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"🚀 Running on: {device.upper()}")

    # 1. Generate Synthetic Historical Yield Curves (30 maturities)
    # We simulate 5000 days of realistic yield curve movements
    maturities = np.linspace(0.25, 30, 30)
    n_days = 5000
    
    # True underlying factors (Level, Slope, Curvature) with fat-tails
    level = np.random.normal(0.03, 0.01, n_days) + np.random.laplace(0, 0.005, n_days)
    slope = np.random.normal(-0.01, 0.005, n_days)
    curvature = np.random.normal(0.002, 0.002, n_days)
    
    # Reconstruct 30D yield curves: r(t) = Level + Slope * (1 - exp(-m/5)) + Curv * (...)
    historical_curves = np.zeros((n_days, 30))
    for i in range(n_days):
        historical_curves[i] = (level[i] 
                                + slope[i] * (1 - np.exp(-maturities / 5)) 
                                + curvature[i] * ((1 - np.exp(-maturities / 5)) - (maturities / 5) * np.exp(-maturities / 5)))
        historical_curves[i] = np.maximum(historical_curves[i], -0.01) # Rates can't be too negative

    # 2. Apply PCA (Compress 30D -> 3D)
    scaler = StandardScaler()
    curves_scaled = scaler.fit_transform(historical_curves)
    pca = PCA(n_components=3)
    pca_scores = pca.fit_transform(curves_scaled)
    logger.info(f"✅ PCA Variance Explained: {np.sum(pca.explained_variance_ratio_):.2%}")

    # 3. Train the Diffusion Model
    diffusion = YieldCurveDiffusion(pca_dim=3, n_steps=150, device=device)
    tensor_scores = torch.tensor(pca_scores, dtype=torch.float32, device=device)
    
    logger.info("🧠 Training Diffusion Model on Yield Curve PCA Space...")
    epochs = 300
    batch_size = 256
    for epoch in range(epochs):
        # Mini-batch training
        idx = torch.randperm(n_days, device=device)[:batch_size]
        batch = tensor_scores[idx]
        loss = diffusion.train_step(batch)
        
        if (epoch + 1) % 50 == 0:
            logger.info(f"Epoch {epoch+1:03d} | Noise Prediction Loss: {loss:.6f}")

    # 4. Generate 10,000 "Dreamed" Scenarios
    logger.info("💭 Generating 10,000 AI Yield Curve Scenarios...")
    generated_pca = diffusion.generate_scenarios(n_scenarios=10000)
    
    # Inverse PCA -> Back to 30D Yield Curves
    generated_curves_scaled = pca.inverse_transform(generated_pca)
    generated_curves = scaler.inverse_transform(generated_curves_scaled)

    # 5. Visualize the Results
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
    # Plot 1: Historical vs AI Generated Curves
    axes[0].plot(maturities, historical_curves[:100].T, color='blue', alpha=0.1, label='Historical (Sample)')
    axes[0].plot(maturities, generated_curves[:100].T, color='red', alpha=0.1, label='AI Diffusion (Sample)')
    axes[0].plot(maturities, historical_curves.mean(axis=0), color='black', linewidth=2, label='Historical Mean')
    axes[0].set_title("Yield Curve Scenarios: Historical vs AI Diffusion")
    axes[0].set_xlabel("Maturity (Years)"); axes[0].set_ylabel("Interest Rate")
    axes[0].legend(); axes[0].grid(True)

    # Plot 2: Distribution of the 10-Year Rate (Showing Fat Tails)
    hist_10y = historical_curves[:, 19] # Index 19 is roughly 10Y
    ai_10y = generated_curves[:, 19]
    
    axes[1].hist(hist_10y, bins=50, density=True, alpha=0.6, color='blue', label='Historical')
    axes[1].hist(ai_10y, bins=50, density=True, alpha=0.6, color='red', label='AI Diffusion')
    axes[1].set_title("Distribution of 10Y Rates (Capturing Fat Tails)")
    axes[1].set_xlabel("10Y Rate"); axes[1].set_ylabel("Density")
    axes[1].legend(); axes[1].grid(True)

    plt.tight_layout()
    plt.show()
    
    # 6. Calculate Risk Metrics (Expected Shortfall)
    # Because we have 10,000 AI-generated scenarios, calculating risk is instant!
    portfolio_pnl = -generated_curves[:, 19] * 1000000 # Mock duration-based PnL
    var_95 = np.percentile(portfolio_pnl, 5)
    es_95 = portfolio_pnl[portfolio_pnl <= var_95].mean()
    
    logger.info(f"📊 AI-Driven Risk Metrics:")
    logger.info(f"95% Value at Risk (VaR):   ${var_95:,.2f}")
    logger.info(f"95% Expected Shortfall (ES): ${es_95:,.2f}")