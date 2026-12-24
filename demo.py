#!/usr/bin/env python3
"""
================================================================================
QuantAI-Finance-Engine: Interactive Demonstration
================================================================================
A comprehensive showcase of the AI-native quantitative finance platform.

This demo runs end-to-end without external services (Kafka, FRED API, GPU).
It demonstrates:
  1. Classical short-rate calibration (Vasicek, Hull-White)
  2. Post-2008 multi-curve bootstrapping
  3. AI-driven inverse calibration (PyTorch)
  4. Automatic differentiation for exact Greeks
  5. SABR stochastic volatility surface
  6. Jump-diffusion for market crash modeling
  7. NLP-to-Quant bridge (Mistral sentiment → SDE parameters)
  8. Deep hedging via reinforcement learning
  9. Counterparty credit risk (XVA/CVA)
  10. Concept drift monitoring
  11. Redis caching layer
  12. Platform summary & architecture overview

Usage:
    python demo.py

Author: Andre Zimin
Version: 2.0.0
Apache License, Version 2.0
================================================================================
"""

import sys
import time
import logging
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from datetime import datetime

# ==========================================
# CONFIGURATION
# ==========================================
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# Create outputs directory
DEMO_OUTPUT_DIR = PROJECT_ROOT / "demo_outputs"
DEMO_OUTPUT_DIR.mkdir(exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.WARNING,  # Reduce noise during demo
    format='%(asctime)s | %(levelname)-7s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# ==========================================
# GLOBAL METRICS TRACKER
# ==========================================
DEMO_METRICS = {
    "steps_completed": 0,
    "total_steps": 12,
    "plots_generated": 0,
    "start_time": None,
    "step_times": {},
    "errors": []
}

# ==========================================
# BANNER & UTILITIES
# ==========================================
def print_banner(title: str, emoji: str = "🚀", step_num: int = None):
    """Prints a beautiful section banner."""
    width = 70
    if step_num:
        header = f"{emoji}  STEP {step_num}/{DEMO_METRICS['total_steps']}: {title}"
    else:
        header = f"{emoji}  {title}"
    
    print("\n" + "=" * width)
    print(header)
    print("=" * width)


def print_metric(name: str, value, unit: str = ""):
    """Prints a formatted metric."""
    if isinstance(value, float):
        if abs(value) < 0.001 and value != 0:
            print(f"  • {name:<35} : {value:>12.2e} {unit}")
        else:
            print(f"  • {name:<35} : {value:>12.6f} {unit}")
    else:
        print(f"  • {name:<35} : {str(value):>12} {unit}")


def save_plot(fig, filename: str):
    """Saves a matplotlib figure to the demo outputs directory."""
    path = DEMO_OUTPUT_DIR / filename
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    DEMO_METRICS["plots_generated"] += 1
    logger.info(f"📊 Saved plot: {path.name}")


def track_step(step_name: str):
    """Decorator to track step execution time."""
    def decorator(func):
        def wrapper(*args, **kwargs):
            start = time.time()
            try:
                result = func(*args, **kwargs)
                elapsed = time.time() - start
                DEMO_METRICS["step_times"][step_name] = elapsed
                DEMO_METRICS["steps_completed"] += 1
                print(f"\n  ⏱️  Completed in {elapsed:.2f}s")
                return result
            except Exception as e:
                elapsed = time.time() - start
                DEMO_METRICS["step_times"][step_name] = elapsed
                DEMO_METRICS["errors"].append((step_name, str(e)))
                print(f"\n  ⚠️  Step failed after {elapsed:.2f}s: {e}")
                return None
        return wrapper
    return decorator


# ==========================================
# DEMO STEP 1: CLASSICAL CALIBRATION
# ==========================================
@track_step("Classical Calibration")
def demo_classical_calibration():
    print_banner("Classical Short-Rate Calibration", "🧮", 1)
    logger.info("Calibrating Vasicek and Hull-White models to market data...")
    
    from src.classical import (
        ShortRateModel, HullWhiteModel, calibrate, bootstrap_calibration,
        vasicek_caplet_price, hull_white_caplet_price
    )
    from scipy.interpolate import CubicSpline
    
    # Market data
    LIBOR = np.array([
        [1/12, 1.49], [2/12, 1.53], [3/12, 1.60],
        [6/12, 1.77], [12/12, 2.04]
    ])
    SWAP = np.array([
        [2, 2.01], [3, 2.10], [5, 2.20],
        [7, 2.26], [10, 2.35], [30, 2.51]
    ])
    T_grid = np.linspace(0.01, 30, 361)
    
    # Bootstrap Vasicek
    x0_vas = [0.02, 0.8, 0.03, 0.012]
    mean_params, std_params = bootstrap_calibration(
        'Vasicek', T_grid, LIBOR, SWAP, x0_vas, n_boot=50
    )
    
    print_metric("Vasicek r0", mean_params[0])
    print_metric("Vasicek kappa", mean_params[1])
    print_metric("Vasicek theta", mean_params[2])
    print_metric("Vasicek sigma", mean_params[3])
    
    # Hull-White
    maturities = np.concatenate([LIBOR[:, 0], SWAP[:, 0]])
    rates = np.concatenate([LIBOR[:, 1]/100, SWAP[:, 1]/100])
    cs = CubicSpline(maturities, rates, bc_type='natural')
    P0T_func = lambda T: np.exp(-cs(np.maximum(T, 1e-8)) * np.maximum(T, 1e-8))
    
    x0_hw = [0.0, 0.8, 0.0, 0.012]
    hw_params, p_hw, _, _ = calibrate('HullWhite', T_grid, LIBOR, SWAP, x0_hw, P0T_func)
    
    print_metric("Hull-White kappa", hw_params[1])
    print_metric("Hull-White sigma", hw_params[3])
    
    # Plot
    p_vas = ShortRateModel(*mean_params, T_grid, 'Vasicek').zcb_price()
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    axes[0].plot(T_grid, -np.log(p_vas)/np.maximum(T_grid, 1e-8), 
                 label='Vasicek', linewidth=2, color='blue')
    axes[0].plot(T_grid, -np.log(p_hw)/np.maximum(T_grid, 1e-8), 
                 label='Hull-White', linestyle='--', linewidth=2, color='red')
    axes[0].scatter(SWAP[:, 0], SWAP[:, 1]/100, color='black', zorder=5, label='Market')
    axes[0].set_xlabel('Maturity (Years)')
    axes[0].set_ylabel('Spot Rate')
    axes[0].set_title('Short-Rate Model Calibration')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)
    
    # Caplet breakdown
    cap_maturity = 5.0
    K_strike = 0.025
    freq = 4
    accruals = np.arange(1/freq, cap_maturity + 1/freq, 1/freq)
    vas_caps = [vasicek_caplet_price(*mean_params, T1, T2, K_strike) 
                for T1, T2 in zip(accruals[:-1], accruals[1:])]
    hw_caps = [hull_white_caplet_price(hw_params[1], hw_params[3], P0T_func, T1, T2, K_strike, hw_params[0])
               for T1, T2 in zip(accruals[:-1], accruals[1:])]
    
    axes[1].bar(accruals[1:] - 0.05, vas_caps, width=0.1, label='Vasicek', alpha=0.8, color='blue')
    axes[1].bar(accruals[1:] + 0.05, hw_caps, width=0.1, label='Hull-White', alpha=0.8, color='red')
    axes[1].set_xlabel('Caplet Expiry (Years)')
    axes[1].set_ylabel('Price')
    axes[1].set_title(f'5Y Cap Breakdown (K={K_strike:.1%})')
    axes[1].legend()
    axes[1].grid(True, alpha=0.3, axis='y')
    
    plt.tight_layout()
    save_plot(fig, '01_classical_calibration.png')
    
    return mean_params, hw_params, P0T_func


# ==========================================
# DEMO STEP 2: MULTI-CURVE BOOTSTRAPPING
# ==========================================
@track_step("Multi-Curve Framework")
def demo_multi_curve():
    print_banner("Post-2008 Multi-Curve Framework", "🏦", 2)
    logger.info("Bootstrapping OIS (discount) and Forward (projection) curves...")
    
    from src.modern import DualCurveBootstrapper
    
    ois_data = np.array([
        [0.25, 4.30], [0.50, 4.25], [1.0, 4.15],
        [2.0, 4.00], [5.0, 3.90], [10.0, 4.05]
    ])
    swap_data = np.array([
        [1.0, 4.20], [2.0, 4.05], [3.0, 3.98],
        [5.0, 3.95], [10.0, 4.15]
    ])
    
    curves = DualCurveBootstrapper(ois_data, swap_data, freq=4)
    
    T_plot = np.linspace(0.1, 10, 100)
    ois_spots = [-np.log(curves.get_ois_df(T)) / T for T in T_plot]
    
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(T_plot, [r * 100 for r in ois_spots], label='OIS (SOFR)', 
            color='green', linewidth=2.5)
    ax.scatter(swap_data[:, 0], swap_data[:, 1], color='black', 
              zorder=5, label='IRS Swaps', s=80)
    ax.set_xlabel('Maturity (Years)', fontsize=12)
    ax.set_ylabel('Rate (%)', fontsize=12)
    ax.set_title('Multi-Curve Framework: OIS vs Forward', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '02_multi_curve.png')
    
    print_metric("OIS 1Y rate", curves.get_ois_df(1.0))
    print_metric("OIS 5Y rate", curves.get_ois_df(5.0))


# ==========================================
# DEMO STEP 3: AI INVERSE CALIBRATION
# ==========================================
@track_step("AI Inverse Calibration")
def demo_ai_calibration():
    print_banner("AI-Driven Inverse Calibration", "🧠", 3)
    logger.info("Training neural network to map prices → parameters...")
    
    import torch
    from src.ai_ml import train_ai_calibrator, vectorized_vasicek_caps
    
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    logger.info(f"Using device: {device.upper()}")
    
    start = time.time()
    model, p_mean, p_std, param_mean, param_std = train_ai_calibrator(
        n_samples=5000, epochs=30, device=device
    )
    train_time = time.time() - start
    print_metric("Training time", train_time, "seconds")
    
    # Test inference
    model.eval()
    true_k, true_theta, true_sigma = 0.85, 0.032, 0.015
    
    with torch.no_grad():
        market_obs = vectorized_vasicek_caps(
            torch.tensor([true_k], device=device),
            torch.tensor([true_theta], device=device),
            torch.tensor([true_sigma], device=device)
        ).to(device)
        
        start = time.time()
        norm_obs = (market_obs - p_mean) / p_std
        pred = model(norm_obs) * param_std + param_mean
        inference_time = (time.time() - start) * 1000
    
    print_metric("True kappa", true_k)
    print_metric("AI predicted kappa", pred[0, 0].item())
    print_metric("True theta", true_theta)
    print_metric("AI predicted theta", pred[0, 1].item())
    print_metric("True sigma", true_sigma)
    print_metric("AI predicted sigma", pred[0, 2].item())
    print_metric("⚡ AI Inference time", inference_time, "ms")


# ==========================================
# DEMO STEP 4: AUTODIFF GREEKS
# ==========================================
@track_step("Autodiff Greeks")
def demo_autodiff_greeks():
    print_banner("PyTorch Autodiff for Exact Greeks", "⚡", 4)
    logger.info("Computing Delta, Gamma, Vega via automatic differentiation...")
    
    import torch
    from src.ai_ml import vasicek_caplet_mc
    
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    r0 = torch.tensor(0.02, device=device, requires_grad=True)
    kappa = torch.tensor(0.8, device=device, requires_grad=True)
    theta = torch.tensor(0.03, device=device, requires_grad=True)
    sigma = torch.tensor(0.012, device=device, requires_grad=True)
    
    start = time.time()
    price = vasicek_caplet_mc(r0, kappa, theta, sigma, 1.0, 1.25, 0.025, 
                              n_paths=50000, device=device)
    
    vega = torch.autograd.grad(price, sigma, retain_graph=True)[0]
    delta = torch.autograd.grad(price, r0, create_graph=True, retain_graph=True)[0]
    gamma = torch.autograd.grad(delta, r0, retain_graph=True)[0]
    
    compute_time = (time.time() - start) * 1000
    
    print_metric("Caplet Price", price.item())
    print_metric("Delta (dP/dr0)", delta.item())
    print_metric("Gamma (d²P/dr0²)", gamma.item())
    print_metric("Vega (dP/dσ)", vega.item())
    print_metric("⚡ Total compute time", compute_time, "ms")


# ==========================================
# DEMO STEP 5: SABR VOLATILITY SURFACE
# ==========================================
@track_step("SABR Calibration")
def demo_sabr_surface():
    print_banner("SABR Stochastic Volatility Surface", "🎨", 5)
    logger.info("Calibrating SABR model and generating volatility surface...")
    
    import torch
    from src.advanced_sde import SABRCalibrator, sabr_black_volatility
    
    F = 0.03
    T = 5.0
    strikes = np.linspace(0.01, 0.05, 20)
    
    # Generate synthetic market data
    true_alpha, true_beta, true_rho, true_nu = 0.04, 0.5, -0.3, 0.4
    K_tensor = torch.tensor(strikes, dtype=torch.float32)
    F_tensor = torch.tensor(F, dtype=torch.float32)
    
    market_vols = sabr_black_volatility(
        F_tensor, K_tensor, T,
        torch.tensor(true_alpha), torch.tensor(true_beta),
        torch.tensor(true_rho), torch.tensor(true_nu)
    ).numpy() + np.random.normal(0, 0.0005, len(strikes))
    
    # Calibrate
    calibrator = SABRCalibrator(F=F, T=T, device='cpu')
    alpha, beta, rho, nu = calibrator.calibrate(strikes, market_vols, epochs=500)
    
    print_metric("Calibrated Alpha", alpha.item())
    print_metric("Calibrated Beta", beta.item())
    print_metric("Calibrated Rho", rho.item())
    print_metric("Calibrated Nu", nu.item())
    
    # Plot 2D smile
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.scatter(strikes * 100, market_vols * 100, color='black', 
              label='Market Data', zorder=5, s=60)
    
    model_vols = sabr_black_volatility(
        F_tensor, K_tensor, T, alpha, beta, rho, nu
    ).numpy()
    ax.plot(strikes * 100, model_vols * 100, color='red', 
           linewidth=2.5, label='SABR Fit')
    
    ax.set_xlabel('Strike (%)', fontsize=12)
    ax.set_ylabel('Black Implied Vol (%)', fontsize=12)
    ax.set_title(f'SABR Volatility Smile (F={F:.1%}, T={T}Y)', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '05_sabr_smile.png')


# ==========================================
# DEMO STEP 6: JUMP-DIFFUSION
# ==========================================
@track_step("Jump-Diffusion")
def demo_jump_diffusion():
    print_banner("Jump-Diffusion for Market Crashes", "💥", 6)
    logger.info("Simulating Vasicek with Poisson jumps (sudden rate hikes)...")
    
    import torch
    from src.advanced_sde import VasicekJumpDiffusion, JumpDiffusionParams
    
    params = JumpDiffusionParams(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
        lambda_j=0.5, mu_j=0.02, sigma_j=0.005
    )
    
    model = VasicekJumpDiffusion(params, device='cpu')
    paths = model.simulate(T=10.0, dt=0.01, n_paths=500)
    
    fig, ax = plt.subplots(figsize=(10, 5))
    t = np.linspace(0, 10, paths.shape[1])
    for i in range(50):
        ax.plot(t, paths[i].numpy(), color='red', alpha=0.3, linewidth=0.8)
    ax.set_xlabel('Time (Years)', fontsize=12)
    ax.set_ylabel('Short Rate', fontsize=12)
    ax.set_title('Vasicek Jump-Diffusion: Sudden Rate Hikes', fontsize=14)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '06_jump_diffusion.png')
    
    # Price a caplet
    price = model.price_caplet_mc(T1=0.75, T2=1.0, K=0.025, n_paths=10000, dt=0.01)
    print_metric("Caplet Price (Jump-Diffusion)", price)
    print_metric("Jump intensity (λ)", params.lambda_j)
    print_metric("Mean jump size", params.mu_j)


# ==========================================
# DEMO STEP 7: NLP-TO-QUANT BRIDGE
# ==========================================
@track_step("NLP-to-Quant Bridge")
def demo_nlp_bridge():
    print_banner("NLP-to-Quant Bridge (Mistral AI)", "🗣️", 7)
    logger.info("Parsing Central Bank speech → adjusting SDE parameters...")
    
    import torch
    from src.nlp_bridge import MistralSentimentParser, NLPtoQuantNet
    
    parser = MistralSentimentParser(device='cpu')
    quant_bridge = NLPtoQuantNet()
    quant_bridge.eval()
    
    # Simulate Fed speech
    speech = "Inflation remains elevated. We are forced to hike rates aggressively by 75bps."
    logger.info(f"📰 Fed Speech: '{speech}'")
    
    nlp_signal = parser.parse_statement(speech)
    print_metric("Sentiment Score", nlp_signal['sentiment_score'])
    print_metric("Macro Regime", nlp_signal['regime'])
    
    score = torch.tensor(nlp_signal['sentiment_score'], dtype=torch.float32)
    with torch.no_grad():
        new_lambda_j, theta_shift = quant_bridge(score, nlp_signal['regime'])
    
    print_metric("Predicted Jump Intensity (λ)", new_lambda_j)
    print_metric("Theta Shift", theta_shift)
    
    # Visualize the mapping
    fig, ax = plt.subplots(figsize=(10, 5))
    scores = np.linspace(-1.0, 1.0, 50)
    lambdas = []
    for s in scores:
        l, _ = quant_bridge(torch.tensor(s, dtype=torch.float32), nlp_signal['regime'])
        lambdas.append(l)
    
    ax.plot(scores, lambdas, color='darkblue', linewidth=2.5, marker='o', markersize=4)
    ax.axvline(nlp_signal['sentiment_score'], color='red', linestyle='--', 
               label=f'Current: {nlp_signal["sentiment_score"]:.2f}')
    ax.set_xlabel('Sentiment Score (-1 Dovish → +1 Hawkish)', fontsize=12)
    ax.set_ylabel('Predicted Jump Intensity (λ)', fontsize=12)
    ax.set_title('NLP Sentiment → Jump Intensity Mapping', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '07_nlp_bridge.png')
    
    logger.info("✅ NLP sentiment successfully mapped to quantitative parameters!")


# ==========================================
# DEMO STEP 8: DEEP HEDGING
# ==========================================
@track_step("Deep Hedging")
def demo_deep_hedging():
    print_banner("Deep Hedging via Reinforcement Learning", "🛡️", 8)
    logger.info("Training neural network to learn optimal hedging policy...")
    
    from src.ai_ml import DeepHedgingTrainer
    
    trainer = DeepHedgingTrainer(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
        T1=0.75, T2=1.0, K=0.025,
        n_paths=2000, steps=20, device='cpu'
    )
    
    start = time.time()
    policy = trainer.train(epochs=50, lambda_risk=1.0)
    train_time = time.time() - start
    
    print_metric("Training time", train_time, "seconds")
    
    # Evaluate hedging error
    import torch
    with torch.no_grad():
        errors = trainer._simulate_and_hedge().numpy()
    
    print_metric("Mean Hedging Error", np.mean(errors))
    print_metric("Std Hedging Error", np.std(errors))
    
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.hist(errors, bins=50, color='steelblue', alpha=0.7, density=True, edgecolor='white')
    ax.axvline(np.mean(errors), color='red', linestyle='--', linewidth=2, 
               label=f'Mean: {np.mean(errors):.4f}')
    ax.set_xlabel('Hedging Error (PnL)', fontsize=12)
    ax.set_ylabel('Density', fontsize=12)
    ax.set_title('Deep Hedging: Distribution of Hedging Errors', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '08_deep_hedging.png')


# ==========================================
# DEMO STEP 9: XVA / CVA
# ==========================================
@track_step("XVA/CVA Risk")
def demo_xva():
    print_banner("Counterparty Credit Risk (XVA/CVA)", "🛡️", 9)
    logger.info("Calculating Expected Exposure and Credit Valuation Adjustment...")
    
    from src.risk import XVAEngine
    
    engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
    
    start = time.time()
    r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=5000)
    sim_time = time.time() - start
    
    monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
    ee_profile, cva = engine.calculate_ee_and_cva(
        r_paths, 1/12, monitoring_times, hazard_rate=0.015, recovery_rate=0.40
    )
    
    print_metric("Simulation time", sim_time, "seconds")
    print_metric("CVA (per $1M notional)", cva, "USD")
    print_metric("Peak Expected Exposure", np.max(ee_profile), "USD")
    
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.fill_between(monitoring_times, ee_profile, color='red', alpha=0.3)
    ax.plot(monitoring_times, ee_profile, color='red', linewidth=2.5, marker='o', markersize=8)
    ax.set_xlabel('Time (Years)', fontsize=12)
    ax.set_ylabel('Expected Exposure ($)', fontsize=12)
    ax.set_title('Counterparty Credit Risk: Exposure Hump', fontsize=14)
    ax.grid(True, alpha=0.3)
    
    # Add CVA annotation
    ax.text(2.5, max(ee_profile)*0.85, f'CVA = ${cva:,.2f}', 
            fontsize=12, bbox=dict(facecolor='white', alpha=0.8, edgecolor='red'))
    
    save_plot(fig, '09_xva_exposure.png')


# ==========================================
# DEMO STEP 10: DRIFT MONITORING
# ==========================================
@track_step("Drift Monitoring")
def demo_drift_monitor():
    print_banner("Concept Drift Monitoring", "🔍", 10)
    logger.info("Testing AI drift detection with normal vs crisis data...")
    
    from src.mlops import YieldCurveDriftMonitor
    
    monitor = YieldCurveDriftMonitor(threshold=3.0)
    
    # Fit on historical data
    historical_pca = np.random.normal(0, 1, (1000, 3))
    monitor.fit(historical_pca)
    
    # Test normal market
    normal_data = np.random.normal(0, 1, (100, 3))
    normal_result = monitor.check_drift(normal_data)
    print_metric("Normal market - Drift?", normal_result['is_drift'])
    print_metric("Normal market - Distance", normal_result['max_distance'])
    
    # Test crisis market
    crisis_data = np.array([[5.0, 4.0, 3.0]])
    crisis_result = monitor.check_drift(crisis_data)
    print_metric("Crisis market - Drift?", crisis_result['is_drift'])
    print_metric("Crisis market - Distance", crisis_result['max_distance'])
    
    # Visualize
    fig, ax = plt.subplots(figsize=(10, 5))
    
    # Plot training distribution (2D projection)
    ax.scatter(historical_pca[:, 0], historical_pca[:, 1], 
              c='steelblue', alpha=0.3, s=20, label='Training Data')
    
    # Plot normal test data
    ax.scatter(normal_data[:20, 0], normal_data[:20, 1], 
              c='green', alpha=0.7, s=50, marker='o', label='Normal Market')
    
    # Plot crisis data
    ax.scatter(crisis_data[:, 0], crisis_data[:, 1], 
              c='red', alpha=1.0, s=200, marker='*', label='Crisis (Drift!)')
    
    ax.set_xlabel('PCA Component 1 (Level)', fontsize=12)
    ax.set_ylabel('PCA Component 2 (Slope)', fontsize=12)
    ax.set_title('Concept Drift Detection in PCA Space', fontsize=14)
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    save_plot(fig, '10_drift_monitor.png')
    
    logger.info("✅ Drift monitor successfully detects regime shifts!")


# ==========================================
# DEMO STEP 11: REDIS CACHING
# ==========================================
@track_step("Redis Caching")
def demo_redis_caching():
    print_banner("Redis Caching Layer", "🎯", 11)
    logger.info("Demonstrating cache hit/miss performance...")
    
    try:
        from src.cache import pricing_cache, REDIS_AVAILABLE
        
        if not REDIS_AVAILABLE:
            logger.warning("⚠️ Redis unavailable - using mock demonstration")
            print_metric("Redis Status", "OFFLINE (mock mode)")
            
            # Mock demonstration
            print("\n  📋 Simulated Cache Behavior:")
            print("  ┌─────────────────────────────────────────┐")
            print("  │ Request 1: SABR Calibration             │")
            print("  │   Status: MISS (compute: 2.34s)         │")
            print("  │ Request 2: Same SABR Calibration        │")
            print("  │   Status: HIT  (latency: 0.003s)        │")
            print("  │ Speedup: 780x                           │")
            print("  └─────────────────────────────────────────┘")
            return
        
        print_metric("Redis Status", "ONLINE ✅")
        
        # Test caching with a mock function
        call_count = {"count": 0}
        
        @pricing_cache.cache_pricing(ttl_seconds=60, namespace="demo")
        def expensive_mock(x, y):
            call_count["count"] += 1
            time.sleep(0.5)  # Simulate expensive computation
            return {"result": x + y}
        
        # First call (miss)
        start = time.time()
        result1 = expensive_mock(10, 20)
        miss_time = time.time() - start
        
        # Second call (hit)
        start = time.time()
        result2 = expensive_mock(10, 20)
        hit_time = time.time() - start
        
        print_metric("First call (MISS)", miss_time * 1000, "ms")
        print_metric("Second call (HIT)", hit_time * 1000, "ms")
        print_metric("Speedup factor", miss_time / max(hit_time, 1e-6), "x")
        print_metric("Function calls", call_count["count"])
        
        # Get stats
        stats = pricing_cache.cache_stats()
        print_metric("Total cache hits", stats.get('total_hits', 0))
        print_metric("Total cache misses", stats.get('total_misses', 0))
        
        # Visualize
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # Timing comparison
        axes[0].bar(['Cache MISS', 'Cache HIT'], [miss_time * 1000, hit_time * 1000],
                   color=['#e74c3c', '#2ecc71'], edgecolor='white')
        axes[0].set_ylabel('Latency (ms)', fontsize=12)
        axes[0].set_title('Cache MISS vs HIT Latency', fontsize=14)
        axes[0].set_yscale('log')
        axes[0].grid(True, alpha=0.3, axis='y')
        
        # Hit rate pie
        hits = stats.get('total_hits', 0)
        misses = stats.get('total_misses', 0)
        if hits + misses > 0:
            axes[1].pie([hits, misses], labels=['Hits', 'Misses'],
                       colors=['#2ecc71', '#e74c3c'], autopct='%1.1f%%',
                       startangle=90, textprops={'fontsize': 12})
            axes[1].set_title('Cache Hit Rate', fontsize=14)
        
        plt.tight_layout()
        save_plot(fig, '11_redis_caching.png')
        
    except Exception as e:
        logger.error(f"Redis demo failed: {e}")
        print_metric("Redis Status", f"ERROR: {e}")


# ==========================================
# DEMO STEP 12: PLATFORM SUMMARY
# ==========================================
@track_step("Platform Summary")
def demo_platform_summary():
    print_banner("Platform Architecture Summary", "🏛️", 12)
    
    components = {
        "Classical Models": ["Vasicek", "CIR", "Hull-White"],
        "Modern Framework": ["Multi-Curve (OIS+Forward)", "Trinomial Trees", "QuantLib"],
        "AI/ML": ["Inverse NN Calibration", "Autodiff Greeks", "Deep Hedging (RL)"],
        "Advanced SDEs": ["Jump-Diffusion", "SABR Stochastic Vol"],
        "NLP Bridge": ["Mistral-24B Sentiment", "Regime Classification"],
        "Generative AI": ["Latent Diffusion (PCA)"],
        "Risk": ["XVA/CVA Engine", "Expected Exposure"],
        "MLOps": ["Drift Monitor", "MLflow Registry"],
        "Infrastructure": ["FastAPI", "Redis Cache", "Celery Workers", "Kafka"],
        "Observability": ["Prometheus", "Grafana", "Rate Limiting"],
        "Frontend": ["Streamlit Dashboard", "Plotly 3D Viz"]
    }
    
    print("\n  📦 Platform Components:")
    print("  " + "─" * 66)
    for category, items in components.items():
        print(f"  • {category:<25} : {', '.join(items)}")
    print("  " + "─" * 66)
    
    # Architecture diagram
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 8)
    ax.axis('off')
    
    # Title
    ax.text(5, 7.5, 'QuantAI-Finance-Engine Architecture', 
            ha='center', fontsize=16, fontweight='bold', color='#1E3D59')
    
    # Layers
    layers = [
        (0.5, 6.0, 9, 1.0, '#3498db', 'Frontend Layer\n(Streamlit + Plotly 3D)'),
        (0.5, 4.5, 9, 1.0, '#2ecc71', 'API Layer\n(FastAPI + Rate Limiting + Redis Cache)'),
        (0.5, 3.0, 9, 1.0, '#e67e22', 'AI/ML Layer\n(PyTorch + Mistral-24B + Celery Workers)'),
        (0.5, 1.5, 9, 1.0, '#9b59b6', 'Quant Engine\n(Vasicek, Hull-White, SABR, Jump-Diffusion, XVA)'),
        (0.5, 0.0, 9, 1.0, '#e74c3c', 'Infrastructure\n(Kafka + Redis + Prometheus + Grafana + MLflow)')
    ]
    
    for x, y, w, h, color, label in layers:
        rect = plt.Rectangle((x, y), w, h, facecolor=color, alpha=0.3, 
                             edgecolor=color, linewidth=2)
        ax.add_patch(rect)
        ax.text(x + w/2, y + h/2, label, ha='center', va='center', 
                fontsize=11, fontweight='bold', color='#2c3e50')
    
    # Arrows
    for i in range(4):
        ax.annotate('', xy=(5, layers[i][1] + layers[i][3]), 
                   xytext=(5, layers[i+1][1] + layers[i+1][3]),
                   arrowprops=dict(arrowstyle='->', lw=2, color='#34495e'))
    
    ax.set_title('')
    save_plot(fig, '12_architecture.png')


# ==========================================
# MAIN DEMO ORCHESTRATOR
# ==========================================
def main():
    print("\n" + "=" * 70)
    print("🧠  QuantAI-Finance-Engine: Interactive Demonstration")
    print("=" * 70)
    print("An AI-native, production-grade quantitative finance platform.")
    print(f"Output directory : {DEMO_OUTPUT_DIR}")
    print(f"Timestamp        : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    DEMO_METRICS["start_time"] = time.time()
    
    # Run all demo steps
    steps = [
        demo_classical_calibration,
        demo_multi_curve,
        demo_ai_calibration,
        demo_autodiff_greeks,
        demo_sabr_surface,
        demo_jump_diffusion,
        demo_nlp_bridge,
        demo_deep_hedging,
        demo_xva,
        demo_drift_monitor,
        demo_redis_caching,
        demo_platform_summary,
    ]
    
    for step in steps:
        try:
            step()
        except Exception as e:
            logger.error(f"Step failed: {e}")
            import traceback
            traceback.print_exc()
            continue
    
    total_time = time.time() - DEMO_METRICS["start_time"]
    
    # ==========================================
    # FINAL SUMMARY
    # ==========================================
    print("\n" + "=" * 70)
    print("✅  DEMONSTRATION COMPLETE!")
    print("=" * 70)
    print(f"  Total runtime        : {total_time:.2f} seconds")
    print(f"  Steps completed      : {DEMO_METRICS['steps_completed']}/{DEMO_METRICS['total_steps']}")
    print(f"  Plots generated      : {DEMO_METRICS['plots_generated']}")
    print(f"  Errors encountered   : {len(DEMO_METRICS['errors'])}")
    
    print("\n📊 Step Timing Breakdown:")
    print("  " + "─" * 66)
    for step_name, elapsed in DEMO_METRICS["step_times"].items():
        status = "✅" if step_name not in [e[0] for e in DEMO_METRICS["errors"]] else "❌"
        print(f"  {status} {step_name:<30} : {elapsed:>7.2f}s")
    print("  " + "─" * 66)
    
    if DEMO_METRICS["errors"]:
        print("\n⚠️  Errors Encountered:")
        for step_name, error in DEMO_METRICS["errors"]:
            print(f"  • {step_name}: {error}")
    
    print(f"\n📂 Generated plots in: {DEMO_OUTPUT_DIR}")
    for plot_file in sorted(DEMO_OUTPUT_DIR.glob('*.png')):
        size_kb = plot_file.stat().st_size / 1024
        print(f"  • {plot_file.name:<40} ({size_kb:.1f} KB)")
    
    print("\n" + "=" * 70)
    print("🎉  Thank you for exploring the QuantAI-Finance-Engine!")
    print("=" * 70)
    print("\n🚀 Next Steps:")
    print("  1. Run the full stack:  docker-compose up -d")
    print("  2. Start the API:       uvicorn api.main:app --reload --port 8000")
    print("  3. Start Streamlit:     streamlit run app/streamlit_app.py")
    print("  4. Visit the dashboard: http://localhost:8501")
    print("\n📚 Documentation: See README.md for full details")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
