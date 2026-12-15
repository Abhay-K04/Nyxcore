"""
Keep the lighting smooth while a game runs.

When a fullscreen game (for example Warzone) is in front, Windows favours it:
Game Mode and the scheduler push background processes back, and Windows 11's
power throttling (EcoQoS) slows down processes that have no visible window, such
as NYXCORE sitting in the tray, and stretches their timers. The lighting loop
then gets the CPU too late and too rarely, and the keyboard looks slow or frozen.

This module opts NYXCORE out of that, the way audio and capture apps do:
  - the process opts out of power throttling and timer-resolution throttling,
  - the process runs at "above normal" priority (above a game's normal threads,
    below anything real-time),
  - the animation thread registers with the Multimedia Class Scheduler (MMCSS,
    task "Games"), which Windows uses to keep short periodic work on time
    while a game runs,
  - frames are paced with a high-resolution waitable timer on absolute deadlines.
It also lifts OMEN Light Studio's helper (LightStudioHelper, the process that
copies our colours to the keyboard) the same way, when Windows lets us, and
puts its old priority back when NYXCORE stops.

Everything here is best effort: a call that fails leaves things as they were.
On other operating systems it does nothing, so the tests run anywhere.
"""

import atexit
import ctypes
import logging
import sys
import threading
import time
from typing import Dict, Optional

logger = logging.getLogger("nyxcore.realtime")

IS_WINDOWS = sys.platform == "win32"

# Process priority classes
NORMAL_PRIORITY_CLASS = 0x00000020
IDLE_PRIORITY_CLASS = 0x00000040
HIGH_PRIORITY_CLASS = 0x00000080
REALTIME_PRIORITY_CLASS = 0x00000100
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000
ABOVE_NORMAL_PRIORITY_CLASS = 0x00008000
# Rank of each class, lowest first, so "raise only if lower" is easy
_CLASS_RANK = {
    IDLE_PRIORITY_CLASS: 0, BELOW_NORMAL_PRIORITY_CLASS: 1, NORMAL_PRIORITY_CLASS: 2,
    ABOVE_NORMAL_PRIORITY_CLASS: 3, HIGH_PRIORITY_CLASS: 4, REALTIME_PRIORITY_CLASS: 5,
}

# Thread priorities
THREAD_PRIORITY_ABOVE_NORMAL = 1
THREAD_PRIORITY_HIGHEST = 2

# SetProcessInformation(ProcessPowerThrottling)
PROCESS_POWER_THROTTLING_CURRENT_VERSION = 1
PROCESS_POWER_THROTTLING_EXECUTION_SPEED = 0x1
PROCESS_POWER_THROTTLING_IGNORE_TIMER_RESOLUTION = 0x4
ProcessPowerThrottling = 4

# SetThreadInformation(ThreadPowerThrottling)
THREAD_POWER_THROTTLING_CURRENT_VERSION = 1
THREAD_POWER_THROTTLING_EXECUTION_SPEED = 0x1
ThreadPowerThrottling = 3

# OpenProcess rights
PROCESS_SET_INFORMATION = 0x0200
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000

# Waitable timer
CREATE_WAITABLE_TIMER_HIGH_RESOLUTION = 0x00000002
TIMER_ALL_ACCESS = 0x001F0003
INFINITE = 0xFFFFFFFF
WAIT_OBJECT_0 = 0

# MMCSS
AVRT_PRIORITY_HIGH = 1

HELPER_NAME = "lightstudiohelper"


class _POWER_THROTTLING_STATE(ctypes.Structure):
    _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong), ("StateMask", ctypes.c_ulong)]


_k32 = None
_avrt = None


def _kernel32():
    """Our own kernel32 binding with proper 64-bit handle types (not the shared ctypes.windll one)."""
    global _k32
    if _k32 is None and IS_WINDOWS:
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        H = wintypes.HANDLE
        k.GetCurrentProcess.restype = H
        k.GetCurrentThread.restype = H
        k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k.OpenProcess.restype = H
        k.CloseHandle.argtypes = [H]
        k.GetPriorityClass.argtypes = [H]
        k.GetPriorityClass.restype = wintypes.DWORD
        k.SetPriorityClass.argtypes = [H, wintypes.DWORD]
        k.SetThreadPriority.argtypes = [H, ctypes.c_int]
        k.SetProcessInformation.argtypes = [H, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.SetThreadInformation.argtypes = [H, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.CreateWaitableTimerExW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        k.CreateWaitableTimerExW.restype = H
        k.SetWaitableTimer.argtypes = [H, ctypes.POINTER(ctypes.c_longlong), ctypes.c_long,
                                       ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL]
        k.WaitForSingleObject.argtypes = [H, wintypes.DWORD]
        k.WaitForSingleObject.restype = wintypes.DWORD
        _k32 = k
    return _k32


def _avrt_dll():
    global _avrt
    if _avrt is None and IS_WINDOWS:
        from ctypes import wintypes
        a = ctypes.WinDLL("avrt", use_last_error=True)
        a.AvSetMmThreadCharacteristicsW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
        a.AvSetMmThreadCharacteristicsW.restype = wintypes.HANDLE
        a.AvSetMmThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
        a.AvRevertMmThreadCharacteristics.argtypes = [wintypes.HANDLE]
        _avrt = a
    return _avrt


# What was applied, for /api/perf and the logs
status: Dict[str, object] = {
    "process_priority": None,      # "above normal" once raised
    "power_throttling_off": False,
    "mmcss": False,                # animation thread registered with MMCSS
    "high_res_timer": False,
    "helper_boosted": False,
    "helper_note": "",
}


def _no_power_throttling_process(k, handle) -> bool:
    """Opt a process out of EcoQoS: full execution speed and honoured timer resolution."""
    state = _POWER_THROTTLING_STATE(
        PROCESS_POWER_THROTTLING_CURRENT_VERSION,
        PROCESS_POWER_THROTTLING_EXECUTION_SPEED | PROCESS_POWER_THROTTLING_IGNORE_TIMER_RESOLUTION,
        0,  # StateMask 0 = never throttle for the bits in ControlMask
    )
    return bool(k.SetProcessInformation(handle, ProcessPowerThrottling, ctypes.byref(state), ctypes.sizeof(state)))


def _raise_priority(k, handle) -> Optional[int]:
    """Raise a process to above normal if it is lower. Returns its old class, or None if unchanged."""
    old = k.GetPriorityClass(handle)
    if old and _CLASS_RANK.get(old, 2) < _CLASS_RANK[ABOVE_NORMAL_PRIORITY_CLASS]:
        if k.SetPriorityClass(handle, ABOVE_NORMAL_PRIORITY_CLASS):
            return old
    return None


_process_done = False


def boost_process() -> None:
    """Run NYXCORE above normal priority and without power throttling. Safe to call again."""
    global _process_done
    if _process_done or not IS_WINDOWS:
        return
    _process_done = True
    try:
        k = _kernel32()
        me = k.GetCurrentProcess()
        status["power_throttling_off"] = _no_power_throttling_process(k, me)
        if _raise_priority(k, me) is not None or k.GetPriorityClass(me) == ABOVE_NORMAL_PRIORITY_CLASS:
            status["process_priority"] = "above normal"
        logger.info("Realtime boost: %s", status)
    except Exception as e:
        logger.warning("Couldn't boost the NYXCORE process: %s", e)


class ThreadBoost:
    """Raise the calling thread for frame work; `release()` undoes the MMCSS registration."""

    def __init__(self, mmcss: bool = True, priority: int = THREAD_PRIORITY_HIGHEST):
        self._mmcss_handle = None
        if not IS_WINDOWS:
            return
        try:
            k = _kernel32()
            me = k.GetCurrentThread()
            k.SetThreadPriority(me, priority)
            state = _POWER_THROTTLING_STATE(THREAD_POWER_THROTTLING_CURRENT_VERSION,
                                            THREAD_POWER_THROTTLING_EXECUTION_SPEED, 0)
            k.SetThreadInformation(me, ThreadPowerThrottling, ctypes.byref(state), ctypes.sizeof(state))
        except Exception as e:
            logger.debug("Thread priority not raised: %s", e)
        if mmcss:
            try:
                from ctypes import wintypes
                a = _avrt_dll()
                task_index = wintypes.DWORD(0)
                h = a.AvSetMmThreadCharacteristicsW("Games", ctypes.byref(task_index))
                if h:
                    a.AvSetMmThreadPriority(h, AVRT_PRIORITY_HIGH)
                    self._mmcss_handle = h
                    status["mmcss"] = True
            except Exception as e:
                logger.debug("MMCSS registration failed: %s", e)

    def release(self):
        if self._mmcss_handle:
            try:
                _avrt_dll().AvRevertMmThreadCharacteristics(self._mmcss_handle)
            except Exception:
                pass
            self._mmcss_handle = None


class PreciseSleeper:
    """Sleeps on a high-resolution waitable timer (Windows 10 1803+), else time.sleep.

    One timer per thread. The wait happens in a ctypes call, which releases the GIL.
    """

    def __init__(self):
        self._timer = None
        if not IS_WINDOWS:
            return
        try:
            k = _kernel32()
            h = k.CreateWaitableTimerExW(None, None, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION, TIMER_ALL_ACCESS)
            if h:
                self._timer = h
                status["high_res_timer"] = True
        except Exception as e:
            logger.debug("High-resolution timer unavailable: %s", e)

    def sleep(self, seconds: float) -> None:
        if seconds <= 0:
            return
        if self._timer is None:
            time.sleep(seconds)
            return
        k = _kernel32()
        due = ctypes.c_longlong(-max(1, int(seconds * 10_000_000)))  # relative, in 100 ns units
        if k.SetWaitableTimer(self._timer, ctypes.byref(due), 0, None, None, False):
            k.WaitForSingleObject(self._timer, INFINITE)
        else:
            time.sleep(seconds)

    def close(self):
        if self._timer is not None:
            try:
                _kernel32().CloseHandle(self._timer)
            except Exception:
                pass
            self._timer = None


class FramePacer:
    """Paces a loop on absolute deadlines so small delays don't add up into a slower rate.

    `wait(period)` sleeps until one period after the previous deadline. If the loop fell
    more than a frame behind (the CPU was taken away), it starts again from now instead
    of rushing out a burst of catch-up frames, and counts the frame as late.
    """

    def __init__(self, sleeper: Optional[PreciseSleeper] = None, clock=time.perf_counter):
        self._sleeper = sleeper or PreciseSleeper()
        self._clock = clock
        self._deadline: Optional[float] = None
        self.late = 0
        self.lag_max_ms = 0.0

    def reset(self):
        """Forget the schedule (after an idle wait), so the next frame isn't counted late."""
        self._deadline = None

    def wait(self, period: float) -> None:
        now = self._clock()
        if self._deadline is None:
            self._deadline = now
        target = self._deadline + period
        lag = now - target
        if lag > period:
            self.late += 1
            self.lag_max_ms = max(self.lag_max_ms * 0.999, lag * 1000.0)
            self._deadline = now  # resync, no burst
            return
        if target > now:
            self._sleeper.sleep(target - now)
        self._deadline = target

    def close(self):
        self._sleeper.close()


class HelperBooster:
    """Lift LightStudioHelper's priority and power throttling while NYXCORE drives it.

    The helper runs as the signed-in user on most OMEN laptops, so this usually works;
    when Windows refuses (another user, protected process), it records why and moves on.
    The helper's old priority class is put back by `restore()` and at exit.
    """

    def __init__(self):
        self._pid: Optional[int] = None
        self._old_class: Optional[int] = None
        self._lock = threading.Lock()
        atexit.register(self.restore)

    @staticmethod
    def find_pid() -> Optional[int]:
        try:
            import psutil
            for p in psutil.process_iter(["pid", "name"]):
                name = (p.info.get("name") or "").lower()
                if name.startswith(HELPER_NAME):
                    return p.info["pid"]
        except Exception:
            pass
        return None

    def ensure(self, pid: Optional[int] = None) -> bool:
        """Boost the helper if it is running and not boosted yet (it may have restarted)."""
        if not IS_WINDOWS:
            return False
        pid = pid if pid is not None else self.find_pid()
        with self._lock:
            if not pid:
                self._pid = None
                status["helper_boosted"] = False
                return False
            if pid == self._pid:
                return True
            k = _kernel32()
            h = k.OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h:
                err = ctypes.get_last_error()
                note = f"Windows refused access to LightStudioHelper (error {err})"
                if status["helper_note"] != note:
                    logger.info(note)
                status["helper_note"] = note
                self._pid = pid  # don't retry every tick for the same process
                return False
            try:
                throttling = _no_power_throttling_process(k, h)
                old = _raise_priority(k, h)
                self._pid = pid
                self._old_class = old
                status["helper_boosted"] = True
                status["helper_note"] = ("above normal" if old is not None else "priority unchanged") + (
                    ", power throttling off" if throttling else "")
                logger.info("LightStudioHelper (PID %d): %s", pid, status["helper_note"])
                return True
            finally:
                k.CloseHandle(h)

    def restore(self):
        """Put the helper's priority back to what it was."""
        if not IS_WINDOWS:
            return
        with self._lock:
            pid, old = self._pid, self._old_class
            self._pid = None
            self._old_class = None
            status["helper_boosted"] = False
            if not pid or old is None:
                return
            try:
                k = _kernel32()
                h = k.OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                if h:
                    try:
                        k.SetPriorityClass(h, old)
                    finally:
                        k.CloseHandle(h)
            except Exception:
                pass


helper_booster = HelperBooster()
