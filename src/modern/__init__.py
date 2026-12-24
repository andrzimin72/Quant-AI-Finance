# src/modern/__init__.py
from .torch_dual_curve import DualCurveBootstrapper
from .trinomial_tree import HullWhiteTrinomialTree

__all__ = ["DualCurveBootstrapper", "HullWhiteTrinomialTree"]