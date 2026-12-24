import torch
import torch.nn as nn

class NLPtoQuantNet(nn.Module):
    """
    Maps NLP signals to Stochastic Differential Equation (SDE) parameters.
    Input:  Sentiment Score (-1 to 1) + Macro Regime (One-Hot Encoded)
    Output: lambda_j (Jump Intensity), theta_shift (Mean Reversion Shift)
    """
    def __init__(self):
        super().__init__()
        # 1 score + 4 regime classes = 5 input features
        self.net = nn.Sequential(
            nn.Linear(5, 32),
            nn.ReLU(),
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 2)
        )
        
        # Predefined regime mapping
        self.regimes = ["Soft Landing", "Stagflation", "Recession", "Overheating"]

    def forward(self, score: torch.Tensor, regime: str):
        # One-hot encode the regime
        regime_idx = self.regimes.index(regime)
        regime_oh = torch.zeros(1, 4, device=score.device)
        regime_oh[0, regime_idx] = 1.0
        
        # Concatenate score and regime
        x = torch.cat([score.unsqueeze(0), regime_oh], dim=1)
        out = self.net(x)
        
        # Map outputs to valid Quant parameters using activation functions
        # lambda_j must be > 0. Softplus ensures this. Scaled to realistic jump frequencies.
        lambda_j = torch.nn.functional.softplus(out[0, 0]) * 1.5 
        
        # theta_shift can be positive or negative. Tanh bounds it to +/- 5% (0.05).
        theta_shift = torch.tanh(out[0, 1]) * 0.05 
        
        return lambda_j.item(), theta_shift.item()