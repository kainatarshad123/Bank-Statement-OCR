"""Tests for the backend root and health endpoints."""

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    """The root endpoint should expose basic API information."""

    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "service": "bank-statement-ocr-api",
        "version": "0.1.0",
        "health": "/api/health",
        "docs": "/docs",
    }


def test_health_endpoint() -> None:
    """The health endpoint should report a healthy service."""

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "bank-statement-ocr-api",
        "version": "0.1.0",
    }