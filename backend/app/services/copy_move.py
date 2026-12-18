"""Copy-move forgery detection.

Pipeline
--------
1. ``extract_features``  - ORB keypoints + binary descriptors on a lightly
   denoised grayscale image.
2. ``analyze``
   a. brute-force Hamming self-matching (k nearest neighbours, self removed)
   b. spatial filter  (a match closer than ``MIN_PAIR_DISTANCE_FRACTION`` of
      the image is the same structure seen at another scale, not a duplicate)
   c. Lowe's ratio test + absolute Hamming distance limit
   d. de-duplicate symmetric pairs (A->B and B->A)
   e. RANSAC similarity transform (``cv2.estimateAffinePartial2D``); the
      procedure is repeated so several copied regions can be found
   f. dense verification: the image is warped with the estimated transform and
      compared with itself pixel-by-pixel (textured areas only).  Only pixels
      that really reproduce are put in the suspicion mask.

The mask contains BOTH the source region and its duplicate - copy-move analysis
can prove that two regions are identical, never which one is the original.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

from .. import config
from .stats_utils import local_std

TRANSFORM_COLORS = [(255, 200, 0), (0, 255, 120), (255, 80, 220)]  # BGR


def extract_features(prep) -> Dict[str, Any]:
    orb = cv2.ORB_create(
        nfeatures=config.ORB_FEATURES,
        scaleFactor=1.2,
        nlevels=8,
        edgeThreshold=15,
        patchSize=31,
        fastThreshold=7,
    )
    keypoints, descriptors = orb.detectAndCompute(prep.gray_denoised, None)
    return {"keypoints": list(keypoints or []), "descriptors": descriptors}


def _empty_result(prep, keypoints: int, note: str) -> Dict[str, Any]:
    h, w = prep.gray.shape
    return {
        "map": np.zeros((h, w), np.float32),
        "mask": np.zeros((h, w), np.uint8),
        "keypoints": keypoints,
        "pairs_after_ratio": 0,
        "pairs_after_spatial": 0,
        "inliers": 0,
        "transforms": [],
        "detected": False,
        "match_visualization": None,
        "notes": [note],
        "score": 0.0,
    }


def _match_pairs(keypoints, descriptors, min_dist: float) -> Tuple[List[Tuple[int, int, float]], int]:
    """Return (pairs, n_after_ratio). pairs = [(i, j, hamming)] with i < j."""
    n = len(keypoints)
    k = min(10, n)
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    knn = matcher.knnMatch(descriptors, descriptors, k=k)
    pts = np.array([kp.pt for kp in keypoints], dtype=np.float32)

    pairs: Dict[Tuple[int, int], float] = {}
    after_ratio = 0
    for i, candidates in enumerate(knn):
        valid = []
        for m in candidates:
            j = m.trainIdx
            if j == i:
                continue
            if float(np.hypot(*(pts[i] - pts[j]))) < min_dist:
                continue  # same structure at another octave / neighbouring keypoint
            valid.append(m)
        if not valid:
            continue
        best = valid[0]
        if best.distance > config.MAX_HAMMING_DISTANCE:
            continue
        if len(valid) > 1 and best.distance >= config.LOWE_RATIO * valid[1].distance:
            continue
        after_ratio += 1
        key = (min(i, best.trainIdx), max(i, best.trainIdx))
        if key not in pairs or best.distance < pairs[key]:
            pairs[key] = float(best.distance)
    return [(a, b, d) for (a, b), d in pairs.items()], after_ratio


def _similarity_params(M: np.ndarray) -> Tuple[float, float, float, float]:
    scale = float(math.hypot(M[0, 0], M[1, 0]))
    angle = float(math.degrees(math.atan2(M[1, 0], M[0, 0])))
    return scale, angle, float(M[0, 2]), float(M[1, 2])


def _dense_verify(gray_f: np.ndarray, M: np.ndarray) -> np.ndarray:
    """Pixels p where I(p) reproduces at I(M p); returns a boolean mask."""
    h, w = gray_f.shape
    sentinel = -10000.0
    warped = cv2.warpAffine(
        gray_f, M, (w, h),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_CONSTANT, borderValue=sentinel,
    )
    valid = warped > -5000.0
    # Compare *structure*, not sensor noise: both images are smoothed first, so
    # flat noisy areas (dark corners, sky) do not count as duplicated texture.
    smooth = cv2.GaussianBlur(gray_f, (0, 0), 1.2)
    warped_s = cv2.GaussianBlur(np.where(valid, warped, 0.0).astype(np.float32), (0, 0), 1.2)
    diff = np.abs(smooth - warped_s)
    diff[~valid] = 255.0
    diff_blur = cv2.blur(diff, (9, 9))
    texture = local_std(smooth, 9)
    sim = (diff_blur < config.DENSE_DIFF_TAU) & valid & (texture > config.DENSE_MIN_TEXTURE)
    return sim


def _clean(mask: np.ndarray, min_area: int) -> np.ndarray:
    mask = mask.astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    out = np.zeros_like(mask)
    for lab in range(1, n):
        if stats[lab, cv2.CC_STAT_AREA] >= min_area:
            out[labels == lab] = 1
    return out


def analyze(prep, feats: Dict[str, Any]) -> Dict[str, Any]:
    keypoints = feats["keypoints"]
    descriptors = feats["descriptors"]
    h, w = prep.gray.shape
    n_kp = len(keypoints)
    if descriptors is None or n_kp < 12:
        return _empty_result(
            prep, n_kp,
            "Too few ORB keypoints were found (the image is very smooth or very small), so "
            "copy-move analysis is not informative for this image.",
        )

    min_dist = config.MIN_PAIR_DISTANCE_FRACTION * max(h, w)
    pairs, after_ratio = _match_pairs(keypoints, descriptors, min_dist)
    pts = np.array([kp.pt for kp in keypoints], dtype=np.float32)

    notes: List[str] = []
    transforms: List[Dict[str, Any]] = []
    union_mask = np.zeros((h, w), np.uint8)
    conf_map = np.zeros((h, w), np.float32)
    remaining = list(pairs)
    min_area = max(30, int(config.MIN_REGION_AREA_FRACTION * h * w * 0.5))
    gray_f = prep.gray_denoised.astype(np.float32)
    inlier_pairs_all: List[List[Tuple[int, int]]] = []
    rejected_models = 0

    for _ in range(config.MAX_TRANSFORMS):
        if len(remaining) < config.MIN_RANSAC_INLIERS:
            break
        # both orientations of every pair so either copy direction can be fitted
        src = np.vstack([np.array([pts[a] for a, _, _ in remaining]),
                         np.array([pts[b] for _, b, _ in remaining])]).astype(np.float32)
        dst = np.vstack([np.array([pts[b] for _, b, _ in remaining]),
                         np.array([pts[a] for a, _, _ in remaining])]).astype(np.float32)
        M, inl = cv2.estimateAffinePartial2D(
            src, dst, method=cv2.RANSAC,
            ransacReprojThreshold=config.RANSAC_REPROJ_THRESHOLD,
            maxIters=3000, confidence=0.995,
        )
        if M is None or inl is None:
            break
        inl = inl.ravel().astype(bool)
        m = len(remaining)
        pair_inlier = inl[:m] | inl[m:]
        n_inl = int(pair_inlier.sum())
        if n_inl < config.MIN_RANSAC_INLIERS:
            break
        if transforms:
            best_so_far = max(t["inliers"] for t in transforms)
            if n_inl < max(8, int(0.15 * best_so_far)):
                break  # weak secondary models are far more likely to be coincidences
        # orientation that holds the most inliers defines M
        use_forward = int(inl[:m].sum()) >= int(inl[m:].sum())
        scale, angle, tx, ty = _similarity_params(M)
        inlier_pairs = [(remaining[i][0], remaining[i][1]) for i in range(m) if pair_inlier[i]]
        remaining = [remaining[i] for i in range(m) if not pair_inlier[i]]

        if not (0.5 <= scale <= 2.0):
            rejected_models += 1
            continue
        disp = np.median(np.hypot(*(dst[:m][pair_inlier] - src[:m][pair_inlier]).T))
        if disp < min_dist:
            rejected_models += 1
            continue

        near_translation = abs(angle) < 2.0 and abs(scale - 1.0) < 0.03
        if not near_translation and n_inl < config.MIN_RANSAC_INLIERS_ROTATED:
            rejected_models += 1
            continue

        sim = _dense_verify(gray_f, M)
        src_mask = _clean(sim, min_area)
        area_src = int(src_mask.sum())
        if area_src >= min_area:
            n_cc, _, cc_stats, _ = cv2.connectedComponentsWithStats(src_mask, connectivity=8)
            comp_areas = cc_stats[1:, cv2.CC_STAT_AREA]
            if comp_areas.size and comp_areas.max() < 0.4 * comp_areas.sum():
                area_src = 0  # verified pixels are scattered speckle, not a duplicated object
        if area_src < min_area:
            rejected_models += 1
            notes.append(
                "A geometrically consistent set of keypoint matches was found but the pixels do not "
                "reproduce densely, so it was discarded (typical for repeated natural patterns)."
            )
            continue
        dup_mask = cv2.warpAffine(src_mask, M, (w, h), flags=cv2.INTER_NEAREST)
        dup_mask = (dup_mask > 0).astype(np.uint8)
        region = ((src_mask > 0) | (dup_mask > 0)).astype(np.uint8)
        conf = float(np.clip(0.55 + n_inl / 40.0, 0.55, 1.0))
        conf_map = np.maximum(conf_map, region.astype(np.float32) * conf)
        union_mask |= region
        idx = len(transforms)
        transforms.append({
            "index": idx + 1,
            "inliers": n_inl,
            "dx": round(tx, 1), "dy": round(ty, 1),
            "rotation_deg": round(angle, 2),
            "scale": round(scale, 3),
            "source_area_px": area_src,
            "duplicate_area_px": int(dup_mask.sum()),
            "area_fraction": round(float(region.sum()) / float(h * w), 5),
            "confidence": round(conf, 3),
            "color": TRANSFORM_COLORS[idx % len(TRANSFORM_COLORS)],
            "forward": bool(use_forward),
        })
        inlier_pairs_all.append(inlier_pairs)

    total_inliers = int(sum(t["inliers"] for t in transforms))
    detected = len(transforms) > 0

    # ---- visualisation ----------------------------------------------------
    vis = prep.bgr.copy()
    dark = (vis.astype(np.float32) * 0.55).astype(np.uint8)
    vis = dark
    drawn = set()
    for t_idx, plist in enumerate(inlier_pairs_all):
        color = TRANSFORM_COLORS[t_idx % len(TRANSFORM_COLORS)]
        for a, b in plist:
            p1 = tuple(int(round(v)) for v in pts[a])
            p2 = tuple(int(round(v)) for v in pts[b])
            cv2.line(vis, p1, p2, color, 1, cv2.LINE_AA)
            cv2.circle(vis, p1, 4, color, 1, cv2.LINE_AA)
            cv2.circle(vis, p2, 4, color, -1, cv2.LINE_AA)
            drawn.add(a); drawn.add(b)
    if detected:
        contours, _ = cv2.findContours(union_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vis, contours, -1, (255, 255, 255), 1, cv2.LINE_AA)
    # all keypoints that survived the ratio/spatial tests but were not verified
    for a, b, _ in remaining:
        for idx_ in (a, b):
            if idx_ not in drawn:
                cv2.circle(vis, tuple(int(round(v)) for v in pts[idx_]), 2, (60, 160, 255), -1, cv2.LINE_AA)

    if not detected:
        if pairs:
            notes.append(
                f"{len(pairs)} descriptor pairs passed the ratio and distance tests, but none formed a "
                "geometrically consistent, densely verified duplicated region."
            )
        else:
            notes.append("No descriptor pair passed the Lowe ratio test and spatial filters.")

    score = 0.0
    if detected:
        best = max(transforms, key=lambda t: t["inliers"])
        area_frac = float(union_mask.sum()) / float(h * w)
        score = 100.0 * (0.55 * min(1.0, best["inliers"] / 25.0) + 0.45 * min(1.0, area_frac / 0.03))
        score = max(score, 50.0)

    heat = cv2.GaussianBlur(conf_map, (0, 0), 1.5) if detected else conf_map
    return {
        "map": np.clip(heat, 0, 1).astype(np.float32),
        "mask": union_mask,
        "keypoints": n_kp,
        "pairs_after_ratio": int(after_ratio),
        "pairs_after_spatial": int(len(pairs)),
        "inliers": total_inliers,
        "transforms": transforms,
        "detected": detected,
        "match_visualization": vis,
        "notes": notes,
        "score": float(min(100.0, score)),
        "rejected_models": rejected_models,
    }


def run(prep) -> Dict[str, Any]:
    return analyze(prep, extract_features(prep))
