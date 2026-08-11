"""Tests for safe backend error responses."""

from fastapi.testclient import TestClient

from backend.app.core.exceptions import InvalidRequestError
from backend.app.main import app

client = TestClient(app)


@app.get("/test-controlled-error", include_in_schema=False)
def raise_controlled_error() -> None:
    """Raise a controlled application error for testing."""

    raise InvalidRequestError(
        code="test_invalid_request",
        message="The supplied test request is invalid.",
        details={"field": "test_field"},
    )


def test_controlled_application_error() -> None:
    """Known application errors should return safe structured JSON."""

    response = client.get("/test-controlled-error")

    assert response.status_code == 400
    assert response.json() == {
        "error": {
            "code": "test_invalid_request",
            "message": "The supplied test request is invalid.",
            "details": {
                "field": "test_field",
            },
        }
    }