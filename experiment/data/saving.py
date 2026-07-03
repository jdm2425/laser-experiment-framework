from __future__ import annotations
from pathlib import Path
from datetime import datetime
from typing import Sequence, Dict, Any, Tuple
import numpy as np
import json

def save_spectrum_csv(
    filename: Path,
    wavelengths: Sequence[float],
    intensities: Sequence[float],
    metadata: Dict[str, Any] | None = None,
) -> None:
    """Save a spectrum as a CSV (two columns) and a sidecar JSON metadata file."""
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)

    wl = np.asarray(wavelengths, dtype=float).ravel()
    it = np.asarray(intensities, dtype=float).ravel()

    if wl.size != it.size:
        raise ValueError(f"wavelengths ({wl.size}) and intensities ({it.size}) length mismatch")

    arr = np.column_stack((wl, it))
    # Use savetxt to guarantee one row per pixel, no embedded brackets or ellipses.
    np.savetxt(
        filename,
        arr,
        delimiter=",",
        header="wavelength_nm,intensity_counts",
        comments="",
        fmt="%0.8f,%0.6f",
    )

    meta = dict(metadata or {})
    meta.setdefault("saved_at", datetime.utcnow().isoformat() + "Z")
    meta.setdefault("rows", int(wl.size))
    meta_path = filename.with_suffix(".json")
    with meta_path.open("w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

def load_spectrum_csv(filename: Path) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any] | None]:
    """Load CSV saved by save_spectrum_csv. Returns (wavelengths, intensities, metadata)."""
    filename = Path(filename)
    data = np.loadtxt(filename, delimiter=",", skiprows=1)
    if data.ndim == 1 and data.size == 2:
        data = data.reshape((1, 2))
    wl = data[:, 0].astype(float)
    it = data[:, 1].astype(float)
    meta_path = filename.with_suffix(".json")
    meta = None
    if meta_path.exists():
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
    return wl, it, meta
