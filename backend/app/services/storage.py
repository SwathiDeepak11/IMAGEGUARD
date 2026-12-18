"""Safe file handling: unique ids, exclusive creation, path confinement and cleanup."""
from __future__ import annotations

import re
import shutil
import uuid
from pathlib import Path
from typing import Optional, Tuple

from .. import config

ID_RE = re.compile(r"^IG-[0-9A-F]{10}$")
FILE_NAME_RE = re.compile(r"^[a-z0-9_]{1,40}\.(png|jpg)$")


def is_valid_id(value: str) -> bool:
    return bool(value and ID_RE.match(value))


def new_id() -> str:
    return "IG-" + uuid.uuid4().hex[:10].upper()


def save_upload(data: bytes, extension: str) -> Tuple[str, str]:
    """Write an upload under a generated name. Never overwrites an existing file."""
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    for _ in range(10):
        inv_id = new_id()
        stored = f"{inv_id}{extension}"
        target = config.UPLOAD_DIR / stored
        try:
            with open(target, "xb") as fh:  # 'x' = fail if it already exists
                fh.write(data)
            return inv_id, stored
        except FileExistsError:
            continue
    raise RuntimeError("Could not allocate a unique investigation id")


def resolve_under(root: Path, relative: Optional[str]) -> Optional[Path]:
    """Resolve ``relative`` below ``root``; return None if it escapes the folder."""
    if not relative:
        return None
    candidate = (config.DATA_DIR / relative).resolve()
    root = root.resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate


def upload_path(stored_filename: str) -> Optional[Path]:
    return resolve_under(config.UPLOAD_DIR, f"uploads/{stored_filename}")


def results_dir(inv_id: str) -> Path:
    if not is_valid_id(inv_id):
        raise ValueError("invalid investigation id")
    return config.RESULTS_DIR / inv_id


def report_file(inv_id: str) -> Path:
    if not is_valid_id(inv_id):
        raise ValueError("invalid investigation id")
    return config.REPORTS_DIR / f"{inv_id}.pdf"


def reset_results(inv_id: str) -> Path:
    """Fresh, empty results folder for an investigation."""
    target = results_dir(inv_id)
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)
    return target


def delete_files(inv_id: str, stored_filename: Optional[str]) -> None:
    """Remove every file that belongs to one investigation (upload, results, report)."""
    if not is_valid_id(inv_id):
        return
    if stored_filename:
        p = upload_path(stored_filename)
        if p and p.exists():
            try:
                p.unlink()
            except OSError:
                pass
    shutil.rmtree(results_dir(inv_id), ignore_errors=True)
    rp = report_file(inv_id)
    if rp.exists():
        try:
            rp.unlink()
        except OSError:
            pass
