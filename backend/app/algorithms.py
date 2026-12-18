"""Human-readable algorithm descriptions served by /api/info (values come from config)."""
from __future__ import annotations

from typing import Any, Dict, List

from . import config


def describe_algorithms() -> List[Dict[str, Any]]:
    return [
        {"key": "orb_ransac", "name": "ORB + RANSAC copy-move detection", "category": "Copy-move",
         "description": "ORB keypoints are matched against each other (Hamming distance), filtered with Lowe's ratio test "
                        f"({config.LOWE_RATIO}) and a minimum spatial distance, then a similarity transform is fitted with RANSAC "
                        "(reprojection threshold %.1f px, >= %d inliers). A dense pixel comparison confirms the duplicated area."
                        % (config.RANSAC_REPROJ_THRESHOLD, config.MIN_RANSAC_INLIERS)},
        {"key": "ela", "name": "Error Level Analysis (ELA)", "category": "Splicing",
         "description": f"The image is re-saved as JPEG (quality {config.ELA_QUALITY}) and the difference is compared between blocks of "
                        "similar texture. Regions with a different compression history stand out."},
        {"key": "noise", "name": "Local noise inconsistency", "category": "Splicing",
         "description": "Sensor-noise level per block from Haar diagonal wavelet coefficients (trimmed mean), compared with "
                        "blocks of similar texture."},
        {"key": "illumination", "name": "Colour / illumination inconsistency", "category": "Splicing",
         "description": "Gray-edge illuminant chromaticity and chroma/luma gradient ratio per block versus the image median."},
        {"key": "edge_texture", "name": "Edge / texture inconsistency", "category": "Splicing",
         "description": "Edge sharpness and Laplacian energy relative to local gradient energy."},
        {"key": "local_features", "name": "Local feature analysis (LBP)", "category": "Splicing",
         "description": "Local Binary Pattern histograms per block compared with the image-wide distribution (chi-square)."},
        {"key": "removal", "name": "Object-removal clues", "category": "Object removal",
         "description": "LBP texture entropy, edge discontinuity (centre-surround edge density), Haar noise level, 8x8 block-DCT "
                        "high-frequency energy, SRM-KV residual energy and local smoothness, each compared with the image's own "
                        "noise floor. Skipped when the image has no measurable sensor noise."},
        {"key": "fusion", "name": "Top-two agreement fusion", "category": "Heat-map",
         "description": "Per pixel, heat = %.2f x strongest clue + %.2f x second-strongest clue. A pixel reaches the default "
                        "threshold (%.2f) only when two independent clues agree." %
                        (config.FUSION_PRIMARY, 1 - config.FUSION_PRIMARY, config.DEFAULT_HEAT_THRESHOLD)},
        {"key": "score", "name": "Suspicion score and assessment", "category": "Scoring",
         "description": "0-100 heuristic estimate (not a probability). >= %d: suspicious indicators detected; %d-%d: inconclusive; "
                        "< %d: no significant evidence detected." %
                        (config.SCORE_SUSPICIOUS, config.SCORE_INCONCLUSIVE, config.SCORE_SUSPICIOUS - 1, config.SCORE_INCONCLUSIVE)},
    ]
