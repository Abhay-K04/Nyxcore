"""
Stay out of a game's way on memory.

While a fullscreen game (or other fullscreen app) is in front, NYXCORE:
  - closes the Studio window's process if it is open behind the game (it is the
    biggest part of NYXCORE's memory; reopen it from the tray any time), and
  - hands the engine's idle memory back to Windows (empties its working set,
    after a garbage collection), then does that again every minute while the
    game runs. Pages the animation loop uses every frame come straight back;
    the rest (API server, tray icon, startup code) stays out of RAM for the game.
The lighting itself keeps running at full speed.

Detection uses SHQueryUserNotificationState, the same signal Windows uses to
hold back notifications during fullscreen games, and needs it twice in a row
(a few seconds) so alt-tabbing doesn't flap it. Does nothing off Windows.
"""

import ctypes
import gc
import logging
import sys
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("nyxcore.game_mode")

IS_WINDOWS = sys.platform == "win32"

# SHQueryUserNotificationState results that mean a fullscreen app is in front
QUNS_BUSY = 2                      # fullscreen app (borderless or exclusive)
QUNS_RUNNING_D3D_FULL_SCREEN = 3   # exclusive-fullscreen Direct3D game
GAME_STATES = (QUNS_BUSY, QUNS_RUNNING_D3D_FULL_SCREEN)

POLL_S = 2.0
TRIM_EVERY_S = 60.0


def fullscreen_app_in_front() -> bool:
    if not IS_WINDOWS:
        return False
    try:
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return False
        return state.value in GAME_STATES
    except Exception:
        return False


def foreground_pid() -> Optional[int]:
    if not IS_WINDOWS:
        return None
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = ctypes.c_ulong(0)
        user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        return pid.value or None
    except Exception:
        return None


def trim_memory() -> None:
    """Collect garbage, then let Windows take back this process's pages that aren't in use."""
    gc.collect()
    if not IS_WINDOWS:
        return
    try:
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.K32EmptyWorkingSet(ctypes.c_void_p(k.GetCurrentProcess()))
    except Exception as e:
        logger.debug("Working set trim failed: %s", e)


def memory_mb() -> float:
    """This process's working set (resident memory) in MB."""
    try:
        import psutil
        return psutil.Process().memory_info().rss / (1024 * 1024)
    except Exception:
        return 0.0


# The running watcher (set by main), for /api/perf
watcher: Optional["GameMode"] = None


class GameMode:
    """Watches for a fullscreen game and keeps NYXCORE's memory small while one runs."""

    def __init__(
        self,
        close_studio: Optional[Callable[[], bool]] = None,
        studio_pid: Optional[Callable[[], Optional[int]]] = None,
        detect: Callable[[], bool] = fullscreen_app_in_front,
        front_pid: Callable[[], Optional[int]] = foreground_pid,
        trim: Callable[[], None] = trim_memory,
        poll_s: float = POLL_S,
        trim_every_s: float = TRIM_EVERY_S,
    ):
        self._close_studio = close_studio
        self._studio_pid = studio_pid
        self._detect = detect
        self._front_pid = front_pid
        self._trim = trim
        self._poll_s = poll_s
        self._trim_every_s = trim_every_s
        self.active = False
        self._seen = 0
        self._last_trim = 0.0
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self._thread or (not IS_WINDOWS and self._detect is fullscreen_app_in_front):
            return
        self._thread = threading.Thread(target=self._loop, name="NyxcoreGameMode", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _game_in_front(self) -> bool:
        if not self._detect():
            return False
        # Our own Studio in fullscreen is not a game
        sp = self._studio_pid() if self._studio_pid else None
        return not (sp and self._front_pid() == sp)

    def tick(self, now: Optional[float] = None):
        now = time.monotonic() if now is None else now
        if self._game_in_front():
            self._seen += 1
        else:
            self._seen = 0
            if self.active:
                self.active = False
                logger.info("Game mode off")
            return
        if self._seen < 2:
            return
        if not self.active:
            self.active = True
            logger.info("Game mode on: closing the Studio window and trimming memory")
            if self._close_studio:
                try:
                    self._close_studio()
                except Exception:
                    pass
            self._trim()
            self._last_trim = now
        elif now - self._last_trim >= self._trim_every_s:
            self._trim()
            self._last_trim = now

    def _loop(self):
        while not self._stop.wait(self._poll_s):
            try:
                self.tick()
            except Exception as e:
                logger.debug("Game mode check failed: %s", e)
