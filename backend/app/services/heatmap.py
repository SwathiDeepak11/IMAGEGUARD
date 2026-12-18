"""Heat-map, binary mask, overlay and suspicious-region extraction.

All visualisations are computed from the fused per-method suspicion maps; no
region is ever coloured without a numeric contribution from at least one
implemented analysis method.
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

import cv2
import numpy as np

from .. import config

# Dark navy -> violet -> magenta -> red -> amber (BGR key colours)
_KEYS = [
    (0.00, (40, 22, 12)),
    (0.30, (140, 40, 90)),
    (0.55, (200, 40, 170)),
    (0.78, (60, 50, 235)),
    (1.00, (40, 200, 255)),
]


def _build_lut() -> np.ndarray:
    xs = np.linspace(0, 1, 256)
    lut = np.zeros((256, 3), np.uint8)
    pos = [k[0] for k in _KEYS]
    for c in range(3):
        vals = [k[1][c] for k in _KEYS]
        lut[:, c] = np.clip(np.interp(xs, pos, vals), 0, 255).astype(np.uint8)
    return lut


_LUT = _build_lut()


def to_u8(heat: np.ndarray) -> np.ndarray:
    return np.clip(heat * 255.0 + 0.5, 0, 255).astype(np.uint8)


def colorize(heat: np.ndarray) -> np.ndarray:
    """Float [0,1] heat -> BGR colour image (consistent colour scale)."""
    return _LUT[to_u8(heat)]


def binary_mask(heat: np.ndarray, threshold: float = config.DEFAULT_HEAT_THRESHOLD,
                min_area_fraction: float = config.MIN_REGION_AREA_FRACTION) -> np.ndarray:
    """Binary suspicious-region mask (0/255).

    Documented rule: pixels with fused heat >= ``threshold`` are kept, a 3x3
    opening removes speckle and connected components smaller than
    ``min_area_fraction`` of the image are discarded.
    """
    h, w = heat.shape
    raw = (heat >= threshold).astype(np.uint8)
    raw = cv2.morphologyEx(raw, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(raw, connectivity=8)
    min_area = max(16, int(min_area_fraction * h * w))
    keep = np.zeros_like(raw)
    for lab in range(1, n):
        if stats[lab, cv2.CC_STAT_AREA] >= min_area:
            keep[labels == lab] = 1
    return (keep * 255).astype(np.uint8)


def make_overlay(bgr: np.ndarray, heat: np.ndarray, mask: np.ndarray, opacity: float = 0.55) -> np.ndarray:
    """Transparent purple -> red overlay on the suspicious pixels + region outlines."""
    base = bgr.astype(np.float32)
    purple = np.array([170, 40, 150], np.float32)   # BGR
    red = np.array([50, 40, 235], np.float32)
    t = np.clip((heat - 0.3) / 0.7, 0.0, 1.0)[..., None]
    colour = purple * (1 - t) + red * t
    alpha = (mask > 0).astype(np.float32)
    alpha = cv2.GaussianBlur(alpha, (0, 0), 1.2) * opacity
    out = base * (1 - alpha[..., None]) + colour * alpha[..., None]
    out = np.clip(out, 0, 255).astype(np.uint8)
    contours, _ = cv2.findContours((mask > 0).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, contours, -1, (255, 255, 255), 1, cv2.LINE_AA)
    return out


def scale_for_display(a: np.ndarray, percentile: float = 99.0) -> np.ndarray:
    """Normalise an arbitrary non-negative map for display (e.g. the ELA image)."""
    a = a.astype(np.float32)
    top = max(float(np.percentile(a, percentile)), 1e-6)
    return np.clip(a / top, 0, 1)


def side_by_side(left: np.ndarray, right: np.ndarray, labels: Tuple[str, str] = ("ORIGINAL", "ANALYSED")) -> np.ndarray:
    h = left.shape[0]
    canvas = np.hstack([left, np.full((h, 6, 3), 24, np.uint8), right])
    for text, x in ((labels[0], 10), (labels[1], left.shape[1] + 16)):
        cv2.putText(canvas, text, (x, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(canvas, text, (x, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
    return canvas


def extract_regions(
    mask: np.ndarray,
    category_heats: Dict[str, np.ndarray],
    method_maps: Dict[Tuple[str, str], np.ndarray],
    method_names: Dict[Tuple[str, str], str],
    category_labels: Dict[str, str],
    max_regions: int = config.MAX_REPORTED_REGIONS,
    contributor_min: float = 0.30,
) -> List[Dict[str, Any]]:
    """Connected components of the mask with the methods that contributed to each."""
    h, w = mask.shape
    n, labels, stats, centroids = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), connectivity=8)
    regions: List[Dict[str, Any]] = []
    for lab in range(1, n):
        area = int(stats[lab, cv2.CC_STAT_AREA])
        sel = labels == lab
        x, y = int(stats[lab, cv2.CC_STAT_LEFT]), int(stats[lab, cv2.CC_STAT_TOP])
        bw, bh = int(stats[lab, cv2.CC_STAT_WIDTH]), int(stats[lab, cv2.CC_STAT_HEIGHT])
        cat_scores = {c: float(hm[sel].mean()) for c, hm in category_heats.items()}
        best_cat = max(cat_scores, key=cat_scores.get)
        contributors = []
        for (cat, key), m in method_maps.items():
            mean_val = float(m[sel].mean())
            if mean_val >= contributor_min:
                contributors.append({
                    "method": key, "name": method_names.get((cat, key), key), "category": cat,
                    "mean_suspicion": round(mean_val, 3),
                })
        contributors.sort(key=lambda c: -c["mean_suspicion"])
        heat_here = category_heats[best_cat][sel]
        regions.append({
            "bbox": {"x": x, "y": y, "width": bw, "height": bh},
            "bbox_fraction": {"x": round(x / w, 4), "y": round(y / h, 4),
                              "width": round(bw / w, 4), "height": round(bh / h, 4)},
            "area_px": area,
            "area_percent": round(100.0 * area / float(h * w), 3),
            "mean_heat": round(float(heat_here.mean()), 3),
            "peak_heat": round(float(heat_here.max()), 3),
            "category": best_cat,
            "category_label": category_labels.get(best_cat, best_cat),
            "contributors": contributors,
            "_strength": float(heat_here.mean()) * np.sqrt(area),
        })
    regions.sort(key=lambda r: -r["_strength"])
    regions = regions[:max_regions]
    for i, r in enumerate(regions, 1):
        r["id"] = i
        r.pop("_strength", None)
    return regions
