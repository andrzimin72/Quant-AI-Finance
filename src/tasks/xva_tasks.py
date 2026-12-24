# src/tasks/xva_tasks.py
"""
Async XVA (Counterparty Credit Risk) calculations using Celery.
"""

import sys
import logging
import numpy as np
from pathlib import Path
from celery.utils.log import get_task_logger

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.tasks.celery_app import celery_app
from src.risk.xva_engine import XVAEngine

logger = get_task_logger(__name__)


@celery_app.task(
    bind=True,
    name='src.tasks.xva_tasks.calculate_xva_async',
    queue='risk',
    max_retries=2,
    default_retry_delay=30
)
def calculate_xva_async(
    self,
    r0: float,
    kappa: float,
    theta: float,
    sigma: float,
    swap_maturity: float,
    fixed_rate: float,
    hazard_rate: float,
    recovery_rate: float,
    n_paths: int
) -> dict:
    """
    Async XVA calculation with progress tracking.
    
    Returns a dict with CVA, Expected Exposure profile, and monitoring times.
    """
    task_id = self.request.id
    logger.info(f"🚀 Starting XVA calculation [task={task_id}]")
    
    try:
        # Step 1: Initialize engine (10%)
        self.update_state(
            state='PROGRESS',
            meta={'progress': 10, 'status': 'Initializing XVA engine...'}
        )
        engine = XVAEngine(r0, kappa, theta, sigma, device='cpu')
        
        # Step 2: Simulate market paths (40%)
        self.update_state(
            state='PROGRESS',
            meta={'progress': 25, 'status': f'Simulating {n_paths} market paths...'}
        )
        dt = 1 / 12
        r_paths = engine.simulate_market_paths(swap_maturity, dt, n_paths)
        
        self.update_state(
            state='PROGRESS',
            meta={'progress': 50, 'status': 'Market paths simulated.'}
        )
        
        # Step 3: Calculate Expected Exposure (70%)
        monitoring_times = np.arange(1.0, swap_maturity, 1.0)
        
        self.update_state(
            state='PROGRESS',
            meta={'progress': 60, 'status': 'Calculating Expected Exposure...'}
        )
        
        ee_profile = []
        for i, t in enumerate(monitoring_times):
            col_idx = int(t / dt)
            r_t = r_paths[:, col_idx]
            mtm_paths = engine.calculate_swap_mtm(
                r_t, t, swap_maturity, fixed_rate, notional=1000000.0
            )
            ee = float(np.mean(np.maximum(mtm_paths.numpy(), 0)))
            ee_profile.append(ee)
            
            # Update progress incrementally
            progress = 60 + int(20 * (i + 1) / len(monitoring_times))
            self.update_state(
                state='PROGRESS',
                meta={'progress': progress, 'status': f'EE at t={t:.1f}Y calculated'}
            )
        
        # Step 4: Calculate CVA (90%)
        self.update_state(
            state='PROGRESS',
            meta={'progress': 85, 'status': 'Calculating CVA...'}
        )
        
        cva = 0.0
        pd_prev = 0.0
        for i, t in enumerate(monitoring_times):
            pd_curr = 1.0 - np.exp(-hazard_rate * t)
            delta_pd = pd_curr - pd_prev
            df = engine.vasicek_zcb(np.array([r0]), 0.0, t).item()
            cva += (1.0 - recovery_rate) * ee_profile[i] * delta_pd * df
            pd_prev = pd_curr
        
        # Step 5: Finalize (100%)
        self.update_state(
            state='PROGRESS',
            meta={'progress': 100, 'status': 'Complete!'}
        )
        
        result = {
            "status": "completed",
            "task_id": task_id,
            "cva_usd": round(cva, 2),
            "monitoring_times": monitoring_times.tolist(),
            "expected_exposure": [round(ee, 2) for ee in ee_profile],
            "parameters": {
                "r0": r0,
                "kappa": kappa,
                "theta": theta,
                "sigma": sigma,
                "swap_maturity": swap_maturity,
                "fixed_rate": fixed_rate,
                "hazard_rate": hazard_rate,
                "recovery_rate": recovery_rate,
                "n_paths": n_paths
            }
        }
        
        logger.info(f"✅ XVA calculation complete [task={task_id}, CVA=${cva:.2f}]")
        return result
        
    except Exception as exc:
        logger.error(f"❌ XVA calculation failed [task={task_id}]: {exc}")
        # Retry on transient errors
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=self.default_retry_delay)
        return {
            "status": "error",
            "task_id": task_id,
            "error": str(exc)
        }


@celery_app.task(name='src.tasks.xva_tasks.health_check')
def health_check() -> dict:
    """Simple health check task to verify worker is running."""
    return {
        "status": "healthy",
        "worker": "xva_worker",
        "timestamp": __import__('time').time()
    }