from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = PROJECT_ROOT / "evaluation" / "datasets" / "schemas" / "ground-truth.schema.json"
ANNOTATIONS_DIR = PROJECT_ROOT / "evaluation" / "datasets" / "annotations"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def validate_annotation(
    annotation_path: Path,
    validator: Draft202012Validator,
) -> list[str]:
    data = load_json(annotation_path)

    errors = sorted(
        validator.iter_errors(data),
        key=lambda error: list(error.absolute_path),
    )

    messages: list[str] = []

    for error in errors:
        location = ".".join(str(part) for part in error.absolute_path)
        location = location or "<root>"
        messages.append(f"{location}: {error.message}")

    return messages


def main() -> int:
    if not SCHEMA_PATH.exists():
        print(f"Schema file not found: {SCHEMA_PATH}")
        return 1

    annotation_files = sorted(ANNOTATIONS_DIR.glob("*.json"))

    if not annotation_files:
        print(f"No annotation JSON files found in: {ANNOTATIONS_DIR}")
        return 1

    schema = load_json(SCHEMA_PATH)
    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )

    total_errors = 0

    for annotation_path in annotation_files:
        errors = validate_annotation(annotation_path, validator)

        if errors:
            print(f"[FAIL] {annotation_path.name}")

            for error in errors:
                print(f"  - {error}")

            total_errors += len(errors)
        else:
            print(f"[PASS] {annotation_path.name}")

    print()
    print(f"Files checked: {len(annotation_files)}")
    print(f"Validation errors: {total_errors}")

    return 1 if total_errors else 0


if __name__ == "__main__":
    sys.exit(main())
