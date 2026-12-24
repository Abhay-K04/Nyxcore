"""
Handover Manager for OMEN Light Studio and NYXCORE coexistence.
Controls seamless transfer of keyboard lighting ownership between
OMEN Light Studio and NYXCORE without process terminations or glitches.
"""

import atexit
import ctypes
from enum import Enum
import logging
import os
import threading
import time
from typing import Optional, Callable

import psutil

from .realtime import helper_booster

logger = logging.getLogger("nyxcore.handover")

ntdll = ctypes.windll.ntdll
kernel32 = ctypes.windll.kernel32

PROCESS_SUSPEND_RESUME = 0x0800
PROCESS_QUERY_INFORMATION = 0x0400
THREAD_SUSPEND_RESUME = 0x0002

# OMEN Light Studio's packaged app (family name + application id from its manifest).
OLS_APP_URI = r"shell:AppsFolder\AD2F1837.OMENLightStudio_v10z8vjag6ke6!AD2F1837.OMENLightStudio"

WATCHDOG_INTERVAL_S = 1.5
# Light Studio often starts after NYXCORE at sign-in: look more often at first, so its lighting
# hardly gets to show before NYXCORE's is back.
WATCHDOG_STARTUP_INTERVAL_S = 0.4
WATCHDOG_STARTUP_S = 120.0
# A Light Studio that is still starting is left to run until LightStudioHelper (which puts the
# colours on the keyboard) is up, or for this long if the helper never shows.
OLS_STARTUP_GRACE_S = 20.0


def resume_all_ols_threads(pid: int) -> bool:
    """Ensure all threads of the OLS process have their suspend count decremented to 0."""
    try:
        proc = psutil.Process(pid)
        for t in proc.threads():
            h_thread = kernel32.OpenThread(THREAD_SUSPEND_RESUME, False, t.id)
            if h_thread:
                try:
                    while True:
                        prev = kernel32.ResumeThread(h_thread)
                        if prev <= 1:
                            break
                finally:
                    kernel32.CloseHandle(h_thread)
        return True
    except Exception as e:
        logger.warning("Error resuming threads for PID %d: %s", pid, e)
        return False


class ControlOwner(Enum):
    OLS = "OMEN Light Studio"
    NYXCORE = "NYXCORE"
    STANDALONE = "Standalone (OLS Not Running)"


class OlsHandoverManager:
    """Manages control handover between OMEN Light Studio and NYXCORE."""

    def __init__(self, on_state_changed: Optional[Callable[[ControlOwner], None]] = None, shm=None):
        self._current_owner: ControlOwner = ControlOwner.OLS
        self._suspended_pid: Optional[int] = None
        self._process_handle: Optional[int] = None
        self._is_suspended: bool = False
        self._on_state_changed = on_state_changed
        # True while the user wants NYXCORE to drive the keyboard. The watchdog only
        # re-suspends Light Studio in that case, so a release is never undone by it.
        self._want_control: bool = False
        # Taking and releasing control never overlap (watchdog, tray and API threads)
        self._control_lock = threading.RLock()

        self._watchdog_active: bool = False
        self._watchdog_thread: Optional[threading.Thread] = None

        # Light Studio's own lighting frame, kept while NYXCORE drives the keyboard and put
        # back on release. Light Studio only rewrites the buffer when its lighting changes,
        # so without this a static Light Studio profile stays stuck on NYXCORE's last frame.
        self._shm = shm
        self._ols_frame: Optional[bytes] = None
        self._remember_ols_frame()  # before NYXCORE writes anything

        # Register safety exit handler to guarantee OLS is resumed on exit
        atexit.register(self.ensure_ols_resumed)
        self.start_watchdog()

    def start_watchdog(self):
        """Start background watchdog to automatically intercept OLS if it starts late on boot."""
        if self._watchdog_active:
            return
        self._watchdog_active = True
        self._watchdog_thread = threading.Thread(target=self._watchdog_loop, daemon=True, name="NyxcoreOlsWatchdog")
        self._watchdog_thread.start()

    def stop_watchdog(self):
        """Stop background watchdog."""
        self._watchdog_active = False
        if self._watchdog_thread and self._watchdog_thread.is_alive():
            self._watchdog_thread.join(timeout=1.0)
        self._watchdog_thread = None

    def _watchdog_loop(self):
        """Polls periodically to ensure LightStudio-background remains suspended
        while NYXCORE owns control, especially when OLS spawns late after Windows boot.
        """
        started = time.monotonic()
        while self._watchdog_active:
            try:
                if self._want_control:
                    self._enforce_control()
                    # Keep the helper that writes our colours to the keyboard on time during games
                    # (it can restart, so check each tick; a boosted PID is a no-op)
                    helper_booster.ensure()
            except Exception as e:
                logger.debug("Watchdog check error: %s", e)
            starting = time.monotonic() - started < WATCHDOG_STARTUP_S
            time.sleep(WATCHDOG_STARTUP_INTERVAL_S if starting else WATCHDOG_INTERVAL_S)

    def _enforce_control(self):
        """Suspend a Light Studio that runs although NYXCORE should have the keyboard."""
        pid = self.get_ols_pid()
        if not pid:
            return
        with self._control_lock:
            # Checked again under the lock: the user may have released control meanwhile
            if self._want_control and (not self._is_suspended or self._suspended_pid != pid):
                self.take_control()

    def _ols_still_starting(self, pid: int) -> bool:
        """True while a just-started Light Studio has no LightStudioHelper yet. Suspending it
        then could keep the helper from ever starting, and nothing would light the keyboard."""
        if self.is_helper_running():
            return False
        try:
            return time.time() - psutil.Process(pid).create_time() < OLS_STARTUP_GRACE_S
        except Exception:
            return False

    @property
    def current_owner(self) -> ControlOwner:
        return self._current_owner

    def get_ols_pid(self) -> Optional[int]:
        """Find the PID of LightStudio-background.exe if running."""
        try:
            for p in psutil.process_iter(["pid", "name"]):
                name = p.info.get("name")
                if name and "lightstudio-background" in name.lower():
                    return p.info["pid"]
        except Exception as e:
            logger.warning("Error finding LightStudio-background: %s", e)
        return None

    def is_ols_running(self) -> bool:
        """Check if LightStudio-background is currently running."""
        return self.get_ols_pid() is not None

    def is_helper_running(self) -> bool:
        """Check if LightStudioHelper is running."""
        try:
            for p in psutil.process_iter(["pid", "name"]):
                name = p.info.get("name")
                if name and "lightstudiohelper" in name.lower():
                    return True
        except Exception:
            pass
        return False

    def take_control(self) -> bool:
        """Take control of the keyboard lighting from OMEN Light Studio.
        
        Suspends LightStudio-background so it ceases streaming to the MMF,
        leaving LightStudioHelper free to receive NYXCORE commands.
        Guarantees that NtSuspendProcess is called at most ONCE to prevent
        thread suspend count accumulation.
        """
        with self._control_lock:
            return self._take_control()

    def _take_control(self) -> bool:
        self._want_control = True
        pid = self.get_ols_pid()
        if not pid:
            self._current_owner = ControlOwner.STANDALONE
            if self._on_state_changed:
                self._on_state_changed(self._current_owner)
            return True

        # Avoid redundant NtSuspendProcess calls which increment suspend counts
        if self._is_suspended and self._suspended_pid == pid:
            self._current_owner = ControlOwner.NYXCORE
            return True

        if self._ols_still_starting(pid):
            # NYXCORE already draws; the watchdog suspends Light Studio once its helper is up
            if self._current_owner != ControlOwner.NYXCORE:
                logger.info("OLS (PID %d) is still starting, suspending it once its helper runs", pid)
                self._current_owner = ControlOwner.NYXCORE
                if self._on_state_changed:
                    self._on_state_changed(self._current_owner)
            return True

        try:
            h_proc = kernel32.OpenProcess(
                PROCESS_SUSPEND_RESUME | PROCESS_QUERY_INFORMATION, False, pid
            )
            if not h_proc:
                err = kernel32.GetLastError()
                logger.error("Failed to open LightStudio process %d (error %d)", pid, err)
                return False

            status = ntdll.NtSuspendProcess(h_proc)
            if status != 0:
                logger.error("NtSuspendProcess failed with NTSTATUS: 0x%X", status)
                kernel32.CloseHandle(h_proc)
                return False

            self._process_handle = h_proc
            self._suspended_pid = pid
            self._is_suspended = True
            self._remember_ols_frame()
            self._current_owner = ControlOwner.NYXCORE
            logger.info("Successfully took control from OLS (PID %d suspended)", pid)

            if self._on_state_changed:
                self._on_state_changed(self._current_owner)
            return True

        except Exception as e:
            logger.exception("Exception taking control: %s", e)
            return False

    def ensure_ols_started(self, timeout_s: float = 8.0) -> bool:
        """Make sure LightStudio-background is running, starting OMEN Light Studio if not.

        Used before a user-requested release: if Light Studio's background process is
        gone (closed, crashed, or killed with its owner), handing control to it would
        leave nobody driving the keyboard. Starting the app through its package
        (the same as opening it from the Start menu) brings the background process back.
        """
        if self.get_ols_pid():
            return True
        previous = self._want_control
        self._want_control = False  # don't let the watchdog suspend it as it comes up
        try:
            os.startfile(OLS_APP_URI)
        except Exception as e:
            logger.warning("Couldn't start OMEN Light Studio: %s", e)
            self._want_control = previous
            return False
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            if self.get_ols_pid():
                logger.info("Started OMEN Light Studio for handover")
                return True
            time.sleep(0.5)
        logger.warning("OMEN Light Studio's background process didn't start within %.0fs", timeout_s)
        self._want_control = previous
        return False

    def handover_to_ols(self) -> bool:
        """Release keyboard lighting control back to OMEN Light Studio.
        
        Resumes LightStudio-background and sweeps all its threads to guarantee
        that the suspend count is reduced to 0 so OLS resumes immediately.
        """
        with self._control_lock:
            return self._handover_to_ols()

    def _handover_to_ols(self) -> bool:
        self._want_control = False
        helper_booster.restore()
        pid = self._suspended_pid or self.get_ols_pid()
        # Light Studio's lighting goes back first, so the keyboard switches at once even if
        # Light Studio has nothing new to write once it runs again.
        self._restore_ols_frame()
        if self._process_handle:
            try:
                ntdll.NtResumeProcess(self._process_handle)
                kernel32.CloseHandle(self._process_handle)
            except Exception as e:
                logger.warning("Error resuming OLS via stored handle: %s", e)
            self._process_handle = None

        if pid:
            resume_all_ols_threads(pid)
            try:
                h_proc = kernel32.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
                if h_proc:
                    try:
                        ntdll.NtResumeProcess(h_proc)
                    finally:
                        kernel32.CloseHandle(h_proc)
            except Exception as e:
                logger.exception("Error resuming OLS via fresh handle: %s", e)

        self._is_suspended = False
        self._suspended_pid = None
        self._current_owner = ControlOwner.OLS if self.is_ols_running() else ControlOwner.STANDALONE
        logger.info("Control handed back to OLS (current state: %s)", self._current_owner)

        if self._on_state_changed:
            self._on_state_changed(self._current_owner)
        return self._current_owner == ControlOwner.OLS

    def _remember_ols_frame(self):
        """Keep the frame in the buffer if Light Studio wrote it (not NYXCORE)."""
        if self._shm is None:
            return
        try:
            frame = self._shm.read_raw()
        except Exception:
            return
        if frame and frame != self._shm.last_payload:
            self._ols_frame = frame

    def _restore_ols_frame(self):
        if self._shm is None:
            return
        try:
            if self._ols_frame and self._shm.write_raw(self._ols_frame):
                logger.info("Put OMEN Light Studio's lighting back")
            # The buffer now holds someone else's frame: NYXCORE's next frame must be written.
            self._shm.forget_last_write()
        except Exception as e:
            logger.debug("Couldn't put Light Studio's lighting back: %s", e)

    def ensure_ols_resumed(self):
        """Safety cleanup: ensures OLS is never left suspended if NYXCORE quits."""
        self.stop_watchdog()
        if self._process_handle:
            try:
                ntdll.NtResumeProcess(self._process_handle)
                kernel32.CloseHandle(self._process_handle)
            except Exception:
                pass
            self._process_handle = None
            self._suspended_pid = None
