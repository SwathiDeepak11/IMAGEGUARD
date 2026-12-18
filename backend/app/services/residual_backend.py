"""High-pass residual extraction (SRM "KV" kernel).

The residual suppresses image content and exposes the noise / processing
fingerprint of the pixels.  The default implementation uses OpenCV on the CPU.
If PyTorch happens to be installed, the same convolution is also executed with
``torch.nn.functional.conv2d`` and used only when it reproduces the OpenCV
result; any failure silently falls back to OpenCV so the application never
depends on PyTorch.
"""
from __future__ import annotations

import cv2
import numpy as np

KV_KERNEL = (
    np.array(
        [
            [-1, 2, -2, 2, -1],
            [2, -6, 8, -6, 2],
            [-2, 8, -12, 8, -2],
            [2, -6, 8, -6, 2],
            [-1, 2, -2, 2, -1],
        ],
        dtype=np.float32,
    )
    / 12.0
)

_torch_state = {"checked": False, "torch": None}


def _get_torch():
    if not _torch_state["checked"]:
        _torch_state["checked"] = True
        try:  # optional dependency
            import torch  # type: ignore

            _torch_state["torch"] = torch
        except Exception:
            _torch_state["torch"] = None
    return _torch_state["torch"]


def backend_name() -> str:
    return "pytorch-cpu (optional)" if _get_torch() is not None else "opencv-cpu"


def kv_residual(gray: np.ndarray) -> np.ndarray:
    """Return the KV high-pass residual of a grayscale image (float32, same size)."""
    g = gray.astype(np.float32)
    ref = cv2.filter2D(g, cv2.CV_32F, KV_KERNEL, borderType=cv2.BORDER_REFLECT_101)
    torch = _get_torch()
    if torch is None:
        return ref
    try:
        with torch.no_grad():
            x = torch.from_numpy(g)[None, None]
            k = torch.from_numpy(KV_KERNEL)[None, None]
            x = torch.nn.functional.pad(x, (2, 2, 2, 2), mode="reflect")
            out = torch.nn.functional.conv2d(x, k)[0, 0].numpy()
        if out.shape == ref.shape and np.allclose(out, ref, atol=1e-3):
            return out.astype(np.float32)
    except Exception:
        pass
    return ref
