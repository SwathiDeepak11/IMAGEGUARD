"""Image preprocessing shared by every detector.

* decode with Pillow (EXIF orientation applied, alpha flattened, 16-bit scaled)
* resize oversized images while keeping the aspect ratio
* derive grayscale / Lab / YCrCb representations
* normalise to float [0, 1]
* build a *lightly* denoised grayscale copy that is used ONLY for keypoint
  matching.  The noise, ELA and residual analyses always use the untouched
  pixels because denoising would erase the very evidence they look for.

The original upload on disk is never modified.
"""
from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple, Union

import cv2
import numpy as np
from PIL import Image, ImageOps

from .. import config


@dataclass
class PreparedImage:
    bgr: np.ndarray            # uint8 HxWx3, analysis resolution
    gray: np.ndarray           # uint8 HxW
    gray_f: np.ndarray         # float32 HxW in [0, 1]
    gray_denoised: np.ndarray  # uint8 HxW (keypoint matching only)
    lab: np.ndarray            # uint8 HxWx3
    ycrcb: np.ndarray          # uint8 HxWx3
    original_size: Tuple[int, int]   # (w, h) as decoded
    scale: float               # analysis size / original size
    resized: bool

    @property
    def height(self) -> int:
        return int(self.bgr.shape[0])

    @property
    def width(self) -> int:
        return int(self.bgr.shape[1])

    @property
    def size(self) -> Tuple[int, int]:
        return self.width, self.height


def pil_to_bgr(img: Image.Image) -> np.ndarray:
    """Convert any Pillow image to an 8-bit BGR array (alpha flattened on white)."""
    img = ImageOps.exif_transpose(img)
    if img.mode in ("I;16", "I;16L", "I;16B", "I", "F"):
        arr = np.asarray(img).astype(np.float64)
        top = arr.max() if arr.size and arr.max() > 255 else 255.0
        arr = np.clip(arr / max(top, 1.0) * 255.0, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr, mode="L")
    if img.mode in ("P", "PA", "LA", "RGBA") or "transparency" in img.info:
        rgba = img.convert("RGBA")
        background = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        img = Image.alpha_composite(background, rgba).convert("RGB")
    else:
        img = img.convert("RGB")
    rgb = np.asarray(img, dtype=np.uint8)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def load_bgr(source: Union[str, Path, bytes]) -> np.ndarray:
    """Decode an image file (or raw bytes) to a BGR uint8 array."""
    if isinstance(source, (bytes, bytearray)):
        handle = io.BytesIO(source)
    else:
        handle = open(source, "rb")
    try:
        with Image.open(handle) as img:
            img.load()
            return pil_to_bgr(img)
    finally:
        handle.close()


def resize_keep_aspect(bgr: np.ndarray, max_dim: int) -> Tuple[np.ndarray, float]:
    """Downscale so the longest side is <= max_dim. Never upscales."""
    h, w = bgr.shape[:2]
    longest = max(h, w)
    if longest <= max_dim:
        return bgr, 1.0
    scale = max_dim / float(longest)
    new_w = max(config.MIN_IMAGE_SIDE // 2, int(round(w * scale)))
    new_h = max(config.MIN_IMAGE_SIDE // 2, int(round(h * scale)))
    return cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA), scale


def normalize01(arr: np.ndarray) -> np.ndarray:
    """Scale an array to float32 [0, 1] (constant arrays map to zeros)."""
    a = arr.astype(np.float32)
    lo, hi = float(a.min()), float(a.max())
    if hi - lo < 1e-9:
        return np.zeros_like(a, dtype=np.float32)
    return (a - lo) / (hi - lo)


def prepare(bgr: np.ndarray, max_dim: int = config.ANALYSIS_MAX_DIM) -> PreparedImage:
    """Build the analysis bundle from a decoded BGR image."""
    if bgr is None or bgr.ndim != 3 or bgr.shape[2] != 3:
        raise ValueError("Expected a 3-channel BGR image.")
    original_size = (int(bgr.shape[1]), int(bgr.shape[0]))
    work, scale = resize_keep_aspect(bgr, max_dim)
    work = np.ascontiguousarray(work)
    gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
    return PreparedImage(
        bgr=work,
        gray=gray,
        gray_f=(gray.astype(np.float32) / 255.0),
        gray_denoised=cv2.GaussianBlur(gray, (3, 3), 0),
        lab=cv2.cvtColor(work, cv2.COLOR_BGR2LAB),
        ycrcb=cv2.cvtColor(work, cv2.COLOR_BGR2YCrCb),
        original_size=original_size,
        scale=float(scale),
        resized=scale < 1.0,
    )


def prepare_from_path(path: Union[str, Path], max_dim: int = config.ANALYSIS_MAX_DIM) -> PreparedImage:
    return prepare(load_bgr(path), max_dim)
