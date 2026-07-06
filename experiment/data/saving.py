# experiment/data/saving.py
from __future__ import annotations
from pathlib import Path
from datetime import datetime
from typing import Sequence, Dict, Any
import json
import numpy as np

def save_spectrum_csv(
    filename: Path,
    wavelengths: Sequence[float],
    intensities: Sequence[float],
    metadata: Dict[str, Any] | None = None,
    ) -> None:
    """
    Save a spectrum as a CSV with columns: wavelength_nm,intensity_counts
    and write a sidecar JSON metadata file.
    """
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)

    wl = np.asarray(wavelengths, dtype=float).ravel()
    it = np.asarray(intensities, dtype=float).ravel()

    if wl.size != it.size:
        raise ValueError(f"wavelengths ({wl.size}) and intensities ({it.size}) length mismatch")

    arr = np.column_stack((wl, it))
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
