# api/main.py
"""
QuantAI-Finance-Engine: Production-Grade FastAPI Backend
=========================================================
Features:
  - Redis caching for expensive computations
  - Celery async tasks for long-running XVA calculations
  - Rate limiting with slowapi
  - Prometheus metrics for observability
  - Multi-currency support (USD/EUR)
  - Comprehensive error handling

Author: Andre Zimin
Version: 2.0.0
Licence: Apache-2.0
"""

import sys
import time
import logging
import numpy as np
import psutil
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest

# Rate limiting
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi import Limiter
from slowapi.util import get_remote_address

# ==========================================
# PATH & LOGGING CONFIGURATION
# ==========================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-7s | %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# ==========================================
# IMPORT QUANT MODULES
# ==========================================
from src.data.live_data import LiveMarketData
from src.data.ecb_data import ECBMarketData
from src.advanced_sde.sabr_calibration import SABRCalibrator
from src.modern.trinomial_tree import HullWhiteTrinomialTree
from src.risk.xva_engine import XVAEngine

# ==========================================
# IMPORT REDIS & CELERY COMPONENTS
# ==========================================
from src.cache.pricing_cache import cache_pricing, cache_stats, clear_cache
from src.tasks.xva_tasks import calculate_xva_async
from celery.result import AsyncResult

# ==========================================
# RATE LIMITER SETUP
# ==========================================
limiter = Limiter(key_func=get_remote_address)

# Rate limit tiers
RATE_LIMITS = {
    "market_data": "60/minute",
    "pricing": "30/minute",
    "calibration": "20/minute",
    "xva_sync": "10/minute",
    "xva_async": "50/minute",
    "cache": "120/minute",
    "health": "300/minute",
}

# ==========================================
# PROMETHEUS METRICS DEFINITIONS
# ==========================================
bermudan_pricing_counter = Counter(
    'bermudan_pricings_total',
    'Total number of Bermudan Swaptions priced',
    ['currency', 'option_maturity']
)

sabr_calibration_duration = Histogram(
    'sabr_calibration_duration_seconds',
    'Time taken to calibrate SABR model',
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
)

xva_paths_gauge = Gauge(
    'xva_mc_paths_current',
    'Number of Monte Carlo paths in last XVA calculation'
)

xva_cva_gauge = Gauge(
    'xva_cva_usd_current',
    'Most recent CVA value in USD',
    ['swap_maturity']
)

drift_alerts_counter = Counter(
    'concept_drift_alerts_total',
    'Number of times the Drift Monitor detected a regime shift',
    ['model']
)

system_info = Info('quantai_engine', 'Information about the QuantAI Engine')
system_info.info({
    'version': '2.0.0',
    'models': 'Vasicek,HullWhite,SABR,JumpDiffusion,Diffusion,XVA',
    'cache': 'Redis',
    'async_tasks': 'Celery',
    'rate_limiting': 'slowapi'
})

# System metrics
cpu_usage = Gauge('system_cpu_usage_percent', 'CPU usage percentage')
ram_usage = Gauge('system_ram_usage_percent', 'RAM usage percentage')


def update_system_metrics():
    """Updates system resource metrics."""
    try:
        cpu_usage.set(psutil.cpu_percent())
        ram_usage.set(psutil.virtual_memory().percent)
    except Exception as e:
        logger.warning(f"Could not update system metrics: {e}")


# ==========================================
# FASTAPI INITIALIZATION
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("=" * 60)
    logger.info("🚀 QuantAI Finance Engine API starting up...")
    logger.info("📦 Redis cache: ENABLED")
    logger.info("⚡ Celery async tasks: ENABLED")
    logger.info("🛡️ Rate limiting: ENABLED")
    logger.info("📊 Prometheus metrics: ENABLED")
    logger.info("=" * 60)
    update_system_metrics()
    yield
    logger.info("🛑 QuantAI Finance Engine API shutting down...")


app = FastAPI(
    title="QuantAI Finance Engine API",
    description=(
        "Production-grade REST API for Interest Rate Modeling, "
        "SABR Calibration, Bermudan Pricing, and XVA Risk with "
        "Redis caching, Celery async tasks, and rate limiting."
    ),
    version="2.0.0",
    lifespan=lifespan
)

# ==========================================
# MIDDLEWARE
# ==========================================
# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Prometheus instrumentation
Instrumentator().instrument(app).expose(
    app, endpoint="/metrics", include_in_schema=True
)

# ==========================================
# DATA PROVIDERS
# ==========================================
fred_data = LiveMarketData()
ecb_data = ECBMarketData()

# ==========================================
# PYDANTIC MODELS (Request Schemas)
# ==========================================
class SABRRequest(BaseModel):
    F: float = Field(..., description="Forward Rate")
    T: float = Field(..., description="Time to Expiry (Years)")
    strikes: list[float] = Field(..., description="List of Strike Rates")
    market_vols: list[float] = Field(..., description="List of Market Implied Vols")


class BermudanRequest(BaseModel):
    r0: float = 0.03
    kappa: float = 0.1
    theta: float = 0.03
    sigma: float = 0.01
    option_maturity: float = 5.0
    swap_tenor: float = 5.0
    fixed_rate: float = 0.03
    notional: float = 1000000.0


class XVARequest(BaseModel):
    r0: float = 0.03
    kappa: float = 0.8
    theta: float = 0.03
    sigma: float = 0.01
    swap_maturity: float = 5.0
    fixed_rate: float = 0.03
    hazard_rate: float = 0.015
    recovery_rate: float = 0.40
    n_paths: int = 5000


# ==========================================
# API ENDPOINTS
# ==========================================
@app.get("/")
@limiter.limit(RATE_LIMITS["health"])
def read_root(request: Request):
    """Health check endpoint."""
    update_system_metrics()
    return {
        "message": "Welcome to the QuantAI Finance Engine API",
        "status": "operational",
        "version": "2.0.0",
        "features": {
            "cache": "Redis",
            "async_tasks": "Celery",
            "rate_limiting": "slowapi",
            "metrics": "Prometheus"
        }
    }


@app.get("/api/v1/market/live")
@limiter.limit(RATE_LIMITS["market_data"])
def get_live_market(request: Request, currency: str = "USD"):
    """Fetches live OIS and Swap rates based on the selected currency."""
    try:
        if currency.upper() == "EUR":
            logger.info("Routing to ECB Data Portal for EUR rates...")
            return ecb_data.get_eur_curves()
        else:
            logger.info("Routing to FRED API for USD rates...")
            return fred_data.get_ois_and_swaps(currency)
    except Exception as e:
        logger.error(f"Market data fetch failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch market data: {str(e)}"
        )


@app.post("/api/v1/calibrate/sabr")
@limiter.limit(RATE_LIMITS["calibration"])
@cache_pricing(ttl_seconds=1800, namespace="sabr")
def calibrate_sabr(request: Request, req: SABRRequest):
    """Calibrates the SABR stochastic volatility model using PyTorch."""
    with sabr_calibration_duration.time():
        try:
            calibrator = SABRCalibrator(F=req.F, T=req.T, device='cpu')
            alpha, beta, rho, nu = calibrator.calibrate(
                np.array(req.strikes),
                np.array(req.market_vols),
                epochs=500
            )
            return {
                "alpha": round(alpha.item(), 5),
                "beta": round(beta.item(), 5),
                "rho": round(rho.item(), 5),
                "nu": round(nu.item(), 5)
            }
        except Exception as e:
            logger.error(f"SABR calibration failed: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"SABR Calibration failed: {str(e)}"
            )


@app.post("/api/v1/pricing/bermudan")
@limiter.limit(RATE_LIMITS["pricing"])
@cache_pricing(ttl_seconds=3600, namespace="bermudan")
def price_bermudan(request: Request, req: BermudanRequest):
    """Prices a Bermudan Swaption using the Hull-White Trinomial Tree."""
    try:
        tree = HullWhiteTrinomialTree(
            req.r0, req.kappa, req.theta, req.sigma,
            T=req.option_maturity, n_steps=50
        )
        
        # Generate cashflows for a par swap
        cf_times = np.arange(1.0, req.swap_tenor + 0.1, 1.0)
        cf_amounts = np.full(len(cf_times), req.fixed_rate)
        cf_amounts[-1] += 1.0  # Add notional at maturity
        ex_times = cf_times[:-1]  # Exercise annually

        price_per_unit = tree.price_bermudan_swaption(
            ex_times, cf_amounts, cf_times, strike_npv=1.0
        )
        total_npv = price_per_unit * req.notional

        # Emit Prometheus metrics
        bermudan_pricing_counter.labels(
            currency="USD",
            option_maturity=str(req.option_maturity)
        ).inc()

        return {
            "bermudan_price_per_unit": round(price_per_unit, 6),
            "total_npv": round(total_npv, 2),
            "currency": "USD",
            "notional": req.notional
        }
    except Exception as e:
        logger.error(f"Bermudan pricing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Bermudan pricing failed: {str(e)}"
        )


@app.post("/api/v1/risk/xva")
@limiter.limit(RATE_LIMITS["xva_sync"])
def calculate_xva(request: Request, req: XVARequest):
    """Calculates Expected Exposure (EE) and CVA - SYNCHRONOUS."""
    try:
        engine = XVAEngine(req.r0, req.kappa, req.theta, req.sigma, device='cpu')

        dt = 1 / 12
        r_paths = engine.simulate_market_paths(
            req.swap_maturity, dt, req.n_paths
        )

        monitoring_times = np.arange(1.0, req.swap_maturity, 1.0)

        # Calculate EE profile
        ee_profile = []
        for t in monitoring_times:
            col_idx = int(t / dt)
            r_t = r_paths[:, col_idx]
            mtm_paths = engine.calculate_swap_mtm(
                r_t, t, req.swap_maturity, req.fixed_rate, req.notional
            )
            ee_profile.append(float(np.mean(np.maximum(mtm_paths.numpy(), 0))))

        # Calculate CVA
        cva = 0.0
        pd_prev = 0.0
        for i, t in enumerate(monitoring_times):
            pd_curr = 1.0 - np.exp(-req.hazard_rate * t)
            delta_pd = pd_curr - pd_prev
            df = engine.vasicek_zcb(np.array([req.r0]), 0.0, t).item()
            cva += (1.0 - req.recovery_rate) * ee_profile[i] * delta_pd * df
            pd_prev = pd_curr

        # Emit Prometheus metrics
        xva_paths_gauge.set(req.n_paths)
        xva_cva_gauge.labels(swap_maturity=str(req.swap_maturity)).set(cva)

        return {
            "cva_usd": round(cva, 2),
            "monitoring_times": monitoring_times.tolist(),
            "expected_exposure": ee_profile
        }
    except Exception as e:
        logger.error(f"XVA calculation failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"XVA calculation failed: {str(e)}"
        )


@app.post("/api/v1/risk/xva/async")
@limiter.limit(RATE_LIMITS["xva_async"])
def calculate_xva_async_endpoint(request: Request, req: XVARequest):
    """Submit XVA calculation as async task (returns task_id for polling)."""
    try:
        task = calculate_xva_async.delay(
            req.r0, req.kappa, req.theta, req.sigma,
            req.swap_maturity, req.fixed_rate,
            req.hazard_rate, req.recovery_rate, req.n_paths
        )
        logger.info(f"📤 XVA task submitted: {task.id}")
        return {
            "task_id": task.id,
            "status": "queued",
            "poll_url": f"/api/v1/tasks/{task.id}"
        }
    except Exception as e:
        logger.error(f"Failed to submit XVA task: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to submit task: {str(e)}"
        )


@app.get("/api/v1/tasks/{task_id}")
@limiter.limit(RATE_LIMITS["health"])
def get_task_status(request: Request, task_id: str):
    """Poll for async task result."""
    try:
        result = AsyncResult(task_id)
        response = {
            "task_id": task_id,
            "status": result.status,
        }
        if result.status == 'PROGRESS':
            response['progress'] = result.info.get('progress', 0)
            response['status_message'] = result.info.get('status', 'Processing...')
        elif result.status == 'SUCCESS':
            response['result'] = result.result
        elif result.status == 'FAILURE':
            response['error'] = str(result.result)
        elif result.status == 'PENDING':
            response['status_message'] = 'Task is waiting in queue...'
        return response
    except Exception as e:
        logger.error(f"Failed to get task status: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get task status: {str(e)}"
        )


@app.get("/api/v1/cache/stats")
@limiter.limit(RATE_LIMITS["cache"])
def get_cache_stats(request: Request):
    """Returns comprehensive Redis cache statistics."""
    try:
        stats = cache_stats()
        return stats
    except Exception as e:
        logger.error(f"Failed to get cache stats: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get cache stats: {str(e)}"
        )


@app.delete("/api/v1/cache")
@limiter.limit(RATE_LIMITS["cache"])
def clear_pricing_cache(request: Request):
    """Clears all cached pricing results."""
    try:
        deleted = clear_cache()
        logger.info(f"🗑️ Cleared {deleted} cache entries")
        return {"deleted_keys": deleted, "status": "success"}
    except Exception as e:
        logger.error(f"Failed to clear cache: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear cache: {str(e)}"
        )


# ==========================================
# PROMETHEUS METRICS ENDPOINT
# ==========================================
@app.get("/metrics")
def metrics():
    """Exposes Prometheus metrics in text format."""
    update_system_metrics()
    return generate_latest()


# ==========================================
# MAIN ENTRY POINT
# ==========================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
