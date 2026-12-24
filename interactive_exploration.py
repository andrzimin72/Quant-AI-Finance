#!/usr/bin/env python3
"""
================================================================================
QuantAI-Finance-Engine — Interactive Exploration CLI
================================================================================
A rich, interactive terminal application for exploring the platform's
capabilities module-by-module. Perfect for learning, debugging, and demos.

Features:
  • Beautiful terminal UI with colors and tables
  • Interactive parameter adjustment with live feedback
  • Module-by-module exploration
  • No web stack required — runs entirely in terminal
  • Graceful fallbacks for missing dependencies

Usage:
    python interactive_exploration.py

Author: Andre Zimin
Version: 2.0.0
Apache License, Version 2.0
================================================================================
"""

import sys
import time
import logging
import numpy as np
from pathlib import Path
from typing import Optional

# ==========================================
# CONFIGURATION
# ==========================================
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# Reduce log noise during exploration
logging.basicConfig(level=logging.WARNING, format='%(levelname)s: %(message)s')

# ==========================================
# RICH IMPORTS (with fallback)
# ==========================================
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.prompt import Prompt, IntPrompt, FloatPrompt
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.columns import Columns
    from rich import box
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False
    print("⚠️  'rich' library not installed. Install with: pip install rich")
    print("Falling back to basic output...\n")
    
    # Minimal fallback console
    class FallbackConsole:
        def print(self, *args, **kwargs): print(*args, **kwargs)
        def input(self, prompt=""): return input(prompt)
    console = FallbackConsole()


# ==========================================
# BANNER & UTILITIES
# ==========================================
def print_banner():
    """Prints the welcome banner."""
    banner = """
[bold cyan]╔════════════════════════════════════════════════════════════════╗[/bold cyan]
[bold cyan]║[/bold cyan]                                                                [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [bold white]🧠 QuantAI-Finance-Engine — Interactive Explorer[/bold white]         [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]                                                                [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [dim]Explore classical models, AI calibration, risk metrics,[/dim]     [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [dim]and NLP-driven pricing — all from your terminal.[/dim]            [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]                                                                [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]   [green]Version 2.0.0[/green]  •  [yellow]Author: Sara[/yellow]                          [bold cyan]║[/bold cyan]
[bold cyan]║[/bold cyan]                                                                [bold cyan]║[/bold cyan]
[bold cyan]╚════════════════════════════════════════════════════════════════╝[/bold cyan]
"""
    if RICH_AVAILABLE:
        console.print(banner)
    else:
        print("🧠 QuantAI-Finance-Engine — Interactive Explorer")
        print("=" * 66)


def print_menu(options: list) -> str:
    """Prints a numbered menu and returns user choice."""
    if RICH_AVAILABLE:
        console.print("\n[bold yellow]📋 Choose an option:[/bold yellow]")
        for i, opt in enumerate(options, 1):
            console.print(f"  [cyan]{i:2d}[/cyan]. {opt}")
        console.print(f"  [red] 0[/red]. Exit")
        return Prompt.ask("\n[bold green]Your choice[/bold green]", default="0")
    else:
        print("\n📋 Choose an option:")
        for i, opt in enumerate(options, 1):
            print(f"  {i:2d}. {opt}")
        print("   0. Exit")
        return input("\nYour choice: ").strip() or "0"


def wait_for_enter():
    """Waits for user to press Enter."""
    if RICH_AVAILABLE:
        Prompt.ask("\n[dim]Press Enter to continue...[/dim]")
    else:
        input("\nPress Enter to continue...")


# ==========================================
# MODULE 1: CLASSICAL SHORT-RATE MODELS
# ==========================================
def explore_classical_models():
    """Interactive exploration of Vasicek and Hull-White models."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🧮 Classical Short-Rate Models[/bold]\n"
            "Explore Vasicek and Hull-White zero-coupon bond pricing",
            border_style="blue"
        ))
    else:
        print("\n🧮 Classical Short-Rate Models")
        print("-" * 40)
    
    from src.classical import ShortRateModel, HullWhiteModel
    
    # Get parameters
    if RICH_AVAILABLE:
        console.print("\n[bold]Enter Vasicek parameters:[/bold]")
        r0 = FloatPrompt.ask("  r0 (initial rate)", default=0.02)
        kappa = FloatPrompt.ask("  kappa (mean reversion)", default=0.8)
        theta = FloatPrompt.ask("  theta (long-term mean)", default=0.03)
        sigma = FloatPrompt.ask("  sigma (volatility)", default=0.012)
        maturity = FloatPrompt.ask("  Maturity (years)", default=5.0)
    else:
        r0, kappa, theta, sigma, maturity = 0.02, 0.8, 0.03, 0.012, 5.0
    
    # Compute prices
    tau = np.array([0.5, 1.0, 2.0, 5.0, 10.0, maturity])
    model = ShortRateModel(r0, kappa, theta, sigma, tau, 'Vasicek')
    prices = model.zcb_price()
    spots = -np.log(prices) / tau
    
    # Display results
    if RICH_AVAILABLE:
        table = Table(title="Vasicek Zero-Coupon Bond Prices", box=box.ROUNDED)
        table.add_column("Maturity (Y)", style="cyan")
        table.add_column("ZCB Price", style="green")
        table.add_column("Spot Rate", style="yellow")
        
        for t, p, s in zip(tau, prices, spots):
            table.add_row(f"{t:.2f}", f"{p:.6f}", f"{s:.4%}")
        
        console.print(table)
    else:
        print(f"\n{'Maturity':<10} {'ZCB Price':<12} {'Spot Rate':<12}")
        print("-" * 34)
        for t, p, s in zip(tau, prices, spots):
            print(f"{t:<10.2f} {p:<12.6f} {s:<12.4%}")
    
    wait_for_enter()


# ==========================================
# MODULE 2: CALIBRATION EXPLORER
# ==========================================
def explore_calibration():
    """Interactive calibration to market data."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🎯 Model Calibration[/bold]\n"
            "Calibrate Vasicek to LIBOR/Swap market data with bootstrap",
            border_style="green"
        ))
    else:
        print("\n🎯 Model Calibration")
        print("-" * 40)
    
    from src.classical import bootstrap_calibration
    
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
    x0 = [0.02, 0.8, 0.03, 0.012]
    
    if RICH_AVAILABLE:
        n_boot = IntPrompt.ask("  Number of bootstrap iterations", default=50)
    else:
        n_boot = 50
    
    # Run calibration with progress
    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Calibrating...", total=None)
            start = time.time()
            mean_params, std_params = bootstrap_calibration(
                'Vasicek', T_grid, LIBOR, SWAP, x0, n_boot=n_boot
            )
            elapsed = time.time() - start
    else:
        start = time.time()
        mean_params, std_params = bootstrap_calibration(
            'Vasicek', T_grid, LIBOR, SWAP, x0, n_boot=n_boot
        )
        elapsed = time.time() - start
    
    # Display results
    if RICH_AVAILABLE:
        table = Table(title=f"Calibrated Vasicek Parameters ({elapsed:.2f}s)", box=box.ROUNDED)
        table.add_column("Parameter", style="cyan")
        table.add_column("Mean", style="green")
        table.add_column("Std Dev", style="yellow")
        table.add_column("Confidence", style="magenta")
        
        param_names = ['r0', 'kappa', 'theta', 'sigma']
        for name, mu, std in zip(param_names, mean_params, std_params):
            conf_low = mu - 1.96 * std
            conf_high = mu + 1.96 * std
            table.add_row(
                name,
                f"{mu:.6f}",
                f"± {std:.6f}",
                f"[{conf_low:.4f}, {conf_high:.4f}]"
            )
        
        console.print(table)
    else:
        print(f"\nCalibrated Parameters ({elapsed:.2f}s):")
        print(f"{'Parameter':<10} {'Mean':<12} {'Std':<12}")
        print("-" * 34)
        for name, mu, std in zip(['r0', 'kappa', 'theta', 'sigma'], mean_params, std_params):
            print(f"{name:<10} {mu:<12.6f} {std:<12.6f}")
    
    wait_for_enter()


# ==========================================
# MODULE 3: AUTODIFF GREEKS
# ==========================================
def explore_greeks():
    """Compute Greeks using PyTorch automatic differentiation."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]⚡ Automatic Differentiation Greeks[/bold]\n"
            "Exact Delta, Gamma, Vega via PyTorch Autodiff",
            border_style="yellow"
        ))
    else:
        print("\n⚡ Automatic Differentiation Greeks")
        print("-" * 40)
    
    try:
        import torch
        from src.ai_ml import vasicek_caplet_mc
    except ImportError:
        console.print("[red]❌ PyTorch not available. Install with: pip install torch[/red]")
        wait_for_enter()
        return
    
    # Get parameters
    if RICH_AVAILABLE:
        console.print("\n[bold]Caplet parameters:[/bold]")
        r0 = FloatPrompt.ask("  r0", default=0.02)
        kappa = FloatPrompt.ask("  kappa", default=0.8)
        theta = FloatPrompt.ask("  theta", default=0.03)
        sigma = FloatPrompt.ask("  sigma", default=0.012)
        K = FloatPrompt.ask("  Strike K", default=0.025)
        n_paths = IntPrompt.ask("  MC paths", default=50000)
    else:
        r0, kappa, theta, sigma, K, n_paths = 0.02, 0.8, 0.03, 0.012, 0.025, 50000
    
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    # Compute with autodiff
    r0_t = torch.tensor(r0, device=device, requires_grad=True)
    kappa_t = torch.tensor(kappa, device=device, requires_grad=True)
    theta_t = torch.tensor(theta, device=device, requires_grad=True)
    sigma_t = torch.tensor(sigma, device=device, requires_grad=True)
    
    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Computing Greeks...", total=None)
            start = time.time()
            price = vasicek_caplet_mc(r0_t, kappa_t, theta_t, sigma_t, 1.0, 1.25, K, 
                                      n_paths=n_paths, device=device)
            vega = torch.autograd.grad(price, sigma_t, retain_graph=True)[0]
            delta = torch.autograd.grad(price, r0_t, create_graph=True, retain_graph=True)[0]
            gamma = torch.autograd.grad(delta, r0_t, retain_graph=True)[0]
            elapsed = (time.time() - start) * 1000
    else:
        start = time.time()
        price = vasicek_caplet_mc(r0_t, kappa_t, theta_t, sigma_t, 1.0, 1.25, K, 
                                  n_paths=n_paths, device=device)
        vega = torch.autograd.grad(price, sigma_t, retain_graph=True)[0]
        delta = torch.autograd.grad(price, r0_t, create_graph=True, retain_graph=True)[0]
        gamma = torch.autograd.grad(delta, r0_t, retain_graph=True)[0]
        elapsed = (time.time() - start) * 1000
    
    # Display results
    if RICH_AVAILABLE:
        table = Table(title=f"Greeks ({elapsed:.1f}ms, {n_paths:,} paths)", box=box.ROUNDED)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green", justify="right")
        table.add_column("Interpretation", style="yellow")
        
        table.add_row("Price", f"${price.item():.6f}", "Caplet NPV")
        table.add_row("Delta (dP/dr0)", f"{delta.item():.6f}", "Rate sensitivity")
        table.add_row("Gamma (d²P/dr0²)", f"{gamma.item():.6f}", "Convexity")
        table.add_row("Vega (dP/dσ)", f"{vega.item():.6f}", "Vol sensitivity")
        
        console.print(table)
    else:
        print(f"\nGreeks ({elapsed:.1f}ms):")
        print(f"  Price: ${price.item():.6f}")
        print(f"  Delta: {delta.item():.6f}")
        print(f"  Gamma: {gamma.item():.6f}")
        print(f"  Vega:  {vega.item():.6f}")
    
    wait_for_enter()


# ==========================================
# MODULE 4: SABR VOLATILITY SURFACE
# ==========================================
def explore_sabr():
    """Explore SABR stochastic volatility model."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🎨 SABR Stochastic Volatility[/bold]\n"
            "Calibrate to market vols and explore the smile",
            border_style="magenta"
        ))
    else:
        print("\n🎨 SABR Stochastic Volatility")
        print("-" * 40)
    
    try:
        import torch
        from src.advanced_sde import SABRCalibrator, sabr_black_volatility
    except ImportError:
        console.print("[red]❌ PyTorch not available[/red]")
        wait_for_enter()
        return
    
    F = 0.03
    T = 5.0
    strikes = np.linspace(0.01, 0.05, 10)
    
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
    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Calibrating SABR...", total=None)
            calibrator = SABRCalibrator(F=F, T=T, device='cpu')
            alpha, beta, rho, nu = calibrator.calibrate(strikes, market_vols, epochs=500)
    else:
        calibrator = SABRCalibrator(F=F, T=T, device='cpu')
        alpha, beta, rho, nu = calibrator.calibrate(strikes, market_vols, epochs=500)
    
    # Compute model vols
    model_vols = sabr_black_volatility(
        F_tensor, K_tensor, T, alpha, beta, rho, nu
    ).numpy()
    
    # Display comparison
    if RICH_AVAILABLE:
        table = Table(title=f"SABR Calibration (F={F:.1%}, T={T}Y)", box=box.ROUNDED)
        table.add_column("Strike", style="cyan")
        table.add_column("Market Vol", style="yellow")
        table.add_column("Model Vol", style="green")
        table.add_column("Error", style="red")
        
        for k, mv, modv in zip(strikes, market_vols, model_vols):
            err = abs(mv - modv)
            table.add_row(
                f"{k:.1%}",
                f"{mv:.4%}",
                f"{modv:.4%}",
                f"{'🔴' if err > 0.005 else '🟢'} {err:.4%}"
            )
        
        console.print(table)
        
        console.print("\n[bold]Calibrated Parameters:[/bold]")
        console.print(f"  α (alpha) = [green]{alpha.item():.4f}[/green]  (initial vol)")
        console.print(f"  β (beta)  = [green]{beta.item():.4f}[/green]   (elasticity)")
        console.print(f"  ρ (rho)   = [green]{rho.item():.4f}[/green]   (correlation)")
        console.print(f"  ν (nu)    = [green]{nu.item():.4f}[/green]   (vol of vol)")
    else:
        print(f"\n{'Strike':<8} {'Market':<10} {'Model':<10} {'Error':<10}")
        print("-" * 38)
        for k, mv, modv in zip(strikes, market_vols, model_vols):
            print(f"{k:<8.1%} {mv:<10.4%} {modv:<10.4%} {abs(mv-modv):<10.4%}")
        
        print(f"\nCalibrated: α={alpha.item():.4f}, β={beta.item():.4f}, ρ={rho.item():.4f}, ν={nu.item():.4f}")
    
    wait_for_enter()


# ==========================================
# MODULE 5: JUMP-DIFFUSION SIMULATOR
# ==========================================
def explore_jump_diffusion():
    """Simulate and visualize jump-diffusion paths."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]💥 Jump-Diffusion Model[/bold]\n"
            "Simulate Vasicek with Poisson jumps (market crashes)",
            border_style="red"
        ))
    else:
        print("\n💥 Jump-Diffusion Model")
        print("-" * 40)
    
    try:
        import torch
        from src.advanced_sde import VasicekJumpDiffusion, JumpDiffusionParams
    except ImportError:
        console.print("[red]❌ PyTorch not available[/red]")
        wait_for_enter()
        return
    
    # Get parameters
    if RICH_AVAILABLE:
        console.print("\n[bold]Jump-diffusion parameters:[/bold]")
        lambda_j = FloatPrompt.ask("  λ (jump intensity)", default=0.5)
        mu_j = FloatPrompt.ask("  μ (mean jump size)", default=0.02)
        sigma_j = FloatPrompt.ask("  σ_j (jump std)", default=0.005)
        n_paths = IntPrompt.ask("  Number of paths", default=500)
    else:
        lambda_j, mu_j, sigma_j, n_paths = 0.5, 0.02, 0.005, 500
    
    params = JumpDiffusionParams(
        r0=0.02, kappa=0.8, theta=0.03, sigma=0.01,
        lambda_j=lambda_j, mu_j=mu_j, sigma_j=sigma_j
    )
    
    model = VasicekJumpDiffusion(params, device='cpu')
    paths = model.simulate(T=10.0, dt=0.01, n_paths=n_paths)
    
    # Statistics
    final_rates = paths[:, -1].numpy()
    max_rates = paths.max(dim=1).values.numpy()
    min_rates = paths.min(dim=1).values.numpy()
    
    if RICH_AVAILABLE:
        table = Table(title=f"Jump-Diffusion Statistics ({n_paths} paths, 10Y)", box=box.ROUNDED)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Mean final rate", f"{final_rates.mean():.4%}")
        table.add_row("Std final rate", f"{final_rates.std():.4%}")
        table.add_row("Max rate observed", f"{max_rates.max():.4%}")
        table.add_row("Min rate observed", f"{min_rates.min():.4%}")
        table.add_row("Expected jumps", f"{lambda_j * 10:.1f} (over 10Y)")
        
        console.print(table)
    else:
        print(f"\nStatistics ({n_paths} paths, 10Y):")
        print(f"  Mean final rate: {final_rates.mean():.4%}")
        print(f"  Std final rate:  {final_rates.std():.4%}")
        print(f"  Max rate:        {max_rates.max():.4%}")
        print(f"  Min rate:        {min_rates.min():.4%}")
        print(f"  Expected jumps:  {lambda_j * 10:.1f} (over 10Y)")
    
    wait_for_enter()


# ==========================================
# MODULE 6: XVA / CVA RISK
# ==========================================
def explore_xva():
    """Calculate counterparty credit risk (CVA)."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🛡️ Counterparty Credit Risk (XVA)[/bold]\n"
            "Calculate Expected Exposure and Credit Valuation Adjustment",
            border_style="red"
        ))
    else:
        print("\n🛡️ Counterparty Credit Risk (XVA)")
        print("-" * 40)
    
    from src.risk import XVAEngine
    
    # Get parameters
    if RICH_AVAILABLE:
        console.print("\n[bold]XVA parameters:[/bold]")
        hazard = FloatPrompt.ask("  Hazard rate (default prob)", default=0.015)
        recovery = FloatPrompt.ask("  Recovery rate", default=0.40)
        n_paths = IntPrompt.ask("  MC paths", default=5000)
    else:
        hazard, recovery, n_paths = 0.015, 0.40, 5000
    
    engine = XVAEngine(r0=0.03, kappa=0.8, theta=0.03, sigma=0.01, device='cpu')
    
    if RICH_AVAILABLE:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Simulating market paths...", total=None)
            start = time.time()
            r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=n_paths)
            monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
            ee_profile, cva = engine.calculate_ee_and_cva(
                r_paths, 1/12, monitoring_times, hazard_rate=hazard, recovery_rate=recovery
            )
            elapsed = time.time() - start
    else:
        start = time.time()
        r_paths = engine.simulate_market_paths(T=5.0, dt=1/12, n_paths=n_paths)
        monitoring_times = np.array([1.0, 2.0, 3.0, 4.0])
        ee_profile, cva = engine.calculate_ee_and_cva(
            r_paths, 1/12, monitoring_times, hazard_rate=hazard, recovery_rate=recovery
        )
        elapsed = time.time() - start
    
    # Display results
    if RICH_AVAILABLE:
        console.print(f"\n[bold green]✅ CVA: ${cva:,.2f}[/bold green] per $1M notional ({elapsed:.2f}s)")
        
        table = Table(title="Expected Exposure Profile", box=box.ROUNDED)
        table.add_column("Time (Years)", style="cyan")
        table.add_column("Expected Exposure", style="green", justify="right")
        table.add_column("Bar", style="yellow")
        
        max_ee = max(ee_profile) if ee_profile else 1.0
        for t, ee in zip(monitoring_times, ee_profile):
            bar_len = int(30 * ee / max_ee) if max_ee > 0 else 0
            bar = "█" * bar_len
            table.add_row(f"{t:.1f}", f"${ee:,.2f}", bar)
        
        console.print(table)
    else:
        print(f"\nCVA: ${cva:,.2f} per $1M notional ({elapsed:.2f}s)")
        print(f"\n{'Time':<8} {'EE':<15}")
        print("-" * 23)
        for t, ee in zip(monitoring_times, ee_profile):
            print(f"{t:<8.1f} ${ee:<14,.2f}")
    
    wait_for_enter()


# ==========================================
# MODULE 7: NLP-TO-QUANT BRIDGE
# ==========================================
def explore_nlp_bridge():
    """Demonstrate NLP sentiment → quantitative parameters."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🗣️ NLP-to-Quant Bridge[/bold]\n"
            "Parse Central Bank speech → adjust SDE parameters",
            border_style="magenta"
        ))
    else:
        print("\n🗣️ NLP-to-Quant Bridge")
        print("-" * 40)
    
    try:
        import torch
        from src.nlp_bridge import MistralSentimentParser, NLPtoQuantNet
    except ImportError as e:
        console.print(f"[red]❌ Missing dependency: {e}[/red]")
        wait_for_enter()
        return
    
    parser = MistralSentimentParser(device='cpu')
    quant_bridge = NLPtoQuantNet()
    quant_bridge.eval()
    
    # Sample speeches
    speeches = [
        ("Dovish", "Inflation is moderating. We may consider rate cuts to support growth."),
        ("Neutral", "The economy is evolving as expected. We will monitor incoming data."),
        ("Hawkish", "Inflation remains elevated. We are forced to hike rates aggressively."),
    ]
    
    if RICH_AVAILABLE:
        console.print("\n[bold]Sample Central Bank Speeches:[/bold]")
        for i, (label, text) in enumerate(speeches, 1):
            console.print(f"\n[cyan]{i}. [{label}][/cyan] {text}")
        
        choice = IntPrompt.ask("\nSelect a speech", default=1, choices=["1", "2", "3"])
        speech_text = speeches[choice - 1][1]
    else:
        print("\nSample speeches:")
        for i, (label, text) in enumerate(speeches, 1):
            print(f"  {i}. [{label}] {text}")
        choice = int(input("\nSelect (1-3): ") or "1")
        speech_text = speeches[choice - 1][1]
    
    # Parse and map
    nlp_signal = parser.parse_statement(speech_text)
    score = torch.tensor(nlp_signal['sentiment_score'], dtype=torch.float32)
    
    with torch.no_grad():
        new_lambda_j, theta_shift = quant_bridge(score, nlp_signal['regime'])
    
    # Display results
    if RICH_AVAILABLE:
        console.print(f"\n[bold]📰 Speech:[/bold] {speech_text}")
        console.print(f"\n[bold green]🤖 NLP Output:[/bold green]")
        console.print(f"  Sentiment Score: [cyan]{nlp_signal['sentiment_score']:+.2f}[/cyan]")
        console.print(f"  Macro Regime:    [cyan]{nlp_signal['regime']}[/cyan]")
        
        console.print(f"\n[bold yellow]⚙️ Quantitative Impact:[/bold yellow]")
        console.print(f"  Jump Intensity (λ): [green]{new_lambda_j:.4f}[/green]")
        console.print(f"  Theta Shift:        [green]{theta_shift:+.4f}[/green]")
        
        if nlp_signal['sentiment_score'] > 0.5:
            console.print("\n[red]⚠️  Hawkish stance → Higher jump intensity (rate hike risk)[/red]")
        elif nlp_signal['sentiment_score'] < -0.5:
            console.print("\n[green]✅ Dovish stance → Lower jump intensity (rate cut expectations)[/green]")
        else:
            console.print("\n[yellow]🟡 Neutral stance → Baseline parameters[/yellow]")
    else:
        print(f"\nSpeech: {speech_text}")
        print(f"Sentiment: {nlp_signal['sentiment_score']:+.2f}")
        print(f"Regime: {nlp_signal['regime']}")
        print(f"λ = {new_lambda_j:.4f}, θ_shift = {theta_shift:+.4f}")
    
    wait_for_enter()


# ==========================================
# MODULE 8: REDIS CACHE EXPLORER
# ==========================================
def explore_cache():
    """Explore Redis caching performance."""
    if RICH_AVAILABLE:
        console.print(Panel.fit(
            "[bold]🎯 Redis Cache Explorer[/bold]\n"
            "Test cache hit/miss performance",
            border_style="green"
        ))
    else:
        print("\n🎯 Redis Cache Explorer")
        print("-" * 40)
    
    try:
        from src.cache import pricing_cache, REDIS_AVAILABLE
        
        if not REDIS_AVAILABLE:
            console.print("[yellow]⚠️  Redis not available. Start with: docker-compose up -d redis[/yellow]")
            wait_for_enter()
            return
        
        # Test caching
        call_count = {"count": 0}
        
        @pricing_cache.cache_pricing(ttl_seconds=60, namespace="explorer")
        def expensive_mock(x, y):
            call_count["count"] += 1
            time.sleep(0.5)
            return {"result": x + y}
        
        if RICH_AVAILABLE:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
            ) as progress:
                task = progress.add_task("[cyan]First call (MISS)...", total=None)
                start = time.time()
                r1 = expensive_mock(10, 20)
                miss_time = (time.time() - start) * 1000
                
                task = progress.add_task("[cyan]Second call (HIT)...", total=None)
                start = time.time()
                r2 = expensive_mock(10, 20)
                hit_time = (time.time() - start) * 1000
            
            stats = pricing_cache.cache_stats()
            
            table = Table(title="Cache Performance", box=box.ROUNDED)
            table.add_column("Metric", style="cyan")
            table.add_column("Value", style="green")
            
            table.add_row("Cache MISS latency", f"{miss_time:.2f} ms")
            table.add_row("Cache HIT latency", f"{hit_time:.2f} ms")
            table.add_row("Speedup", f"[bold green]{miss_time/max(hit_time, 0.01):.0f}x[/bold green]")
            table.add_row("Total hits", f"{stats.get('total_hits', 0)}")
            table.add_row("Total misses", f"{stats.get('total_misses', 0)}")
            table.add_row("Hit rate", f"{stats.get('hit_rate', 0):.1f}%")
            
            console.print(table)
        else:
            start = time.time()
            r1 = expensive_mock(10, 20)
            miss_time = (time.time() - start) * 1000
            start = time.time()
            r2 = expensive_mock(10, 20)
            hit_time = (time.time() - start) * 1000
            
            print(f"  MISS: {miss_time:.2f}ms")
            print(f"  HIT:  {hit_time:.2f}ms")
            print(f"  Speedup: {miss_time/max(hit_time, 0.01):.0f}x")
    
    except Exception as e:
        console.print(f"[red]❌ Cache exploration failed: {e}[/red]")
    
    wait_for_enter()


# ==========================================
# MAIN MENU
# ==========================================
def main():
    """Main entry point for the interactive explorer."""
    print_banner()
    
    main_menu = [
        "🧮 Classical Short-Rate Models (Vasicek, Hull-White)",
        "🎯 Model Calibration with Bootstrap",
        "⚡ Automatic Differentiation Greeks",
        "🎨 SABR Stochastic Volatility",
        "💥 Jump-Diffusion Simulator",
        "🛡️ Counterparty Credit Risk (XVA/CVA)",
        "🗣️ NLP-to-Quant Bridge (Mistral AI)",
        "🎯 Redis Cache Explorer",
    ]
    
    module_handlers = {
        "1": explore_classical_models,
        "2": explore_calibration,
        "3": explore_greeks,
        "4": explore_sabr,
        "5": explore_jump_diffusion,
        "6": explore_xva,
        "7": explore_nlp_bridge,
        "8": explore_cache,
    }
    
    while True:
        choice = print_menu(main_menu)
        
        if choice == "0":
            if RICH_AVAILABLE:
                console.print("\n[bold green]👋 Thanks for exploring QuantAI-Finance-Engine![/bold green]")
                console.print("[dim]Run 'python demo.py' for the full end-to-end demonstration.[/dim]\n")
            else:
                print("\n👋 Thanks for exploring QuantAI-Finance-Engine!")
                print("Run 'python demo.py' for the full end-to-end demonstration.\n")
            break
        
        handler = module_handlers.get(choice)
        if handler:
            try:
                handler()
            except KeyboardInterrupt:
                if RICH_AVAILABLE:
                    console.print("\n[yellow]⚠️  Interrupted. Returning to menu...[/yellow]")
                else:
                    print("\n⚠️  Interrupted. Returning to menu...")
            except Exception as e:
                if RICH_AVAILABLE:
                    console.print(f"\n[red]❌ Error: {e}[/red]")
                else:
                    print(f"\n❌ Error: {e}")
                wait_for_enter()
        else:
            if RICH_AVAILABLE:
                console.print("[red]❌ Invalid choice. Please try again.[/red]")
            else:
                print("❌ Invalid choice. Please try again.")


# ==========================================
# ENTRY POINT
# ==========================================
if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        if RICH_AVAILABLE:
            console.print("\n[bold yellow]👋 Goodbye![/bold yellow]\n")
        else:
            print("\n👋 Goodbye!\n")
        sys.exit(0)
