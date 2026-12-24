import numpy as np
from scipy.spatial.distance import mahalanobis
import logging

logger = logging.getLogger(__name__)

class YieldCurveDriftMonitor:
    """
    Monitors market regimes using Mahalanobis Distance in PCA space.
    If the live market drifts too far from the training baseline, it triggers an alert.
    """
    def __init__(self, threshold: float = 3.0):
        # Threshold of 3.0 means 3 standard deviations (99.7% confidence interval)
        self.threshold = threshold 
        self.mean = None
        self.inv_cov = None
        self.is_fitted = False
        
    def fit(self, historical_pca_scores: np.ndarray):
        """Fits the monitor on the historical training data (e.g., 2015-2023)."""
        self.mean = np.mean(historical_pca_scores, axis=0)
        cov = np.cov(historical_pca_scores, rowvar=False)
        
        # Add small epsilon for numerical stability (prevents singular matrix errors)
        self.inv_cov = np.linalg.inv(cov + np.eye(cov.shape[0]) * 1e-6)
        self.is_fitted = True
        logger.info(f"✅ Drift Monitor fitted on {historical_pca_scores.shape[0]} historical scenarios.")
        
    def check_drift(self, live_pca_scores: np.ndarray) -> dict:
        """Checks if the live market data is in a new, unseen regime."""
        if not self.is_fitted:
            raise RuntimeError("DriftMonitor must be fitted before checking for drift.")
            
        # Calculate Mahalanobis distance for each live scenario
        distances = np.array([
            mahalanobis(score, self.mean, self.inv_cov) 
            for score in live_pca_scores
        ])
        
        max_dist = np.max(distances)
        is_drift = max_dist > self.threshold
        
        if is_drift:
            logger.warning(f"🚨 CONCEPT DRIFT DETECTED! Max Mahalanobis Distance: {max_dist:.2f} (Threshold: {self.threshold})")
            logger.warning("⚠️ Market regime has shifted. AI models may be unreliable. Falling back to classical models.")
        else:
            logger.info(f"✅ Market regime stable. Max Distance: {max_dist:.2f}")
            
        return {
            "is_drift": bool(is_drift),
            "max_distance": float(max_dist),
            "threshold": self.threshold
        }