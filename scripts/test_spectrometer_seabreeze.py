#!/usr/bin/env python3
"""Safe spectrometer connection test using the central OceanSpectrometerDriver.
This script explicitly selects the pyseabreeze backend before attempting to access devices.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import os, sys, math, statistics
from experiment.hardware.drivers.ocean_seabreeze import OceanSpectrometerDriver, SpectrometerError
from experiment.data.saving import save_spectrum_csv
import json, datetime

def next_filename(folder: Path, prefix: str = "spectrum_") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    existing = sorted(folder.glob(prefix + "*.csv"))
    if not existing:
        return folder / (prefix + "000.csv")
    # pick next index:
    last = existing[-1].stem.replace(prefix, "")
    try:
        idx = int(last)
    except Exception:
        idx = len(existing)
    return folder / f"{prefix}{idx+1:03d}.csv"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--integration_ms", type=int, default=200)
    p.add_argument("--n_average", type=int, default=1)
    p.add_argument("--output_dir", type=str, default=None)
    p.add_argument("--backend", type=str, default="pyseabreeze", help="SeaBreeze backend to use (pyseabreeze or cseabreeze)")
    args = p.parse_args()

    # Default output: Desktop/LaserExperiments/connection_tests/spectrometer
    out = Path(args.output_dir) if args.output_dir else Path(os.environ.get("USERPROFILE", Path.home())) / "Desktop" / "LaserExperiments" / "connection_tests" / "spectrometer"
    out = out.expanduser().resolve()

    print("Spectrometer test: output directory:", out)
    driver = OceanSpectrometerDriver(backend=args.backend)

    try:
        devices = driver.list_devices()
        print("Detected devices:", devices)
    except SpectrometerError as e:
        print("Error listing devices:", e)
        sys.exit(1)

    if not devices:
        print("No devices found. Try running: python -c \"import seabreeze; seabreeze.use('pyseabreeze'); from seabreeze.spectrometers import list_devices; print(list_devices())\"")
        sys.exit(1)

    try:
        info = driver.connect(0)
        print("Connected to:", info)
        driver.set_integration_time_ms(args.integration_ms)
        spec = driver.acquire(n_average=args.n_average)
        # Save using robust saver
        csv_path = next_filename(out)
        save_spectrum_csv(csv_path, spec.wavelengths, spec.intensities, metadata={
            "integration_time_ms": spec.integration_time_ms,
            "n_averages": spec.n_averages,
            "device": {"model": info.model, "serial": info.serial},
            "collected_at": spec.timestamp_iso
        })
        print(f"Saved spectrum CSV to: {csv_path}")
        meta_path = csv_path.with_suffix('.json')
        print(f"Saved metadata JSON to: {meta_path}")
        # Print simple summary
        try:
            import numpy as _np
            it = _np.array(spec.intensities, dtype=float)
            print(f"points={it.size}, min={it.min():.3f}, max={it.max():.3f}, mean={it.mean():.3f}")
        except Exception:
            print("Acquired spectrum (could not compute numeric summary)")
    except SpectrometerError as e:
        print("Spectrometer error:", e)
    except Exception as e:
        print("Unexpected error:", e)
    finally:
        try:
            driver.disconnect()
        except Exception:
            pass

if __name__ == '__main__':
    main()
