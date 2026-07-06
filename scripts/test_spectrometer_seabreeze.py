# scripts/test_spectrometer_seabreeze.py
"""
Test script for Ocean spectrometer using the OceanSpectrometerDriver.
Safe: connects, acquires one spectrum (or averages), saves CSV + JSON metadata, and disconnects.
Run:
  python scripts\test_spectrometer_seabreeze.py --integration_ms 200 --averages 1
"""
import argparse
from pathlib import Path
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

from experiment.hardware.drivers.ocean_seabreeze import OceanSpectrometerDriver
from experiment.data.saving import save_spectrum_csv

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--integration_ms", type=int, default=200)
    p.add_argument("--averages", type=int, default=1)
    p.add_argument("--output_dir", type=str, default=str(Path.home() / "Desktop" / "LaserExperiments" / "connection_tests" / "spectrometer"))
    args = p.parse_args()

    outdir = Path(args.output_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    driver = OceanSpectrometerDriver(integration_time_ms=args.integration_ms, backend="pyseabreeze")
    try:
        info = driver.connect()
        print("Connected to:", info)
        driver.set_integration_time_ms(args.integration_ms)
        spectrum = driver.acquire(n_average=args.averages)

        # Compose filename
        tstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        csv_path = outdir / f"spectrum_{tstamp}.csv"

        save_spectrum_csv(csv_path, spectrum.wavelengths, spectrum.intensities, metadata=spectrum.metadata)
        print("Saved CSV:", csv_path)
        print("Saved metadata:", csv_path.with_suffix(".json"))
        print("First 5 wavelengths:", spectrum.wavelengths[:5])
        print("First 5 intensities:", spectrum.intensities[:5])

    except Exception as e:
        print("Unexpected error:", e)
        raise
    finally:
        try:
            driver.disconnect()
        except Exception:
            pass

if __name__ == "__main__":
    main()