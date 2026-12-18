"""Image splicing analysis.

Five complementary, block-based clues are computed.  Each produces a
suspicion map in [0, 1] derived from a *robust z-score* (median / MAD) of the
block feature relative to blocks with similar local texture, so the result
reflects inconsistency inside the image rather than absolute pixel values:

``ela``            Error Level Analysis - JPEG re-compression residual
``noise``          local sensor-noise level (Haar HH, Mahdian & Saic style)
``illumination``   gray-edge illuminant chromaticity + chroma/luma gradient ratio
``edge_texture``   edge-sharpness / Laplacian-energy relationship
``local_features`` Local Binary Pattern histogram deviation

None of these is proof of splicing; they are forensic *clues*.  A pasted region
usually (not always) disagrees with its surroundings in several of them.
"""
from __future__ import annotations

from typing import Any, Dict

import cv2
import numpy as np
from skimage.feature import local_binary_pattern

from .. import config
from . import stats_utils as su

METHOD_INFO = {
    "ela": ("Error Level Analysis", "JPEG re-compression residual (quality %d) compared between blocks of similar texture." % config.ELA_QUALITY),
    "noise": ("Local noise inconsistency", "Block-wise sensor-noise level estimated from Haar diagonal wavelet coefficients."),
    "illumination": ("Colour / illumination inconsistency", "Gray-edge illuminant chromaticity and chroma-to-luma gradient ratio per block."),
    "edge_texture": ("Edge / texture inconsistency", "Edge sharpness and Laplacian energy relative to local gradient energy."),
    "local_features": ("Local feature analysis (LBP)", "Local Binary Pattern micro-texture histograms compared with the image-wide distribution."),
}


def _smooth(grid: np.ndarray, sigma: float = 1.2) -> np.ndarray:
    """Spatial averaging of a block-feature grid before scoring.

    A pasted region is spatially coherent while natural block-to-block jitter is
    not, so averaging first makes a modest but consistent shift detectable.
    """
    return cv2.GaussianBlur(grid.astype(np.float32), (0, 0), sigma, borderType=cv2.BORDER_REFLECT)


def _block_size(prep) -> int:
    return 16 if min(prep.height, prep.width) >= 400 else 8


def extract_features(prep) -> Dict[str, Any]:
    bgr = prep.bgr
    gray = prep.gray.astype(np.float32)

    ok, enc = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, config.ELA_QUALITY])
    if not ok:
        raise RuntimeError("JPEG re-compression for ELA failed")
    recompressed = cv2.imdecode(enc, cv2.IMREAD_COLOR)
    ela = np.abs(bgr.astype(np.int16) - recompressed.astype(np.int16)).astype(np.float32)

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = cv2.magnitude(gx, gy)

    blurred = cv2.GaussianBlur(bgr, (0, 0), 1.0).astype(np.float32)
    chan_grad = []
    for c in range(3):
        cx = cv2.Sobel(blurred[:, :, c], cv2.CV_32F, 1, 0, ksize=3)
        cy = cv2.Sobel(blurred[:, :, c], cv2.CV_32F, 0, 1, ksize=3)
        chan_grad.append(cv2.magnitude(cx, cy))

    ycc = cv2.GaussianBlur(prep.ycrcb, (0, 0), 1.0).astype(np.float32)
    ygrad = cv2.magnitude(cv2.Sobel(ycc[:, :, 0], cv2.CV_32F, 1, 0, ksize=3),
                          cv2.Sobel(ycc[:, :, 0], cv2.CV_32F, 0, 1, ksize=3))
    cgrad = np.zeros_like(ygrad)
    for c in (1, 2):
        cgrad += cv2.magnitude(cv2.Sobel(ycc[:, :, c], cv2.CV_32F, 1, 0, ksize=3),
                               cv2.Sobel(ycc[:, :, c], cv2.CV_32F, 0, 1, ksize=3))

    smooth = cv2.GaussianBlur(prep.gray, (0, 0), 1.0)
    gs = cv2.magnitude(cv2.Sobel(smooth.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3),
                       cv2.Sobel(smooth.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3))
    hi = max(40.0, float(np.percentile(gs, 90)))
    edges = cv2.Canny(smooth, 0.4 * hi, hi, L2gradient=True)

    return {
        "ela": ela,
        "grad": grad,
        "hh": su.haar_hh(gray),
        "chan_grad": chan_grad,
        "ygrad": ygrad,
        "cgrad": cgrad,
        "lbp": local_binary_pattern(prep.gray, 8, 1, "uniform").astype(np.float32),
        "laplacian": cv2.Laplacian(gray, cv2.CV_32F, ksize=3),
        "edges": edges,
        "grad_edge_mag": gs,
    }


# --------------------------------------------------------------------------- #
# individual clues: each returns (grid_suspicion, details)
# --------------------------------------------------------------------------- #
def _ela(f, bs):
    E = su.block_mean(f["ela"].mean(axis=2), bs)
    T = su.block_mean(f["grad"], bs)
    z = su.conditional_robust_z(_smooth(np.log(E + 0.05)), _smooth(np.log(T + 1.0)), nbins=6, floor=0.05)
    return su.z_to_suspicion(z, config.SPLICE_Z0, config.SPLICE_Z1), {"max_abs_z": float(np.max(np.abs(z)))}


def _noise(f, bs):
    hh = np.abs(f["hh"])
    half = max(2, bs // 2)
    sigma = su.block_trimmed_mean(hh, half, 0.75) / 0.5147
    T = su.block_mean(cv2.resize(f["grad"], (hh.shape[1], hh.shape[0]), interpolation=cv2.INTER_AREA), half)
    z = su.conditional_robust_z(_smooth(np.log(sigma + 0.1)), _smooth(np.log(T + 1.0)), nbins=6, floor=0.05)
    return su.z_to_suspicion(z, config.SPLICE_Z0, config.SPLICE_Z1), {
        "max_abs_z": float(np.max(np.abs(z))),
        "median_sigma": float(np.median(sigma)),
    }


def _illumination(f, bs):
    bs2 = bs * 2
    e = np.stack([su.block_mean(g, bs2) for g in f["chan_grad"]], axis=-1)
    chroma = e / (e.sum(axis=-1, keepdims=True) + 1e-6)
    T = su.block_mean(f["grad"], bs2)
    med = np.median(chroma.reshape(-1, 3), axis=0)
    dev = np.linalg.norm(chroma - med, axis=-1)
    valid = T > np.percentile(T, 25)
    z_ill = su.robust_z(_smooth(np.log(dev + 0.002), 0.8), floor=0.1)
    z_ill[~valid] = 0.0
    ratio = np.log((su.block_mean(f["cgrad"], bs2) + 0.5) / (su.block_mean(f["ygrad"], bs2) + 0.5))
    z_ratio = su.conditional_robust_z(_smooth(ratio, 0.8), _smooth(np.log(T + 1.0), 0.8), nbins=5, floor=0.05)
    z_ratio[~valid] = 0.0
    s_ill = su.one_sided(z_ill, config.SPLICE_Z0, config.SPLICE_Z1)
    s_ratio = su.z_to_suspicion(z_ratio, config.SPLICE_Z0, config.SPLICE_Z1)
    grid = 0.5 * s_ill + 0.5 * s_ratio
    # grid is on the bs*2 raster; resample onto the common bs raster later
    return grid, {"max_illuminant_z": float(z_ill.max()), "max_ratio_z": float(np.max(np.abs(z_ratio)))}


def _edge_texture(f, bs):
    lap_var = su.block_mean(f["laplacian"] ** 2, bs)
    T = su.block_mean(f["grad"], bs)
    edge_density = su.block_mean((f["edges"] > 0).astype(np.float32), bs)
    edge_strength = su.block_mean(f["grad_edge_mag"] * (f["edges"] > 0), bs) / (edge_density + 0.02)
    z1 = su.conditional_robust_z(_smooth(np.log(lap_var + 1.0)), _smooth(np.log(T + 1.0)), nbins=6, floor=0.05)
    z2 = su.conditional_robust_z(_smooth(np.log(edge_strength + 1.0)), _smooth(np.log(edge_density + 0.01)), nbins=6, floor=0.05)
    z = np.sqrt(0.5 * (z1 ** 2 + z2 ** 2))
    return su.one_sided(z, config.SPLICE_Z0 + 0.2, config.SPLICE_Z1), {"max_z": float(z.max())}


def _local_features(f, bs):
    bs2 = bs * 2
    lbp = f["lbp"]
    h, w = lbp.shape
    gh, gw = max(1, h // bs2), max(1, w // bs2)
    crop = lbp[: gh * bs2, : gw * bs2]
    blocks = crop.reshape(gh, bs2, gw, bs2).transpose(0, 2, 1, 3).reshape(gh, gw, -1).astype(np.int64)
    hist = np.zeros((gh, gw, 10), np.float32)
    for k in range(10):
        hist[:, :, k] = (blocks == k).mean(axis=-1)
    global_h = np.median(hist.reshape(-1, 10), axis=0)
    global_h /= global_h.sum() + 1e-9
    chi = 0.5 * ((hist - global_h) ** 2 / (hist + global_h + 1e-6)).sum(axis=-1)
    T = su.block_mean(f["grad"], bs2)
    T = cv2.resize(T, (gw, gh), interpolation=cv2.INTER_AREA) if T.shape != (gh, gw) else T
    z = su.conditional_robust_z(_smooth(np.log(chi + 0.01), 0.8), _smooth(np.log(T + 1.0), 0.8), nbins=6, floor=0.05)
    return su.one_sided(z, config.SPLICE_Z0 + 0.2, config.SPLICE_Z1), {"max_z": float(z.max())}


_METHODS = {
    "ela": _ela,
    "noise": _noise,
    "illumination": _illumination,
    "edge_texture": _edge_texture,
    "local_features": _local_features,
}


def analyze(prep, feats: Dict[str, Any]) -> Dict[str, Any]:
    h, w = prep.gray.shape
    bs = _block_size(prep)
    maps: Dict[str, np.ndarray] = {}
    methods = []
    for key, fn in _METHODS.items():
        name, desc = METHOD_INFO[key]
        entry = {"key": key, "name": name, "description": desc, "category": "splicing"}
        try:
            grid, details = fn(feats, bs)
            m = su.grid_to_image(grid, (w, h), sigma=bs * 0.5)
            maps[key] = m
            entry.update(status="ok", mean=float(m.mean()), peak=float(m.max()),
                         area_percent=float((m > 0.5).mean() * 100.0), details=details)
        except Exception as exc:  # a failing clue must not kill the analysis
            entry.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        methods.append(entry)

    if not maps:
        raise RuntimeError("All splicing clues failed")
    heat = su.fuse_top_two(maps, config.FUSION_PRIMARY)
    return {"heat": heat, "maps": maps, "methods": methods}


def run(prep) -> Dict[str, Any]:
    return analyze(prep, extract_features(prep))
