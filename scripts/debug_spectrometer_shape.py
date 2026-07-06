"""
Debug helper: inspect seabreeze Spectrometer.wavelengths() and .spectrum()
Safe: connects only to the spectrometer and reads once (no motion).
Run:
  python scripts\\debug_spectrometer_shape.py
"""
import seabreeze
seabreeze.use("pyseabreeze")

from seabreeze.spectrometers import list_devices, Spectrometer
import numpy as np
import pprint

def main():
    devs = list_devices()
    print("Detected devices:", devs)
    if not devs:
        print("No devices found. Ensure seabreeze.use('pyseabreeze') is working.")
        return

    spec = Spectrometer(devs[0])
    wl = np.asarray(spec.wavelengths())
    counts = np.asarray(spec.spectrum())

    print("Wavelengths: dtype=%s shape=%s" % (wl.dtype, wl.shape))
    print("Counts:      dtype=%s shape=%s" % (counts.dtype, counts.shape))
    print("Counts sample (first 40):", counts[:40])
    print("Counts sample (last 40):", counts[-40:])
    print("Counts stats: min=%s max=%s mean=%s" % (counts.min(), counts.max(), counts.mean()))

    # Helpful checks for doubled-length cases
    if counts.size == 2 * wl.size:
        print("\n==> counts.size == 2 * wavelengths.size. Showing pair candidates ...")
        try:
            pairs = counts.reshape(-1, 2)
            print("pairs shape:", pairs.shape)
            p0 = pairs[:, 0].astype(np.uint32)
            p1 = pairs[:, 1].astype(np.uint32)
            cand_le = (p1 << 16) | p0  # if pair = [low16, high16] (little-endian)
            cand_be = (p0 << 16) | p1  # if pair = [high16, low16] (big-endian)
            print("cand_le sample (first 10):", cand_le[:10])
            print("cand_be sample (first 10):", cand_be[:10])
            print("cand_le stats: min=%s max=%s mean=%s" % (cand_le.min(), cand_le.max(), cand_le.mean()))
            print("cand_be stats: min=%s max=%s mean=%s" % (cand_be.min(), cand_be.max(), cand_be.mean()))
        except Exception as e:
            print("Error reshaping/processing pairs:", e)

    # Also check if counts can be interpreted as Nx2 shape
    if counts.ndim == 2:
        print("\n==> counts has ndim==2, shape:", counts.shape)

    spec.close()

if __name__ == "__main__":
    main()