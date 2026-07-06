# experiment/data/saving.py
"""
Spectrum CSV saver + loader.

CSV format:
# key: value          <-- optional commented metadata lines (human readable)
# ...
wavelength_nm,intensity_counts
189.14221191,2241.000000
189.61423144,2260.000000
...

A sidecar JSON with full metadata is also written at the same path with suffix .json.
"""
from __future__ import annotations
from pathlib import Path
from datetime import datetime
from typing import Sequence, Dict, Any, Tuple
import json
import numpy as np
import io


def _coerce_literal(s: str):
    """Attempt to coerce a string value into int/float/bool/None if reasonable."""
    s2 = s.strip()
    if not s2:
        return s2
    low = s2.lower()
    if low in ("none", "null"):
        return None
    if low in ("true", "false"):
        return low == "true"
    # int
    try:
        return int(s2)
    except Exception:
        pass
    # float
    try:
        return float(s2)
    except Exception:
        pass
    # fallback: keep as string
    return s2


def save_spectrum_csv(
    filename: Path,
    wavelengths: Sequence[float],
    intensities: Sequence[float],
    metadata: Dict[str, Any] | None = None,
    header_keys: Sequence[str] | None = None,
) -> None:
    """
    Save spectrum to CSV with commented metadata header lines and a JSON sidecar.

    Parameters
    ----------
    filename
      Path to CSV file (e.g. .../spectrum_000.csv)
    wavelengths, intensities
      Sequences of equal length (N)
    metadata
      Arbitrary metadata dict. We include a few keys at the top of the CSV:
      - integration_time_ms
      - n_averages
      - saved_at
      (You can override which keys appear in the CSV header via header_keys.)
    header_keys
      sequence of metadata keys to render at the top of the CSV (in order).
      Defaults to ["integration_time_ms","n_averages","saved_at"].
    """
    filename = Path(filename)
    filename.parent.mkdir(parents=True, exist_ok=True)

    wl = np.asarray(wavelengths, dtype=float).ravel()
    it = np.asarray(intensities, dtype=float).ravel()

    if wl.size != it.size:
        raise ValueError(f"wavelengths ({wl.size}) and intensities ({it.size}) length mismatch")

    meta = dict(metadata or {})
    # Ensure saved_at is present
    meta.setdefault("saved_at", datetime.utcnow().isoformat() + "Z")
    # default header keys
    if header_keys is None:
        header_keys = ["integration_time_ms", "n_averages", "saved_at"]

    # Prepare header metadata values
    header_lines = []
    for key in header_keys:
        if key in meta:
            val = meta[key]
        else:
            # If not present, try to extract from nested places (common shapes)
            if key == "integration_time_ms" and "integration_time_ms" not in meta:
                val = meta.get("integration_time_ms", None)
            elif key == "n_averages":
                val = meta.get("n_averages", None)
            elif key == "saved_at":
                val = meta.get("saved_at")
            else:
                val = meta.get(key, None)
        header_lines.append((key, val))

    # Write CSV with commented metadata header lines
    with open(filename, "w", encoding="utf-8", newline="") as fh:
        for k, v in header_lines:
            if v is None:
                continue
            fh.write(f"# {k}: {v}\n")
        # optional device serial
        device = meta.get("device")
        if isinstance(device, dict) and device.get("serial"):
            fh.write(f"# device_serial: {device.get('serial')}\n")
        # column header
        fh.write("wavelength_nm,intensity_counts\n")
        # write numeric data
        arr = np.column_stack((wl, it))
        # use savetxt writing to the open file object
        np.savetxt(fh, arr, delimiter=",", fmt="%0.8f,%0.6f")

    # Write sidecar JSON with full metadata (canonical)
    meta_out = dict(meta)
    meta_out.setdefault("rows", int(wl.size))
    meta_path = filename.with_suffix(".json")
    with meta_path.open("w", encoding="utf-8") as jf:
        json.dump(meta_out, jf, indent=2)


def load_spectrum_csv(filename: Path) -> Tuple[np.ndarray, np.ndarray, Dict[str, Any]]:
    """
    Load spectrum CSV saved by save_spectrum_csv.

    Returns (wavelengths, intensities, metadata)

    - metadata: merged dict combining CSV header metadata and sidecar JSON (sidecar JSON takes precedence).
    """
    filename = Path(filename)
    if not filename.exists():
        raise FileNotFoundError(filename)

    header_meta: Dict[str, Any] = {}
    data_lines: list[str] = []
    header_seen = False

    with open(filename, "r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            ls = line.lstrip()
            if ls.startswith("#"):
                # remove leading '#' and whitespace
                text = ls[1:].strip()
                # expected form "key: value" or free text
                if ":" in text:
                    key, val = text.split(":", 1)
                    header_meta[key.strip()] = _coerce_literal(val.strip())
                else:
                    # try to parse as JSON blob
                    try:
                        parsed = json.loads(text)
                        if isinstance(parsed, dict):
                            header_meta.update(parsed)
                        else:
                            # store raw
                            header_meta.setdefault("_comments", []).append(text)
                    except Exception:
                        header_meta.setdefault("_comments", []).append(text)
                continue
            # non-comment line
            if not header_seen:
                # this is the column header (e.g. wavelength_nm,intensity_counts) — skip it
                header_seen = True
                continue
            # else collect data line (wavelength,intensity)
            data_lines.append(line.strip())

    if not data_lines:
        raise ValueError(f"No spectral data found in {filename}")

    # parse numeric data using numpy
    data_text = "\n".join(data_lines)
    arr = np.loadtxt(io.StringIO(data_text), delimiter=",")
    if arr.ndim == 1:
        if arr.size == 2:
            arr = arr.reshape((1, 2))
        else:
            raise ValueError("Unexpected numeric data shape in CSV")

    wavelengths = arr[:, 0].astype(float)
    intensities = arr[:, 1].astype(float)

    # load sidecar JSON and merge (sidecar wins)
    meta_path = filename.with_suffix(".json")
    if meta_path.exists():
        try:
            with meta_path.open("r", encoding="utf-8") as jf:
                side_meta = json.load(jf)
                # merge header_meta into side_meta, but preserve side_meta priority
                merged = dict(header_meta)
                merged.update(side_meta)
                return wavelengths, intensities, merged
        except Exception:
            # if JSON bad, return header_meta and continue
            pass

    return wavelengths, intensities, header_meta