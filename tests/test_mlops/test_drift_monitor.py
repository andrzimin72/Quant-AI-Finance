# tests/test_mlops/test_drift_monitor.py
import pytest
import numpy as np
from src.mlops.drift_monitor import YieldCurveDriftMonitor

class TestDriftMonitor:
    """Tests for concept drift detection."""
    
    def test_no_drift_for_similar_data(self):
        """Monitor should not trigger drift for data similar to training."""
        monitor = YieldCurveDriftMonitor(threshold=3.0)
        
        # Fit on normal data
        train_data = np.random.normal(0, 1, (1000, 3))
        monitor.fit(train_data)
        
        # Test on similar data
        test_data = np.random.normal(0, 1, (100, 3))
        result = monitor.check_drift(test_data)
        
        assert not result['is_drift'], "Should not detect drift for similar data"
    
    def test_drift_detected_for_extreme_data(self):
        """Monitor should detect drift for extreme outliers."""
        monitor = YieldCurveDriftMonitor(threshold=3.0)
        
        # Fit on normal data
        train_data = np.random.normal(0, 1, (1000, 3))
        monitor.fit(train_data)
        
        # Test on extreme outliers
        test_data = np.array([[10.0, 10.0, 10.0]])  # Far from mean
        result = monitor.check_drift(test_data)
        
        assert result['is_drift'], "Should detect drift for extreme outliers"
    
    def test_mahalanobis_distance_positive(self):
        """Mahalanobis distance should always be non-negative."""
        monitor = YieldCurveDriftMonitor(threshold=3.0)
        
        train_data = np.random.normal(0, 1, (500, 3))
        monitor.fit(train_data)
        
        test_data = np.random.normal(0, 1, (50, 3))
        result = monitor.check_drift(test_data)
        
        assert result['max_distance'] >= 0, "Mahalanobis distance must be non-negative"
    
    def test_monitor_requires_fit(self):
        """Monitor should raise error if check_drift called before fit."""
        monitor = YieldCurveDriftMonitor(threshold=3.0)
        
        with pytest.raises(RuntimeError, match="must be fitted"):
            monitor.check_drift(np.array([[0, 0, 0]]))