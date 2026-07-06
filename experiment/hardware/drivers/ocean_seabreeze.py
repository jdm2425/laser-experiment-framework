# experiment/hardware/drivers/ocean_seabreeze.py
"""
Ocean Insight spectrometer driver (SeaBreeze) with robust handling of returned spectrum shapes.
This module explicitly sets the SeaBreeze backend (default: 'pyseabreeze') before importing
the spectrometer classes and hides all SeaBreeze details behind a clean driver API.
"""

from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence, Dict, Any, List
import logging
import numpy as np

logger = logging.getLogger(__name__)


# --------------------
# Exceptions
# --------------------
class SpectrometerError(Exception):
    pass


class SpectrometerNotFoundError(SpectrometerError):
    pass


# --------------------
# Helpers
# --------------------
def _select_seabreeze_backend(backend: str = "pyseabreeze") -> None:
    """
    Select seabreeze backend before importing seabreeze.spectrometers.
    """
    import seabreeze

    try:
        seabreeze.use(backend)
        logger.debug("SeaBreeze backend set to %s", backend)
    except Exception as exc:
        logger.exception("Failed to set SeaBreeze backend %s", backend)
        raise SpectrometerError(
            f"Failed to configure SeaBreeze backend '{backend}': {exc}"
        ) from exc


def _row_matches_wavelengths(row: np.ndarray, wavelengths: np.ndarray) -> bool:
    """
    Heuristic: check whether a candidate row matches the wavelengths vector.
    Use relative tolerance and an absolute fallback.
    """
    if row.shape != wavelengths.shape:
        return False
    # If values are nearly identical (account for floating-point rounding)
    try:
        if np.allclose(row, wavelengths, rtol=1e-5, atol=1e-6):
            return True
    except Exception:
        pass
    diff = np.abs(row - wavelengths)
    if np.max(diff) < 1e-3:  # less than 0.001 nm difference across all points
        return True
    return False


# --------------------
# Data classes
# --------------------
@dataclass
class DeviceInfo:
    model: str
    serial: str
    vendor: str
    extra: Dict[str, Any] | None = None


@dataclass
class Spectrum:
    wavelengths: Sequence[float]
    intensities: Sequence[float]
    timestamp_iso: str
    integration_time_ms: int
    n_averages: int
    metadata: Dict[str, Any]


# --------------------
# Driver
# --------------------
class OceanSpectrometerDriver:
    """
    Ocean spectrometer driver using SeaBreeze. The driver will explicitly select
    the seabreeze backend and then use the SeaBreeze API while hiding details.
    """

    def __init__(
        self,
        expected_serial: Optional[str] = None,
        backend: str = "pyseabreeze",
        integration_time_ms: int = 200,
        channel_policy: str = "average",  # if two rows are channels: 'average'|'sum'|'first'|'second'
    ):
        self.expected_serial = expected_serial
        self._backend = backend
        self._integration_time_ms = int(integration_time_ms)
        self._spec = None
        self._list_devices = None
        self._SpectrometerClass = None
        self._channel_policy = channel_policy

    def _ensure_seabreeze_imported(self) -> None:
        if self._list_devices is not None and self._SpectrometerClass is not None:
            return
        _select_seabreeze_backend(self._backend)
        # import SeaBreeze spectrometer objects after selecting backend
        from seabreeze.spectrometers import list_devices, Spectrometer

        self._list_devices = list_devices
        self._SpectrometerClass = Spectrometer

    def list_devices(self) -> List[str]:
        self._ensure_seabreeze_imported()
        devs = list(self._list_devices())
        return [str(d) for d in devs]

    def connect(self, index: int = 0) -> DeviceInfo:
        self._ensure_seabreeze_imported()
        devs = list(self._list_devices())
        if not devs:
            raise SpectrometerNotFoundError(
                "No Ocean Insight spectrometer detected. "
                "Possible causes: disconnected device, incorrect SeaBreeze backend "
                "(try 'pyseabreeze'), or missing WinUSB/libusb driver."
            )
        # If expected_serial provided, try to find it
        if self.expected_serial:
            match = [d for d in devs if getattr(d, "serial_number", "") == self.expected_serial or str(d).find(self.expected_serial) >= 0]
            if match:
                dev = match[0]
            else:
                dev = devs[index]
        else:
            dev = devs[index]

        self._spec = self._SpectrometerClass(dev)
        # configure default integration time
        try:
            self.set_integration_time_ms(self._integration_time_ms)
        except Exception:
            logger.exception("Failed to set integration time during connect (nonfatal)")

        info = DeviceInfo(model=str(dev), serial=str(getattr(dev, "serial_number", str(dev))), vendor="Ocean Insight")
        logger.info("Connected to spectrometer: %s", info)
        return info

    def set_integration_time_ms(self, ms: int) -> None:
        if self._spec is None:
            raise SpectrometerError("Spectrometer not connected")
        self._integration_time_ms = int(ms)
        # SeaBreeze expects microseconds
        try:
            self._spec.integration_time_micros(self._integration_time_ms * 1000)
        except Exception as exc:
            # Some SeaBreeze versions expose different method names; raise a clear error
            logger.exception("Failed to set integration time")
            raise SpectrometerError(f"Failed to set integration time: {exc}") from exc

    def acquire(self, n_average: int = 1) -> Spectrum:
        if self._spec is None:
            raise SpectrometerError("Spectrometer not connected")

        # read wavelengths once (should be length N)
        wavelengths = np.asarray(self._spec.wavelengths())
        if wavelengths.ndim != 1:
            raise SpectrometerError("Unexpected wavelengths shape: %s" % (wavelengths.shape,))

        acc = None
        reconstructions: List[Dict[str, Any]] = []

        for i in range(max(1, int(n_average))):
            raw = self._spec.spectrum()
            arr = np.asarray(raw)
            meta: Dict[str, Any] = {"raw_shape": tuple(arr.shape)}

            # CASE A: 1D -> treat as intensities
            if arr.ndim == 1:
                counts = arr.astype(float)
                meta["interpretation"] = "1d_intensities"

            # CASE B: 2D array
            elif arr.ndim == 2:
                r, c = arr.shape
                # shape (2, N) or (N, 2)
                if r == 2 and c == wavelengths.size:
                    row0 = arr[0, :].astype(float)
                    row1 = arr[1, :].astype(float)
                    # If one row matches wavelengths, the other is intensities
                    if _row_matches_wavelengths(row0, wavelengths):
                        counts = row1
                        meta["interpretation"] = "2xN_first_row_is_wavelengths"
                        meta["reconstruction"] = {"method": "use_second_row_as_intensities"}
                    elif _row_matches_wavelengths(row1, wavelengths):
                        counts = row0
                        meta["interpretation"] = "2xN_second_row_is_wavelengths"
                        meta["reconstruction"] = {"method": "use_first_row_as_intensities"}
                    else:
                        # Two-channel intensities: apply policy
                        if self._channel_policy == "average":
                            counts = ((row0 + row1) / 2.0)
                            meta["reconstruction"] = {"method": "average_two_rows"}
                        elif self._channel_policy == "sum":
                            counts = (row0 + row1)
                            meta["reconstruction"] = {"method": "sum_two_rows"}
                        elif self._channel_policy == "first":
                            counts = row0
                            meta["reconstruction"] = {"method": "pick_first_row"}
                        else:  # "second"
                            counts = row1
                            meta["reconstruction"] = {"method": "pick_second_row"}
                        meta["interpretation"] = "2xN_two_channel_policy"
                elif c == 2 and r == wavelengths.size:
                    # shape (N, 2): columns are channels
                    col0 = arr[:, 0].astype(float)
                    col1 = arr[:, 1].astype(float)
                    if _row_matches_wavelengths(col0, wavelengths):
                        counts = col1
                        meta["interpretation"] = "Nx2_first_col_is_wavelengths"
                        meta["reconstruction"] = {"method": "use_second_column_as_intensities"}
                    elif _row_matches_wavelengths(col1, wavelengths):
                        counts = col0
                        meta["interpretation"] = "Nx2_second_col_is_wavelengths"
                        meta["reconstruction"] = {"method": "use_first_column_as_intensities"}
                    else:
                        if self._channel_policy == "average":
                            counts = ((col0 + col1) / 2.0)
                            meta["reconstruction"] = {"method": "average_two_columns"}
                        elif self._channel_policy == "sum":
                            counts = (col0 + col1)
                            meta["reconstruction"] = {"method": "sum_two_columns"}
                        elif self._channel_policy == "first":
                            counts = col0
                            meta["reconstruction"] = {"method": "pick_first_column"}
                        else:
                            counts = col1
                            meta["reconstruction"] = {"method": "pick_second_column"}
                        meta["interpretation"] = "Nx2_two_channel_policy"
                else:
                    # Unexpected 2D shape: fallback flatten and try to salvage
                    flat = arr.ravel().astype(float)
                    if flat.size == wavelengths.size:
                        counts = flat
                        meta["interpretation"] = "flattened_to_match_wavelengths"
                        meta["reconstruction"] = {"method": "flatten_2d_to_1d"}
                    else:
                        raise SpectrometerError(
                            f"Cannot interpret spectrometer spectrum array with shape {arr.shape}; "
                            f"wavelength length {wavelengths.size}"
                        )
            else:
                # higher-dim -> raise clear error
                raise SpectrometerError(
                    f"Unsupported spectrum array ndim={arr.ndim} shape={arr.shape}"
                )

            # final length check
            if counts.size != wavelengths.size:
                raise SpectrometerError(
                    f"wavelengths ({wavelengths.size}) and intensities ({counts.size}) length mismatch"
                )

            # accumulate for averaging
            if acc is None:
                acc = counts.astype(float)
            else:
                acc += counts.astype(float)

            # record metadata for this raw read
            meta["sample"] = {"first5_counts": acc[:5].tolist()}
            reconstructions.append(meta)

        if n_average > 1:
            acc = acc / float(n_average)

        spec_metadata = {
            "backend": self._backend,
            "integration_time_ms": self._integration_time_ms,
            "n_averages_requested": int(n_average),
            "reconstructions": reconstructions,
        }

        return Spectrum(
            wavelengths=wavelengths.tolist(),
            intensities=acc.tolist(),
            timestamp_iso=datetime.utcnow().isoformat() + "Z",
            integration_time_ms=self._integration_time_ms,
            n_averages=int(n_average),
            metadata=spec_metadata,
        )

    def disconnect(self) -> None:
        if self._spec is not None:
            try:
                self._spec.close()
            except Exception:
                logger.exception("Error closing spectrometer")
            finally:
                self._spec = None