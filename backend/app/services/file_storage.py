from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import fitz
from fastapi import UploadFile

from backend.app.core.config import Settings
from backend.app.core.exceptions import InvalidRequestError


@dataclass(frozen=True, slots=True)
class StoredStatementFile:
    """Metadata for a validated and stored PDF."""

    statement_id: str
    original_filename: str
    stored_filename: str
    content_type: str
    file_size_bytes: int
    sha256: str
    uploaded_at: datetime
    stored_path: Path


async def validate_and_store_pdf(
    upload: UploadFile,
    settings: Settings,
) -> StoredStatementFile:
    """Validate an uploaded PDF and store it with a generated safe filename."""

    settings.ensure_storage_directories()

    original_filename = (upload.filename or "").strip()
    content_type = (upload.content_type or "").strip().lower()

    _validate_filename(original_filename)
    _validate_content_type(content_type, settings)

    file_bytes = await upload.read()

    _validate_file_size(file_bytes, settings)
    _validate_pdf_signature(file_bytes)
    _validate_pdf_document(file_bytes)

    statement_id = str(uuid4())
    stored_filename = f"{statement_id}.pdf"
    stored_path = settings.upload_directory / stored_filename
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    uploaded_at = datetime.now(UTC)

    try:
        stored_path.write_bytes(file_bytes)
    except OSError as exc:
        raise InvalidRequestError(
            code="file_storage_failed",
            message="The uploaded PDF could not be stored.",
        ) from exc
    finally:
        await upload.close()

    return StoredStatementFile(
        statement_id=statement_id,
        original_filename=original_filename,
        stored_filename=stored_filename,
        content_type=content_type,
        file_size_bytes=len(file_bytes),
        sha256=file_hash,
        uploaded_at=uploaded_at,
        stored_path=stored_path,
    )


def delete_stored_pdf(
    stored_filename: str,
    settings: Settings,
) -> bool:
    """Delete one stored PDF without allowing path traversal."""

    settings.ensure_storage_directories()

    safe_filename = Path(stored_filename).name

    if (
        not stored_filename
        or safe_filename != stored_filename
        or safe_filename in {".", ".."}
        or Path(safe_filename).suffix.lower() != ".pdf"
    ):
        raise ValueError("Invalid stored PDF filename.")

    upload_directory = settings.upload_directory.resolve()
    stored_path = (upload_directory / safe_filename).resolve()

    if stored_path.parent != upload_directory:
        raise ValueError("Invalid stored PDF path.")

    try:
        stored_path.unlink()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise RuntimeError(
            "The stored PDF could not be deleted."
        ) from exc

    return True


def _validate_filename(filename: str) -> None:
    """Validate the client-provided filename without trusting it for storage."""

    if not filename:
        raise InvalidRequestError(
            code="filename_missing",
            message="A PDF filename is required.",
        )

    if Path(filename).suffix.lower() != ".pdf":
        raise InvalidRequestError(
            code="invalid_file_extension",
            message="Only PDF files are accepted.",
            details={"allowed_extension": ".pdf"},
        )


def _validate_content_type(
    content_type: str,
    settings: Settings,
) -> None:
    """Validate the supplied MIME type."""

    if content_type not in settings.pdf_mime_types:
        raise InvalidRequestError(
            code="invalid_mime_type",
            message="The uploaded file must use a supported PDF MIME type.",
            details={
                "allowed_mime_types": sorted(settings.pdf_mime_types),
            },
        )


def _validate_file_size(
    file_bytes: bytes,
    settings: Settings,
) -> None:
    """Reject empty and oversized uploads."""

    file_size = len(file_bytes)

    if file_size == 0:
        raise InvalidRequestError(
            code="empty_file",
            message="The uploaded PDF is empty.",
        )

    if file_size > settings.max_upload_size_bytes:
        raise InvalidRequestError(
            code="file_too_large",
            message="The uploaded PDF exceeds the maximum allowed size.",
            details={
                "maximum_size_bytes": settings.max_upload_size_bytes,
                "actual_size_bytes": file_size,
            },
        )


def _validate_pdf_signature(file_bytes: bytes) -> None:
    """Reject files that do not contain a valid PDF signature."""

    if not file_bytes.startswith(b"%PDF-"):
        raise InvalidRequestError(
            code="invalid_pdf_signature",
            message="The uploaded file is not a valid PDF.",
        )


def _validate_pdf_document(file_bytes: bytes) -> None:
    """Validate PDF readability and reject password-protected documents."""

    try:
        with fitz.open(stream=file_bytes, filetype="pdf") as document:
            if document.needs_pass:
                raise InvalidRequestError(
                    code="password_protected_pdf",
                    message="Password-protected PDFs are not supported.",
                )

            if document.page_count < 1:
                raise InvalidRequestError(
                    code="invalid_pdf",
                    message="The uploaded PDF does not contain any pages.",
                )

    except InvalidRequestError:
        raise
    except Exception as exc:
        raise InvalidRequestError(
            code="invalid_pdf",
            message="The uploaded file could not be opened as a PDF.",
        ) from exc