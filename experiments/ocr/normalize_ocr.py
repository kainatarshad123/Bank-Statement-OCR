from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from typing import TYPE_CHECKING, Any, Protocol

from experiments.ocr.tesseract_engine import OCRPageResult, OCRWord

if TYPE_CHECKING:
    from experiments.ocr.extract_scanned_pdf import RenderedPage

class RenderedPageLike(Protocol):
    """Minimum rendered-page interface required for OCR normalization."""

    page_number: int
    pdf_width: float
    pdf_height: float
    image_width: int
    image_height: int
    scale_x: float
    scale_y: float

@dataclass(frozen=True)
class PDFBoundingBox:
    """A bounding box expressed in PDF page coordinates."""

    x0: float
    y0: float
    x1: float
    y1: float
    page_width: float
    page_height: float
    coordinate_origin: str = "top_left"

    def as_dict(self) -> dict[str, Any]:
        return {
            "x0": round(self.x0, 3),
            "y0": round(self.y0, 3),
            "x1": round(self.x1, 3),
            "y1": round(self.y1, 3),
            "page_width": round(self.page_width, 3),
            "page_height": round(self.page_height, 3),
            "coordinate_origin": self.coordinate_origin,
        }


def pixel_box_to_pdf_box(
    word: OCRWord,
    rendered_page: RenderedPageLike,
) -> PDFBoundingBox:
    """
    Convert one Tesseract pixel bounding box into PDF coordinates.

    Tesseract coordinates use the top-left corner of the rendered image.
    PyMuPDF word coordinates also use a top-left origin, so only scale
    conversion and boundary clamping are required.
    """
    if rendered_page.scale_x <= 0 or rendered_page.scale_y <= 0:
        raise ValueError("Rendered-page scale values must be positive.")

    x0 = word.left / rendered_page.scale_x
    y0 = word.top / rendered_page.scale_y
    x1 = word.right / rendered_page.scale_x
    y1 = word.bottom / rendered_page.scale_y

    x0 = max(0.0, min(x0, rendered_page.pdf_width))
    y0 = max(0.0, min(y0, rendered_page.pdf_height))
    x1 = max(x0, min(x1, rendered_page.pdf_width))
    y1 = max(y0, min(y1, rendered_page.pdf_height))

    return PDFBoundingBox(
        x0=x0,
        y0=y0,
        x1=x1,
        y1=y1,
        page_width=rendered_page.pdf_width,
        page_height=rendered_page.pdf_height,
    )


def normalize_ocr_word(
    word: OCRWord,
    rendered_page: RenderedPageLike,
) -> dict[str, Any]:
    """
    Convert one OCRWord into the common word schema used by the parser.
    """
    bounding_box = pixel_box_to_pdf_box(
        word,
        rendered_page,
    )

    return {
        "text": word.text,
        "page_number": rendered_page.page_number,
        "block_number": word.block_number,
        "paragraph_number": word.paragraph_number,
        "line_number": word.line_number,
        "word_number": word.word_number,
        "bounding_box": bounding_box.as_dict(),
        "extraction_method": "ocr",
        "ocr_confidence": round(word.confidence, 4),
        "parser_confidence": None,
        "needs_review": word.confidence < 0.70,
    }


def normalize_ocr_page(
    rendered_page: RenderedPageLike,
    ocr_result: OCRPageResult,
) -> dict[str, Any]:
    """
    Convert one rendered OCR page into the same page structure consumed by
    reconstruct_lines() and parse_native_transactions().
    """
    if rendered_page.page_number != ocr_result.page_number:
        raise ValueError(
            "Rendered-page number does not match OCR-result page number."
        )

    if rendered_page.image_width != ocr_result.image_width:
        raise ValueError(
            "Rendered-page width does not match OCR-result width."
        )

    if rendered_page.image_height != ocr_result.image_height:
        raise ValueError(
            "Rendered-page height does not match OCR-result height."
        )

    normalized_words = [
        normalize_ocr_word(word, rendered_page)
        for word in ocr_result.words
    ]

    return {
        "page_number": rendered_page.page_number,
        "width": round(rendered_page.pdf_width, 3),
        "height": round(rendered_page.pdf_height, 3),
        "rotation": 0,
        "native_text_available": False,
        "ocr_required": True,
        "extraction_method": "ocr",
        "word_count": len(normalized_words),
        "ocr_average_confidence": round(
            ocr_result.average_confidence,
            4,
        ),
        "words": normalized_words,
    }


def normalize_ocr_document(
    rendered_pages: list[RenderedPageLike],
    ocr_results: list[OCRPageResult],
) -> list[dict[str, Any]]:
    """
    Normalize all OCR pages into parser-compatible page dictionaries.
    """
    if len(rendered_pages) != len(ocr_results):
        raise ValueError(
            "Rendered-page count does not match OCR-result count."
        )

    rendered_by_number = {
        page.page_number: page
        for page in rendered_pages
    }

    ocr_by_number = {
        result.page_number: result
        for result in ocr_results
    }

    if set(rendered_by_number) != set(ocr_by_number):
        raise ValueError(
            "Rendered pages and OCR results contain different page numbers."
        )

    normalized_pages: list[dict[str, Any]] = []

    for page_number in sorted(rendered_by_number):
        normalized_pages.append(
            normalize_ocr_page(
                rendered_by_number[page_number],
                ocr_by_number[page_number],
            )
        )

    return normalized_pages