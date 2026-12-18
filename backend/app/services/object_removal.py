"""Object-removal / inpainting analysis (classical, heuristic).

Inpainting (and many "content-aware fill" tools) replaces a region with a
smooth interpolation.  A genuine camera image carries sensor noise and
micro-texture everywhere - including in flat areas - so a patch that is *far
smoother than the quiet parts of the same image* and sits inside a textured
context is suspicious.  Six clues are evaluated on a common block grid; each
block is compared with a reference taken from the image's own flat blocks:

``texture``        entropy of the Local Binary Pattern histogram (low = synthetic)
``edge_void``      centre-surround edge density: edges vanish inside a patch whose
                   surroundings are edge-rich ("edge discontinuity")
``noise_low``      Haar-wavelet noise level far below the image noise floor
``frequency``      8x8 block-DCT high-frequency energy far below the reference
``residual``       SRM-KV high-pass residual energy far below the reference
``smooth_region``  local standard deviation relative to the image noise floor

A context gate (how much real structure surrounds each pixel) suppresses large
natural flat areas such as sky or studio backdrops.  If the image has no
measurable sensor-noise floor (denoised phone photo, heavy compression,
synthetic art) the noise-based clues are skipped because they would only flag
naturally smooth areas.

Reliably detecting object removal from a single final image is an open
research problem: this module can miss content-aware fills that copy real
texture, and can flag naturally smooth patches.
"""
from __future__ import annotations

from typing import Any, Dict

import cv2
import numpy as np
from skimage.feature import local_binary_pattern

from .. import config
from . import residual_backend
from . import stats_utils as su

try:
    from scipy.fft import dctn
except Exception:  # pragma: no cover
    dctn = None

METHOD_INFO = {
    "texture": ("Local texture inconsistency", "Entropy of Local Binary Pattern histograms; synthetic fills have unusually low texture entropy."),
    "edge_void": ("Edge discontinuity", "Edges disappear inside a patch whose surroundings are edge-rich (centre-surround edge density)."),
    "noise_low": ("Noise pattern inconsistency", "Wavelet noise level far below the noise floor measured in the image's own flat areas."),
    "frequency": ("Local frequency analysis", "8x8 block-DCT high-frequency energy far below the image reference."),
    "residual": ("High-pass residual analysis", "SRM-KV residual energy far below the image reference (backend: %s)." % residual_backend.backend_name()),
    "smooth_region": ("Suspicious smooth-region analysis", "Local standard deviation relative to the estimated sensor-noise floor."),
}
NOISE_BASED = {"texture", "noise_low", "frequency", "residual", "smooth_region"}


def _bs(prep) -> int:
    return 16 if min(prep.height, prep.width) >= 400 else 8


def extract_features(prep) -> Dict[str, Any]:
    gray = prep.gray.astype(np.float32)
    lbp = local_binary_pattern(prep.gray, 8, 1, "uniform").astype(np.int64)
    smooth = cv2.GaussianBlur(prep.gray, (0, 0), 1.0)
    gs = cv2.magnitude(cv2.Sobel(smooth.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3),
                       cv2.Sobel(smooth.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3))
    hi = max(40.0, float(np.percentile(gs, 90)))
    edges = cv2.Canny(smooth, 0.4 * hi, hi, L2gradient=True)
    return {
        "lbp": lbp,
        "edges": edges,
        "residual": residual_backend.kv_residual(gray),
        "gray": gray,
        "local_std": su.local_std(gray, 9),
    }


def _low_side(ratio: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """1 when ratio <= lo, 0 when ratio >= hi."""
    return np.clip((hi - ratio) / (hi - lo), 0.0, 1.0).astype(np.float32)


def _to_grid(a: np.ndarray, gh: int, gw: int) -> np.ndarray:
    if a.shape == (gh, gw):
        return a.astype(np.float32)
    return cv2.resize(a.astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA)


def _lbp_entropy(lbp: np.ndarray, bs: int, gh: int, gw: int) -> np.ndarray:
    crop = lbp[: gh * bs, : gw * bs]
    blocks = crop.reshape(gh, bs, gw, bs).transpose(0, 2, 1, 3).reshape(gh, gw, -1)
    ent = np.zeros((gh, gw), np.float32)
    for k in range(10):
        p = (blocks == k).mean(axis=-1).astype(np.float32)
        ent -= p * np.log(p + 1e-9)
    return ent


def _dct_hf_energy(gray: np.ndarray) -> np.ndarray:
    h, w = gray.shape
    gh8, gw8 = h // 8, w // 8
    blocks = gray[: gh8 * 8, : gw8 * 8].reshape(gh8, 8, gw8, 8).transpose(0, 2, 1, 3)
    if dctn is not None:
        coef = dctn(blocks, axes=(-2, -1), norm="ortho")
    else:  # pragma: no cover - slow dependency-free fallback
        coef = np.empty_like(blocks)
        for i in range(gh8):
            for j in range(gw8):
                coef[i, j] = cv2.dct(np.ascontiguousarray(blocks[i, j], dtype=np.float32))
    uu, vv = np.meshgrid(np.arange(8), np.arange(8), indexing="ij")
    hf = (uu + vv) >= 7
    return (coef[..., hf] ** 2).sum(axis=-1).astype(np.float32)


def _context_gate(f, sigma_ref: float) -> np.ndarray:
    """Share of the surroundings that carries real image structure (0..1)."""
    thr = max(6.0, 2.5 * sigma_ref)
    textured = (f["local_std"] > thr).astype(np.float32)
    ctx = cv2.GaussianBlur(textured, (0, 0), 35)
    return np.clip((ctx - 0.08) / 0.30, 0.0, 1.0).astype(np.float32)


def analyze(prep, feats: Dict[str, Any]) -> Dict[str, Any]:
    h, w = prep.gray.shape
    bs = _bs(prep)
    gh, gw = max(1, h // bs), max(1, w // bs)
    gray = feats["gray"]

    sd_blk = su.block_mean(feats["local_std"], bs)
    sigma = _to_grid(su.noise_sigma_blocks(gray, bs), gh, gw)
    flat = sd_blk <= np.median(sd_blk)
    if flat.sum() < 8:
        flat = np.ones_like(flat, dtype=bool)
    sigma_ref = float(np.median(sigma[flat]))
    floor_ok = sigma_ref >= config.MIN_NOISE_FLOOR

    res_blk = su.block_mean(feats["residual"] ** 2, bs)
    ent = _lbp_entropy(feats["lbp"], bs, gh, gw)
    dct_e = _to_grid(_dct_hf_energy(gray), gh, gw)
    e_edges = (feats["edges"] > 0).astype(np.float32)
    inner = cv2.GaussianBlur(e_edges, (0, 0), 6)
    ring = cv2.GaussianBlur(e_edges, (0, 0), 28)
    void = np.clip((ring - inner) / (ring + 0.01), 0, 1)
    void[ring < 0.02] = 0.0
    void_blk = su.block_mean(void, bs)

    def ref(a):
        return max(float(np.median(a[flat])), 1e-3)

    grids = {
        "edge_void": (np.clip((void_blk - 0.55) / 0.35, 0, 1).astype(np.float32), {"max_void": float(void_blk.max())}),
    }
    if floor_ok:
        grids["noise_low"] = (_low_side(sigma / sigma_ref, 0.25, 0.60), {"noise_floor_sigma": sigma_ref})
        grids["residual"] = (_low_side(res_blk / ref(res_blk), 0.20, 0.55), {"reference_energy": ref(res_blk)})
        grids["smooth_region"] = (_low_side(sd_blk / ref(sd_blk), 0.30, 0.65), {"reference_std": ref(sd_blk)})
        grids["frequency"] = (_low_side(dct_e / ref(dct_e), 0.20, 0.55), {"reference_energy": ref(dct_e)})
        grids["texture"] = (_low_side(ent / ref(ent), 0.60, 0.85), {"reference_entropy": ref(ent)})

    gate = _context_gate(feats, sigma_ref)
    maps: Dict[str, np.ndarray] = {}
    methods = []
    for key in ("texture", "edge_void", "noise_low", "frequency", "residual", "smooth_region"):
        name, desc = METHOD_INFO[key]
        entry = {"key": key, "name": name, "description": desc, "category": "object_removal"}
        if key not in grids:
            entry.update(status="skipped",
                         error=f"No measurable sensor-noise floor (estimated sigma {sigma_ref:.2f} < {config.MIN_NOISE_FLOOR}); "
                               "this clue would only flag naturally smooth areas.")
            methods.append(entry)
            continue
        try:
            grid, details = grids[key]
            m = su.grid_to_image(su.coherence(grid), (w, h), sigma=bs * 0.5)
            m = (m * gate).astype(np.float32)
            maps[key] = m
            entry.update(status="ok", mean=float(m.mean()), peak=float(m.max()),
                         area_percent=float((m > 0.5).mean() * 100.0), details=details)
        except Exception as exc:
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        methods.append(entry)

    if not maps:
        raise RuntimeError("All object-removal clues failed")
    heat = su.fuse_top_two(maps, config.FUSION_PRIMARY)
    return {
        "heat": heat, "maps": maps, "methods": methods, "gate": gate,
        "noise_floor_sigma": sigma_ref, "noise_floor_ok": bool(floor_ok),
    }


def run(prep) -> Dict[str, Any]:
    return analyze(prep, extract_features(prep))
