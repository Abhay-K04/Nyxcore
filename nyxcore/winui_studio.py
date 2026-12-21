"""
NYXCORE native Studio: the WinUI 3 app (NyxcoreStudio.exe).

The Python side keeps everything it already does (animation engine, local API,
OMEN Light Studio handover, tray, battery pacing). The Studio window is a
separate, fully native WinUI 3 process that talks to the local API.

  * The UI process is started on demand (tray "Open Studio", a second launch,
    or app start) and is handed the API port and the per-launch token through
    its environment, never on the command line and never on disk.
  * Closing or hiding the window to the tray ends the UI process after a short
    delay (the UI decides that), so only the Python side stays in memory.
  * If the UI process is still alive, "show" sets a named event that the UI
    waits on, and it brings its window back.
  * Quitting NYXCORE closes the UI (it also watches this process and exits
    when it goes away).

"""

import ctypes
import logging
import os
import subprocess
import sys
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("nyxcore.winui_studio")

# Named Win32 event a second NYXCORE launch sets to ask the running one to show its Studio.
SHOW_EVENT_NAME = "Local\\NYXCORE.Studio.ShowWindow"
EVENT_MODIFY_STATE = 0x0002
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0

STUDIO_EXE_NAME = "NyxcoreStudio.exe"
# Named events owned by the running WinUI Studio: set them to show it or close it.
UI_SHOW_EVENT = "Local\\NYXCORE.WinUI.Show"
UI_QUIT_EVENT = "Local\\NYXCORE.WinUI.Quit"


def _app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_studio_exe() -> Optional[str]:
    """Where the WinUI Studio is: next to NYXCORE.exe in an install, or the local build in a checkout."""
    candidates = []
    env = os.environ.get("NYXCORE_STUDIO_EXE")
    if env:
        candidates.append(env)
    base = _app_dir()
    candidates += [
        os.path.join(base, "studio", STUDIO_EXE_NAME),
        os.path.join(base, "build", "studio", STUDIO_EXE_NAME),
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def is_available() -> bool:
    return sys.platform == "win32" and find_studio_exe() is not None


def _set_named_event(name: str) -> bool:
    """Set a named event if it exists. True if it did."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenEventW.restype = ctypes.c_void_p
        handle = kernel32.OpenEventW(EVENT_MODIFY_STATE | SYNCHRONIZE, False, name)
        if not handle:
            return False
        try:
            return bool(kernel32.SetEvent(ctypes.c_void_p(handle)))
        finally:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
    except Exception:
        return False


def signal_running_instance(show: bool = True) -> bool:
    """Find an already running NYXCORE and (if show) ask it to show its Studio. True if one is running."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenEventW.restype = ctypes.c_void_p
        handle = kernel32.OpenEventW(EVENT_MODIFY_STATE | SYNCHRONIZE, False, SHOW_EVENT_NAME)
        if not handle:
            return False
        try:
            if show:
                kernel32.SetEvent(ctypes.c_void_p(handle))
        finally:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
        return True
    except Exception:
        return False


class WinUIStudio:
    def __init__(
        self,
        exe_path: str,
        port: int,
        token: str,
        should_exit: Callable[[], bool],
        request_exit: Callable[[], None],
        close_to_tray: Callable[[], bool],
        exit_event: Optional[threading.Event] = None,
    ):
        self.exe_path = exe_path
        self.port = port
        self._token = token
        self._should_exit = should_exit
        self._request_exit = request_exit
        self._close_to_tray = close_to_tray
        self._exit_event = exit_event
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self._quitting = False
        self._show_event_handle = None

    # ----------------------------------------------------------- lifecycle

    def run(self, start_hidden: bool = False):
        """Show the Studio (unless starting in the tray) and block until the app quits."""
        self._listen_for_second_instance()
        if not start_hidden:
            self.show()
        try:
            while not self._should_exit():
                if self._exit_event is not None:
                    self._exit_event.wait(0.25)
                else:
                    time.sleep(0.25)
        finally:
            self.quit()

    def show(self):
        """Bring the Studio window up: wake the running UI, or start a new one."""
        if self._quitting:
            return
        with self._lock:
            if self._ui_alive() and _set_named_event(UI_SHOW_EVENT):
                # The UI may have been just about to exit after a long stay in the tray.
                threading.Thread(target=self._respawn_if_it_exited, daemon=True).start()
                return
            self._spawn()

    def hide(self):
        """The UI hides itself (and exits later); nothing to do from here."""

    def quit(self):
        if self._quitting:
            return
        self._quitting = True
        proc = self._proc
        if proc and proc.poll() is None:
            _set_named_event(UI_QUIT_EVENT)
            try:
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass

    def close_ui(self) -> bool:
        """Close the Studio window's process (NYXCORE keeps running; the tray reopens it)."""
        with self._lock:
            if self._quitting or not self._ui_alive():
                return False
            return _set_named_event(UI_QUIT_EVENT)

    def ui_pid(self) -> Optional[int]:
        return self._proc.pid if self._ui_alive() else None

    # ------------------------------------------------------------ helpers

    def _ui_alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _respawn_if_it_exited(self):
        time.sleep(1.5)
        with self._lock:
            if not self._quitting and not self._ui_alive():
                self._spawn()

    def _spawn(self):
        env = dict(os.environ)
        env.update({
            "NYXCORE_API_PORT": str(self.port),
            "NYXCORE_API_TOKEN": self._token,
            "NYXCORE_PARENT_PID": str(os.getpid()),
            "NYXCORE_CLOSE_TO_TRAY": "1" if self._close_to_tray() else "0",
        })
        try:
            self._proc = subprocess.Popen(
                [self.exe_path],
                cwd=os.path.dirname(self.exe_path),
                env=env,
                close_fds=True,
            )
            logger.info("Started WinUI Studio (pid %s)", self._proc.pid)
        except Exception as e:
            logger.error("Could not start the WinUI Studio: %s", e)
            self._proc = None

    def _listen_for_second_instance(self):
        """A second NYXCORE launch sets SHOW_EVENT_NAME: show the Studio when it does."""
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.CreateEventW.restype = ctypes.c_void_p
            handle = kernel32.CreateEventW(None, False, False, SHOW_EVENT_NAME)  # auto-reset
            if not handle:
                return
            self._show_event_handle = handle
        except Exception:
            return

        def _wait_loop():
            kernel32 = ctypes.windll.kernel32
            while not self._quitting:
                res = kernel32.WaitForSingleObject(ctypes.c_void_p(self._show_event_handle), 500)
                if res == WAIT_OBJECT_0 and not self._quitting:
                    self.show()

        threading.Thread(target=_wait_loop, name="studio-show-listener", daemon=True).start()
