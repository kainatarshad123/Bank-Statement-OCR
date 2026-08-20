from __future__ import annotations

from statistics import mean
from typing import Any, Iterable

from experiments.transactions.transaction_schema import (
    TransactionSource,
)


LineRecord = dict[str, Any]


def _normalize_spaces(value: str) -> str:
    return " ".join(value.split())


def _line_text(line: LineRecord) -> str:
    return _normalize_spaces(
        str(line.get("text", ""))
    )


def _line_confidence(line: LineRecord) -> float:
    word_confidences: list[float] = []

    words = line.get("words", [])

    if isinstance(words, list):
        for word in words:
            if not isinstance(word, dict):
                continue

            confidence = word.get("ocr_confidence")

            if isinstance(confidence, (int, float)):
                word_confidences.append(
                    float(confidence)
                )

    if word_confidences:
        return round(
            mean(word_confidences),
            4,
        )

    confidence = line.get("ocr_confidence")

    if isinstance(confidence, (int, float)):
        return round(float(confidence), 4)

    return 0.5


def _validate_bounding_box(
    bounding_box: Any,
) -> dict[str, float | str]:
    if not isinstance(bounding_box, dict):
        raise ValueError(
            "Transaction source requires a bounding box."
        )

    required = {
        "x0",
        "y0",
        "x1",
        "y1",
        "page_width",
        "page_height",
        "coordinate_origin",
    }

    missing = required - set(bounding_box)

    if missing:
        raise ValueError(
            "Transaction source bounding box is missing: "
            + ", ".join(sorted(missing))
        )

    return {
        "x0": float(bounding_box["x0"]),
        "y0": float(bounding_box["y0"]),
        "x1": float(bounding_box["x1"]),
        "y1": float(bounding_box["y1"]),
        "page_width": float(
            bounding_box["page_width"]
        ),
        "page_height": float(
            bounding_box["page_height"]
        ),
        "coordinate_origin": str(
            bounding_box["coordinate_origin"]
        ),
    }


def _optional_bounding_box(
    bounding_box: Any,
) -> dict[str, float | str] | None:
    # Return validated row geometry when it exists.
    if bounding_box is None:
        return None

    return _validate_bounding_box(
        bounding_box
    )


def build_transaction_source(
    line: LineRecord,
    *,
    extraction_method: str = "ocr",
) -> TransactionSource:
    if not isinstance(line, dict):
        raise TypeError(
            "Transaction source line must be a dictionary."
        )

    page_number = int(
        line.get("page_number", 0)
    )

    source_text = _line_text(line)

    if not source_text:
        raise ValueError(
            "Transaction source line text cannot be empty."
        )

    return TransactionSource(
        page_number=page_number,
        bounding_box=_optional_bounding_box(
            line.get("bounding_box")
        ),
        extraction_method=extraction_method,
        source_text=source_text,
        confidence=_line_confidence(line),
    )


def merge_transaction_sources(
    lines: Iterable[LineRecord],
    *,
    extraction_method: str = "ocr",
) -> TransactionSource:
    valid_lines = [
        line
        for line in lines
        if isinstance(line, dict)
        and _line_text(line)
    ]

    if not valid_lines:
        raise ValueError(
            "At least one valid transaction line is required."
        )

    page_numbers = {
        int(line.get("page_number", 0))
        for line in valid_lines
    }

    if len(page_numbers) != 1:
        raise ValueError(
            "Merged transaction lines must belong to one page."
        )

    boxes = [
        _validate_bounding_box(
            line.get("bounding_box")
        )
        for line in valid_lines
    ]

    coordinate_origins = {
        str(box["coordinate_origin"])
        for box in boxes
    }

    if len(coordinate_origins) != 1:
        raise ValueError(
            "Merged transaction lines must use one coordinate origin."
        )

    page_widths = {
        float(box["page_width"])
        for box in boxes
    }

    page_heights = {
        float(box["page_height"])
        for box in boxes
    }

    if len(page_widths) != 1 or len(page_heights) != 1:
        raise ValueError(
            "Merged transaction lines must use one page size."
        )

    merged_box: dict[str, float | str] = {
        "x0": min(float(box["x0"]) for box in boxes),
        "y0": min(float(box["y0"]) for box in boxes),
        "x1": max(float(box["x1"]) for box in boxes),
        "y1": max(float(box["y1"]) for box in boxes),
        "page_width": page_widths.pop(),
        "page_height": page_heights.pop(),
        "coordinate_origin": coordinate_origins.pop(),
    }

    source_text = " ".join(
        _line_text(line)
        for line in valid_lines
    )

    confidence = round(
        mean(
            _line_confidence(line)
            for line in valid_lines
        ),
        4,
    )

    return TransactionSource(
        page_number=page_numbers.pop(),
        bounding_box=merged_box,
        extraction_method=extraction_method,
        source_text=source_text,
        confidence=confidence,
    )