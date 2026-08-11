from __future__ import annotations

import pytest

from experiments.transactions.build_transaction_source import (
    build_transaction_source,
    merge_transaction_sources,
)


def build_line(
    *,
    text: str = "10/12 Grocery Store 42.50 527.46",
    page_number: int = 1,
    x0: float = 10.0,
    y0: float = 20.0,
    x1: float = 300.0,
    y1: float = 40.0,
    confidence: float = 0.94,
) -> dict[str, object]:
    return {
        "page_number": page_number,
        "text": text,
        "bounding_box": {
            "x0": x0,
            "y0": y0,
            "x1": x1,
            "y1": y1,
            "page_width": 612.0,
            "page_height": 792.0,
            "coordinate_origin": "top_left",
        },
        "ocr_confidence": confidence,
        "words": [],
    }


def test_single_transaction_source_is_built() -> None:
    source = build_transaction_source(
        build_line()
    )

    assert source.page_number == 1
    assert source.extraction_method == "ocr"
    assert source.source_text == (
        "10/12 Grocery Store 42.50 527.46"
    )
    assert source.confidence == pytest.approx(0.94)


def test_single_source_preserves_coordinates() -> None:
    source = build_transaction_source(
        build_line()
    )

    box = source.bounding_box

    assert box["x0"] == pytest.approx(10.0)
    assert box["y0"] == pytest.approx(20.0)
    assert box["x1"] == pytest.approx(300.0)
    assert box["y1"] == pytest.approx(40.0)
    assert box["page_width"] == pytest.approx(612.0)
    assert box["page_height"] == pytest.approx(792.0)
    assert box["coordinate_origin"] == "top_left"


def test_custom_extraction_method_is_preserved() -> None:
    source = build_transaction_source(
        build_line(),
        extraction_method="native_pdf",
    )

    assert source.extraction_method == "native_pdf"


def test_word_confidence_is_used_when_available() -> None:
    line = build_line()
    line["words"] = [
        {
            "text": "Grocery",
            "ocr_confidence": 0.90,
        },
        {
            "text": "Store",
            "ocr_confidence": 0.98,
        },
    ]

    source = build_transaction_source(line)

    assert source.confidence == pytest.approx(0.94)


def test_missing_word_confidence_uses_line_confidence() -> None:
    line = build_line(confidence=0.88)

    source = build_transaction_source(line)

    assert source.confidence == pytest.approx(0.88)


def test_missing_confidence_uses_default() -> None:
    line = build_line()
    line.pop("ocr_confidence")

    source = build_transaction_source(line)

    assert source.confidence == pytest.approx(0.5)


def test_empty_source_text_is_rejected() -> None:
    line = build_line(text="   ")

    with pytest.raises(
        ValueError,
        match="line text cannot be empty",
    ):
        build_transaction_source(line)


def test_missing_bounding_box_is_rejected() -> None:
    line = build_line()
    line.pop("bounding_box")

    with pytest.raises(
        ValueError,
        match="requires a bounding box",
    ):
        build_transaction_source(line)


def test_incomplete_bounding_box_is_rejected() -> None:
    line = build_line()
    line["bounding_box"] = {
        "x0": 10.0,
        "y0": 20.0,
    }

    with pytest.raises(
        ValueError,
        match="bounding box is missing",
    ):
        build_transaction_source(line)


def test_multi_line_sources_are_merged() -> None:
    first_line = build_line(
        text="10/12 Card Purchase",
        x0=20.0,
        y0=100.0,
        x1=250.0,
        y1=112.0,
        confidence=0.90,
    )

    second_line = build_line(
        text="Grocery Store 42.50 527.46",
        x0=35.0,
        y0=114.0,
        x1=500.0,
        y1=128.0,
        confidence=0.96,
    )

    source = merge_transaction_sources(
        [first_line, second_line]
    )

    assert source.source_text == (
        "10/12 Card Purchase "
        "Grocery Store 42.50 527.46"
    )

    assert source.confidence == pytest.approx(0.93)

    box = source.bounding_box

    assert box["x0"] == pytest.approx(20.0)
    assert box["y0"] == pytest.approx(100.0)
    assert box["x1"] == pytest.approx(500.0)
    assert box["y1"] == pytest.approx(128.0)


def test_merge_requires_at_least_one_valid_line() -> None:
    with pytest.raises(
        ValueError,
        match="At least one valid transaction line",
    ):
        merge_transaction_sources([])


def test_merge_rejects_multiple_pages() -> None:
    first_line = build_line(
        page_number=1
    )
    second_line = build_line(
        page_number=2
    )

    with pytest.raises(
        ValueError,
        match="must belong to one page",
    ):
        merge_transaction_sources(
            [first_line, second_line]
        )


def test_merge_rejects_different_coordinate_origins() -> None:
    first_line = build_line()
    second_line = build_line()

    second_box = dict(
        second_line["bounding_box"]
    )
    second_box["coordinate_origin"] = "bottom_left"
    second_line["bounding_box"] = second_box

    with pytest.raises(
        ValueError,
        match="one coordinate origin",
    ):
        merge_transaction_sources(
            [first_line, second_line]
        )


def test_merge_rejects_different_page_sizes() -> None:
    first_line = build_line()
    second_line = build_line()

    second_box = dict(
        second_line["bounding_box"]
    )
    second_box["page_width"] = 700.0
    second_line["bounding_box"] = second_box

    with pytest.raises(
        ValueError,
        match="one page size",
    ):
        merge_transaction_sources(
            [first_line, second_line]
        )


def test_source_serialization_preserves_values() -> None:
    result = build_transaction_source(
        build_line()
    ).as_dict()

    assert result["page_number"] == 1
    assert result["extraction_method"] == "ocr"
    assert result["confidence"] == pytest.approx(0.94)
    assert result["bounding_box"]["coordinate_origin"] == "top_left"
