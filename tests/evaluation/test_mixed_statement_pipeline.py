from __future__ import annotations

import importlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from experiments.pipeline.extract_mixed_statement import (
    extract_mixed_statement,
    merge_extracted_pages,
)


mixed_module = importlib.import_module(
    "experiments.pipeline.extract_mixed_statement"
)


def make_word(
    text: str,
    *,
    x0: float,
    y0: float,
) -> dict:
    return {
        "text": text,
        "block_number": 0,
        "line_number": 0,
        "word_number": 0,
        "bounding_box": {
            "x0": x0,
            "y0": y0,
            "x1": x0 + 20.0,
            "y1": y0 + 10.0,
            "page_width": 600.0,
            "page_height": 800.0,
            "coordinate_origin": "top_left",
        },
    }


def make_page(
    page_number: int,
    *,
    method: str,
) -> dict:
    return {
        "page_number": page_number,
        "width": 600.0,
        "height": 800.0,
        "rotation": 0,
        "native_text_available": (
            method == "native_text"
        ),
        "ocr_required": method == "ocr",
        "extraction_method": method,
        "word_count": 1,
        "words": [
            make_word(
                f"PAGE{page_number}",
                x0=10.0,
                y0=10.0,
            )
        ],
    }


def test_merge_preserves_page_order() -> None:
    merged = merge_extracted_pages(
        [
            make_page(
                1,
                method="native_text",
            ),
            make_page(
                3,
                method="native_text",
            ),
        ],
        [
            make_page(
                2,
                method="ocr",
            )
        ],
    )

    assert [
        page["page_number"]
        for page in merged
    ] == [1, 2, 3]


def test_merge_preserves_extraction_methods() -> None:
    merged = merge_extracted_pages(
        [
            make_page(
                1,
                method="native_text",
            )
        ],
        [
            make_page(
                2,
                method="ocr",
            )
        ],
    )

    assert (
        merged[0]["extraction_method"]
        == "native_text"
    )
    assert merged[1]["extraction_method"] == "ocr"


def test_merge_rejects_duplicate_page_numbers() -> None:
    with pytest.raises(
        ValueError,
        match="Duplicate page numbers",
    ):
        merge_extracted_pages(
            [
                make_page(
                    1,
                    method="native_text",
                )
            ],
            [
                make_page(
                    1,
                    method="ocr",
                )
            ],
        )


def test_missing_pdf_is_rejected(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="Statement PDF not found",
    ):
        extract_mixed_statement(
            tmp_path / "missing.pdf"
        )


def test_non_pdf_is_rejected(
    tmp_path: Path,
) -> None:
    path = tmp_path / "statement.txt"
    path.write_text(
        "x",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="must be a PDF",
    ):
        extract_mixed_statement(path)


def test_mixed_extractor_calls_ocr_only_for_required_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "mixed.pdf"
    path.write_bytes(b"%PDF-1.4\n")

    native_page = make_page(
        1,
        method="native_text",
    )
    ocr_page = make_page(
        2,
        method="ocr",
    )

    monkeypatch.setattr(
        mixed_module,
        "inspect_pdf",
        lambda path: {
            "pages": [
                native_page,
                {
                    **ocr_page,
                    "native_text_available": False,
                    "ocr_required": True,
                },
            ]
        },
    )

    captured: dict = {}

    def fake_extract(
        path: Path,
        **kwargs,
    ) -> SimpleNamespace:
        captured["page_numbers"] = kwargs[
            "page_numbers"
        ]

        return SimpleNamespace(
            normalized_pages=(ocr_page,),
        )

    monkeypatch.setattr(
        mixed_module,
        "extract_scanned_pdf",
        fake_extract,
    )

    monkeypatch.setattr(
        mixed_module,
        "parse_native_transactions",
        lambda *args, **kwargs: {
            "transactions": [],
            "warnings": [],
        },
    )

    result = extract_mixed_statement(path)

    assert captured["page_numbers"] == [2]
    assert result.native_page_numbers == (1,)
    assert result.ocr_page_numbers == (2,)


def test_mixed_extractor_merges_all_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "mixed.pdf"
    path.write_bytes(b"%PDF-1.4\n")

    native_page = make_page(
        1,
        method="native_text",
    )
    ocr_page = make_page(
        2,
        method="ocr",
    )

    monkeypatch.setattr(
        mixed_module,
        "inspect_pdf",
        lambda path: {
            "pages": [
                native_page,
                {
                    **ocr_page,
                    "native_text_available": False,
                    "ocr_required": True,
                },
            ]
        },
    )

    monkeypatch.setattr(
        mixed_module,
        "extract_scanned_pdf",
        lambda *args, **kwargs: SimpleNamespace(
            normalized_pages=(ocr_page,),
        ),
    )

    monkeypatch.setattr(
        mixed_module,
        "parse_native_transactions",
        lambda *args, **kwargs: {
            "transactions": [],
            "warnings": [],
        },
    )

    result = extract_mixed_statement(path)

    assert result.page_count == 2

    assert [
        page["page_number"]
        for page in result.pages
    ] == [1, 2]


def test_mixed_result_serializes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "mixed.pdf"
    path.write_bytes(b"%PDF-1.4\n")

    native_page = make_page(
        1,
        method="native_text",
    )

    monkeypatch.setattr(
        mixed_module,
        "inspect_pdf",
        lambda path: {
            "pages": [native_page]
        },
    )

    monkeypatch.setattr(
        mixed_module,
        "parse_native_transactions",
        lambda *args, **kwargs: {
            "transactions": [],
            "warnings": [],
        },
    )

    result = extract_mixed_statement(path)
    payload = result.as_dict()

    assert payload["page_count"] == 1
    assert payload["native_page_numbers"] == [1]
    assert payload["ocr_page_numbers"] == []


def test_native_only_document_skips_ocr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "native.pdf"
    path.write_bytes(b"%PDF-1.4\n")

    native_page = make_page(
        1,
        method="native_text",
    )

    monkeypatch.setattr(
        mixed_module,
        "inspect_pdf",
        lambda path: {
            "pages": [native_page]
        },
    )

    def fail_ocr(*args, **kwargs):
        raise AssertionError(
            "OCR should not be called."
        )

    monkeypatch.setattr(
        mixed_module,
        "extract_scanned_pdf",
        fail_ocr,
    )

    monkeypatch.setattr(
        mixed_module,
        "parse_native_transactions",
        lambda *args, **kwargs: {
            "transactions": [],
            "warnings": [],
        },
    )

    result = extract_mixed_statement(path)

    assert result.native_page_numbers == (1,)
    assert result.ocr_page_numbers == ()


def test_ocr_only_document_contains_no_native_pages(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "ocr.pdf"
    path.write_bytes(b"%PDF-1.4\n")

    ocr_page = make_page(
        1,
        method="ocr",
    )

    monkeypatch.setattr(
        mixed_module,
        "inspect_pdf",
        lambda path: {
            "pages": [
                {
                    **ocr_page,
                    "native_text_available": False,
                    "ocr_required": True,
                }
            ]
        },
    )

    monkeypatch.setattr(
        mixed_module,
        "extract_scanned_pdf",
        lambda *args, **kwargs: SimpleNamespace(
            normalized_pages=(ocr_page,),
        ),
    )

    monkeypatch.setattr(
        mixed_module,
        "parse_native_transactions",
        lambda *args, **kwargs: {
            "transactions": [],
            "warnings": [],
        },
    )

    result = extract_mixed_statement(path)

    assert result.native_page_numbers == ()
    assert result.ocr_page_numbers == (1,)
