import sys
import logging
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
from scipy.interpolate import CubicSpline

# Add project root to path to allow clean imports
sys.path.append(str(Path(__file__).resolve().parent.parent))

from src.classical.shortrate import (
    ShortRateModel, HullWhiteModel, calibrate, bootstrap_calibration,
    swap_rates, libor_rates, vasicek_caplet_price, hull_white_caplet_price,
    hull_white_swaption_price
)

# ==========================================
# CONFIGURATION & LOGGING
# ==========================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
logger = logging.getLogger(__name__)

# Create output directories dynamically
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

def create_initial_curve(libor: np.ndarray, swap: np.ndarray) -> callable:
    """Creates a continuous discount curve using Cubic Spline interpolation."""
    maturities = np.concatenate([libor[:, 0], swap[:, 0]])
    rates = np.concatenate([libor[:, 1]/100, swap[:, 1]/100])
    cs = CubicSpline(maturities, rates, bc_type='natural')
    
    def df_func(T):
        T = np.asarray(T)
        df = np.ones_like(T, dtype=float)
        mask = T > 0
        if np.any(mask):
            r = cs(T[mask])
            df[mask] = np.exp(-r * T[mask])
        return df
    return df_func

def main():
    logger.info("🚀 Starting Classical Short-Rate Calibration Pipeline...")
    
    # 1. Market Data
    LIBOR = np.array([[1/12, 1.49], [2/12, 1.53], [3/12, 1.60], [6/12, 1.77], [12/12, 2.04]])
    SWAP = np.array([[2, 2.01], [3, 2.10], [5, 2.20], [7, 2.26], [10, 2.35], [30, 2.51]])
    T_grid = np.linspace(0, 30, 361)
    
    # 2. Bootstrapping Vasicek
    logger.info("Calibrating Vasicek via Bootstrap...")
    x0_vas = [0.02, 0.8, 0.03, 0.012]
    mean_params, std_params = bootstrap_calibration('Vasicek', T_grid, LIBOR, SWAP, x0_vas, n_boot=100)
    logger.info(f"Vasicek Params: r0={mean_params[0]:.4f}, kappa={mean_params[1]:.4f}, theta={mean_params[2]:.4f}, sigma={mean_params[3]:.4f}")

    # 3. Hull-White Calibration
    logger.info("Calibrating Hull-White...")
    P0T_func = create_initial_curve(LIBOR, SWAP)
    x0_hw = [0.0, 0.8, 0.0, 0.012]
    hw_params, p_hw, _, _ = calibrate('HullWhite', T_grid, LIBOR, SWAP, x0_hw, P0T_func)
    hw_params[3] = max(hw_params[3], 0.005) # Enforce minimum vol
    
    # 4. Generate Curves & Export
    p_vas = ShortRateModel(*mean_params, T_grid, 'Vasicek').zcb_price()
    p_hw = HullWhiteModel(hw_params[1], hw_params[3], P0T_func, T_grid).zcb_price(hw_params[0])
    
    df_curves = pd.DataFrame({
        'Maturity': T_grid,
        'Vasicek_ZCB': p_vas,
        'HullWhite_ZCB': p_hw,
        'Vasicek_Spot': -np.log(p_vas) / np.maximum(T_grid, 1e-8),
        'HullWhite_Spot': -np.log(p_hw) / np.maximum(T_grid, 1e-8)
    })
    df_curves.to_csv(OUTPUT_DIR / 'yield_curves.csv', index=False)
    logger.info(f"✅ Yield curves saved to {OUTPUT_DIR / 'yield_curves.csv'}")

    # 5. Plotting
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    axes[0].plot(T_grid, -np.log(p_vas)/np.maximum(T_grid, 1e-8), label='Vasicek Spot')
    axes[0].plot(T_grid, -np.log(p_hw)/np.maximum(T_grid, 1e-8), label='Hull-White Spot', linestyle='--')
    axes[0].set_title("Spot Rate Curves"); axes[0].set_xlabel("Maturity"); axes[0].legend(); axes[0].grid(True)
    
    # Caplet breakdown
    cap_maturity, K_strike, freq = 5.0, 0.025, 4
    accruals = np.arange(1/freq, cap_maturity + 1/freq, 1/freq)
    vas_caps = [vasicek_caplet_price(*mean_params, T1, T2, K_strike) for T1, T2 in zip(accruals[:-1], accruals[1:])]
    hw_caps = [hull_white_caplet_price(hw_params[1], hw_params[3], P0T_func, T1, T2, K_strike, hw_params[0]) for T1, T2 in zip(accruals[:-1], accruals[1:])]
    
    axes[1].bar(accruals[1:] - 0.05, vas_caps, width=0.1, label='Vasicek', alpha=0.8)
    axes[1].bar(accruals[1:] + 0.05, hw_caps, width=0.1, label='Hull-White', alpha=0.8)
    axes[1].set_title(f"5Y Caplet Breakdown (K={K_strike:.1%})"); axes[1].set_xlabel("Expiry"); axes[1].legend(); axes[1].grid(True, axis='y')
    
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / 'classical_calibration_plots.png', dpi=300)
    logger.info("✅ Plots saved. Pipeline Complete!")

if __name__ == "__main__":
    main()