"""Reproducible synthetic manipulations for the demonstration gallery.

Everything is generated locally - no dataset download.  Base photographs come
from the sample images that ship inside scikit-image (public-domain / CC0
photographs).  If they are unavailable a procedural textured scene is used.

To behave like a real camera original, every base image first goes through a
documented *camera simulation*: additive sensor noise followed by JPEG
compression.  The manipulated image is then written with a different final
JPEG quality, exactly as a real forged image would be re-saved.

The three demonstrations
------------------------
copy_move       the spoon bowl is duplicated onto the table (feathered paste)
splicing        a cat's face from a different photograph (different noise level
                and an older, heavier JPEG history) is pasted into the scene
object_removal  the spoon is removed with ``cv2.inpaint`` (Telea)

These are SYNTHETIC demonstrations, never real forensic evidence.  The exact
parameters are stored in ``manifest.json`` so every result is reproducible.
"""
from __future__ import annotations

import json
import os
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .. import config

DEMO_SPECS: List[Dict[str, Any]] = [
    {
        "id": "copy_move",
        "title": "Copy-move: duplicated spoon",
        "category": "copy_move",
        "recommended_analysis": "copy_move",
        "summary": "A region of the photograph (the spoon bowl) was copied and pasted elsewhere in the same image.",
        "how": "The bowl region is copied with a soft elliptical mask and pasted onto the table; the file is then re-saved as JPEG.",
        "parameters": {"sensor_noise_sigma": 3.0, "camera_jpeg_quality": 90, "final_jpeg_quality": 90, "seed": 11},
    },
    {
        "id": "splicing",
        "title": "Splicing: foreign object inserted",
        "category": "splicing",
        "recommended_analysis": "splicing",
        "summary": "A cat's face from a different photograph was inserted into the scene.",
        "how": "The donor photo has its own, lower noise level and an older, heavier JPEG compression history. "
               "It is pasted with a feathered mask and the composite is saved at high quality.",
        "parameters": {"base_sigma": 3.5, "base_quality": 97, "donor_sigma": 0.3, "donor_quality": 40,
                       "final_jpeg_quality": 95, "seed": 11},
    },
    {
        "id": "object_removal",
        "title": "Object removal: spoon inpainted",
        "category": "object_removal",
        "recommended_analysis": "object_removal",
        "summary": "The spoon was removed and the area filled in with OpenCV inpainting (Telea).",
        "how": "A mask is drawn over the spoon and cv2.inpaint fills it from the surrounding pixels. "
               "Inpainting leaves a patch that lacks the sensor-noise texture of its surroundings.",
        "parameters": {"sensor_noise_sigma": 3.0, "camera_jpeg_quality": 90, "final_jpeg_quality": 90,
                       "inpaint_radius": 5, "seed": 11},
    },
]


# --------------------------------------------------------------------------- #
# source photographs
# --------------------------------------------------------------------------- #
def procedural_scene(seed: int, width: int = 600, height: int = 400) -> np.ndarray:
    """Textured synthetic scene (fractal noise + shapes). Used if no photo is available."""
    rng = np.random.default_rng(seed)
    field = np.zeros((height, width), np.float32)
    for octave in range(6):
        gh, gw = max(2, height // (2 ** (6 - octave))), max(2, width // (2 ** (6 - octave)))
        layer = cv2.resize(rng.random((gh, gw)).astype(np.float32), (width, height), interpolation=cv2.INTER_CUBIC)
        field += layer * (0.55 ** (5 - octave))
    field = (field - field.min()) / (field.max() - field.min() + 1e-9)
    base = np.stack([0.25 + 0.55 * field, 0.30 + 0.40 * field, 0.40 + 0.25 * (1 - field)], axis=-1)
    img = (base * 255).astype(np.uint8)
    margin = max(8, min(60, min(width, height) // 4))
    for _ in range(7):
        c = tuple(int(v) for v in rng.integers(40, 230, 3))
        center = (int(rng.integers(margin, max(margin + 1, width - margin))),
                  int(rng.integers(margin, max(margin + 1, height - margin))))
        axes = (int(rng.integers(max(4, margin // 3), max(5, margin))), int(rng.integers(max(4, margin // 3), max(5, margin))))
        cv2.ellipse(img, center, axes, float(rng.integers(0, 180)), 0, 360, c, -1, cv2.LINE_AA)
    return img


def load_photo(name: str, seed: int = 0) -> Tuple[np.ndarray, str]:
    """Return (BGR image, source label). Falls back to a procedural scene."""
    try:
        from skimage import data as skdata

        arr = getattr(skdata, name)()
        if arr.ndim == 3 and arr.shape[2] >= 3:
            return cv2.cvtColor(np.ascontiguousarray(arr[..., :3]), cv2.COLOR_RGB2BGR), f"scikit-image sample '{name}'"
    except Exception:
        pass
    return procedural_scene(seed + zlib.crc32(name.encode()) % 1000), f"procedural scene ({name})"


# --------------------------------------------------------------------------- #
# camera simulation
# --------------------------------------------------------------------------- #
def jpeg_encode(bgr: np.ndarray, quality: int) -> bytes:
    ok, enc = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    return enc.tobytes()


def jpeg_decode(data: bytes) -> np.ndarray:
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def simulate_camera(bgr: np.ndarray, sigma: float, quality: int, seed: int) -> Tuple[np.ndarray, bytes]:
    """Add sensor noise and compress. Returns (decoded pixels, JPEG bytes)."""
    rng = np.random.default_rng(seed)
    # black-level offset: real sensors keep noise in the shadows instead of clipping at 0
    f = bgr.astype(np.float32) * 0.96 + 6.0
    luma = rng.normal(0, sigma, f.shape[:2]).astype(np.float32)[..., None]
    chroma = rng.normal(0, sigma * 0.5, f.shape).astype(np.float32)
    noisy = np.clip(f + luma + chroma, 0, 255).astype(np.uint8)
    data = jpeg_encode(noisy, quality)
    return jpeg_decode(data), data


def _feather_ellipse(h: int, w: int, blur: float = 2.0, margin: int = 3) -> np.ndarray:
    m = np.zeros((h, w), np.uint8)
    cv2.ellipse(m, (w // 2, h // 2), (max(1, w // 2 - margin), max(1, h // 2 - margin)), 0, 0, 360, 255, -1)
    return (cv2.GaussianBlur(m, (0, 0), blur).astype(np.float32) / 255.0)[..., None]


def _paste(canvas: np.ndarray, patch: np.ndarray, x0: int, y0: int) -> np.ndarray:
    ph, pw = patch.shape[:2]
    alpha = _feather_ellipse(ph, pw)
    out = canvas.astype(np.float32)
    roi = out[y0:y0 + ph, x0:x0 + pw]
    out[y0:y0 + ph, x0:x0 + pw] = roi * (1 - alpha) + patch.astype(np.float32) * alpha
    truth = np.zeros(canvas.shape[:2], np.uint8)
    truth[y0:y0 + ph, x0:x0 + pw] = (alpha[..., 0] > 0.5).astype(np.uint8) * 255
    return np.clip(out, 0, 255).astype(np.uint8), truth


def _rect(w: int, h: int, fx: float, fy: float, fw: float, fh: float) -> Tuple[int, int, int, int]:
    return int(fx * w), int(fy * h), max(8, int(fw * w)), max(8, int(fh * h))


# --------------------------------------------------------------------------- #
# individual demonstrations: each returns (original_jpeg_bytes, manipulated_jpeg_bytes, truth_mask, source_label)
# --------------------------------------------------------------------------- #
def build_copy_move(spec) -> Tuple[bytes, bytes, np.ndarray, str]:
    p = spec["parameters"]
    photo, label = load_photo("coffee", p["seed"])
    base, original_bytes = simulate_camera(photo, p["sensor_noise_sigma"], p["camera_jpeg_quality"], p["seed"])
    h, w = base.shape[:2]
    sx, sy, sw, sh = _rect(w, h, 0.533, 0.538, 0.158, 0.30)    # spoon bowl
    dx, dy = int(0.783 * w), int(0.538 * h)                     # destination on the table
    patch = base[sy:sy + sh, sx:sx + sw].copy()
    dx = min(dx, w - sw - 1)
    dy = min(dy, h - sh - 1)
    out, truth = _paste(base, patch, dx, dy)
    return original_bytes, jpeg_encode(out, p["final_jpeg_quality"]), truth, label


def build_splicing(spec) -> Tuple[bytes, bytes, np.ndarray, str]:
    p = spec["parameters"]
    photo, label = load_photo("coffee", p["seed"])
    donor_photo, donor_label = load_photo("chelsea", p["seed"] + 6)
    base, original_bytes = simulate_camera(photo, p["base_sigma"], p["base_quality"], p["seed"])
    donor, _ = simulate_camera(donor_photo, p["donor_sigma"], p["donor_quality"], p["seed"] + 6)
    h, w = base.shape[:2]
    dh, dw = donor.shape[:2]
    cx, cy, cw, ch = _rect(dw, dh, 0.133, 0.133, 0.443, 0.50)   # cat face
    crop = donor[cy:cy + ch, cx:cx + cw]
    pw, ph = int(0.25 * w), int(0.275 * h)
    patch = cv2.resize(crop, (pw, ph), interpolation=cv2.INTER_AREA)
    x0, y0 = int(0.667 * w), int(0.025 * h)
    x0 = min(x0, w - pw - 1)
    out, truth = _paste(base, patch, x0, y0)
    return original_bytes, jpeg_encode(out, p["final_jpeg_quality"]), truth, f"{label} + donor from {donor_label}"


def build_object_removal(spec) -> Tuple[bytes, bytes, np.ndarray, str]:
    p = spec["parameters"]
    photo, label = load_photo("coffee", p["seed"])
    base, original_bytes = simulate_camera(photo, p["sensor_noise_sigma"], p["camera_jpeg_quality"], p["seed"])
    h, w = base.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    cv2.ellipse(mask, (int(0.612 * w), int(0.675 * h)), (int(0.08 * w), int(0.165 * h)), 0, 0, 360, 255, -1)
    cv2.line(mask, (int(0.658 * w), int(0.175 * h)), (int(0.642 * w), int(0.50 * h)), 255, max(4, int(0.04 * h)))
    mask = cv2.dilate(mask, np.ones((5, 5), np.uint8))
    out = cv2.inpaint(base, mask, p["inpaint_radius"], cv2.INPAINT_TELEA)
    return original_bytes, jpeg_encode(out, p["final_jpeg_quality"]), mask, label


_BUILDERS = {
    "copy_move": build_copy_move,
    "splicing": build_splicing,
    "object_removal": build_object_removal,
}


# --------------------------------------------------------------------------- #
# public API
# --------------------------------------------------------------------------- #
def _atomic_write(path: Path, data: bytes) -> None:
    """Write via a temp file + rename so a concurrent reader never sees a partial image."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _paths(out_dir: Path, demo_id: str) -> Dict[str, Path]:
    return {
        "original": out_dir / f"{demo_id}_original.jpg",
        "manipulated": out_dir / f"{demo_id}_manipulated.jpg",
        "truth_mask": out_dir / f"{demo_id}_truth_mask.png",
    }


def demo_file(demo_id: str, kind: str, out_dir: Optional[Path] = None) -> Optional[Path]:
    """Resolve a demonstration file (whitelisted ids/kinds only)."""
    out_dir = out_dir or config.DEMO_DIR
    if demo_id not in _BUILDERS:
        return None
    paths = _paths(out_dir, demo_id)
    if kind not in paths:
        return None
    return paths[kind] if paths[kind].exists() else None


def generate_all(out_dir: Optional[Path] = None, force: bool = False) -> List[Dict[str, Any]]:
    """Create (or reuse) all demonstration images and the manifest."""
    out_dir = out_dir or config.DEMO_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    records = []
    for spec in DEMO_SPECS:
        paths = _paths(out_dir, spec["id"])
        if force or not all(p.exists() for p in paths.values()):
            original_bytes, manipulated_bytes, truth, source = _BUILDERS[spec["id"]](spec)
            ok, mask_png = cv2.imencode(".png", truth)
            if not ok:
                raise RuntimeError("PNG encoding failed")
            _atomic_write(paths["original"], original_bytes)
            _atomic_write(paths["manipulated"], manipulated_bytes)
            _atomic_write(paths["truth_mask"], mask_png.tobytes())
            spec_record = dict(spec, source=source)
        else:
            spec_record = dict(spec, source=_read_source(manifest_path, spec["id"]))
        spec_record["generated"] = True
        records.append(spec_record)
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": "Synthetic demonstrations generated locally. Not real forensic evidence.",
        "demos": records,
    }
    _atomic_write(manifest_path, json.dumps(manifest, indent=2).encode("utf-8"))
    return records


def _read_source(manifest_path: Path, demo_id: str) -> str:
    try:
        data = json.loads(manifest_path.read_text())
        for d in data.get("demos", []):
            if d["id"] == demo_id:
                return d.get("source", "")
    except Exception:
        pass
    return ""


def list_demos(out_dir: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return the demo descriptions with a ``generated`` flag (no generation)."""
    out_dir = out_dir or config.DEMO_DIR
    manifest_path = out_dir / "manifest.json"
    records = []
    for spec in DEMO_SPECS:
        paths = _paths(out_dir, spec["id"])
        rec = dict(spec, source=_read_source(manifest_path, spec["id"]))
        rec["generated"] = all(p.exists() for p in paths.values())
        records.append(rec)
    return records


if __name__ == "__main__":  # python -m app.services.demo_generator
    config.ensure_directories()
    for rec in generate_all(force=True):
        print("generated", rec["id"], "-", rec["source"])
