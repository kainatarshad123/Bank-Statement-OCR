import json
from pathlib import Path
from typing import Any


DEFAULT_RESULTS_DIRECTORY = Path(
    "backend",
    "storage",
    "generated_results",
)


def get_results_directory() -> Path:
    """Return the local generated-results directory."""

    DEFAULT_RESULTS_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    return DEFAULT_RESULTS_DIRECTORY


def _validate_statement_id(statement_id: str) -> str:
    """Validate a statement identifier before using it in a path."""

    safe_statement_id = Path(statement_id).name

    if (
        not statement_id
        or safe_statement_id != statement_id
        or statement_id in {".", ".."}
        or "/" in statement_id
        or "\\" in statement_id
    ):
        raise ValueError("Invalid statement identifier.")

    return safe_statement_id


def get_result_path(statement_id: str) -> Path:
    """Return the processing-result JSON path."""

    safe_statement_id = _validate_statement_id(statement_id)

    return get_results_directory() / f"{safe_statement_id}.json"


def get_metadata_path(statement_id: str) -> Path:
    """Return the upload-metadata JSON path."""

    safe_statement_id = _validate_statement_id(statement_id)

    return get_results_directory() / f"{safe_statement_id}.metadata.json"


def _write_json_safely(
    path: Path,
    data: dict[str, Any],
) -> None:
    """Write JSON through a temporary file."""

    temporary_path = path.with_suffix(path.suffix + ".tmp")

    serialized_data = json.dumps(
        data,
        ensure_ascii=False,
        indent=2,
        default=str,
    )

    temporary_path.write_text(
        serialized_data,
        encoding="utf-8",
    )

    temporary_path.replace(path)


def _load_json(path: Path) -> dict[str, Any] | None:
    """Load one JSON object or return None if it is missing."""

    if not path.exists():
        return None

    try:
        loaded_data = json.loads(
            path.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "The stored statement data could not be read."
        ) from exc

    if not isinstance(loaded_data, dict):
        raise RuntimeError(
            "The stored statement data has an invalid structure."
        )

    return loaded_data


def save_statement_metadata(
    statement_id: str,
    metadata: dict[str, Any],
) -> Path:
    """Store safe upload metadata."""

    metadata_path = get_metadata_path(statement_id)
    _write_json_safely(metadata_path, metadata)

    return metadata_path


def load_statement_metadata(
    statement_id: str,
) -> dict[str, Any] | None:
    """Load stored upload metadata."""

    return _load_json(get_metadata_path(statement_id))


def save_statement_result(
    statement_id: str,
    result: dict[str, Any],
) -> Path:
    """Store a completed processing response."""

    result_path = get_result_path(statement_id)
    _write_json_safely(result_path, result)

    return result_path


def load_statement_result(
    statement_id: str,
) -> dict[str, Any] | None:
    """Load a stored processing result."""

    return _load_json(get_result_path(statement_id))


def statement_result_exists(statement_id: str) -> bool:
    """Return whether a result exists."""

    return get_result_path(statement_id).is_file()


def delete_statement_storage(statement_id: str) -> int:
    """Delete stored result and metadata JSON files for one statement."""

    paths = (
        get_result_path(statement_id),
        get_metadata_path(statement_id),
    )

    deleted_count = 0

    for path in paths:
        try:
            path.unlink()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise RuntimeError(
                "Stored statement data could not be deleted."
            ) from exc

        deleted_count += 1

    return deleted_count