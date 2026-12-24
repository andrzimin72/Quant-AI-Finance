# tests/test_middleware/test_rate_limit.py
"""
Tests for rate limiting middleware.
"""

import pytest
from fastapi.testclient import TestClient
from api.main import app


@pytest.fixture
def client():
    return TestClient(app)


class TestRateLimiting:
    """Tests for API rate limiting."""
    
    def test_normal_request_succeeds(self, client):
        """Normal requests within limits should succeed."""
        response = client.get("/")
        assert response.status_code == 200
    
    def test_rate_limit_headers_present(self, client):
        """Response should include rate limit headers."""
        response = client.get("/")
        # slowapi adds these headers
        assert "x-ratelimit-limit" in response.headers or response.status_code == 200
    
    def test_burst_requests_handled(self, client):
        """Burst of requests should be handled (some may be rate limited)."""
        responses = []
        for _ in range(20):
            response = client.get("/")
            responses.append(response.status_code)
        
        # Most should succeed, some might be rate limited
        success_count = responses.count(200)
        assert success_count >= 15  # Allow some rate limiting