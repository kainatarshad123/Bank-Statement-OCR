from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = (
    PROJECT_ROOT
    / "evaluation" / "datasets"
    / "manifests"
    / "evaluation-dataset.json"
)
MANIFEST_SCHEMA_PATH = (
    PROJECT_ROOT
    / "evaluation" / "datasets"
    / "schemas"
    / "evaluation-manifest.schema.json"
)


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_manifest_files_exist() -> None:
    assert MANIFEST_PATH.exists(), f"Manifest not found: {MANIFEST_PATH}"
    assert MANIFEST_SCHEMA_PATH.exists(), (
        f"Manifest schema not found: {MANIFEST_SCHEMA_PATH}"
    )


def test_manifest_matches_schema() -> None:
    schema = load_json(MANIFEST_SCHEMA_PATH)
    manifest = load_json(MANIFEST_PATH)

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )

    errors = sorted(
        validator.iter_errors(manifest),
        key=lambda error: list(error.absolute_path),
    )

    messages: list[str] = []

    for error in errors:
        location = ".".join(
            str(part) for part in error.absolute_path
        )
        location = location or "<root>"
        messages.append(f"{location}: {error.message}")

    assert not errors, (
        "Evaluation manifest failed schema validation:\n"
        + "\n".join(messages)
    )


def test_manifest_document_ids_are_unique() -> None:
    manifest = load_json(MANIFEST_PATH)
    document_ids = [
        document["document_id"]
        for document in manifest["documents"]
    ]

    assert len(document_ids) == len(set(document_ids)), (
        "Duplicate document_id values found in evaluation manifest"
    )
