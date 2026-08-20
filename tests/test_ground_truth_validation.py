from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "evaluation" / "datasets" / "schemas" / "ground-truth.schema.json"
ANNOTATIONS_DIR = PROJECT_ROOT / "evaluation" / "datasets" / "annotations"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


ANNOTATION_FILES = sorted(ANNOTATIONS_DIR.glob("*.json"))


def test_ground_truth_schema_exists() -> None:
    assert SCHEMA_PATH.exists(), f"Schema not found: {SCHEMA_PATH}"


def test_at_least_one_annotation_exists() -> None:
    assert ANNOTATION_FILES, (
        f"No annotation JSON files found in {ANNOTATIONS_DIR}"
    )


@pytest.mark.parametrize(
    "annotation_path",
    ANNOTATION_FILES,
    ids=lambda path: path.name,
)
def test_annotation_matches_ground_truth_schema(
    annotation_path: Path,
) -> None:
    schema = load_json(SCHEMA_PATH)
    annotation = load_json(annotation_path)

    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )

    errors = sorted(
        validator.iter_errors(annotation),
        key=lambda error: list(error.absolute_path),
    )

    error_messages = []

    for error in errors:
        location = ".".join(
            str(part) for part in error.absolute_path
        )
        location = location or "<root>"
        error_messages.append(f"{location}: {error.message}")

    assert not errors, (
        f"{annotation_path.name} failed schema validation:\n"
        + "\n".join(error_messages)
    )
