"""Forensic analysis orchestrator.

``run_analysis`` executes the real processing stages in order and reports each
stage through the ``progress`` callback so the user interface can show what the
backend is actually doing:

    preprocessing -> features -> detection -> heatmap

(the PDF report is produced afterwards by the caller, stage ``report``).
Individual detector failures never abort the run: the failing method is marked
``failed`` and the result is flagged as partial.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .. import config
from . import copy_move, heatmap, object_removal, preprocessing, splicing
from . import residual_backend

STAGES: List[Tuple[str, str]] = [
    ("uploading", "Uploading image"),
    ("preprocessing", "Preprocessing image"),
    ("features", "Extracting image features"),
    ("detection", "Detecting suspicious regions"),
    ("heatmap", "Generating heatmap"),
    ("report", "Preparing forensic report"),
]

CATEGORY_LABELS = {
    "copy_move": "Copy-move forgery",
    "splicing": "Image splicing",
    "object_removal": "Object removal / inpainting",
}
ASSESSMENT_LABELS = {
    "no_evidence": "No significant evidence detected",
    "suspicious": "Suspicious indicators detected",
    "inconclusive": "Inconclusive",
}
CM_KEY = ("copy_move", "orb_ransac")

COMMON_LIMITATIONS = [
    "An authentic-looking result does NOT establish that an image is genuine. Skilled manipulation, "
    "re-compression, resizing, screenshots and social-media processing can hide every clue examined here.",
    "The suspicion score is an algorithmic estimate produced by heuristic thresholds. It is not a probability "
    "and has not been validated on a large benchmark.",
    "Highlighted regions are forensic clues. Natural scene content (flat sky, shadows, repeated patterns, "
    "depth-of-field blur, in-camera denoising) can also produce them.",
    "Detection quality depends on image resolution, JPEG quality and the capture device. Images downscaled to "
    f"{config.ANALYSIS_MAX_DIM}px for analysis lose fine noise evidence.",
]
CATEGORY_LIMITATIONS = {
    "copy_move": "Copy-move analysis shows that two regions are near-identical; it cannot tell which one is the "
                 "original. Heavily rotated, scaled, blurred or re-sampled copies and repeated textures (bricks, "
                 "windows, foliage) can be missed or mis-flagged.",
    "splicing": "ELA, noise, illumination, edge and texture inconsistencies are clues, not proof of splicing. They "
                "are weaker on heavily compressed, resized or screenshot images, and a careful composite saved at "
                "a uniform quality can evade all of them.",
    "object_removal": "Reliably identifying object removal from a single final image is difficult and cannot be "
                      "guaranteed with classical image analysis alone. Patch-based fills that copy real texture are "
                      "often invisible to these clues, while naturally smooth areas (denoised phone photos, shadows, "
                      "clipped blacks) can be flagged.",
}


def _noop(stage: str) -> None:
    return None


def _colored_map(m: np.ndarray) -> np.ndarray:
    return heatmap.colorize(m)


def _write(path: Path, img: np.ndarray, jpeg_quality: Optional[int] = None) -> None:
    params = [cv2.IMWRITE_JPEG_QUALITY, jpeg_quality] if jpeg_quality else []
    if not cv2.imwrite(str(path), img, params):
        raise IOError(f"Could not write {path.name}")


def evaluate_against_truth(mask: np.ndarray, truth_path: Path) -> Optional[Dict[str, Any]]:
    """Compare the predicted mask with the known mask of a synthetic demonstration."""
    truth = cv2.imread(str(truth_path), cv2.IMREAD_GRAYSCALE)
    if truth is None:
        return None
    truth = cv2.resize(truth, (mask.shape[1], mask.shape[0]), interpolation=cv2.INTER_NEAREST) > 127
    pred = mask > 0
    tp = float((pred & truth).sum())
    fp = float((pred & ~truth).sum())
    fn = float((~pred & truth).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    return {
        "precision": round(precision, 3), "recall": round(recall, 3), "iou": round(iou, 3),
        "note": "Computed against the known mask of this synthetic demonstration.",
    }


def _region_score(mask_cat: np.ndarray, heat_cat: np.ndarray, regions_cat: List[Dict[str, Any]]) -> float:
    """Heuristic 0-100 score for a spatial (heat-map based) category."""
    h, w = heat_cat.shape
    if not regions_cat:
        return round(float(20.0 * np.clip(heat_cat.max() / config.DEFAULT_HEAT_THRESHOLD, 0, 1)), 1)
    best = max(regions_cat, key=lambda r: r["mean_heat"] * np.sqrt(r["area_px"]))
    n_methods = len(best["contributors"])
    s_heat = np.clip((best["mean_heat"] - 0.5) / 0.3, 0, 1)
    s_area = np.clip((best["area_percent"] / 100.0) / 0.03, 0, 1)
    s_methods = np.clip((n_methods - 1) / 2.0, 0, 1)
    return round(float(40.0 + 60.0 * (0.45 * s_heat + 0.35 * s_area + 0.20 * s_methods)), 1)


def run_analysis(
    image_path: Path,
    out_dir: Path,
    analysis_type: str,
    progress: Callable[[str], None] = _noop,
    threshold: float = config.DEFAULT_HEAT_THRESHOLD,
    truth_mask_path: Optional[Path] = None,
) -> Dict[str, Any]:
    if analysis_type not in config.ANALYSIS_TYPES:
        raise ValueError(f"Unknown analysis type: {analysis_type}")
    out_dir.mkdir(parents=True, exist_ok=True)
    timings: Dict[str, float] = {}
    started = time.perf_counter()
    run_cm = analysis_type in ("full", "copy_move")
    run_sp = analysis_type in ("full", "splicing")
    run_or = analysis_type in ("full", "object_removal")
    warnings: List[str] = []

    # ---- stage: preprocessing ------------------------------------------- #
    progress("preprocessing")
    t = time.perf_counter()
    prep = preprocessing.prepare_from_path(image_path)
    h, w = prep.gray.shape
    timings["preprocessing"] = time.perf_counter() - t

    # ---- stage: feature extraction --------------------------------------- #
    progress("features")
    t = time.perf_counter()
    feats: Dict[str, Any] = {}
    failures: Dict[str, str] = {}
    for key, flag, module in (("copy_move", run_cm, copy_move), ("splicing", run_sp, splicing),
                              ("object_removal", run_or, object_removal)):
        if not flag:
            continue
        try:
            feats[key] = module.extract_features(prep)
        except Exception as exc:
            failures[key] = f"{type(exc).__name__}: {exc}"
    timings["features"] = time.perf_counter() - t

    # ---- stage: detection ------------------------------------------------ #
    progress("detection")
    t = time.perf_counter()
    cm_res = sp_res = or_res = None
    if "copy_move" in feats:
        try:
            cm_res = copy_move.analyze(prep, feats["copy_move"])
        except Exception as exc:
            failures["copy_move"] = f"{type(exc).__name__}: {exc}"
    if "splicing" in feats:
        try:
            sp_res = splicing.analyze(prep, feats["splicing"])
        except Exception as exc:
            failures["splicing"] = f"{type(exc).__name__}: {exc}"
    if "object_removal" in feats:
        try:
            or_res = object_removal.analyze(prep, feats["object_removal"])
        except Exception as exc:
            failures["object_removal"] = f"{type(exc).__name__}: {exc}"
    timings["detection"] = time.perf_counter() - t
    for cat, msg in failures.items():
        warnings.append(f"{CATEGORY_LABELS[cat]} analysis failed and was skipped ({msg}). Results are partial.")
    if not any([cm_res, sp_res, or_res]):
        raise RuntimeError("Every selected analysis method failed: " + "; ".join(failures.values()))

    # ---- stage: heat-map generation -------------------------------------- #
    progress("heatmap")
    t = time.perf_counter()
    category_heats: Dict[str, np.ndarray] = {}
    method_maps: Dict[Tuple[str, str], np.ndarray] = {}
    method_names: Dict[Tuple[str, str], str] = {}
    methods: List[Dict[str, Any]] = []

    if cm_res is not None:
        category_heats["copy_move"] = cm_res["map"]
        method_maps[CM_KEY] = cm_res["map"]
        method_names[CM_KEY] = "ORB keypoints + RANSAC + dense verification"
        methods.append({
            "key": "orb_ransac", "name": "ORB keypoints + RANSAC + dense verification", "category": "copy_move",
            "status": "ok", "description": "Self-matching of ORB descriptors with Lowe's ratio test, RANSAC similarity "
            "transform estimation and pixel-level dense verification.",
            "peak": float(cm_res["map"].max()), "mean": float(cm_res["map"].mean()),
            "area_percent": float((cm_res["map"] > 0.5).mean() * 100.0), "details": {
                "keypoints": cm_res["keypoints"], "pairs_after_ratio": cm_res["pairs_after_ratio"],
                "pairs_after_spatial": cm_res["pairs_after_spatial"], "inliers": cm_res["inliers"]},
        })
    elif "copy_move" in failures:
        methods.append({"key": "orb_ransac", "name": "ORB keypoints + RANSAC + dense verification",
                        "category": "copy_move", "status": "failed", "error": failures["copy_move"]})
    for cat, res in (("splicing", sp_res), ("object_removal", or_res)):
        if res is None:
            continue
        category_heats[cat] = res["heat"]
        for entry in res["methods"]:
            methods.append(entry)
            if entry["key"] in res["maps"]:
                method_maps[(cat, entry["key"])] = res["maps"][entry["key"]]
                method_names[(cat, entry["key"])] = entry["name"]

    fused = np.maximum.reduce(list(category_heats.values()))
    mask = heatmap.binary_mask(fused, threshold)
    regions = heatmap.extract_regions(mask, category_heats, method_maps, method_names, CATEGORY_LABELS)

    # per-category scores
    scores: Dict[str, float] = {}
    if cm_res is not None:
        scores["copy_move"] = round(float(cm_res["score"]), 1)
    for cat in ("splicing", "object_removal"):
        if cat in category_heats:
            m_cat = heatmap.binary_mask(category_heats[cat], threshold)
            r_cat = heatmap.extract_regions(m_cat, {cat: category_heats[cat]},
                                            {k: v for k, v in method_maps.items() if k[0] == cat},
                                            method_names, CATEGORY_LABELS)
            scores[cat] = _region_score(m_cat, category_heats[cat], r_cat)

    top_cat = max(scores, key=scores.get)
    score = scores[top_cat]
    if sum(1 for v in scores.values() if v >= 40) >= 2:
        score = min(100.0, score + 5.0)
    score = round(float(score), 1)

    # ---- assessment ------------------------------------------------------ #
    if score >= config.SCORE_SUSPICIOUS:
        assessment = "suspicious"
    elif score >= config.SCORE_INCONCLUSIVE:
        assessment = "inconclusive"
    else:
        assessment = "no_evidence"
    reliability_notes: List[str] = []
    min_side = min(prep.original_size)
    if min_side < config.LOW_RESOLUTION_SIDE:
        reliability_notes.append(f"The image is small ({prep.original_size[0]}x{prep.original_size[1]} px); "
                                 "block statistics are unreliable at this resolution.")
    if or_res is not None and not or_res["noise_floor_ok"] and analysis_type == "object_removal":
        reliability_notes.append("No measurable sensor-noise floor was found, so most object-removal clues were skipped.")
    if failures and assessment == "no_evidence":
        reliability_notes.append("Some analyses failed, so the absence of indicators is not informative.")
    if reliability_notes and assessment == "no_evidence":
        assessment = "inconclusive"
    category = CATEGORY_LABELS[top_cat] if assessment != "no_evidence" else "None detected"

    # ---- visualisations --------------------------------------------------- #
    heat_u8 = heatmap.to_u8(fused)
    colored = heatmap.colorize(fused)
    overlay = heatmap.make_overlay(prep.bgr, fused, mask)
    files: Dict[str, str] = {}

    def save(name: str, img: np.ndarray, q: Optional[int] = None) -> None:
        _write(out_dir / name, img, q)
        files[name.rsplit(".", 1)[0]] = name

    save("original.jpg", prep.bgr, 92)
    save("heat.png", heat_u8)
    save("heatmap.png", colored)
    save("mask.png", mask)
    save("overlay.png", overlay)
    save("comparison.jpg", heatmap.side_by_side(prep.bgr, overlay), 90)
    thumb_scale = 320.0 / max(h, w)
    save("thumb.jpg", cv2.resize(prep.bgr, (max(1, int(w * thumb_scale)), max(1, int(h * thumb_scale))),
                                 interpolation=cv2.INTER_AREA), 80)
    if cm_res is not None and cm_res.get("match_visualization") is not None:
        save("copy_move_matches.jpg", cm_res["match_visualization"], 90)
    if sp_res is not None:
        ela = feats["splicing"]["ela"].mean(axis=2)
        save("ela.png", heatmap.colorize(heatmap.scale_for_display(ela)))
    for (cat, key), m in method_maps.items():
        name = f"map_{key}.png"
        _write(out_dir / name, _colored_map(m))
        files[f"map_{key}"] = name

    truth_eval = evaluate_against_truth(mask, truth_mask_path) if truth_mask_path else None
    timings["heatmap"] = time.perf_counter() - t
    duration = time.perf_counter() - started

    # ---- explanations ------------------------------------------------------ #
    explanations: List[str] = []
    if prep.resized:
        explanations.append(
            f"The image ({prep.original_size[0]}x{prep.original_size[1]} px) was downscaled to "
            f"{w}x{h} px for analysis; the original file was left untouched.")
    if cm_res is not None:
        if cm_res["detected"]:
            for tr in cm_res["transforms"]:
                explanations.append(
                    f"Copy-move: {tr['inliers']} ORB keypoint pairs form a geometrically consistent duplicate "
                    f"(shift {tr['dx']:+.0f}, {tr['dy']:+.0f} px, rotation {tr['rotation_deg']:.1f} deg, scale "
                    f"{tr['scale']:.2f}); dense pixel comparison confirms about {tr['area_fraction'] * 100:.1f}% of "
                    "the image is duplicated (source and copy are both highlighted).")
        else:
            explanations.append(
                f"Copy-move: {cm_res['keypoints']} ORB keypoints were extracted and "
                f"{cm_res['pairs_after_spatial']} candidate pairs survived the ratio test (Lowe ratio "
                f"{config.LOWE_RATIO}); no geometrically consistent, densely verified duplicate was found.")
    if sp_res is not None:
        flagged = [m for m in sp_res["methods"] if m.get("status") == "ok" and m["area_percent"] > 0.3]
        if flagged:
            names = ", ".join(f"{m['name']} ({m['area_percent']:.1f}% of the image)" for m in flagged)
            explanations.append(f"Splicing clues above the 0.5 level: {names}. A region is highlighted only where "
                                "at least two clues agree.")
        else:
            explanations.append("Splicing: none of the ELA, noise, illumination, edge/texture or local-feature clues "
                                "showed a coherent area that disagrees with the rest of the image.")
    if or_res is not None:
        if not or_res["noise_floor_ok"]:
            explanations.append(
                f"Object removal: the image has no measurable sensor-noise floor (sigma "
                f"{or_res['noise_floor_sigma']:.2f} < {config.MIN_NOISE_FLOOR}), so the noise-based clues were skipped.")
        else:
            flagged = [m for m in or_res["methods"] if m.get("status") == "ok" and m["area_percent"] > 0.3]
            if flagged:
                names = ", ".join(f"{m['name']} ({m['area_percent']:.1f}%)" for m in flagged)
                explanations.append(f"Object removal: unusually smooth / noise-free patches were seen in: {names}. "
                                    f"The image noise floor is about sigma {or_res['noise_floor_sigma']:.2f}.")
            else:
                explanations.append("Object removal: no patch was markedly smoother than the image's own noise floor.")
    if regions:
        r = regions[0]
        who = ", ".join(c["name"] for c in r["contributors"][:4]) or "combined evidence"
        explanations.append(f"Strongest region (#1) covers {r['area_percent']:.1f}% of the image; contributing "
                            f"methods: {who}.")
    else:
        explanations.append(f"No region reached the heat-map threshold of {threshold:.2f}.")

    limitations = list(COMMON_LIMITATIONS)
    for cat in category_heats:
        limitations.append(CATEGORY_LIMITATIONS[cat])
    limitations.extend(reliability_notes)

    findings: Dict[str, Any] = {
        "analysis_type": analysis_type,
        "assessment": assessment,
        "assessment_label": ASSESSMENT_LABELS[assessment],
        "suspicion_score": score,
        "score_breakdown": scores,
        "category": category,
        "heat_threshold": threshold,
        "region_count": len(regions),
        "regions": regions,
        "methods": methods,
        "copy_move": None if cm_res is None else {
            "detected": cm_res["detected"], "keypoints": cm_res["keypoints"],
            "pairs_after_ratio": cm_res["pairs_after_ratio"], "pairs_after_spatial": cm_res["pairs_after_spatial"],
            "inliers": cm_res["inliers"], "transforms": cm_res["transforms"], "notes": cm_res["notes"],
        },
        "object_removal_context": None if or_res is None else {
            "noise_floor_sigma": round(or_res["noise_floor_sigma"], 3), "noise_floor_ok": or_res["noise_floor_ok"]},
        "explanations": explanations,
        "limitations": limitations,
        "warnings": warnings,
        "image": {
            "analysis_width": w, "analysis_height": h,
            "original_width": prep.original_size[0], "original_height": prep.original_size[1],
            "scale": round(prep.scale, 4), "resized": prep.resized,
        },
        "visualizations": files,
        "timings": {k: round(v, 3) for k, v in timings.items()},
        "duration_seconds": round(duration, 3),
        "residual_backend": residual_backend.backend_name(),
        "algorithm_version": config.ALGORITHM_VERSION,
        "ground_truth_evaluation": truth_eval,
    }
    return findings
