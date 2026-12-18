"""Shared synthetic-image helpers for the tests (deterministic, no downloads)."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Tuple

import cv2
import numpy as np
from PIL import Image

from app import config
from app.services import demo_generator

_DEMO_READY = {"done": False}


def encode(bgr: np.ndarray, ext: str = ".jpg", quality: int = 90) -> bytes:
    params = [cv2.IMWRITE_JPEG_QUALITY, quality] if ext == ".jpg" else []
    ok, enc = cv2.imencode(ext, bgr, params)
    assert ok
    return enc.tobytes()


def pillow_bytes(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


def noisy_scene(seed: int = 3, size: Tuple[int, int] = (480, 320), sigma: float = 3.0) -> np.ndarray:
    """Textured procedural scene with simulated sensor noise (decoded JPEG pixels)."""
    scene = demo_generator.procedural_scene(seed, size[0], size[1])
    decoded, _ = demo_generator.simulate_camera(scene, sigma, 92, seed)
    return decoded


def copy_move_image(seed: int = 3) -> Tuple[np.ndarray, np.ndarray]:
    """(forged, ground-truth mask): a 90x90 patch duplicated 220 px to the right."""
    img = noisy_scene(seed)
    out = img.copy()
    out[190:280, 220:310] = img[40:130, 30:120]
    out[190:280, 20:110] = img[40:130, 30:120]
    truth = np.zeros(img.shape[:2], np.uint8)
    truth[190:280, 220:310] = 255
    truth[190:280, 20:110] = 255
    return out, truth


def demo_dir() -> Path:
    """Generate the synthetic demonstrations once per test run and return their folder."""
    if not _DEMO_READY["done"]:
        demo_generator.generate_all(config.DEMO_DIR, force=True)
        _DEMO_READY["done"] = True
    return config.DEMO_DIR


def demo_bytes(demo_id: str, kind: str) -> bytes:
    return (demo_dir() / (f"{demo_id}_{kind}.jpg")).read_bytes()


def write_image(tmp: Path, name: str, data: bytes) -> Path:
    p = tmp / name
    p.write_bytes(data)
    return p
