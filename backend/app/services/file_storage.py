from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import fitz
from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

from backend.app.core.config import Settings
from backend.app.core.exceptions import InvalidRequestError


_IMAGE_FORMAT_BY_SUFFIX = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
}

_IMAGE_MIME_BY_SUFFIX = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


@dataclass(frozen=True, slots=True)
class StoredStatementFile:
    """Metadata for a validated and stored statement file."""

    statement_id: str
    original_filename: str
    stored_filename: str
    content_type: str
    file_size_bytes: int
    sha256: str
    uploaded_at: datetime
    stored_path: Path


async def validate_and_store_statement(
    upload: UploadFile,
    settings: Settings,
) -> StoredStatementFile:
    """Validate and store one PDF, JPEG, or PNG bank statement."""

    settings.ensure_storage_directories()

    original_filename = (upload.filename or "").strip()
    content_type = (upload.content_type or "").strip().lower()

    suffix = _validate_statement_filename(
        original_filename,
        settings,
    )
    _validate_statement_content_type(
        suffix,
        content_type,
        settings,
    )

    file_bytes = await upload.read()

    _validate_statement_file_size(
        file_bytes,
        settings,
    )

    if suffix == ".pdf":
        _validate_pdf_signature(file_bytes)
        _validate_pdf_document(file_bytes)
    else:
        _validate_image_document(
            file_bytes,
            suffix=suffix,
        )

    statement_id = str(uuid4())
    stored_filename = f"{statement_id}{suffix}"
    stored_path = settings.upload_directory / stored_filename
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    uploaded_at = datetime.now(UTC)

    try:
        stored_path.write_bytes(file_bytes)
    except OSError as exc:
        raise InvalidRequestError(
            code="file_storage_failed",
            message="The uploaded statement could not be stored.",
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


async def validate_and_store_pdf(
    upload: UploadFile,
    settings: Settings,
) -> StoredStatementFile:
    """
    Preserve the original PDF-only storage API for existing tests/callers.

    New statement-upload routes should use ``validate_and_store_statement``.
    """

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


def delete_stored_statement(
    stored_filename: str,
    settings: Settings,
) -> bool:
    """Delete one stored PDF/image statement without path traversal."""

    settings.ensure_storage_directories()

    safe_filename = Path(stored_filename).name
    suffix = Path(safe_filename).suffix.lower()

    if (
        not stored_filename
        or safe_filename != stored_filename
        or safe_filename in {".", ".."}
        or suffix not in settings.statement_extensions
    ):
        raise ValueError("Invalid stored statement filename.")

    upload_directory = settings.upload_directory.resolve()
    stored_path = (upload_directory / safe_filename).resolve()

    if stored_path.parent != upload_directory:
        raise ValueError("Invalid stored statement path.")

    try:
        stored_path.unlink()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise RuntimeError(
            "The stored statement could not be deleted."
        ) from exc

    return True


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


def _validate_statement_filename(
    filename: str,
    settings: Settings,
) -> str:
    """Validate a statement filename and return its normalized suffix."""

    if not filename:
        raise InvalidRequestError(
            code="filename_missing",
            message="A statement filename is required.",
        )

    suffix = Path(filename).suffix.lower()

    if suffix not in settings.statement_extensions:
        raise InvalidRequestError(
            code="invalid_file_extension",
            message="Only PDF, JPG, JPEG, and PNG files are accepted.",
            details={
                "allowed_extensions": sorted(
                    settings.statement_extensions
                ),
            },
        )

    return suffix


def _validate_statement_content_type(
    suffix: str,
    content_type: str,
    settings: Settings,
) -> None:
    """Validate MIME type and extension agreement."""

    if suffix == ".pdf":
        allowed_mime_types = settings.pdf_mime_types
    else:
        allowed_mime_types = settings.image_mime_types

    if content_type not in allowed_mime_types:
        raise InvalidRequestError(
            code="invalid_mime_type",
            message=(
                "The uploaded file must use a supported "
                "bank-statement MIME type."
            ),
            details={
                "allowed_mime_types": sorted(
                    settings.statement_mime_types
                ),
            },
        )

    expected_image_mime = _IMAGE_MIME_BY_SUFFIX.get(suffix)

    if (
        expected_image_mime is not None
        and content_type != expected_image_mime
    ):
        raise InvalidRequestError(
            code="file_type_mismatch",
            message=(
                "The uploaded image extension does not match "
                "its MIME type."
            ),
            details={
                "extension": suffix,
                "expected_mime_type": expected_image_mime,
                "actual_mime_type": content_type,
            },
        )


def _validate_statement_file_size(
    file_bytes: bytes,
    settings: Settings,
) -> None:
    """Reject empty and oversized statement uploads."""

    file_size = len(file_bytes)

    if file_size == 0:
        raise InvalidRequestError(
            code="empty_file",
            message="The uploaded statement is empty.",
        )

    if file_size > settings.max_upload_size_bytes:
        raise InvalidRequestError(
            code="file_too_large",
            message=(
                "The uploaded statement exceeds the maximum "
                "allowed size."
            ),
            details={
                "maximum_size_bytes": settings.max_upload_size_bytes,
                "actual_size_bytes": file_size,
            },
        )


def _validate_image_document(
    file_bytes: bytes,
    *,
    suffix: str,
) -> None:
    """Validate that an uploaded JPG/PNG is readable and matches its suffix."""

    expected_format = _IMAGE_FORMAT_BY_SUFFIX.get(suffix)

    if expected_format is None:
        raise InvalidRequestError(
            code="invalid_image",
            message="The uploaded image type is not supported.",
        )

    try:
        with Image.open(BytesIO(file_bytes)) as image:
            actual_format = (image.format or "").upper()
            image.verify()

        with Image.open(BytesIO(file_bytes)) as image:
            width, height = image.size

    except (UnidentifiedImageError, OSError, EOFError) as exc:
        raise InvalidRequestError(
            code="invalid_image",
            message=(
                "The uploaded image is empty, damaged, or "
                "not a readable statement image."
            ),
        ) from exc

    if actual_format != expected_format:
        raise InvalidRequestError(
            code="file_type_mismatch",
            message=(
                "The uploaded image contents do not match "
                "the file extension."
            ),
            details={
                "extension": suffix,
                "expected_image_format": expected_format,
                "actual_image_format": actual_format,
            },
        )

    if width < 1 or height < 1:
        raise InvalidRequestError(
            code="invalid_image",
            message="The uploaded statement image has invalid dimensions.",
        )


# ------------------------------------------------------------------
# Original PDF-only validation helpers retained for compatibility.
# ------------------------------------------------------------------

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
