from __future__ import annotations

from pathlib import Path

import fitz
import numpy as np
import pytest
from PIL import Image, ImageDraw

from experiments.ocr.extract_scanned_pdf import (
    RenderedPage,
    render_scanned_pdf,
)
from experiments.ocr.normalize_ocr import (
    normalize_ocr_document,
    pixel_box_to_pdf_box,
)
from experiments.ocr.preprocess_page import PreprocessingResult
from experiments.ocr.tesseract_engine import (
    OCRPageResult,
    OCRWord,
    extract_words,
    verify_tesseract,
)


def create_synthetic_scanned_pdf(output_path: Path) -> Path:
    """
    Create an image-only PDF that resembles a simple bank-statement table.

    The PDF intentionally contains no native text layer.
    """
    image = Image.new(
        "RGB",
        (1654, 2339),
        "white",
    )

    draw = ImageDraw.Draw(image)

    draw.text(
        (100, 100),
        "SYNTHETIC BANK STATEMENT",
        fill="black",
    )

    draw.text(
        (100, 250),
        "Date Description Debit Credit Balance",
        fill="black",
    )

    draw.text(
        (100, 350),
        "01/07/2026 Opening Balance 0.00 1000.00",
        fill="black",
    )

    draw.text(
        (100, 450),
        "02/07/2026 Grocery Store 125.00 875.00",
        fill="black",
    )

    draw.text(
        (100, 550),
        "03/07/2026 Salary Payment 500.00 1375.00",
        fill="black",
    )

    temporary_image = output_path.with_suffix(".png")
    image.save(temporary_image)

    document = fitz.open()
    page = document.new_page(
        width=595,
        height=842,
    )

    page.insert_image(
        page.rect,
        filename=str(temporary_image),
    )

    document.save(output_path)
    document.close()

    temporary_image.unlink(missing_ok=True)

    return output_path


def tesseract_is_available() -> bool:
    """Return True when the local Tesseract executable can be called."""
    try:
        verify_tesseract()
    except RuntimeError:
        return False

    return True


def test_render_scanned_pdf_page(tmp_path: Path) -> None:
    pdf_path = create_synthetic_scanned_pdf(
        tmp_path / "synthetic_statement.pdf"
    )

    pages = render_scanned_pdf(
        pdf_path,
        dpi=300,
    )

    assert len(pages) == 1

    page = pages[0]

    assert page.page_number == 1
    assert page.pdf_width > 0
    assert page.pdf_height > 0
    assert page.image_width > page.pdf_width
    assert page.image_height > page.pdf_height
    assert page.scale_x > 1.0
    assert page.scale_y > 1.0

    processed_image = page.preprocessing.image

    assert isinstance(processed_image, np.ndarray)
    assert processed_image.size > 0
    assert processed_image.shape[0] == page.image_height
    assert processed_image.shape[1] == page.image_width


def test_pixel_box_conversion_stays_inside_pdf_page() -> None:
    original_image = Image.new(
        "RGB",
        (1200, 1600),
        "white",
    )

    processed_image = np.full(
        (1600, 1200),
        255,
        dtype=np.uint8,
    )

    preprocessing = PreprocessingResult(
        image=processed_image,
        original_width=1200,
        original_height=1600,
        processed_width=1200,
        processed_height=1600,
        grayscale_applied=True,
        denoising_applied=True,
        thresholding_applied=True,
        deskew_angle=0.0,
    )

    rendered_page = RenderedPage(
        page_number=1,
        pdf_width=600.0,
        pdf_height=800.0,
        render_dpi=144,
        image_width=1200,
        image_height=1600,
        scale_x=2.0,
        scale_y=2.0,
        original_image=original_image,
        preprocessing=preprocessing,
    )

    word = OCRWord(
        text="Balance",
        confidence=0.95,
        left=200,
        top=400,
        width=300,
        height=100,
        block_number=1,
        paragraph_number=1,
        line_number=1,
        word_number=1,
    )

    bounding_box = pixel_box_to_pdf_box(
        word,
        rendered_page,
    )

    assert bounding_box.x0 == pytest.approx(100.0)
    assert bounding_box.y0 == pytest.approx(200.0)
    assert bounding_box.x1 == pytest.approx(250.0)
    assert bounding_box.y1 == pytest.approx(250.0)

    assert 0 <= bounding_box.x0 <= bounding_box.x1 <= 600.0
    assert 0 <= bounding_box.y0 <= bounding_box.y1 <= 800.0


def test_normalize_ocr_document_preserves_metadata() -> None:
    original_image = Image.new(
        "RGB",
        (1200, 1600),
        "white",
    )

    preprocessing = PreprocessingResult(
        image=np.full(
            (1600, 1200),
            255,
            dtype=np.uint8,
        ),
        original_width=1200,
        original_height=1600,
        processed_width=1200,
        processed_height=1600,
        grayscale_applied=True,
        denoising_applied=False,
        thresholding_applied=True,
        deskew_angle=0.0,
    )

    rendered_page = RenderedPage(
        page_number=1,
        pdf_width=600.0,
        pdf_height=800.0,
        render_dpi=144,
        image_width=1200,
        image_height=1600,
        scale_x=2.0,
        scale_y=2.0,
        original_image=original_image,
        preprocessing=preprocessing,
    )

    ocr_word = OCRWord(
        text="Transaction",
        confidence=0.92,
        left=100,
        top=200,
        width=240,
        height=60,
        block_number=1,
        paragraph_number=1,
        line_number=1,
        word_number=1,
    )

    ocr_result = OCRPageResult(
        page_number=1,
        image_width=1200,
        image_height=1600,
        language="eng",
        requested_language="eng",
        fallback_used=False,
        page_segmentation_mode=6,
        words=(ocr_word,),
    )

    normalized_pages = normalize_ocr_document(
        [rendered_page],
        [ocr_result],
    )

    assert len(normalized_pages) == 1

    normalized_page = normalized_pages[0]

    assert normalized_page["page_number"] == 1
    assert normalized_page["extraction_method"] == "ocr"
    assert normalized_page["ocr_required"] is True
    assert normalized_page["word_count"] == 1

    normalized_word = normalized_page["words"][0]

    assert normalized_word["text"] == "Transaction"
    assert normalized_word["page_number"] == 1
    assert normalized_word["extraction_method"] == "ocr"
    assert normalized_word["ocr_confidence"] == pytest.approx(0.92)
    assert normalized_word["needs_review"] is False


@pytest.mark.skipif(
    not tesseract_is_available(),
    reason="Tesseract is not installed or is unavailable.",
)
def test_tesseract_extracts_words_from_scanned_pdf(
    tmp_path: Path,
) -> None:
    pdf_path = create_synthetic_scanned_pdf(
        tmp_path / "synthetic_ocr_statement.pdf"
    )

    pages = render_scanned_pdf(
        pdf_path,
        dpi=300,
    )

    assert len(pages) == 1

    result = extract_words(
        pages[0].preprocessing.image,
        page_number=1,
        page_segmentation_mode=6,
        minimum_confidence=0.0,
    )

    assert result.page_number == 1
    assert result.word_count > 0
    assert result.average_confidence >= 0.0

    assert all(word.text.strip() for word in result.words)
    assert all(0.0 <= word.confidence <= 1.0 for word in result.words)
    assert all(word.width > 0 for word in result.words)
    assert all(word.height > 0 for word in result.words)

    extracted_text = result.text.lower()

    assert any(
        expected_word in extracted_text
        for expected_word in {
            "statement",
            "date",
            "balance",
            "description",
        }
    )
