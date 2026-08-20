from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = (
    PROJECT_ROOT
    / "evaluation" / "datasets"
    / "manifests"
    / "evaluation-dataset.json"
)
OUTPUT_DIR = PROJECT_ROOT / "development_artifacts" / "evaluation"
OUTPUT_CSV = OUTPUT_DIR / "dataset-inventory.csv"
OUTPUT_SUMMARY = OUTPUT_DIR / "dataset-inventory-summary.txt"


def load_manifest() -> dict[str, Any]:
    with MANIFEST_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def write_inventory_csv(documents: list[dict[str, Any]]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "document_id",
        "source_file",
        "annotation_file",
        "category",
        "country",
        "language",
        "expected_route",
        "included_in_evaluation",
    ]

    with OUTPUT_CSV.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()

        for document in documents:
            writer.writerow(
                {
                    field: document.get(field)
                    for field in fieldnames
                }
            )


def write_summary(documents: list[dict[str, Any]]) -> None:
    categories = Counter(
        document["category"]
        for document in documents
    )
    routes = Counter(
        document["expected_route"]
        for document in documents
    )
    countries = Counter(
        document["country"]
        for document in documents
    )
    languages = Counter(
        document["language"]
        for document in documents
    )

    included = sum(
        bool(document["included_in_evaluation"])
        for document in documents
    )
    excluded = len(documents) - included

    lines = [
        "StatementFlow Evaluation Dataset Inventory",
        "==========================================",
        "",
        f"Total documents: {len(documents)}",
        f"Included in evaluation: {included}",
        f"Excluded from evaluation: {excluded}",
        "",
        "Documents by category:",
    ]

    for name, count in sorted(categories.items()):
        lines.append(f"- {name}: {count}")

    lines.extend(
        [
            "",
            "Documents by expected route:",
        ]
    )

    for name, count in sorted(routes.items()):
        lines.append(f"- {name}: {count}")

    lines.extend(
        [
            "",
            "Documents by country:",
        ]
    )

    for name, count in sorted(countries.items()):
        lines.append(f"- {name}: {count}")

    lines.extend(
        [
            "",
            "Documents by language:",
        ]
    )

    for name, count in sorted(languages.items()):
        lines.append(f"- {name}: {count}")

    OUTPUT_SUMMARY.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    manifest = load_manifest()
    documents = manifest["documents"]

    write_inventory_csv(documents)
    write_summary(documents)

    print(f"Created: {OUTPUT_CSV}")
    print(f"Created: {OUTPUT_SUMMARY}")
    print(f"Documents processed: {len(documents)}")


if __name__ == "__main__":
    main()
