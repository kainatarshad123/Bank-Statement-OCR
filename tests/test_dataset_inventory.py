from __future__ import annotations

import csv
import json
from pathlib import Path

from evaluation_tools.build_dataset_inventory import (
    MANIFEST_PATH,
    OUTPUT_CSV,
    OUTPUT_SUMMARY,
    main,
)


def load_manifest() -> dict:
    with MANIFEST_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def test_inventory_files_are_created() -> None:
    main()

    assert OUTPUT_CSV.exists(), f"Missing inventory CSV: {OUTPUT_CSV}"
    assert OUTPUT_SUMMARY.exists(), (
        f"Missing inventory summary: {OUTPUT_SUMMARY}"
    )


def test_inventory_csv_matches_manifest_count() -> None:
    main()

    manifest = load_manifest()
    expected_count = len(manifest["documents"])

    with OUTPUT_CSV.open(
        "r",
        encoding="utf-8",
        newline="",
    ) as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == expected_count


def test_inventory_summary_contains_expected_totals() -> None:
    main()

    manifest = load_manifest()
    documents = manifest["documents"]

    included = sum(
        bool(document["included_in_evaluation"])
        for document in documents
    )
    excluded = len(documents) - included

    summary = OUTPUT_SUMMARY.read_text(encoding="utf-8")

    assert f"Total documents: {len(documents)}" in summary
    assert f"Included in evaluation: {included}" in summary
    assert f"Excluded from evaluation: {excluded}" in summary
