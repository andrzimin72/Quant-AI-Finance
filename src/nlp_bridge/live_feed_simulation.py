import sys
import logging
import torch
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.nlp_bridge.sentiment_parser import MistralSentimentParser
from src.nlp_bridge.quant_bridge import NLPtoQuantNet
from src.advanced_sde.jump_diffusion import VasicekJumpDiffusion, JumpDiffusionParams

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def run_nlp_quant_simulation():
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    # 1. Initialize Components
    parser = MistralSentimentParser(device=device)
    quant_bridge = NLPtoQuantNet().to(device)
    quant_bridge.eval() # Inference mode
    
    # Base Quant Parameters
    base_params = JumpDiffusionParams(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
        lambda_j=0.2, mu_j=0.01, sigma_j=0.005
    )
    
    # 2. Simulate a Timeline of Central Bank Speeches
    timeline = [
        {"date": "2026-01-15", "text": "Inflation is moderating towards target. We may consider rate cuts in the coming quarters."},
        {"date": "2026-04-10", "text": "The labor market remains too tight. We will maintain a restrictive policy stance to ensure price stability."},
        {"date": "2026-07-20", "text": "An unexpected supply chain shock has occurred. Rates must rise aggressively to anchor inflation expectations."}
    ]
    
    all_paths = []
    current_r0 = base_params.r0
    
    logger.info("🚀 Starting NLP-Driven Quantitative Simulation...")
    
    for event in timeline:
        logger.info(f"\n📅 {event['date']} | Parsing FOMC Statement...")
        
        # Step A: LLM parses the text
        nlp_signal = parser.parse_statement(event['text'])
        score = torch.tensor(nlp_signal['sentiment_score'], dtype=torch.float32, device=device)
        regime = nlp_signal['regime']
        logger.info(f"🧠 NLP Output -> Score: {score.item():.2f} | Regime: {regime}")
        
        # Step B: Neural Network maps NLP -> Quant Parameters
        with torch.no_grad():
            new_lambda_j, theta_shift = quant_bridge(score, regime)
            
        # Update parameters dynamically
        base_params.lambda_j = max(0.05, new_lambda_j) # Jump intensity
        base_params.theta = base_params.theta + theta_shift # Mean reversion level
        base_params.r0 = current_r0 # Carry forward the last rate
        
        logger.info(f"⚙️ Updated SDE Params -> λ (Jump Intensity): {base_params.lambda_j:.3f} | θ (Mean Level): {base_params.theta:.3f}")
        
        # Step C: Simulate Jump-Diffusion paths for the next period
        model = VasicekJumpDiffusion(base_params, device='cpu') # Simulate on CPU for plotting
        paths = model.simulate(T=1.0, dt=0.01, n_paths=500)
        
        # Save the end point to carry forward to the next event
        current_r0 = paths[:, -1].mean().item()
        all_paths.append(paths.numpy())
        
    # 3. Plot the Evolving Yield Curve / Rate Paths
    logger.info("\n📊 Plotting NLP-Driven Rate Evolution...")
    fig, ax = plt.subplots(figsize=(12, 6))
    
    t_offset = 0.0
    for i, paths in enumerate(all_paths):
        t = np.linspace(t_offset, t_offset + 1.0, paths.shape[1])
        for j in range(50): # Plot 50 sample paths per period
            ax.plot(t, paths[j], color='red' if i == 2 else 'blue', alpha=0.3)
        
        # Add vertical lines for the events
        ax.axvline(t_offset, color='black', linestyle='--', alpha=0.5)
        ax.text(t_offset + 0.05, 0.08, f"FOMC {i+1}\nλ={all_paths[i].mean():.3f}", fontsize=9, color='darkgreen')
        t_offset += 1.0
        
    ax.set_title("Dynamic Jump-Diffusion: Rates Driven by Mistral 24B NLP Sentiment", fontsize=14)
    ax.set_xlabel("Time (Years)")
    ax.set_ylabel("Short Rate ($r_t$)")
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    run_nlp_quant_simulation()