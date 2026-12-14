"""
Windows power source detection for battery-aware animation pacing.

Reads GetSystemPowerStatus, which is a cheap user-mode call, and caches the
answer for a few seconds so the animation loop can ask every frame for free.
"""

import ctypes
import threading
import time
from typing import NamedTuple


class _SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),  # 1 = Battery Saver is on
        ("BatteryLifeTime", ctypes.c_ulong),
        ("BatteryFullLifeTime", ctypes.c_ulong),
    ]


class PowerStatus(NamedTuple):
    on_ac: bool
    battery_saver: bool
    battery_percent: int  # -1 when unknown / no battery


def read_power_status() -> PowerStatus:
    """Ask Windows whether we are plugged in. Assumes AC if the call is unavailable."""
    try:
        status = _SYSTEM_POWER_STATUS()
        if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            return PowerStatus(True, False, -1)
        # ACLineStatus: 0 = offline (battery), 1 = online, 255 = unknown (treat as AC)
        on_ac = status.ACLineStatus != 0
        pct = status.BatteryLifePercent if status.BatteryLifePercent != 255 else -1
        return PowerStatus(on_ac, status.SystemStatusFlag == 1, pct)
    except Exception:
        return PowerStatus(True, False, -1)


class PowerMonitor:
    """Cached power status. `get()` re-reads Windows at most every `refresh_s` seconds."""

    def __init__(self, refresh_s: float = 3.0, reader=read_power_status):
        self._refresh_s = refresh_s
        self._reader = reader
        self._lock = threading.Lock()
        self._status = reader()
        self._read_at = time.monotonic()

    def get(self) -> PowerStatus:
        now = time.monotonic()
        if now - self._read_at >= self._refresh_s:
            with self._lock:
                if now - self._read_at >= self._refresh_s:
                    self._status = self._reader()
                    self._read_at = now
        return self._status
