from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pytesseract
from pytesseract import Output


DEFAULT_TESSERACT_PATH = Path(
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)

DEFAULT_OCR_LANGUAGE = "eng"

SUPPORTED_OCR_LANGUAGES: dict[str, str] = {
    "eng": "English",
    "fra": "French",
    "deu": "German",
    "ita": "Italian",
    "rus": "Russian",
    "chi_sim": "Simplified Chinese",
    "chi_tra": "Traditional Chinese",
    "jpn": "Japanese",
    "kor": "Korean",
}

LANGUAGE_ALIASES: dict[str, str] = {
    "en": "eng",
    "english": "eng",
    "fr": "fra",
    "french": "fra",
    "de": "deu",
    "german": "deu",
    "it": "ita",
    "italian": "ita",
    "ru": "rus",
    "russian": "rus",
    "zh": "chi_sim",
    "zh-cn": "chi_sim",
    "simplified_chinese": "chi_sim",
    "simplified chinese": "chi_sim",
    "zh-tw": "chi_tra",
    "traditional_chinese": "chi_tra",
    "traditional chinese": "chi_tra",
    "taiwanese": "chi_tra",
    "ja": "jpn",
    "japanese": "jpn",
    "ko": "kor",
    "korean": "kor",
}



SCRIPT_TO_OCR_LANGUAGE: dict[str, str] = {
    "Latin": "eng",
    "Cyrillic": "rus+eng",
    "Han": "chi_sim+eng",
    "Japanese": "jpn+eng",
    "Hangul": "kor+eng",
    "Korean": "kor+eng",
}


@dataclass(frozen=True)
class OCRWord:
    """One word detected by Tesseract."""

    text: str
    confidence: float
    left: int
    top: int
    width: int
    height: int
    block_number: int
    paragraph_number: int
    line_number: int
    word_number: int

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    def as_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "confidence": round(self.confidence, 4),
            "left": self.left,
            "top": self.top,
            "width": self.width,
            "height": self.height,
            "right": self.right,
            "bottom": self.bottom,
            "block_number": self.block_number,
            "paragraph_number": self.paragraph_number,
            "line_number": self.line_number,
            "word_number": self.word_number,
        }


@dataclass(frozen=True)
class OCRPageResult:
    """OCR output for one rendered page."""

    page_number: int
    image_width: int
    image_height: int
    language: str
    requested_language: str
    fallback_used: bool
    page_segmentation_mode: int
    words: tuple[OCRWord, ...]

    @property
    def word_count(self) -> int:
        return len(self.words)

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)

    @property
    def average_confidence(self) -> float:
        if not self.words:
            return 0.0

        return sum(word.confidence for word in self.words) / len(self.words)

    def metadata(self) -> dict[str, Any]:
        return {
            "page_number": self.page_number,
            "image_width": self.image_width,
            "image_height": self.image_height,
            "language": self.language,
            "requested_language": self.requested_language,
            "fallback_used": self.fallback_used,
            "page_segmentation_mode": self.page_segmentation_mode,
            "word_count": self.word_count,
            "average_confidence": round(self.average_confidence, 4),
            "text_preview": self.text[:300],
        }


def configure_tesseract(
    executable_path: str | Path | None = None,
) -> Path:
    """
    Configure the Tesseract executable.

    Resolution order:

    1. Explicit executable_path argument.
    2. TESSERACT_CMD environment variable.
    3. Default Windows installation path.
    4. Executable available through Windows PATH.
    """
    candidates: list[Path] = []

    if executable_path is not None:
        candidates.append(Path(executable_path))

    environment_path = os.getenv("TESSERACT_CMD")

    if environment_path:
        candidates.append(Path(environment_path))

    candidates.append(DEFAULT_TESSERACT_PATH)

    for candidate in candidates:
        resolved = candidate.expanduser()

        if resolved.exists() and resolved.is_file():
            pytesseract.pytesseract.tesseract_cmd = str(resolved)
            return resolved

    try:
        version = pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError as error:
        raise RuntimeError(
            "Tesseract was not found. Install Tesseract or set the "
            "TESSERACT_CMD environment variable."
        ) from error

    if version:
        return Path("tesseract")

    raise RuntimeError("Tesseract could not be configured.")


def verify_tesseract(
    executable_path: str | Path | None = None,
) -> dict[str, Any]:
    """Verify Tesseract and report installed OCR language packs."""
    resolved_path = configure_tesseract(executable_path)

    try:
        version = pytesseract.get_tesseract_version()
        installed_languages = get_installed_languages(executable_path)
    except pytesseract.TesseractError as error:
        raise RuntimeError(
            f"Tesseract exists but could not run: {error}"
        ) from error

    return {
        "executable": str(resolved_path),
        "version": str(version),
        "installed_languages": installed_languages,
        "supported_languages": {
            code: name
            for code, name in SUPPORTED_OCR_LANGUAGES.items()
        },
    }


def get_installed_languages(
    executable_path: str | Path | None = None,
) -> list[str]:
    """Return all Tesseract language codes installed on the machine."""
    configure_tesseract(executable_path)

    try:
        languages = pytesseract.get_languages(config="")
    except pytesseract.TesseractError as error:
        raise RuntimeError(
            f"Unable to read installed Tesseract languages: {error}"
        ) from error

    return sorted(set(str(language).strip() for language in languages if language))


def _normalize_language_token(token: str) -> str:
    normalized = token.strip().lower().replace("_", "_")
    return LANGUAGE_ALIASES.get(normalized, normalized)


def _split_language_request(language: str | Iterable[str]) -> list[str]:
    if isinstance(language, str):
        raw_tokens = language.replace(",", "+").split("+")
    else:
        raw_tokens = list(language)

    normalized_tokens: list[str] = []

    for token in raw_tokens:
        normalized = _normalize_language_token(str(token))
        if normalized and normalized not in normalized_tokens:
            normalized_tokens.append(normalized)

    return normalized_tokens


def resolve_ocr_language(
    requested_language: str | Iterable[str] | None,
    *,
    executable_path: str | Path | None = None,
    fallback_language: str = DEFAULT_OCR_LANGUAGE,
    include_english: bool = False,
) -> tuple[str, bool, list[str]]:
    """
    Resolve a requested OCR language against installed Tesseract packs.

    Returns:
        A tuple containing:
        - Tesseract language expression, for example ``deu+eng``.
        - Whether fallback behavior was required.
        - Missing requested language packs.
    """
    installed = set(get_installed_languages(executable_path))

    requested_tokens = _split_language_request(
        requested_language or fallback_language
    )

    if include_english and "eng" not in requested_tokens:
        requested_tokens.append("eng")

    available_tokens = [
        token for token in requested_tokens if token in installed
    ]
    missing_tokens = [
        token for token in requested_tokens if token not in installed
    ]

    fallback_used = bool(missing_tokens)

    if not available_tokens:
        if fallback_language in installed:
            available_tokens = [fallback_language]
            fallback_used = True
        elif "eng" in installed:
            available_tokens = ["eng"]
            fallback_used = True
        elif installed:
            available_tokens = [sorted(installed)[0]]
            fallback_used = True
        else:
            raise RuntimeError(
                "Tesseract is installed, but no OCR language packs were found."
            )

    return "+".join(available_tokens), fallback_used, missing_tokens



def detect_script(
    image: np.ndarray,
    *,
    executable_path: str | Path | None = None,
) -> dict[str, Any]:
    """
    Detect the dominant writing script on a rendered page using Tesseract OSD.

    This identifies script families such as Latin, Cyrillic, Han, Japanese,
    or Korean. It does not reliably distinguish every Latin-script language.
    """
    if not isinstance(image, np.ndarray):
        raise TypeError("Script-detection image must be a NumPy array.")

    if image.size == 0:
        raise ValueError("Cannot detect script from an empty image.")

    configure_tesseract(executable_path)

    try:
        osd = pytesseract.image_to_osd(
            image,
            output_type=Output.DICT,
            config="--psm 0",
        )
    except pytesseract.TesseractError:
        return {
            "script": "Unknown",
            "script_confidence": 0.0,
            "orientation": 0,
            "orientation_confidence": 0.0,
        }

    return {
        "script": str(osd.get("script", "Unknown")),
        "script_confidence": float(osd.get("script_conf", 0.0) or 0.0),
        "orientation": int(osd.get("orientation", 0) or 0),
        "orientation_confidence": float(
            osd.get("orientation_conf", 0.0) or 0.0
        ),
    }


def choose_ocr_language_from_script(
    script: str,
    *,
    latin_language_hint: str = "eng",
) -> str:
    """
    Map an OSD script result to a Tesseract language expression.

    Latin-script statements require a language hint because OSD cannot
    distinguish English, French, German, and Italian reliably.
    """
    normalized_script = script.strip()

    if normalized_script == "Latin":
        return latin_language_hint

    return SCRIPT_TO_OCR_LANGUAGE.get(normalized_script, DEFAULT_OCR_LANGUAGE)


def detect_ocr_language(
    image: np.ndarray,
    *,
    latin_language_hint: str = "eng",
    executable_path: str | Path | None = None,
) -> dict[str, Any]:
    """Detect page script and resolve it to an installed OCR language."""
    script_result = detect_script(
        image,
        executable_path=executable_path,
    )

    requested_language = choose_ocr_language_from_script(
        script_result["script"],
        latin_language_hint=latin_language_hint,
    )

    resolved_language, fallback_used, missing_languages = resolve_ocr_language(
        requested_language,
        executable_path=executable_path,
    )

    return {
        **script_result,
        "requested_language": requested_language,
        "resolved_language": resolved_language,
        "fallback_used": fallback_used,
        "missing_languages": missing_languages,
    }


def _normalize_confidence(raw_confidence: Any) -> float:
    """
    Convert a Tesseract confidence value from 0–100 into 0–1.

    Invalid confidence values such as -1 are returned as zero.
    """
    try:
        value = float(raw_confidence)
    except (TypeError, ValueError):
        return 0.0

    if value < 0:
        return 0.0

    return min(value / 100.0, 1.0)


def extract_words(
    image: np.ndarray,
    *,
    page_number: int,
    language: str = DEFAULT_OCR_LANGUAGE,
    page_segmentation_mode: int = 6,
    minimum_confidence: float = 0.0,
    executable_path: str | Path | None = None,
    include_english: bool = False,
) -> OCRPageResult:
    """
    Run Tesseract word-level OCR on a preprocessed image.

    Requested language packs are checked before OCR begins. Missing packs do
    not crash processing when a safe fallback language is available.
    """
    if not isinstance(image, np.ndarray):
        raise TypeError("OCR image must be a NumPy array.")

    if image.size == 0:
        raise ValueError("Cannot OCR an empty image.")

    if image.ndim not in {2, 3}:
        raise ValueError(
            f"Unsupported OCR image dimensions: {image.shape}"
        )

    if page_number < 1:
        raise ValueError("Page number must be at least 1.")

    if not 0.0 <= minimum_confidence <= 1.0:
        raise ValueError(
            "Minimum confidence must be between 0.0 and 1.0."
        )

    if page_segmentation_mode < 0 or page_segmentation_mode > 13:
        raise ValueError(
            "Tesseract page segmentation mode must be between 0 and 13."
        )

    configure_tesseract(executable_path)

    resolved_language, fallback_used, _missing_languages = (
        resolve_ocr_language(
            language,
            executable_path=executable_path,
            include_english=include_english,
        )
    )

    config = f"--oem 3 --psm {page_segmentation_mode}"

    try:
        data = pytesseract.image_to_data(
            image,
            lang=resolved_language,
            config=config,
            output_type=Output.DICT,
        )
    except pytesseract.TesseractError as error:
        raise RuntimeError(
            f"Tesseract OCR failed on page {page_number}: {error}"
        ) from error

    words: list[OCRWord] = []

    item_count = len(data.get("text", []))

    required_keys = {
        "text",
        "conf",
        "left",
        "top",
        "width",
        "height",
        "block_num",
        "par_num",
        "line_num",
        "word_num",
    }

    missing_keys = required_keys.difference(data)

    if missing_keys:
        raise RuntimeError(
            "Tesseract output is missing fields: "
            + ", ".join(sorted(missing_keys))
        )

    for index in range(item_count):
        text = str(data["text"][index]).strip()

        if not text:
            continue

        confidence = _normalize_confidence(data["conf"][index])

        if confidence < minimum_confidence:
            continue

        left = int(data["left"][index])
        top = int(data["top"][index])
        width = int(data["width"][index])
        height = int(data["height"][index])

        if width <= 0 or height <= 0:
            continue

        words.append(
            OCRWord(
                text=text,
                confidence=confidence,
                left=left,
                top=top,
                width=width,
                height=height,
                block_number=int(data["block_num"][index]),
                paragraph_number=int(data["par_num"][index]),
                line_number=int(data["line_num"][index]),
                word_number=int(data["word_num"][index]),
            )
        )

    image_height, image_width = image.shape[:2]

    return OCRPageResult(
        page_number=page_number,
        image_width=image_width,
        image_height=image_height,
        language=resolved_language,
        requested_language=language,
        fallback_used=fallback_used,
        page_segmentation_mode=page_segmentation_mode,
        words=tuple(words),
    )