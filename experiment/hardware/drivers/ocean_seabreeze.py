from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence, Any, Dict, List
import importlib

class SpectrometerError(Exception):
    pass

class SpectrometerNotFoundError(SpectrometerError):
    pass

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

class OceanSpectrometerDriver:
    """Lazy-loading SeaBreeze-based Ocean spectrometer driver.
    The backend selection happens on demand (so importing the module is safe even if seabreeze isn't installed).
    """

    def __init__(self, backend: str = "pyseabreeze", expected_serial: Optional[str] = None):
        self._backend = backend
        self._expected_serial = expected_serial
        self._sb_spectrometer_cls = None
        self._sb_list_devices = None
        self._spec = None
        self._integration_ms = 200  # default until set

    def _ensure_backend_imported(self) -> None:
        if self._sb_list_devices is not None:
            return
        try:
            seabreeze = importlib.import_module("seabreeze")
        except ModuleNotFoundError as exc:
            raise SpectrometerError("The 'seabreeze' package is not installed. Please pip install seabreeze and pyusb.") from exc
        try:
            # Select backend explicitly
            seabreeze.use(self._backend)
        except Exception:
            # Some seabreeze versions may raise if backend unavailable; let the lower-level calls surface useful errors.
            pass
        from seabreeze.spectrometers import Spectrometer as SB_Spectrometer, list_devices as sb_list_devices
        self._sb_spectrometer_cls = SB_Spectrometer
        self._sb_list_devices = sb_list_devices

    def list_devices(self) -> List[str]:
        """Return a list of available SeaBreeze device descriptors (stringified)."""
        self._ensure_backend_imported()
        devices = list(self._sb_list_devices())
        return [str(d) for d in devices]

    def connect(self, index: int = 0) -> DeviceInfo:
        """Connect to a spectrometer by index or by expected serial (if provided at construction)."""
        self._ensure_backend_imported()
        devices = list(self._sb_list_devices())
        if not devices:
            raise SpectrometerNotFoundError(
                "No Ocean Insight spectrometer detected. Check cables, drivers, and ensure SeaBreeze backend is correct (pyseabreeze)."
            )
        chosen = None
        if self._expected_serial:
            for d in devices:
                serial = getattr(d, 'serial_number', None) or str(d)
                if str(serial) == str(self._expected_serial):
                    chosen = d
                    break
            if chosen is None:
                raise SpectrometerNotFoundError(f"Expected serial {self._expected_serial} not found. Available: {[str(x) for x in devices]}")
        else:
            chosen = devices[index]
        # instantiate SeaBreeze Spectrometer object
        self._spec = self._sb_spectrometer_cls(chosen)
        serial = getattr(chosen, 'serial_number', str(chosen))
        return DeviceInfo(model=str(chosen), serial=str(serial), vendor="Ocean Insight")

    def set_integration_time_ms(self, ms: int) -> None:
        if self._spec is None:
            raise SpectrometerError("Not connected")
        self._integration_ms = int(ms)
        # SeaBreeze expects microseconds
        try:
            self._spec.integration_time_micros(self._integration_ms * 1000)
        except Exception as exc:
            # surface a clear error
            raise SpectrometerError(f"Failed to set integration time: {exc}") from exc

    def acquire(self, n_average: int = 1) -> Spectrum:
        if self._spec is None:
            raise SpectrometerError("Not connected")
        import numpy as _np
        wl = _np.array(self._spec.wavelengths(), dtype=float)
        acc = None
        for _ in range(max(1, int(n_average))):
            counts = _np.array(self._spec.spectrum(), dtype=float)
            if acc is None:
                acc = counts
            else:
                acc = acc + counts
        if n_average > 1:
            acc = acc / float(n_average)
        return Spectrum(
            wavelengths=wl.tolist(),
            intensities=acc.tolist(),
            timestamp_iso=datetime.utcnow().isoformat() + "Z",
            integration_time_ms=int(self._integration_ms),
            n_averages=int(n_average),
            metadata={"backend": self._backend},
        )

    def disconnect(self) -> None:
        if self._spec is not None:
            try:
                self._spec.close()
            except Exception:
                pass
            finally:
                self._spec = None
