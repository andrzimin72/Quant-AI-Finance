import torch
import torch.nn as nn
import numpy as np
import time
from scipy.stats import norm

# ==========================================
# PART 1: VECTORIZED VASICEK PRICER (For Data Generation)
# ==========================================
def vectorized_vasicek_caps(kappas, thetas, sigmas, r0=0.02, T_vec=[1.0, 2.0, 3.0, 4.0, 5.0], K=0.03):
    """
    Calculates a batch of Vasicek Cap prices using PyTorch tensors.
    Returns a tensor of shape (batch_size, len(T_vec))
    """
    batch_size = len(kappas)
    n_caps = len(T_vec)
    prices = torch.zeros(batch_size, n_caps)
    
    for i, T2 in enumerate(T_vec):
        T1 = T2 - 0.25 # Quarterly caplets
        delta = 0.25
        
        # Vasicek ZCB formulas (Vectorized)
        B_T1 = (1 - torch.exp(-kappas * T1)) / kappas
        B_T2 = (1 - torch.exp(-kappas * T2)) / kappas
        B_T1_T2 = (1 - torch.exp(-kappas * delta)) / kappas
        
        A_T1 = (thetas - sigmas**2 / (2 * kappas**2)) * (B_T1 - T1) - (sigmas**2 * B_T1**2) / (4 * kappas)
        A_T2 = (thetas - sigmas**2 / (2 * kappas**2)) * (B_T2 - T2) - (sigmas**2 * B_T2**2) / (4 * kappas)
        
        P0T1 = torch.exp(A_T1 - B_T1 * r0)
        P0T2 = torch.exp(A_T2 - B_T2 * r0)
        
        F = (1 / delta) * (P0T1 / P0T2 - 1)
        
        # Volatility of the forward rate
        v = (sigmas / kappas) * (1 - torch.exp(-kappas * T1)) * B_T1_T2
        
        d1 = (torch.log(F / K) + 0.5 * v**2 * T1) / (v * torch.sqrt(T1) + 1e-8)
        d2 = d1 - v * torch.sqrt(T1)
        
        # Black's formula for Caplet
        caplet = delta * P0T2 * (F * norm.cdf(d1.numpy()) - K * norm.cdf(d2.numpy()))
        prices[:, i] = torch.tensor(caplet, dtype=torch.float32)
        
    return prices

# ==========================================
# PART 2: THE INVERSE NEURAL NETWORK
# ==========================================
class InverseCalibrationNet(nn.Module):
    """
    Maps Market Prices -> Model Parameters (kappa, theta, sigma)
    """
    def __init__(self, input_dim=5, hidden_dim=128):
        super(InverseCalibrationNet, self).__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(0.1),
            
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(),
            nn.BatchNorm1d(hidden_dim),
            nn.Dropout(0.1),
            
            nn.Linear(hidden_dim, 64),
            nn.ReLU(),
            
            # Output layer: 3 parameters (kappa, theta, sigma)
            nn.Linear(64, 3),
            nn.Softplus() # Softplus ensures parameters remain strictly positive!
        )

    def forward(self, x):
        return self.network(x)

# ==========================================
# PART 3: TRAINING THE AI CALIBRATOR
# ==========================================
def train_ai_calibrator(n_samples=100000, epochs=50, device='cpu'):
    print(f"🚀 Generating {n_samples} synthetic Vasicek scenarios...")
    
    # 1. Generate random true parameters (The "Ground Truth")
    # Bounds: kappa [0.1, 3.0], theta [0.01, 0.06], sigma [0.005, 0.03]
    true_kappas = torch.rand(n_samples) * 2.9 + 0.1
    true_thetas = torch.rand(n_samples) * 0.05 + 0.01
    true_sigmas = torch.rand(n_samples) * 0.025 + 0.005
    
    true_params = torch.stack([true_kappas, true_thetas, true_sigmas], dim=1).to(device)
    
    # 2. Generate corresponding market prices (The "Inputs")
    with torch.no_grad():
        market_prices = vectorized_vasicek_caps(true_kappas, true_thetas, true_sigmas).to(device)
        
    # Add a tiny bit of market noise (bid-ask spread / market friction)
    market_prices += torch.randn_like(market_prices) * 0.0001 
    
    # 3. Initialize Model, Loss, Optimizer
    model = InverseCalibrationNet(input_dim=5).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=5, factor=0.5)
    loss_fn = nn.MSELoss()
    
    # Normalize inputs (Prices) for better NN convergence
    price_mean = market_prices.mean(dim=0)
    price_std = market_prices.std(dim=0) + 1e-8
    norm_prices = (market_prices - price_mean) / price_std
    
    # Normalize targets (Parameters)
    param_mean = true_params.mean(dim=0)
    param_std = true_params.std(dim=0) + 1e-8
    norm_params = (true_params - param_mean) / param_std

    print("🧠 Training Inverse Neural Network...")
    for epoch in range(epochs):
        model.train()
        optimizer.zero_grad()
        
        preds = model(norm_prices)
        loss = loss_fn(preds, norm_params)
        
        loss.backward()
        optimizer.step()
        scheduler.step(loss)
        
        if (epoch + 1) % 10 == 0:
            print(f"Epoch {epoch+1:03d} | Loss: {loss.item():.6f}")
            
    return model, price_mean, price_std, param_mean, param_std

# ==========================================
# PART 4: INFERENCE (Instant Calibration)
# ==========================================
if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    # 1. Train the AI Calibrator
    model, p_mean, p_std, param_mean, param_std = train_ai_calibrator(n_samples=50000, epochs=30, device=device)
    model.eval()
    
    # 2. Simulate "Real Market Data" (Let's pick a specific set of parameters and see if the NN can guess them)
    true_k, true_theta, true_sigma = 0.85, 0.032, 0.015
    true_p = torch.tensor([true_k, true_theta, true_sigma]).unsqueeze(0)
    
    with torch.no_grad():
        # Calculate what the market prices would be for these parameters
        market_obs = vectorized_vasicek_caps(
            torch.tensor([true_k]), torch.tensor([true_theta]), torch.tensor([true_sigma])
        ).to(device)
        
    # 3. AI Inference (Milliseconds!)
    start_time = time.time()
    norm_obs = (market_obs - p_mean) / p_std
    predicted_norm_params = model(norm_obs)
    
    # Denormalize
    predicted_params = predicted_norm_params * param_std + param_mean
    inference_time = (time.time() - start_time) * 1000
    
    print("\n" + "="*40)
    print("🎯 AI CALIBRATION RESULTS")
    print("="*40)
    print(f"True Parameters      -> kappa: {true_k:.4f} | theta: {true_theta:.4f} | sigma: {true_sigma:.4f}")
    print(f"AI Predicted Params  -> kappa: {predicted_params[0,0].item():.4f} | theta: {predicted_params[0,1].item():.4f} | sigma: {predicted_params[0,2].item():.4f}")
    print(f"⚡ AI Inference Time : {inference_time:.2f} ms")
    print("="*40)