from __future__ import annotations

import pytest

from experiments.fallback.provider import FallbackProviderError
import experiments.pipeline.process_statement_safely as safe_pipeline


@pytest.mark.parametrize(
    (
        "provider_code",
        "provider_retryable",
        "expected_public_code",
        "expected_retryable",
    ),
    [
        (
            "provider_not_configured",
            False,
            "fallback_not_configured",
            False,
        ),
        (
            "rate_limited",
            True,
            "fallback_rate_limited",
            True,
        ),
        (
            "provider_timeout",
            True,
            "fallback_timeout",
            True,
        ),
        (
            "provider_rejected",
            False,
            "fallback_rejected",
            False,
        ),
        (
            "invalid_provider_response",
            False,
            "fallback_invalid_response",
            False,
        ),
        (
            "request_failed",
            True,
            "fallback_unavailable",
            True,
        ),
        (
            "unsupported_file_type",
            False,
            "invalid_file_type",
            False,
        ),
    ],
)
def test_safe_wrapper_maps_fallback_provider_errors(
    monkeypatch,
    provider_code: str,
    provider_retryable: bool,
    expected_public_code: str,
    expected_retryable: bool,
) -> None:
    provider_error = FallbackProviderError(
        code=provider_code,
        message=(
            "PRIVATE PROVIDER DETAILS MUST NOT "
            "REACH THE PUBLIC RESPONSE"
        ),
        provider="fake_provider",
        retryable=provider_retryable,
    )

    def fake_process_statement_with_fallback(
        *args,
        **kwargs,
    ):
        raise provider_error

    monkeypatch.setattr(
        safe_pipeline,
        "process_statement_with_fallback",
        fake_process_statement_with_fallback,
    )

    outcome = safe_pipeline.process_statement_safely(
        "statement.pdf",
    )

    assert outcome.processing_status == "failed"
    assert outcome.succeeded is False
    assert outcome.result is None
    assert outcome.extraction_routing is None

    assert outcome.error is not None
    assert outcome.error.code == expected_public_code
    assert outcome.error.retryable is expected_retryable
    assert outcome.error.exception_type == (
        "FallbackProviderError"
    )

    assert (
        "PRIVATE PROVIDER DETAILS"
        not in outcome.error.message
    )

    assert outcome.warnings == [
        expected_public_code
    ]


def test_safe_wrapper_serializes_failure_without_raw_provider_details(
    monkeypatch,
) -> None:
    provider_error = FallbackProviderError(
        code="request_failed",
        message=(
            "SECRET_TOKEN=do-not-expose "
            "https://provider.example/private"
        ),
        provider="fake_provider",
        retryable=True,
    )

    def fake_process_statement_with_fallback(
        *args,
        **kwargs,
    ):
        raise provider_error

    monkeypatch.setattr(
        safe_pipeline,
        "process_statement_with_fallback",
        fake_process_statement_with_fallback,
    )

    payload = safe_pipeline.process_statement_safely(
        "statement.pdf",
    ).as_dict()

    assert payload["processing_status"] == "failed"
    assert payload["succeeded"] is False
    assert payload["result"] is None
    assert payload["extraction_routing"] is None

    error_payload = payload["error"]

    assert isinstance(
        error_payload,
        dict,
    )

    assert error_payload["code"] == (
        "fallback_unavailable"
    )
    assert error_payload["retryable"] is True

    serialized = str(payload)

    assert "SECRET_TOKEN" not in serialized
    assert "provider.example" not in serialized
    assert "do-not-expose" not in serialized