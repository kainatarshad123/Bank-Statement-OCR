"""API contract and security regression tests."""

from typing import Any

from fastapi.testclient import TestClient

from backend.app.main import app


client = TestClient(app)


EXPECTED_ROUTES = {
    ("GET", "/"),
    ("GET", "/api/health"),
    ("POST", "/api/statements/upload"),
    ("POST", "/api/statements/{statement_id}/process"),
    ("POST", "/api/statements/{statement_id}/retry"),
    ("GET", "/api/statements/{statement_id}/status"),
    ("GET", "/api/statements/{statement_id}"),
    ("GET", "/api/statements/{statement_id}/result"),
    (
    "PATCH",
    "/api/statements/{statement_id}/transactions/{transaction_index}",
),
}


def _application_routes() -> set[tuple[str, str]]:
    """Return public method-and-path combinations from OpenAPI."""

    openapi_schema = app.openapi()
    paths = openapi_schema.get("paths", {})

    discovered_routes: set[tuple[str, str]] = set()

    for path, operations in paths.items():
        if not isinstance(path, str):
            continue

        if not isinstance(operations, dict):
            continue

        for method in operations:
            normalized_method = method.upper()

            if normalized_method in {
                "GET",
                "POST",
                "PUT",
                "PATCH",
                "DELETE",
            }:
                discovered_routes.add(
                    (
                        normalized_method,
                        path,
                    )
                )

    discovered_routes.add(("GET", "/"))

    return discovered_routes


def _contains_private_data(value: Any) -> bool:
    """Detect common private-data leakage patterns recursively."""

    private_patterns = (
        "D:\\Bank-Statement-OCR",
        "D:/Bank-Statement-OCR",
        "venv-new",
        "traceback",
        "site-packages",
        "__pycache__",
    )

    if isinstance(value, str):
        lowered_value = value.lower()

        return any(
            pattern.lower() in lowered_value
            for pattern in private_patterns
        )

    if isinstance(value, dict):
        return any(
            _contains_private_data(key)
            or _contains_private_data(item)
            for key, item in value.items()
        )

    if isinstance(value, list):
        return any(
            _contains_private_data(item)
            for item in value
        )

    return False


def test_required_api_routes_are_registered() -> None:
    routes = _application_routes()

    assert EXPECTED_ROUTES.issubset(routes)


def test_openapi_schema_is_available() -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200

    body = response.json()

    assert body["info"]["title"] == "Bank Statement OCR API"
    assert "/api/statements/upload" in body["paths"]
    assert "/api/statements/{statement_id}/process" in body["paths"]
    assert "/api/statements/{statement_id}/status" in body["paths"]
    assert "/api/statements/{statement_id}/retry" in body["paths"]
    assert "/api/statements/{statement_id}/result" in body["paths"]
    assert (
    "/api/statements/{statement_id}/transactions/{transaction_index}"
    in body["paths"]
)

def test_missing_result_response_does_not_leak_private_data() -> None:
    response = client.get(
        "/api/statements/nonexistent-statement/result"
    )

    assert response.status_code == 404
    assert _contains_private_data(response.json()) is False


def test_missing_status_response_does_not_leak_private_data() -> None:
    response = client.get(
        "/api/statements/nonexistent-statement/status"
    )

    assert response.status_code == 404
    assert _contains_private_data(response.json()) is False


def test_health_response_does_not_leak_private_data() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert _contains_private_data(response.json()) is False