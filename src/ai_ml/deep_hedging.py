import sys
import logging
import torch
import torch.nn as nn
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent.parent / "data" / "outputs"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

class HedgingPolicy(nn.Module):
    """Neural Network mapping state [time, rate, portfolio_value] to hedge ratio."""
    def __init__(self, state_dim=3, hidden_dim=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, hidden_dim), nn.ReLU(),
            nn.Linear(hidden_dim, 1)
        )

    def forward(self, state):
        return self.net(state)

class DeepHedgingTrainer:
    def __init__(self, r0, kappa, theta, sigma, T1, T2, K, 
                 n_paths=10000, steps=20, trans_cost=0.001, device='cpu'):
        self.params = {'r0': r0, 'kappa': kappa, 'theta': theta, 'sigma': sigma}
        self.T1, self.T2, self.K = T1, T2, K
        self.n_paths, self.steps = n_paths, steps
        self.dt = T2 / steps
        self.trans_cost = trans_cost
        self.device = device
        
        self.policy = HedgingPolicy(state_dim=3).to(device)
        self.optimizer = torch.optim.Adam(self.policy.parameters(), lr=1e-3)
        
        # Pre-generate shocks for variance reduction
        self.dW = torch.randn(n_paths, steps, device=device) * np.sqrt(self.dt)

    def _simulate_and_hedge(self):
        p = self.params
        r = torch.full((self.n_paths,), p['r0'], device=self.device)
        V = torch.zeros(self.n_paths, device=self.device)
        phi = torch.zeros(self.n_paths, device=self.device)
        
        for i in range(self.steps):
            t = i * self.dt
            state = torch.stack([
                torch.full((self.n_paths,), t / self.T2, device=self.device), r, V
            ], dim=1)
            
            phi_new = self.policy(state).squeeze()
            cost = self.trans_cost * torch.abs(phi_new - phi)
            
            # Vasicek Step
            r_next = r + p['kappa'] * (p['theta'] - r) * self.dt + p['sigma'] * self.dW[:, i]
            
            # Analytical ZCB for hedging instrument
            tau = self.T2 - t
            B = (1 - torch.exp(-p['kappa'] * tau)) / p['kappa']
            A = (p['theta'] - p['sigma']**2 / (2 * p['kappa']**2)) * (B - tau) - (p['sigma']**2 * B**2) / (4 * p['kappa'])
            P_t = torch.exp(A - B * r)
            
            tau_next = self.T2 - (t + self.dt)
            B_next = (1 - torch.exp(-p['kappa'] * tau_next)) / p['kappa']
            A_next = (p['theta'] - p['sigma']**2 / (2 * p['kappa']**2)) * (B_next - tau_next) - (p['sigma']**2 * B_next**2) / (4 * p['kappa'])
            P_t_next = torch.exp(A_next - B_next * r_next)
            
            V = V + phi_new * (P_t_next - P_t) - cost
            r, phi = r_next, phi_new
            
        # Terminal Payoff
        tau_opt = self.T2 - self.T1
        B_opt = (1 - torch.exp(-p['kappa'] * tau_opt)) / p['kappa']
        A_opt = (p['theta'] - p['sigma']**2 / (2 * p['kappa']**2)) * (B_opt - tau_opt) - (p['sigma']**2 * B_opt**2) / (4 * p['kappa'])
        P_T1_T2 = torch.exp(A_opt - B_opt * r)
        L = (1 / P_T1_T2 - 1) / tau_opt
        payoff = tau_opt * torch.relu(L - self.K)
        
        return payoff - V # Hedging Error

    def train(self, epochs=150, lambda_risk=1.0):
        logger.info("🧠 Training Deep Hedging Policy...")
        for epoch in range(epochs):
            self.optimizer.zero_grad()
            hedging_error = self._simulate_and_hedge()
            
            # Mean-Variance Loss
            loss = torch.mean(hedging_error) + lambda_risk * torch.var(hedging_error)
            loss.backward()
            self.optimizer.step()
            
            if (epoch + 1) % 30 == 0:
                logger.info(f"Epoch {epoch+1:03d} | Loss: {loss.item():.6f}")
                
        # Save model
        torch.save(self.policy.state_dict(), MODEL_DIR / "deep_hedge_model.pth")
        logger.info(f"✅ Model saved to {MODEL_DIR / 'deep_hedge_model.pth'}")
        return self.policy

if __name__ == "__main__":
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    trainer = DeepHedgingTrainer(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.012, 
        T1=0.75, T2=1.0, K=0.025, device=device
    )
    best_policy = trainer.train(epochs=100)