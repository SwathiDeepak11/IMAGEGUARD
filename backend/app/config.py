"""Central configuration for IMAGEGUARD AI.

Every tunable value used by the forensic engine lives here so the thresholds
documented in the README / About page and the thresholds used by the code can
never drift apart.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "IMAGEGUARD AI"
APP_VERSION = "1.0.0"
APP_TAGLINE = "Intelligent Image Forgery Detection and Localization System"
ALGORITHM_VERSION = "classical-forensics-1.0"

# --------------------------------------------------------------------------- #
# Storage layout (all paths are resolved here; routes never build paths from
# user input).  IMAGEGUARD_DATA_DIR lets the automated tests use a temp folder.
# --------------------------------------------------------------------------- #
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("IMAGEGUARD_DATA_DIR", str(BACKEND_DIR))).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
RESULTS_DIR = DATA_DIR / "results"
REPORTS_DIR = DATA_DIR / "reports"
DEMO_DIR = DATA_DIR / "demo"
DATABASE_PATH = DATA_DIR / "imageguard.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

# --------------------------------------------------------------------------- #
# Network / CORS
# --------------------------------------------------------------------------- #
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
]

# --------------------------------------------------------------------------- #
# Upload rules
# --------------------------------------------------------------------------- #
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB
MAX_IMAGE_PIXELS = 60_000_000        # decompression-bomb guard
MIN_IMAGE_SIDE = 64                  # px

# --------------------------------------------------------------------------- #
# Analysis
# --------------------------------------------------------------------------- #
ANALYSIS_TYPES = ("full", "copy_move", "splicing", "object_removal")
ANALYSIS_LABELS = {
    "full": "Full forensic analysis",
    "copy_move": "Copy-move analysis",
    "splicing": "Splicing analysis",
    "object_removal": "Object-removal analysis",
}
ANALYSIS_MAX_DIM = 1024          # longest side used by the detectors
LOW_RESOLUTION_SIDE = 256        # below this the result is flagged unreliable
DEFAULT_HEAT_THRESHOLD = 0.50    # binary-mask threshold on the fused heat-map
MIN_REGION_AREA_FRACTION = 0.0015  # smallest region kept (fraction of image)
MAX_REPORTED_REGIONS = 12

# Copy-move (ORB + Lowe ratio + RANSAC + dense verification)
ORB_FEATURES = 6000
LOWE_RATIO = 0.75
MAX_HAMMING_DISTANCE = 48
MIN_PAIR_DISTANCE_FRACTION = 0.05   # of the longest image side
RANSAC_REPROJ_THRESHOLD = 3.0
MIN_RANSAC_INLIERS = 8             # near-pure translations (the typical copy-move)
MIN_RANSAC_INLIERS_ROTATED = 14    # rotated / scaled transforms need more support
MAX_TRANSFORMS = 3
DENSE_DIFF_TAU = 5.0               # mean abs difference of the smoothed gray images (0-255)
DENSE_MIN_TEXTURE = 4.0            # local std of the smoothed image below this is "flat" (ignored)

# ELA
ELA_QUALITY = 90

# Splicing clues: robust z-score (median/MAD, texture-conditioned) mapped to
# suspicion 0..1 between SPLICE_Z0 (normal variation) and SPLICE_Z1 (extreme).
SPLICE_Z0 = 2.5
SPLICE_Z1 = 6.0

# Score -> assessment mapping (documented in README / About)
SCORE_SUSPICIOUS = 55.0
SCORE_INCONCLUSIVE = 30.0

# Fusion of the per-clue suspicion maps ("top-two agreement"):
#   heat = FUSION_PRIMARY * strongest_clue + (1 - FUSION_PRIMARY) * second_strongest_clue
# A pixel therefore reaches the default threshold (0.5) only when two
# independent clues agree, or one clue is completely saturated.
FUSION_PRIMARY = 0.5

# Object-removal clues compare each block with the image's own noise floor;
# below this sigma (8-bit levels) the image has no measurable sensor noise
# (heavily denoised / synthetic / very low quality) and those clues are skipped.
MIN_NOISE_FLOOR = 0.8

# History / dashboard
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


def ensure_directories() -> None:
    """Create the storage folders if they do not exist yet."""
    for folder in (UPLOAD_DIR, RESULTS_DIR, REPORTS_DIR, DEMO_DIR):
        folder.mkdir(parents=True, exist_ok=True)
