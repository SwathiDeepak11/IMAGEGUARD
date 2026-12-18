"""Small statistical helpers shared by the block-based detectors."""
from __future__ import annotations

from typing import Tuple

import cv2
import numpy as np


def mad_scale(x: np.ndarray) -> Tuple[float, float]:
    """Median and robust sigma (1.4826 * MAD)."""
    med = float(np.median(x))
    mad = 1.4826 * float(np.median(np.abs(x - med)))
    return med, mad


def robust_z(x: np.ndarray, floor: float = 1e-3) -> np.ndarray:
    x = np.asarray(x, dtype=np.float32)
    med, mad = mad_scale(x)
    return ((x - med) / max(mad, floor)).astype(np.float32)


def conditional_robust_z(feature: np.ndarray, texture: np.ndarray, nbins: int = 8,
                         floor: float = 0.1, min_bin: int = 25) -> np.ndarray:
    """Robust z-score of ``feature`` relative to blocks with *similar texture*.

    Many forensic features (noise level, ELA, ...) grow with local texture.
    Comparing a block with all blocks of comparable texture avoids flagging a
    textured area simply because it is textured.
    """
    f = np.asarray(feature, dtype=np.float32)
    t = np.asarray(texture, dtype=np.float32)
    if f.size < 2 * min_bin:
        return robust_z(f, floor)
    flat_f, flat_t = f.ravel(), t.ravel()
    edges = np.quantile(flat_t, np.linspace(0, 1, nbins + 1)[1:-1])
    idx = np.digitize(flat_t, edges)
    gmed, gmad = mad_scale(flat_f)
    z = np.zeros(flat_f.shape, dtype=np.float32)
    for b in range(nbins):
        sel = idx == b
        cnt = int(sel.sum())
        if cnt == 0:
            continue
        if cnt < min_bin:
            med, mad = gmed, gmad
        else:
            med, mad = mad_scale(flat_f[sel])
        z[sel] = (flat_f[sel] - med) / max(mad, floor)
    return z.reshape(f.shape)


def z_to_suspicion(z: np.ndarray, z0: float, z1: float) -> np.ndarray:
    """Map |z| onto [0,1]: 0 below ``z0`` (normal), 1 at/above ``z1``."""
    return np.clip((np.abs(z) - z0) / (z1 - z0), 0.0, 1.0).astype(np.float32)


def one_sided(z: np.ndarray, z0: float, z1: float) -> np.ndarray:
    """Like :func:`z_to_suspicion` but only positive z values count."""
    return np.clip((z - z0) / (z1 - z0), 0.0, 1.0).astype(np.float32)


def block_mean(a: np.ndarray, bs: int) -> np.ndarray:
    """Mean over (approximately) bs x bs blocks, returns a gh x gw grid."""
    h, w = a.shape[:2]
    gh, gw = max(1, h // bs), max(1, w // bs)
    return cv2.resize(a.astype(np.float32), (gw, gh), interpolation=cv2.INTER_AREA)


def block_median(a: np.ndarray, bs: int) -> np.ndarray:
    h, w = a.shape[:2]
    gh, gw = max(1, h // bs), max(1, w // bs)
    crop = a[: gh * bs, : gw * bs].astype(np.float32)
    blocks = crop.reshape(gh, bs, gw, bs).transpose(0, 2, 1, 3).reshape(gh, gw, bs * bs)
    return np.median(blocks, axis=-1).astype(np.float32)


def block_trimmed_mean(a: np.ndarray, bs: int, keep: float = 0.75) -> np.ndarray:
    """Mean of the lowest ``keep`` fraction of values in each block.

    A trimmed mean is robust to a few strong edges but - unlike the median of
    quantised 8-bit data - varies continuously, so it can resolve very low
    noise levels.
    """
    h, w = a.shape[:2]
    gh, gw = max(1, h // bs), max(1, w // bs)
    crop = a[: gh * bs, : gw * bs].astype(np.float32)
    blocks = crop.reshape(gh, bs, gw, bs).transpose(0, 2, 1, 3).reshape(gh, gw, bs * bs)
    blocks = np.sort(blocks, axis=-1)
    n = max(1, int(round(keep * blocks.shape[-1])))
    return blocks[..., :n].mean(axis=-1).astype(np.float32)


def noise_sigma_blocks(gray: np.ndarray, bs: int) -> np.ndarray:
    """Block-wise sensor-noise sigma from Haar HH coefficients (one value per bs x bs pixels).

    For Gaussian noise E|HH| = sigma * sqrt(2/pi); the 25 % largest values are
    discarded so that edges do not inflate the estimate (a trimmed mean of |HH|
    is then rescaled by the Gaussian trimming constant 0.5147).
    """
    hh = np.abs(haar_hh(gray))
    half = max(2, bs // 2)
    return block_trimmed_mean(hh, half, 0.75) / 0.5147


def coherence(grid: np.ndarray, ksize: int = 3) -> np.ndarray:
    """Median filter that removes isolated block outliers (spatial coherence)."""
    g = np.ascontiguousarray(grid.astype(np.float32))
    if min(g.shape) < ksize:
        return g
    return cv2.medianBlur(g, ksize)


def grid_to_image(grid: np.ndarray, size_wh: Tuple[int, int], sigma: float = 0.0) -> np.ndarray:
    """Upsample a block grid to the image size (smooth), clipped to [0, 1]."""
    w, h = size_wh
    out = cv2.resize(grid.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    if sigma > 0:
        out = cv2.GaussianBlur(out, (0, 0), sigma)
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def haar_hh(gray: np.ndarray) -> np.ndarray:
    """Diagonal Haar detail coefficients (used for noise-level estimation)."""
    g = gray.astype(np.float32)
    h, w = (g.shape[0] // 2) * 2, (g.shape[1] // 2) * 2
    g = g[:h, :w]
    a, b = g[0::2, 0::2], g[0::2, 1::2]
    c, d = g[1::2, 0::2], g[1::2, 1::2]
    return ((a - b - c + d) / 2.0).astype(np.float32)


def local_std(a: np.ndarray, win: int) -> np.ndarray:
    a = a.astype(np.float32)
    m = cv2.blur(a, (win, win))
    m2 = cv2.blur(a * a, (win, win))
    return np.sqrt(np.maximum(m2 - m * m, 0.0)).astype(np.float32)


def fuse_top_two(maps, primary: float = 0.5) -> np.ndarray:
    """Top-two agreement fusion of per-clue suspicion maps (all in [0, 1])."""
    stack = np.stack(list(maps.values()), axis=0).astype(np.float32)
    ordered = np.sort(stack, axis=0)[::-1]
    if ordered.shape[0] == 1:
        return np.clip(primary * ordered[0], 0.0, 1.0)
    return np.clip(primary * ordered[0] + (1.0 - primary) * ordered[1], 0.0, 1.0).astype(np.float32)
