# tests/conftest.py
import pytest
import numpy as np
import torch
from pathlib import Path
import sys

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

@pytest.fixture
def market_data():
    """Standard market data for testing."""
    LIBOR = np.array([
        [1/12, 1.49], [2/12, 1.53], [3/12, 1.60],
        [6/12, 1.77], [12/12, 2.04]
    ])
    SWAP = np.array([
        [2, 2.01], [3, 2.10], [5, 2.20],
        [7, 2.26], [10, 2.35], [30, 2.51]
    ])
    return {"libor": LIBOR, "swap": SWAP}

@pytest.fixture
def vasicek_params():
    """Standard Vasicek parameters."""
    return {
        "r0": 0.02,
        "kappa": 0.8,
        "theta": 0.03,
        "sigma": 0.012
    }

@pytest.fixture
def hull_white_params():
    """Standard Hull-White parameters."""
    return {
        "r0": 0.02,
        "kappa": 0.1,
        "sigma": 0.01
    }

@pytest.fixture
def torch_device():
    """PyTorch device for testing."""
    return 'cuda' if torch.cuda.is_available() else 'cpu'

@pytest.fixture
def tau_grid():
    """Standard maturity grid."""
    return np.linspace(0.1, 30, 100)