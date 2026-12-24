"""
================================================================================
QuantAI-Finance-Engine
================================================================================
An AI-native, production-grade quantitative finance platform combining
classical stochastic calculus, deep learning, NLP, and modern DevOps.

Quick Start:
    >>> from quantai import ShortRateModel, calibrate
    >>> import numpy as np
    >>> 
    >>> # Create a Vasicek model
    >>> model = ShortRateModel(r0=0.02, kappa=0.8, theta=0.03, sigma=0.012,
    ...                        tau=np.array([1.0, 5.0, 10.0]), model='Vasicek')
    >>> prices = model.zcb_price()
    >>> print(prices)
    [0.9721 0.8712 0.7583]

Main Modules:
    • classical      — Vasicek, CIR, Hull-White models
    • modern         — Multi-curve bootstrapping, Trinomial Trees
    • ai_ml          — PyTorch autodiff Greeks, AI calibration, deep hedging
    • advanced_sde   — Jump-diffusion, SABR stochastic volatility
    • nlp_bridge     — Mistral-24B NLP → SDE parameter mapping
    • generative_ai  — Latent Diffusion Models for scenario generation
    • risk           — XVA/CVA counterparty credit risk
    • data           — Live data integration (FRED, ECB)
    • streaming      — Kafka-based event-driven architecture
    • mlops          — AI observability (drift monitoring, MLflow)
    • cache          — Redis caching layer
    • tasks          — Celery async task queue

Author: Andre Zimin
Version: 2.0.0
Apache License, Version 2.0
================================================================================
"""

# =============================================================================
# VERSION
# =============================================================================
__version__ = "2.0.0"
__author__ = "Sara"
__license__ = "MIT"
__email__ = "sara@example.com"

# =============================================================================
# PUBLIC API — Classical Models
# =============================================================================
from src.classical.shortrate import (
    ShortRateModel,
    HullWhiteModel,
    calibrate,
    bootstrap_calibration,
    swap_rates,
    libor_rates,
    vasicek_caplet_price,
    vasicek_cap_price,
    hull_white_caplet_price,
    hull_white_cap_price,
    hull_white_swaption_price,
)

# =============================================================================
# PUBLIC API — Modern Framework
# =============================================================================
from src.modern.torch_dual_curve import DualCurveBootstrapper
from src.modern.trinomial_tree import HullWhiteTrinomialTree

# =============================================================================
# PUBLIC API — AI/ML
# =============================================================================
# Lazy imports for heavy dependencies (PyTorch, transformers)
def __getattr__(name):
    """Lazy imports for optional heavy dependencies."""
    # AI/ML module
    if name in ("InverseCalibrationNet", "train_ai_calibrator", 
                "vasicek_caplet_mc", "HedgingPolicy", "DeepHedgingTrainer"):
        from src import ai_ml
        return getattr(ai_ml, name)
    
    # Advanced SDEs
    if name in ("VasicekJumpDiffusion", "JumpDiffusionParams",
                "SABRCalibrator", "sabr_black_volatility"):
        from src import advanced_sde
        return getattr(advanced_sde, name)
    
    # NLP Bridge
    if name in ("MistralSentimentParser", "NLPtoQuantNet"):
        from src import nlp_bridge
        return getattr(nlp_bridge, name)
    
    # Risk
    if name == "XVAEngine":
        from src import risk
        return getattr(risk, name)
    
    # MLOps
    if name in ("YieldCurveDriftMonitor", "QuantMLflowTracker"):
        from src import mlops
        return getattr(mlops, name)
    
    # Cache
    if name in ("cache_pricing", "cache_stats", "clear_cache", "REDIS_AVAILABLE"):
        from src import cache
        return getattr(cache, name)
    
    raise AttributeError(f"module 'quantai' has no attribute '{name}'")

# =============================================================================
# PUBLIC API — Explicit Exports
# =============================================================================
__all__ = [
    # Metadata
    "__version__",
    "__author__",
    "__license__",
    
    # Classical models (eager imports — lightweight)
    "ShortRateModel",
    "HullWhiteModel",
    "calibrate",
    "bootstrap_calibration",
    "swap_rates",
    "libor_rates",
    "vasicek_caplet_price",
    "vasicek_cap_price",
    "hull_white_caplet_price",
    "hull_white_cap_price",
    "hull_white_swaption_price",
    
    # Modern framework
    "DualCurveBootstrapper",
    "HullWhiteTrinomialTree",
    
    # AI/ML (lazy imports — heavy dependencies)
    "InverseCalibrationNet",
    "train_ai_calibrator",
    "vasicek_caplet_mc",
    "HedgingPolicy",
    "DeepHedgingTrainer",
    
    # Advanced SDEs
    "VasicekJumpDiffusion",
    "JumpDiffusionParams",
    "SABRCalibrator",
    "sabr_black_volatility",
    
    # NLP Bridge
    "MistralSentimentParser",
    "NLPtoQuantNet",
    
    # Risk
    "XVAEngine",
    
    # MLOps
    "YieldCurveDriftMonitor",
    "QuantMLflowTracker",
    
    # Cache
    "cache_pricing",
    "cache_stats",
    "clear_cache",
    "REDIS_AVAILABLE",
]

# =============================================================================
# PACKAGE METADATA
# =============================================================================
def get_version() -> str:
    """Returns the package version."""
    return __version__


def get_info() -> dict:
    """Returns package information."""
    return {
        "name": "quantai-finance-engine",
        "version": __version__,
        "author": __author__,
        "license": __license__,
        "description": "AI-native quantitative finance platform",
        "modules": [
            "classical", "modern", "ai_ml", "advanced_sde",
            "nlp_bridge", "generative_ai", "risk", "data",
            "streaming", "mlops", "cache", "tasks", "middleware"
        ],
    }


# =============================================================================
# WELCOME MESSAGE (on import, optional)
# =============================================================================
def _print_welcome():
    """Optional welcome message when importing the package."""
    import os
    if os.getenv("QUANTAI_QUIET", "0") != "1":
        try:
            from rich.console import Console
            console = Console()
            console.print(
                f"[bold cyan]🧠 QuantAI-Finance-Engine[/bold cyan] "
                f"[dim]v{__version__}[/dim]"
            )
        except ImportError:
            pass  # Silent if rich not available


# Uncomment to enable welcome message on import:
# _print_welcome()
