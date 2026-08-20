from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from backend.app.core.config import get_settings
from backend.app.db.database import SessionLocal
from backend.app.db.repository import (
    count_statement_records,
    create_statement_record,
    delete_statement_record,
    get_statement_record,
    list_statement_records,
    load_statement_result as load_database_result,
    load_statement_warnings,
    update_statement_processing_result,
)
from backend.app.schemas.jobs import ProcessingJobResponse
from backend.app.schemas.processing import (
    StatementProcessingRequest,
    StatementProcessingResponse,
)
from backend.app.schemas.retrieval import (
    StatementHistoryItem,
    StatementHistoryResponse,
    StatementMetadataResponse,
    StatementResultResponse,
)
from backend.app.schemas.statements import StatementUploadResponse
from backend.app.schemas.corrections import (
    TransactionAdditionRequest,
    TransactionAdditionResponse,
    TransactionCorrectionRequest,
    TransactionCorrectionResponse,
    TransactionDeletionRequest,
    TransactionDeletionResponse,
)
from backend.app.services.file_storage import (
    delete_stored_statement,
    validate_and_store_statement,
)

# Backward-compatible route-level alias.
#
# Existing backend integration tests monkeypatch
# ``statement_routes.validate_and_store_pdf`` directly. Keep that public
# symbol while pointing it at the new PDF/JPG/PNG-aware storage function.
# New code should use ``validate_and_store_statement`` at the service layer.
validate_and_store_pdf = validate_and_store_statement
from backend.app.services.processing_jobs import (
    clear_processing_jobs,
    create_processing_job,
    delete_processing_job,
    get_processing_job,
    update_processing_job,
)
from backend.app.services.result_storage import (
    load_statement_metadata,
    delete_statement_storage,
    load_statement_result,
    save_statement_metadata,
    save_statement_result,
    statement_result_exists,
)
from backend.app.services.statement_processing import (
    process_uploaded_statement,
)
from backend.app.services.transaction_corrections import (
    apply_transaction_addition,
    apply_transaction_correction,
    apply_transaction_deletion,
)

router = APIRouter(
    prefix="/statements",
)


def _resolve_stored_statement_path(
    stored_filename: str,
) -> Path:
    """Resolve one stored statement file while preventing path traversal."""

    settings = get_settings()
    settings.ensure_storage_directories()

    safe_filename = Path(stored_filename).name
    suffix = Path(safe_filename).suffix.lower()

    if (
        not stored_filename
        or safe_filename != stored_filename
        or suffix not in settings.statement_extensions
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stored filename is invalid.",
        )

    upload_directory = settings.upload_directory.resolve()
    candidate_path = (upload_directory / safe_filename).resolve()

    if candidate_path.parent != upload_directory:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stored filename is invalid.",
        )

    if not candidate_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored statement file not found.",
        )

    return candidate_path


def _default_media_type(path: Path) -> str:
    """Return a safe media type when legacy metadata does not contain one."""

    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return "application/pdf"

    if suffix in {".jpg", ".jpeg"}:
        return "image/jpeg"

    if suffix == ".png":
        return "image/png"

    return "application/octet-stream"


def _model_to_dict(model: Any) -> dict[str, Any]:
    """Convert supported response objects into JSON-safe dictionaries."""

    if hasattr(model, "model_dump"):
        return model.model_dump(mode="json")

    if hasattr(model, "dict"):
        return model.dict()

    if isinstance(model, dict):
        return model

    raise TypeError("Unsupported response object.")


def _extract_error_state(
    response_data: dict[str, Any],
) -> tuple[str | None, bool]:
    """Extract a safe error code and retryable state."""

    error = response_data.get("error")

    if not isinstance(error, dict):
        return None, False

    error_code = error.get("code")
    retryable = error.get("retryable", False)

    return (
        str(error_code) if error_code is not None else None,
        bool(retryable),
    )


def _persist_processing_response(
    statement_id: str,
    response_data: dict[str, Any],
) -> None:
    """Persist one processing response to local JSON and SQLite."""

    save_statement_result(
        statement_id,
        response_data,
    )

    processing_status = str(
        response_data.get(
            "processing_status",
            "failed",
        )
    )

    metadata = load_statement_metadata(statement_id)

    if metadata is not None:
        metadata["status"] = processing_status

        save_statement_metadata(
            statement_id,
            metadata,
        )

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is not None:
            update_statement_processing_result(
                database,
                statement_id=statement_id,
                processing_status=processing_status,
                result=response_data,
            )


def _run_statement_processing(
    statement_id: str,
    request: StatementProcessingRequest,
) -> StatementProcessingResponse:
    """Run processing and update its job state."""

    settings = get_settings()

    create_processing_job(statement_id)

    update_processing_job(
        statement_id,
        status="processing",
    )

    try:
        response = process_uploaded_statement(
            statement_id=statement_id,
            settings=settings,
            currency=request.currency,
            statement_year=request.statement_year,
        )
    except Exception:
        update_processing_job(
            statement_id,
            status="failed",
            error_code="processing_exception",
            retryable=False,
        )
        raise

    response_data = _model_to_dict(response)

    _persist_processing_response(
        statement_id,
        response_data,
    )

    processing_status = str(
        response_data.get(
            "processing_status",
            "failed",
        )
    )

    error_code, retryable = _extract_error_state(response_data)

    if processing_status == "completed":
        update_processing_job(
            statement_id,
            status="completed",
        )
    elif processing_status == "review_required":
        update_processing_job(
            statement_id,
            status="review_required",
        )
    else:
        update_processing_job(
            statement_id,
            status="failed",
            error_code=error_code,
            retryable=retryable,
        )

    return response

@router.get(
    "",
    response_model=StatementHistoryResponse,
    tags=["Statement History"],
)
def list_statements(
    limit: int = 50,
    offset: int = 0,
    status_filter: str | None = None,
) -> StatementHistoryResponse:
    """Return stored statements ordered from newest to oldest."""

    if limit < 1 or limit > 200:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Limit must be between 1 and 200.",
        )

    if offset < 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Offset cannot be negative.",
        )

    with SessionLocal() as database:
        records = list_statement_records(
            database,
            limit=limit,
            offset=offset,
            status_filter=status_filter,
        )

        total = count_statement_records(
            database,
            status_filter=status_filter,
        )

        statements = [
            StatementHistoryItem(
                statement_id=record.statement_id,
                original_filename=record.original_filename,
                content_type=record.content_type,
                file_size_bytes=record.file_size_bytes,
                status=record.status,
                processing_status=record.processing_status,
                extraction_route=record.extraction_route,
                transaction_count=record.transaction_count,
                reconciliation_status=record.reconciliation_status,
                warning_count=len(
                    load_statement_warnings(record)
                ),
                error_code=record.error_code,
                uploaded_at=record.uploaded_at,
                updated_at=record.updated_at,
                has_result=record.result_json is not None,
            )
            for record in records
        ]

    return StatementHistoryResponse(
        statements=statements,
        total=total,
        limit=limit,
        offset=offset,
    )

@router.post(
    "/upload",
    response_model=StatementUploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Statement Upload"],
)
async def upload_statement(
    file: UploadFile = File(...),
) -> StatementUploadResponse:
    """Validate, store, and persist an uploaded bank statement."""

    settings = get_settings()
    stored_file = await validate_and_store_pdf(file, settings)

    response = StatementUploadResponse(
        statement_id=stored_file.statement_id,
        original_filename=stored_file.original_filename,
        stored_filename=stored_file.stored_filename,
        content_type=stored_file.content_type,
        file_size_bytes=stored_file.file_size_bytes,
        sha256=stored_file.sha256,
        status="uploaded",
        uploaded_at=stored_file.uploaded_at,
    )

    response_data = _model_to_dict(response)

    save_statement_metadata(
        stored_file.statement_id,
        response_data,
    )

    with SessionLocal() as database:
        create_statement_record(
            database,
            statement_id=stored_file.statement_id,
            original_filename=stored_file.original_filename,
            stored_filename=stored_file.stored_filename,
            content_type=stored_file.content_type,
            file_size_bytes=stored_file.file_size_bytes,
            sha256=stored_file.sha256,
            uploaded_at=stored_file.uploaded_at,
        )

    return response


@router.post(
    "/{statement_id}/process",
    response_model=StatementProcessingResponse,
    tags=["Statement Processing"],
)
def process_statement(
    statement_id: str,
    request: StatementProcessingRequest,
) -> StatementProcessingResponse:
    """Process a previously uploaded statement."""

    return _run_statement_processing(
        statement_id,
        request,
    )


@router.post(
    "/{statement_id}/retry",
    response_model=StatementProcessingResponse,
    tags=["Statement Processing"],
)
def retry_statement_processing(
    statement_id: str,
    request: StatementProcessingRequest,
) -> StatementProcessingResponse:
    """Retry a previously failed processing job."""

    job = get_processing_job(statement_id)

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement not found.",
        )

    current_status = (
        job.status
        if job is not None
        else record.processing_status
    )

    if current_status != "failed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only failed processing jobs can be retried.",
        )

    return _run_statement_processing(
        statement_id,
        request,
    )


@router.get(
    "/{statement_id}/status",
    response_model=ProcessingJobResponse,
    tags=["Statement Processing"],
)
def get_statement_processing_status(
    statement_id: str,
) -> ProcessingJobResponse:
    """Retrieve the current processing-job status."""

    job = get_processing_job(statement_id)

    if job is None:
        with SessionLocal() as database:
            record = get_statement_record(
                database,
                statement_id,
            )

            if record is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Processing job not found.",
                )

            fallback_status = (
                record.processing_status
                or record.status
            )

            if fallback_status not in {
                "queued",
                "processing",
                "completed",
                "review_required",
                "failed",
            }:
                fallback_status = "queued"

            create_processing_job(statement_id)

            job = update_processing_job(
                statement_id,
                status=fallback_status,
                error_code=record.error_code,
                retryable=False,
            )

    return ProcessingJobResponse(
        statement_id=job.statement_id,
        status=job.status,
        created_at=job.created_at,
        updated_at=job.updated_at,
        error_code=job.error_code,
        retryable=job.retryable,
    )


@router.get(
    "/{statement_id}",
    response_model=StatementMetadataResponse,
    tags=["Statement Retrieval"],
)
def get_statement(
    statement_id: str,
) -> StatementMetadataResponse:
    """Retrieve statement metadata."""

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is not None:
            return StatementMetadataResponse(
                statement_id=record.statement_id,
                original_filename=record.original_filename,
                stored_filename=record.stored_filename,
                content_type=record.content_type,
                file_size_bytes=record.file_size_bytes,
                sha256=record.sha256,
                status=record.status,
                uploaded_at=record.uploaded_at,
                has_result=record.result_json is not None,
            )

    metadata = load_statement_metadata(statement_id)

    if metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement not found.",
        )

    metadata["has_result"] = statement_result_exists(statement_id)

    return StatementMetadataResponse(**metadata)


@router.get(
    "/{statement_id}/file",
    response_class=FileResponse,
    tags=["Statement Retrieval"],
)
def get_statement_file(
    statement_id: str,
) -> FileResponse:
    """Return the original stored PDF/image statement."""

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is not None:
            stored_path = _resolve_stored_statement_path(
                record.stored_filename,
            )

            return FileResponse(
                path=stored_path,
                media_type=(
                    record.content_type
                    or _default_media_type(stored_path)
                ),
                filename=record.original_filename,
            )

    metadata = load_statement_metadata(statement_id)

    if metadata is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement not found.",
        )

    stored_filename = metadata.get("stored_filename")
    original_filename = metadata.get("original_filename")
    content_type = metadata.get("content_type")

    if not isinstance(stored_filename, str) or not stored_filename:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored statement file metadata not found.",
        )

    stored_path = _resolve_stored_statement_path(stored_filename)

    return FileResponse(
        path=stored_path,
        media_type=(
            content_type
            if isinstance(content_type, str) and content_type
            else _default_media_type(stored_path)
        ),
        filename=(
            original_filename
            if isinstance(original_filename, str) and original_filename
            else stored_path.name
        ),
    )


@router.get(
    "/{statement_id}/result",
    response_model=StatementResultResponse,
    tags=["Statement Retrieval"],
)
def get_statement_result(
    statement_id: str,
) -> StatementResultResponse:
    """Retrieve a processed statement result."""

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is not None:
            database_result = load_database_result(record)

            if database_result is not None:
                processing_status = str(
                    database_result.get(
                        "processing_status",
                        record.processing_status or "unknown",
                    )
                )

                return StatementResultResponse(
                    statement_id=statement_id,
                    processing_status=processing_status,
                    result=database_result,
                )

    result = load_statement_result(statement_id)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement result not found.",
        )

    return StatementResultResponse(
        statement_id=statement_id,
        processing_status=str(
            result.get("processing_status", "unknown")
        ),
        result=result,
    )

@router.delete(
    "/{statement_id}",
    tags=["Statement Management"],
)
def delete_statement(
    statement_id: str,
) -> dict[str, Any]:
    """Delete one statement and all locally stored artifacts."""

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Statement not found.",
            )

        stored_filename = record.stored_filename
        original_filename = record.original_filename

    settings = get_settings()

    try:
        pdf_deleted = delete_stored_statement(
            stored_filename,
            settings,
        )
        result_files_deleted = delete_statement_storage(
            statement_id
        )
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Statement files could not be deleted safely.",
        ) from exc

    delete_processing_job(statement_id)

    with SessionLocal() as database:
        deleted = delete_statement_record(
            database,
            statement_id,
        )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Statement not found.",
        )

    return {
        "statement_id": statement_id,
        "original_filename": original_filename,
        "deleted": True,
        "pdf_deleted": pdf_deleted,
        "result_files_deleted": result_files_deleted,
    }

@router.post(
    "/{statement_id}/transactions",
    response_model=TransactionAdditionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Statement Review"],
)
def add_statement_transaction(
    statement_id: str,
    addition: TransactionAdditionRequest,
) -> TransactionAdditionResponse:
    """Add one manual transaction and rerun statement reconciliation."""

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Statement not found.",
            )

        stored_response = load_database_result(
            record
        )

    if stored_response is None:
        stored_response = load_statement_result(
            statement_id
        )

    if stored_response is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The statement has not been processed yet."
            ),
        )

    try:
        (
            updated_response,
            added_transaction,
        ) = apply_transaction_addition(
            statement_id=statement_id,
            stored_response=stored_response,
            addition=addition,
        )

    except LookupError as exc:
        error_message = str(exc)

        if (
            error_message
            == "Insertion anchor transaction was not found."
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_message,
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    _persist_processing_response(
        statement_id,
        updated_response,
    )

    processing_status = str(
        updated_response.get(
            "processing_status",
            "review_required",
        )
    )

    job = get_processing_job(statement_id)

    if job is None:
        create_processing_job(statement_id)

    update_processing_job(
        statement_id,
        status=processing_status,
    )

    statement_result = updated_response.get(
        "result"
    )

    if not isinstance(statement_result, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Updated statement result has "
                "an invalid structure."
            ),
        )

    reconciliation = statement_result.get(
        "reconciliation"
    )

    if not isinstance(reconciliation, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Updated reconciliation result "
                "is unavailable."
            ),
        )

    transaction_index = added_transaction.get(
        "transaction_index"
    )

    if not isinstance(transaction_index, int):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Added transaction index "
                "is unavailable."
            ),
        )

    reconciliation_status = reconciliation.get(
        "status"
    )

    return TransactionAdditionResponse(
        statement_id=statement_id,
        transaction_index=transaction_index,
        processing_status=processing_status,
        reconciliation_status=(
            str(reconciliation_status)
            if reconciliation_status is not None
            else None
        ),
        transaction=added_transaction,
        reconciliation=reconciliation,
    )


@router.patch(
    "/{statement_id}/transactions/{transaction_index}",
    response_model=TransactionCorrectionResponse,
    tags=["Statement Review"],
)
def correct_statement_transaction(
    statement_id: str,
    transaction_index: int,
    correction: TransactionCorrectionRequest,
) -> TransactionCorrectionResponse:
    """Correct one transaction and rerun statement reconciliation."""

    if transaction_index < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="transaction_index must be at least 1.",
        )

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Statement not found.",
            )

        stored_response = load_database_result(
            record
        )

    if stored_response is None:
        stored_response = load_statement_result(
            statement_id
        )

    if stored_response is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The statement has not been processed yet."
            ),
        )

    try:
        (
            updated_response,
            corrected_transaction,
            corrected_fields,
        ) = apply_transaction_correction(
            statement_id=statement_id,
            stored_response=stored_response,
            transaction_index=transaction_index,
            correction=correction,
        )

    except LookupError as exc:
        error_message = str(exc)

        if error_message == "Transaction was not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_message,
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    _persist_processing_response(
        statement_id,
        updated_response,
    )

    processing_status = str(
        updated_response.get(
            "processing_status",
            "review_required",
        )
    )

    job = get_processing_job(statement_id)

    if job is None:
        create_processing_job(statement_id)

    update_processing_job(
        statement_id,
        status=processing_status,
    )

    statement_result = updated_response.get(
        "result"
    )

    if not isinstance(statement_result, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Corrected statement result has "
                "an invalid structure."
            ),
        )

    reconciliation = statement_result.get(
        "reconciliation"
    )

    if not isinstance(reconciliation, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Corrected reconciliation result "
                "is unavailable."
            ),
        )

    reconciliation_status = reconciliation.get(
        "status"
    )

    return TransactionCorrectionResponse(
        statement_id=statement_id,
        transaction_index=transaction_index,
        corrected_fields=corrected_fields,
        processing_status=processing_status,
        reconciliation_status=(
            str(reconciliation_status)
            if reconciliation_status is not None
            else None
        ),
        transaction=corrected_transaction,
        reconciliation=reconciliation,
    )

@router.delete(
    "/{statement_id}/transactions/{transaction_index}",
    response_model=TransactionDeletionResponse,
    tags=["Statement Review"],
)
def delete_statement_transaction(
    statement_id: str,
    transaction_index: int,
    deletion: TransactionDeletionRequest,
) -> TransactionDeletionResponse:
    """Delete one transaction and rerun statement reconciliation."""

    if transaction_index < 1:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="transaction_index must be at least 1.",
        )

    with SessionLocal() as database:
        record = get_statement_record(
            database,
            statement_id,
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Statement not found.",
            )

        stored_response = load_database_result(
            record
        )

    if stored_response is None:
        stored_response = load_statement_result(
            statement_id
        )

    if stored_response is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The statement has not been processed yet."
            ),
        )

    try:
        (
            updated_response,
            deleted_transaction,
        ) = apply_transaction_deletion(
            statement_id=statement_id,
            stored_response=stored_response,
            transaction_index=transaction_index,
            deletion=deletion,
        )

    except LookupError as exc:
        error_message = str(exc)

        if error_message == "Transaction was not found.":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_message,
            ) from exc

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_message,
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    _persist_processing_response(
        statement_id,
        updated_response,
    )

    processing_status = str(
        updated_response.get(
            "processing_status",
            "review_required",
        )
    )

    job = get_processing_job(statement_id)

    if job is None:
        create_processing_job(statement_id)

    update_processing_job(
        statement_id,
        status=processing_status,
    )

    statement_result = updated_response.get(
        "result"
    )

    if not isinstance(statement_result, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Updated statement result has "
                "an invalid structure."
            ),
        )

    reconciliation = statement_result.get(
        "reconciliation"
    )

    if not isinstance(reconciliation, dict):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Updated reconciliation result "
                "is unavailable."
            ),
        )

    remaining_transaction_count = statement_result.get(
        "transaction_count"
    )

    if not isinstance(
        remaining_transaction_count,
        int,
    ):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Remaining transaction count "
                "is unavailable."
            ),
        )

    reconciliation_status = reconciliation.get(
        "status"
    )

    return TransactionDeletionResponse(
        statement_id=statement_id,
        deleted_transaction_index=transaction_index,
        remaining_transaction_count=(
            remaining_transaction_count
        ),
        processing_status=processing_status,
        reconciliation_status=(
            str(reconciliation_status)
            if reconciliation_status is not None
            else None
        ),
        deleted_transaction=deleted_transaction,
        reconciliation=reconciliation,
    )


@router.delete(
    "",
    tags=["Statement History"],
)
def delete_all_statements() -> dict[str, Any]:
    """Delete all stored statements and their local artifacts."""

    with SessionLocal() as database:
        total = count_statement_records(database)
        records = list_statement_records(
            database,
            limit=max(total, 1),
            offset=0,
        )

    if not records:
        clear_processing_jobs()

        return {
            "deleted": True,
            "deleted_count": 0,
            "pdf_files_deleted": 0,
            "result_files_deleted": 0,
        }

    settings = get_settings()
    pdf_files_deleted = 0
    result_files_deleted = 0

    try:
        for record in records:
            if delete_stored_statement(
                record.stored_filename,
                settings,
            ):
                pdf_files_deleted += 1

            result_files_deleted += delete_statement_storage(
                record.statement_id
            )
    except (OSError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Statement history files could not be deleted safely.",
        ) from exc

    deleted_count = 0

    with SessionLocal() as database:
        for record in records:
            if delete_statement_record(
                database,
                record.statement_id,
            ):
                deleted_count += 1

    clear_processing_jobs()

    return {
        "deleted": True,
        "deleted_count": deleted_count,
        "pdf_files_deleted": pdf_files_deleted,
        "result_files_deleted": result_files_deleted,
    }
