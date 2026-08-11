from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fitz
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from experiments.generic_parser.parse_transactions import (
    parse_native_transactions,
    reconstruct_lines,
)
from experiments.native_pdf.extract_native_pdf import build_transaction
from experiments.ocr.normalize_ocr import normalize_ocr_document
from experiments.ocr.preprocess_page import (
    PreprocessingResult,
    preprocess_page,
)
from experiments.ocr.tesseract_engine import (
    OCRPageResult,
    detect_ocr_language,
    extract_words,
)


DEFAULT_RENDER_DPI = 300
DEFAULT_MAX_OCR_WORKERS = min(
    4,
    max(1, os.cpu_count() or 1),
)
SUPPORTED_IMAGE_SUFFIXES = frozenset({
    ".png",
    ".jpg",
    ".jpeg",
    ".tif",
    ".tiff",
})


OCR_PARSER_ID = "generic_ocr_parser"


def build_ocr_transaction(**kwargs: Any) -> dict[str, Any]:
    """
    Build a canonical transaction while preserving OCR provenance.

    The shared generic parser still uses the canonical transaction shape,
    but OCR-created rows must not be reported as native-text transactions.
    """
    transaction = build_transaction(**kwargs)
    transaction["extraction_method"] = "ocr"
    transaction["parser_id"] = OCR_PARSER_ID
    return transaction


@dataclass(frozen=True)
class RenderedPage:
    """A statement page represented as an image for OCR."""

    page_number: int
    pdf_width: float
    pdf_height: float
    render_dpi: int
    image_width: int
    image_height: int
    scale_x: float
    scale_y: float
    original_image: Image.Image
    preprocessing: PreprocessingResult

    def metadata(self) -> dict[str, Any]:
        """Return JSON-safe page-rendering metadata."""

        return {
            "page_number": self.page_number,
            "pdf_width": round(self.pdf_width, 3),
            "pdf_height": round(self.pdf_height, 3),
            "render_dpi": self.render_dpi,
            "image_width": self.image_width,
            "image_height": self.image_height,
            "scale_x": round(self.scale_x, 6),
            "scale_y": round(self.scale_y, 6),
            "preprocessing": self.preprocessing.metadata(),
        }


def _pixmap_to_pillow(
    pixmap: fitz.Pixmap,
) -> Image.Image:
    """Convert a PyMuPDF Pixmap into a Pillow RGB image."""

    if pixmap.alpha:
        mode = "RGBA"
    elif pixmap.n == 1:
        mode = "L"
    else:
        mode = "RGB"

    image = Image.frombytes(
        mode,
        (pixmap.width, pixmap.height),
        pixmap.samples,
    )

    if image.mode == "RGBA":
        background = Image.new(
            "RGB",
            image.size,
            "white",
        )
        background.paste(
            image,
            mask=image.getchannel("A"),
        )
        image = background
    elif image.mode != "RGB":
        image = image.convert("RGB")

    return image


def _normalize_pillow_image(image: Image.Image) -> Image.Image:
    """Normalize an input image to correctly oriented RGB on white."""

    oriented = ImageOps.exif_transpose(image)
    rgba = oriented.convert("RGBA")

    background = Image.new(
        "RGB",
        rgba.size,
        "white",
    )
    background.paste(
        rgba,
        mask=rgba.getchannel("A"),
    )
    return background


def _render_image_page(
    image: Image.Image,
    *,
    page_number: int,
    dpi: int = DEFAULT_RENDER_DPI,
    apply_preprocessing: bool = True,
) -> RenderedPage:
    """
    Convert one Pillow image into the RenderedPage geometry used by OCR.

    Image pixels are mapped into PDF-like point coordinates using the
    requested DPI. This keeps parser geometry and OCR bounding-box scaling
    consistent with PDF pages rendered at the same DPI.
    """

    if page_number < 1:
        raise ValueError("Image page number must be at least 1.")

    if dpi <= 0:
        raise ValueError("DPI must be greater than zero.")

    normalized_image = _normalize_pillow_image(image)
    image_width, image_height = normalized_image.size

    if image_width <= 0 or image_height <= 0:
        raise ValueError("Image page has invalid dimensions.")

    scale = dpi / 72.0
    logical_width = image_width / scale
    logical_height = image_height / scale

    if apply_preprocessing:
        preprocessing_result = preprocess_page(
            normalized_image,
            apply_denoising=False,
            apply_thresholding=True,
            apply_deskew=False,
        )
    else:
        raw_array = np.array(normalized_image)
        preprocessing_result = PreprocessingResult(
            image=raw_array,
            original_width=image_width,
            original_height=image_height,
            processed_width=image_width,
            processed_height=image_height,
            grayscale_applied=False,
            denoising_applied=False,
            thresholding_applied=False,
            deskew_angle=0.0,
        )

    return RenderedPage(
        page_number=page_number,
        pdf_width=logical_width,
        pdf_height=logical_height,
        render_dpi=dpi,
        image_width=image_width,
        image_height=image_height,
        scale_x=scale,
        scale_y=scale,
        original_image=normalized_image,
        preprocessing=preprocessing_result,
    )


def render_statement_image(
    image_path: str | Path,
    *,
    dpi: int = DEFAULT_RENDER_DPI,
    apply_preprocessing: bool = True,
) -> list[RenderedPage]:
    """
    Load a PNG/JPEG/TIFF statement image into OCR-ready pages.

    PNG and JPEG inputs produce one page. Multi-frame TIFF inputs produce
    one RenderedPage per frame, preserving one-based page numbering.
    """

    path = Path(image_path).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"Statement image does not exist: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Statement image path is not a file: {path}"
        )

    if path.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
        supported = ", ".join(sorted(SUPPORTED_IMAGE_SUFFIXES))
        raise ValueError(
            f"Unsupported statement image type: {path.suffix or '<none>'}. "
            f"Supported image types: {supported}."
        )

    rendered_pages: list[RenderedPage] = []

    try:
        with Image.open(path) as source_image:
            frame_count = int(
                getattr(source_image, "n_frames", 1)
            )

            if frame_count < 1:
                raise ValueError(
                    "The statement image contains no readable frames."
                )

            for frame_index in range(frame_count):
                source_image.seek(frame_index)
                frame = source_image.copy()

                rendered_pages.append(
                    _render_image_page(
                        frame,
                        page_number=frame_index + 1,
                        dpi=dpi,
                        apply_preprocessing=apply_preprocessing,
                    )
                )

    except (UnidentifiedImageError, OSError, EOFError) as error:
        raise ValueError(
            f"Unable to read statement image: {path}"
        ) from error

    return rendered_pages


def render_pdf_page(
    page: fitz.Page,
    *,
    dpi: int = DEFAULT_RENDER_DPI,
    apply_preprocessing: bool = True,
) -> RenderedPage:
    """
    Render one PDF page for OCR.

    The output preserves the conversion ratio between rendered-image pixels
    and PDF coordinates. That ratio is later used to convert Tesseract
    bounding boxes back into PDF-space coordinates.
    """

    if dpi <= 0:
        raise ValueError("DPI must be greater than zero.")

    page_rect = page.rect
    pdf_width = float(page_rect.width)
    pdf_height = float(page_rect.height)

    if pdf_width <= 0 or pdf_height <= 0:
        raise ValueError("PDF page has invalid dimensions.")

    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    pixmap = page.get_pixmap(
        matrix=matrix,
        alpha=False,
        colorspace=fitz.csRGB,
    )

    image = _pixmap_to_pillow(pixmap)

    image_width, image_height = image.size

    scale_x = image_width / pdf_width
    scale_y = image_height / pdf_height

    if apply_preprocessing:
        preprocessing_result = preprocess_page(
            image,
            apply_denoising=False,
            apply_thresholding=True,
            apply_deskew=False,
        )
    else:
        raw_array = np.array(image)

        preprocessing_result = PreprocessingResult(
            image=raw_array,
            original_width=image_width,
            original_height=image_height,
            processed_width=image_width,
            processed_height=image_height,
            grayscale_applied=False,
            denoising_applied=False,
            thresholding_applied=False,
            deskew_angle=0.0,
        )

    return RenderedPage(
        page_number=page.number + 1,
        pdf_width=pdf_width,
        pdf_height=pdf_height,
        render_dpi=dpi,
        image_width=image_width,
        image_height=image_height,
        scale_x=scale_x,
        scale_y=scale_y,
        original_image=image,
        preprocessing=preprocessing_result,
    )


def render_scanned_pdf(
    pdf_path: str | Path,
    *,
    page_numbers: list[int] | None = None,
    dpi: int = DEFAULT_RENDER_DPI,
    apply_preprocessing: bool = True,
) -> list[RenderedPage]:
    """
    Render selected pages from a scanned PDF.

    Page numbers are one-based. When page_numbers is None, every page is
    rendered.
    """

    path = Path(pdf_path).expanduser().resolve()

    if not path.exists():
        raise FileNotFoundError(
            f"PDF file does not exist: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"PDF path is not a file: {path}"
        )

    if path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    rendered_pages: list[RenderedPage] = []

    try:
        with fitz.open(path) as document:
            if document.needs_pass:
                raise ValueError(
                    "The PDF is password-protected and must be "
                    "unlocked first."
                )

            total_pages = document.page_count

            if total_pages == 0:
                raise ValueError(
                    "The PDF contains no pages."
                )

            if page_numbers is None:
                selected_pages = list(
                    range(1, total_pages + 1)
                )
            else:
                selected_pages = sorted(
                    set(page_numbers)
                )

                invalid_pages = [
                    number
                    for number in selected_pages
                    if number < 1 or number > total_pages
                ]

                if invalid_pages:
                    raise ValueError(
                        "Invalid page numbers: "
                        + ", ".join(
                            str(number)
                            for number in invalid_pages
                        )
                    )

            for page_number in selected_pages:
                page = document.load_page(
                    page_number - 1
                )

                rendered_pages.append(
                    render_pdf_page(
                        page,
                        dpi=dpi,
                        apply_preprocessing=apply_preprocessing,
                    )
                )

    except fitz.FileDataError as error:
        raise ValueError(
            f"Unable to read PDF file: {path}"
        ) from error

    return rendered_pages


@dataclass(frozen=True)
class ScannedPDFExtractionResult:
    """Complete OCR extraction result for a scanned statement input."""

    document_id: str
    statement_id: str
    account_id: str
    source_path: str
    page_count: int
    rendered_pages: tuple[RenderedPage, ...]
    ocr_results: tuple[OCRPageResult, ...]
    normalized_pages: tuple[dict[str, Any], ...]
    lines: tuple[dict[str, Any], ...]
    parser_result: dict[str, Any]
    language_detection: dict[str, Any]

    @property
    def word_count(self) -> int:
        """Return the total normalized OCR word count."""

        return sum(
            int(page.get("word_count", 0))
            for page in self.normalized_pages
        )

    @property
    def transaction_count(self) -> int:
        """Return the parsed transaction count."""

        return len(
            self.parser_result.get(
                "transactions",
                [],
            )
        )

    @property
    def average_ocr_confidence(self) -> float:
        """Return average confidence across normalized OCR words."""

        word_confidences = [
            float(word.get("ocr_confidence", 0.0))
            for page in self.normalized_pages
            for word in page.get("words", [])
        ]

        if not word_confidences:
            return 0.0

        return sum(word_confidences) / len(
            word_confidences
        )

    def summary(self) -> dict[str, Any]:
        """Return a safe OCR-extraction summary."""

        return {
            "document_id": self.document_id,
            "statement_id": self.statement_id,
            "account_id": self.account_id,
            "source_path": self.source_path,
            "extraction_method": "ocr",
            "page_count": self.page_count,
            "word_count": self.word_count,
            "visual_line_count": len(self.lines),
            "average_ocr_confidence": round(
                self.average_ocr_confidence,
                4,
            ),
            "transaction_header_found": (
                self.parser_result.get("header")
                is not None
            ),
            "transaction_count": self.transaction_count,
            "language_detection": self.language_detection,
            "warnings": self.parser_result.get(
                "warnings",
                [],
            ),
        }


def run_ocr_on_rendered_pages(
    rendered_pages: list[RenderedPage],
    *,
    source_path: str | Path,
    language: str = "auto",
    latin_language_hint: str = "eng",
    page_segmentation_mode: int = 11,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    document_id: str | None = None,
    statement_id: str | None = None,
    account_id: str | None = None,
    max_ocr_workers: int = DEFAULT_MAX_OCR_WORKERS,
) -> ScannedPDFExtractionResult:
    """
    Run the shared OCR, normalization, and transaction-parser stages.

    Callers provide RenderedPage objects from either PDF rendering or direct
    image loading. The downstream OCR and parser behavior is identical.
    """

    if max_ocr_workers < 1:
        raise ValueError(
            "max_ocr_workers must be at least 1."
        )

    if not rendered_pages:
        raise ValueError(
            "No rendered statement pages were provided for OCR."
        )

    source = Path(source_path).expanduser().resolve()

    resolved_document_id = (
        document_id or f"doc_{uuid.uuid4().hex}"
    )
    resolved_statement_id = (
        statement_id or f"stmt_{uuid.uuid4().hex}"
    )
    resolved_account_id = (
        account_id or f"acct_{uuid.uuid4().hex}"
    )

    if language.strip().lower() == "auto":
        language_detection = detect_ocr_language(
            np.array(rendered_pages[0].original_image),
            latin_language_hint=latin_language_hint,
        )
        resolved_language = str(
            language_detection["resolved_language"]
        )
    else:
        language_detection = {
            "script": "manual",
            "script_confidence": None,
            "orientation": None,
            "orientation_confidence": None,
            "requested_language": language,
            "resolved_language": language,
            "fallback_used": False,
            "missing_languages": [],
        }
        resolved_language = language

    def _ocr_score(result: OCRPageResult) -> float:
        """Score an OCR attempt using word coverage and confidence."""
        return result.word_count * max(
            result.average_confidence,
            0.01,
        )

    def run_page_ocr(
        rendered_page: RenderedPage,
    ) -> OCRPageResult:
        """
        Run adaptive OCR and keep the stronger page result.

        Clean statement pages often work best on the original RGB image with
        sparse-text PSM 11. Thresholded preprocessing remains available as a
        fallback for noisy or low-contrast scans and photographs.
        """

        original_result = extract_words(
            np.array(rendered_page.original_image),
            page_number=rendered_page.page_number,
            language=resolved_language,
            page_segmentation_mode=11,
            minimum_confidence=minimum_ocr_confidence,
        )

        processed_result = extract_words(
            rendered_page.preprocessing.image,
            page_number=rendered_page.page_number,
            language=resolved_language,
            page_segmentation_mode=page_segmentation_mode,
            minimum_confidence=minimum_ocr_confidence,
        )

        if _ocr_score(original_result) >= _ocr_score(processed_result):
            return original_result

        return processed_result

    worker_count = min(
        max_ocr_workers,
        max(1, len(rendered_pages)),
    )

    if worker_count == 1:
        ocr_results = [
            run_page_ocr(rendered_page)
            for rendered_page in rendered_pages
        ]
    else:
        with ThreadPoolExecutor(
            max_workers=worker_count,
            thread_name_prefix="statement-ocr",
        ) as executor:
            ocr_results = list(
                executor.map(
                    run_page_ocr,
                    rendered_pages,
                )
            )

    normalized_pages = normalize_ocr_document(
        rendered_pages,
        ocr_results,
    )

    lines = reconstruct_lines(
        normalized_pages,
        y_tolerance=4.0,
    )

    parser_result = parse_native_transactions(
        normalized_pages,
        build_ocr_transaction,
        document_id=resolved_document_id,
        statement_id=resolved_statement_id,
        account_id=resolved_account_id,
        currency=currency,
    )

    return ScannedPDFExtractionResult(
        document_id=resolved_document_id,
        statement_id=resolved_statement_id,
        account_id=resolved_account_id,
        source_path=str(source),
        page_count=len(rendered_pages),
        rendered_pages=tuple(rendered_pages),
        ocr_results=tuple(ocr_results),
        normalized_pages=tuple(normalized_pages),
        lines=tuple(lines),
        parser_result=parser_result,
        language_detection=language_detection,
    )


def extract_scanned_pdf(
    pdf_path: str | Path,
    *,
    page_numbers: list[int] | None = None,
    dpi: int = DEFAULT_RENDER_DPI,
    language: str = "auto",
    latin_language_hint: str = "eng",
    page_segmentation_mode: int = 11,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    document_id: str | None = None,
    statement_id: str | None = None,
    account_id: str | None = None,
    max_ocr_workers: int = DEFAULT_MAX_OCR_WORKERS,
) -> ScannedPDFExtractionResult:
    """
    Run the complete local OCR pipeline on a scanned PDF.

    PDF-specific rendering happens first. The rendered pages are then passed
    through the same OCR, normalization, and generic parser stages used by
    direct image inputs.
    """

    path = Path(pdf_path).expanduser().resolve()

    rendered_pages = render_scanned_pdf(
        path,
        page_numbers=page_numbers,
        dpi=dpi,
        apply_preprocessing=True,
    )

    if not rendered_pages:
        raise ValueError(
            "No PDF pages were rendered for OCR."
        )

    return run_ocr_on_rendered_pages(
        rendered_pages,
        source_path=path,
        language=language,
        latin_language_hint=latin_language_hint,
        page_segmentation_mode=page_segmentation_mode,
        minimum_ocr_confidence=minimum_ocr_confidence,
        currency=currency,
        document_id=document_id,
        statement_id=statement_id,
        account_id=account_id,
        max_ocr_workers=max_ocr_workers,
    )


def extract_statement_image(
    image_path: str | Path,
    *,
    dpi: int = DEFAULT_RENDER_DPI,
    language: str = "auto",
    latin_language_hint: str = "eng",
    page_segmentation_mode: int = 11,
    minimum_ocr_confidence: float = 0.20,
    currency: str | None = None,
    document_id: str | None = None,
    statement_id: str | None = None,
    account_id: str | None = None,
    max_ocr_workers: int = DEFAULT_MAX_OCR_WORKERS,
) -> ScannedPDFExtractionResult:
    """
    Run the complete local OCR pipeline on a statement image.

    Supported inputs are PNG, JPEG, and TIFF. Multi-frame TIFF files are
    treated as multi-page statements. Image pages are converted to the same
    RenderedPage representation used by scanned PDFs before OCR begins.
    """

    path = Path(image_path).expanduser().resolve()

    rendered_pages = render_statement_image(
        path,
        dpi=dpi,
        apply_preprocessing=True,
    )

    if not rendered_pages:
        raise ValueError(
            "No image pages were loaded for OCR."
        )

    return run_ocr_on_rendered_pages(
        rendered_pages,
        source_path=path,
        language=language,
        latin_language_hint=latin_language_hint,
        page_segmentation_mode=page_segmentation_mode,
        minimum_ocr_confidence=minimum_ocr_confidence,
        currency=currency,
        document_id=document_id,
        statement_id=statement_id,
        account_id=account_id,
        max_ocr_workers=max_ocr_workers,
    )
