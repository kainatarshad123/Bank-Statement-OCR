from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class PreprocessingResult:
    """Result returned after preparing a rendered PDF page for OCR."""

    image: np.ndarray
    original_width: int
    original_height: int
    processed_width: int
    processed_height: int
    grayscale_applied: bool
    denoising_applied: bool
    thresholding_applied: bool
    deskew_angle: float

    def metadata(self) -> dict[str, Any]:
        return {
            "original_width": self.original_width,
            "original_height": self.original_height,
            "processed_width": self.processed_width,
            "processed_height": self.processed_height,
            "grayscale_applied": self.grayscale_applied,
            "denoising_applied": self.denoising_applied,
            "thresholding_applied": self.thresholding_applied,
            "deskew_angle": round(self.deskew_angle, 3),
        }


def _to_numpy(image: Image.Image | np.ndarray) -> np.ndarray:
    """Convert a Pillow image or NumPy image into a safe NumPy array."""
    if isinstance(image, Image.Image):
        return np.array(image)

    if isinstance(image, np.ndarray):
        return image.copy()

    raise TypeError(
        "Image must be a PIL.Image.Image or numpy.ndarray instance."
    )


def _to_grayscale(image: np.ndarray) -> np.ndarray:
    """Convert RGB, RGBA, BGR, or grayscale images into grayscale."""
    if image.ndim == 2:
        return image

    if image.ndim != 3:
        raise ValueError(
            f"Unsupported image dimensions: {image.shape}"
        )

    channels = image.shape[2]

    if channels == 4:
        return cv2.cvtColor(image, cv2.COLOR_RGBA2GRAY)

    if channels == 3:
        return cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)

    raise ValueError(
        f"Unsupported number of image channels: {channels}"
    )


def _estimate_skew_angle(image: np.ndarray) -> float:
    """
    Estimate page skew using foreground pixel positions.

    A small angle indicates that the page is already sufficiently straight.
    """
    inverted = cv2.bitwise_not(image)
    coordinates = np.column_stack(np.where(inverted > 0))

    if coordinates.size == 0:
        return 0.0

    angle = cv2.minAreaRect(coordinates)[-1]

    if angle < -45.0:
        angle = 90.0 + angle
    else:
        angle = angle

    return float(-angle)


def _deskew(image: np.ndarray, angle: float) -> np.ndarray:
    """Rotate an image around its center without changing its dimensions."""
    if abs(angle) < 0.1:
        return image

    height, width = image.shape[:2]
    center = (width / 2.0, height / 2.0)

    rotation_matrix = cv2.getRotationMatrix2D(
        center,
        angle,
        1.0,
    )

    return cv2.warpAffine(
        image,
        rotation_matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def preprocess_page(
    image: Image.Image | np.ndarray,
    *,
    apply_denoising: bool = False,
    apply_thresholding: bool = True,
    apply_deskew: bool = True,
    maximum_deskew_angle: float = 10.0,
) -> PreprocessingResult:
    """
    Prepare a rendered bank-statement page for OCR.

    Processing steps:

    1. Convert to grayscale.
    2. Apply light noise reduction.
    3. Apply Otsu binary thresholding.
    4. Detect and correct small page skew.

    The page dimensions are preserved so OCR pixel coordinates can later be
    converted accurately into PDF coordinates.
    """
    source = _to_numpy(image)

    if source.size == 0:
        raise ValueError("Cannot preprocess an empty image.")

    original_height, original_width = source.shape[:2]

    grayscale = _to_grayscale(source)

    processed = grayscale

    if apply_denoising:
        processed = cv2.GaussianBlur(
            processed, 
            (3, 3),
            0,
        )

    if apply_thresholding:
        _, processed = cv2.threshold(
            processed,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )

    deskew_angle = 0.0

    if apply_deskew:
        estimated_angle = _estimate_skew_angle(processed)

        if abs(estimated_angle) <= maximum_deskew_angle:
            deskew_angle = estimated_angle
            processed = _deskew(processed, deskew_angle)

    processed_height, processed_width = processed.shape[:2]

    return PreprocessingResult(
        image=processed,
        original_width=original_width,
        original_height=original_height,
        processed_width=processed_width,
        processed_height=processed_height,
        grayscale_applied=True,
        denoising_applied=apply_denoising,
        thresholding_applied=apply_thresholding,
        deskew_angle=deskew_angle,
    )