from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from PIL import Image, UnidentifiedImageError

from experiments.native_pdf.extract_native_pdf import (
    inspect_pdf,
)
from experiments.ocr.extract_scanned_pdf import (
    SUPPORTED_IMAGE_SUFFIXES,
)


ExtractionRoute = Literal[
    "native_text",
    "ocr",
    "mixed",
]

SUPPORTED_STATEMENT_SUFFIXES = frozenset(
    {".pdf", *SUPPORTED_IMAGE_SUFFIXES}
)


@dataclass(frozen=True)
class ExtractionRoutingDecision:
    route: ExtractionRoute
    reason: str
    page_count: int
    native_text_pages: int
    ocr_candidate_pages: int
    document_word_count: int

    def __post_init__(self) -> None:
        if self.route not in {
            "native_text",
            "ocr",
            "mixed",
        }:
            raise ValueError(
                "route must be native_text, ocr, or mixed."
            )

        if not self.reason.strip():
            raise ValueError(
                "reason cannot be empty."
            )

        numeric_fields = {
            "page_count": self.page_count,
            "native_text_pages": self.native_text_pages,
            "ocr_candidate_pages": self.ocr_candidate_pages,
            "document_word_count": self.document_word_count,
        }

        for field_name, value in numeric_fields.items():
            if value < 0:
                raise ValueError(
                    f"{field_name} cannot be negative."
                )

    def as_dict(self) -> dict[str, Any]:
        return {
            "route": self.route,
            "reason": self.reason,
            "page_count": self.page_count,
            "native_text_pages": self.native_text_pages,
            "ocr_candidate_pages": self.ocr_candidate_pages,
            "document_word_count": self.document_word_count,
        }


def determine_extraction_route(
    inspection: dict[str, Any],
) -> ExtractionRoutingDecision:
    """
    Select native extraction, OCR, or a mixed strategy from PDF evidence.
    """

    if not isinstance(inspection, dict):
        raise TypeError(
            "inspection must be a dictionary."
        )

    pages = inspection.get("pages", [])

    if not isinstance(pages, list):
        raise ValueError(
            "inspection pages must be a list."
        )

    page_count = len(pages)
    native_text_pages = int(
        inspection.get("native_text_pages", 0)
    )
    ocr_candidate_pages = int(
        inspection.get("ocr_candidate_pages", 0)
    )
    document_word_count = int(
        inspection.get("document_word_count", 0)
    )
    native_text_available = bool(
        inspection.get("native_text_available", False)
    )
    ocr_required = bool(
        inspection.get("ocr_required", False)
    )
    ocr_reason = str(
        inspection.get("ocr_reason")
        or "pdf_inspection_result"
    )

    if (
        native_text_pages > 0
        and ocr_candidate_pages > 0
    ):
        return ExtractionRoutingDecision(
            route="mixed",
            reason=(
                "document_contains_native_and_ocr_candidate_pages"
            ),
            page_count=page_count,
            native_text_pages=native_text_pages,
            ocr_candidate_pages=ocr_candidate_pages,
            document_word_count=document_word_count,
        )

    if (
        native_text_available
        and not ocr_required
        and native_text_pages > 0
    ):
        return ExtractionRoutingDecision(
            route="native_text",
            reason="sufficient_embedded_text_available",
            page_count=page_count,
            native_text_pages=native_text_pages,
            ocr_candidate_pages=ocr_candidate_pages,
            document_word_count=document_word_count,
        )

    return ExtractionRoutingDecision(
        route="ocr",
        reason=ocr_reason,
        page_count=page_count,
        native_text_pages=native_text_pages,
        ocr_candidate_pages=ocr_candidate_pages,
        document_word_count=document_word_count,
    )


def _image_page_count(
    image_path: Path,
) -> int:
    """
    Return the number of logical pages in a supported statement image.

    PNG and JPEG inputs normally contain one page. Multi-frame TIFF inputs
    expose one logical page per frame.
    """

    try:
        with Image.open(image_path) as image:
            page_count = int(
                getattr(image, "n_frames", 1)
            )

    except (
        UnidentifiedImageError,
        OSError,
        EOFError,
    ) as error:
        raise ValueError(
            f"Unable to read statement image: {image_path}"
        ) from error

    if page_count < 1:
        raise ValueError(
            "The statement image contains no readable frames."
        )

    return page_count


def route_statement_extraction(
    pdf_path: str | Path,
) -> ExtractionRoutingDecision:
    """
    Route a statement input to native text, OCR, or mixed extraction.

    PDF inputs are inspected using the existing native-PDF inspection path.
    Supported image inputs bypass ``inspect_pdf`` entirely and route directly
    to OCR. Multi-frame TIFF images are represented as multi-page OCR inputs.
    """

    path = Path(pdf_path).expanduser().resolve()
    suffix = path.suffix.lower()

    if not path.exists():
        if suffix == ".pdf":
            raise FileNotFoundError(
                f"Statement PDF not found: {path}"
            )

        if suffix in SUPPORTED_IMAGE_SUFFIXES:
            raise FileNotFoundError(
                f"Statement image not found: {path}"
            )

        raise FileNotFoundError(
            f"Statement input not found: {path}"
        )

    if not path.is_file():
        raise ValueError(
            f"Statement input is not a file: {path}"
        )

    if suffix == ".pdf":
        inspection = inspect_pdf(path)
        return determine_extraction_route(
            inspection
        )

    if suffix in SUPPORTED_IMAGE_SUFFIXES:
        page_count = _image_page_count(path)

        return ExtractionRoutingDecision(
            route="ocr",
            reason="image_input_requires_ocr",
            page_count=page_count,
            native_text_pages=0,
            ocr_candidate_pages=page_count,
            document_word_count=0,
        )

    supported_images = ", ".join(
        sorted(SUPPORTED_IMAGE_SUFFIXES)
    )
    raise ValueError(
        "The statement input must be a PDF or supported image file "
        f"({supported_images}). "
        f"Received: {suffix or '<none>'}."
    )
