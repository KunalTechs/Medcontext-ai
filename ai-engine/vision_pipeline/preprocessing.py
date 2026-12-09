"""Chest X-Ray image & DICOM preprocessing (PHI stripping, CLAHE, 224x224 normalization)."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

_IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass
class XRayPreprocessResult:
    """Preprocessed X-ray tensor paired with CLAHE display image and quality checks."""

    tensor: np.ndarray            # (1, 3, target_size, target_size) float32 NCHW
    display_rgb: np.ndarray       # (target_size, target_size, 3) uint8 RGB
    original_size: tuple[int, int]
    is_dicom: bool = False
    quality_warnings: list[str] = field(default_factory=list)


def _is_dicom_bytes(data: bytes, filename: str) -> bool:
    if Path(filename).suffix.lower() in {".dcm", ".dicom"}:
        return True
    return len(data) > 132 and data[128:132] == b"DICM"


def _decode_dicom_to_gray_uint8(data: bytes) -> np.ndarray:
    """Decode DICOM pixel array, apply rescale/MONOCHROME1 inversion, and drop PHI tags."""
    import pydicom

    ds = pydicom.dcmread(io.BytesIO(data), force=True)
    pixels = ds.pixel_array.astype(np.float32)

    slope = float(getattr(ds, "RescaleSlope", 1.0))
    intercept = float(getattr(ds, "RescaleIntercept", 0.0))
    pixels = pixels * slope + intercept

    # Handle multi-frame or RGB DICOM by taking first/mean luminance frame
    if pixels.ndim == 3:
        pixels = pixels[0] if pixels.shape[0] < pixels.shape[2] else pixels.mean(axis=2)

    photometric = str(getattr(ds, "PhotometricInterpretation", "")).upper()
    p_min, p_max = float(np.percentile(pixels, 0.5)), float(np.percentile(pixels, 99.5))
    if p_max <= p_min:
        p_min, p_max = float(pixels.min()), float(pixels.max())
    denom = max(p_max - p_min, 1e-5)
    norm = np.clip((pixels - p_min) / denom, 0.0, 1.0)

    if photometric == "MONOCHROME1":
        norm = 1.0 - norm

    return (norm * 255.0).astype(np.uint8)


def preprocess_xray_bytes(
    data: bytes,
    filename: str = "xray.png",
    target_size: int = 224,
) -> XRayPreprocessResult:
    """Decode PNG/JPEG/DICOM X-ray, run quality checks, apply CLAHE, and normalize."""
    if not data:
        raise ValueError("Uploaded X-ray file is empty.")

    warnings: list[str] = []
    is_dicom = _is_dicom_bytes(data, filename)

    if is_dicom:
        gray = _decode_dicom_to_gray_uint8(data)
    else:
        arr = np.frombuffer(data, dtype=np.uint8)
        decoded = cv2.imdecode(arr, cv2.IMREAD_GRAYSCALE)
        if decoded is None:
            raise ValueError(f"Unable to decode X-ray image: {filename}")
        gray = decoded

    orig_h, orig_w = gray.shape[:2]
    if min(orig_h, orig_w) < 128:
        warnings.append(f"Low input resolution ({orig_w}x{orig_h}); visual accuracy may degrade.")

    aspect = orig_w / max(orig_h, 1)
    if aspect < 0.45 or aspect > 2.2:
        warnings.append(f"Unusual chest X-ray aspect ratio ({aspect:.2f}).")

    if float(gray.std()) < 8.0:
        warnings.append("Extremely low image contrast detected before CLAHE enhancement.")

    # CLAHE contrast normalization for consistent lung/mediastinal visibility
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    resized = cv2.resize(enhanced, (target_size, target_size), interpolation=cv2.INTER_AREA)

    display_rgb = cv2.cvtColor(resized, cv2.COLOR_GRAY2RGB)
    float_rgb = display_rgb.astype(np.float32) / 255.0
    norm_rgb = (float_rgb - _IMAGENET_MEAN) / _IMAGENET_STD
    tensor = np.transpose(norm_rgb, (2, 0, 1))[np.newaxis, ...].astype(np.float32)

    return XRayPreprocessResult(
        tensor=tensor,
        display_rgb=display_rgb,
        original_size=(orig_w, orig_h),
        is_dicom=is_dicom,
        quality_warnings=warnings,
    )
