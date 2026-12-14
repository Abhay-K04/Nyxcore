"""
NYXCORE native Studio window.

Hosts the Studio UI in a real desktop window backed by Microsoft Edge WebView2
(through pywebview), instead of launching Edge/Chrome in --app mode.

The window is created once and lives for the whole session:
  * Closing it hides it to the tray (or quits, if the user chose that in Settings).
  * The tray's "Open Studio" and a second launch of NYXCORE bring it back.
  * In --background mode it starts hidden.
  * While it is hidden in the tray, the WebView2 browser behind it is shut down
    (after a short delay) so its ~300 MB is given back, and rebuilt when the
    window is opened again. Only the Python side (~60 MB) stays in memory.

pywebview needs the GUI loop on the main thread, so `run()` blocks until the
app quits. Everything else (Flask server, animation engine, tray) runs on
background threads.
"""

import ctypes
import logging
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger("omenglow.native_window")

WINDOW_TITLE = "NYXCORE"
BACKGROUND_HEX = "#0B0D12"  # Matches --bg in style.css, so there's no white flash on open

# Named Win32 event a second NYXCORE launch signals to ask the running one to show its window.
SHOW_EVENT_NAME = "Local\\NYXCORE.Studio.ShowWindow"
EVENT_MODIFY_STATE = 0x0002
SYNCHRONIZE = 0x00100000
WAIT_OBJECT_0 = 0

# How long the window must stay hidden before WebView2 is shut down. Short enough that the
# memory comes back soon after closing to the tray, long enough that a quick close/reopen
# doesn't have to reload the page.
RELEASE_DELAY_S = 15.0


def is_available() -> bool:
    """True if pywebview with the WebView2 backend can be imported."""
    try:
        import webview  # noqa: F401
        return True
    except Exception:
        return False


def signal_running_instance(show: bool = True) -> bool:
    """Find an already running native NYXCORE and (if show) ask it to show its Studio window.

    Returns True if one is running."""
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


class StudioApi:
    """Methods the Studio page can call through window.pywebview.api.* (only our own page is ever loaded)."""

    def __init__(self, studio: "StudioWindow"):
        self._studio = studio

    def hide_to_tray(self):
        self._studio.hide()
        return True

    def minimize(self):
        if self._studio.window:
            self._studio.window.minimize()
        return True


class StudioWindow:
    def __init__(
        self,
        url: str,
        should_exit: Callable[[], bool],
        request_exit: Callable[[], None],
        close_to_tray: Callable[[], bool],
        icon_path: Optional[str] = None,
        storage_path: Optional[str] = None,
    ):
        self.url = url
        self._should_exit = should_exit
        self._request_exit = request_exit
        self._close_to_tray = close_to_tray
        self._icon_path = icon_path
        self._storage_path = storage_path
        self.window = None
        self._visible = False
        self._maximize_on_show = False
        self._quitting = False
        self._show_event_handle = None
        # WebView2 shutdown while hidden (see _release_webview)
        self._released = False
        self._release_timer: Optional[threading.Timer] = None
        self._release_lock = threading.Lock()

    # ----------------------------------------------------------- lifecycle

    def run(self, start_hidden: bool = False):
        """Create the window and run the GUI loop on the calling (main) thread until the app quits."""
        import webview

        self.window = webview.create_window(
            WINDOW_TITLE,
            self.url,
            js_api=StudioApi(self),
            width=1440,
            height=900,
            min_size=(900, 620),
            hidden=start_hidden,
            maximized=not start_hidden,
            background_color=BACKGROUND_HEX,
            text_select=False,
            zoomable=False,
        )
        self._visible = not start_hidden
        self._maximize_on_show = start_hidden
        self.window.events.closing += self._on_closing
        self.window.events.shown += self._on_shown

        self._listen_for_second_instance()
        threading.Thread(target=self._exit_watcher, name="studio-exit-watcher", daemon=True).start()
        if start_hidden:
            # Started in the tray: don't keep a browser around that nobody is looking at.
            self.window.events.loaded += self._release_if_still_hidden

        start_kwargs = dict(gui="edgechromium", debug=False)
        if self._storage_path:
            start_kwargs.update(private_mode=False, storage_path=self._storage_path)
        if self._icon_path:
            start_kwargs["icon"] = self._icon_path
        webview.start(**start_kwargs)
        # GUI loop ended: the window is gone, so the app is quitting.
        self._quitting = True
        self._request_exit()

    def show(self):
        """Bring the Studio window back (from the tray or a second launch)."""
        if not self.window or self._quitting:
            return
        self._cancel_release()
        self._restore_webview()
        try:
            self.window.show()
            if self._maximize_on_show:
                self._maximize_on_show = False
                self.window.maximize()
            self._visible = True
            self._bring_to_front()
        except Exception as e:
            logger.warning("Could not show Studio window: %s", e)

    def hide(self):
        if not self.window:
            return
        try:
            self.window.hide()
            self._visible = False
        except Exception as e:
            logger.warning("Could not hide Studio window: %s", e)
            return
        self._schedule_release()

    def quit(self):
        """Close the window for real, which ends the GUI loop and the app."""
        if self._quitting:
            return
        self._quitting = True
        self._cancel_release()
        try:
            if self.window:
                self.window.destroy()
        except Exception:
            pass

    # ------------------------------------------------------------- events

    def _on_closing(self):
        if self._quitting or self._should_exit():
            return True
        if self._close_to_tray():
            # Keep the lighting running: just hide the window. Returning False cancels the close.
            threading.Thread(target=self.hide, daemon=True).start()
            return False
        self._quitting = True
        self._request_exit()
        return True

    def _on_shown(self):
        self._apply_dark_title_bar()

    def _exit_watcher(self):
        """Quitting from the tray or the API sets should_exit: close the window when that happens."""
        while not self._quitting:
            if self._should_exit():
                self.quit()
                return
            time.sleep(0.25)

    # ------------------------------------------- free WebView2 while hidden
    #
    # pywebview has no API to unload a hidden window's browser, so this reaches into its
    # WinForms/EdgeChromium backend (pinned pywebview 6.x): the form keeps its WebView2
    # control in form.browser.webview. Disposing that control closes the last WebView2
    # controller, and the msedgewebview2 processes exit. Showing the window builds a new
    # EdgeChrome browser on the same form, which loads the Studio URL again.
    # If anything here fails, the window simply stays as it was (hidden, browser alive).

    def _schedule_release(self):
        with self._release_lock:
            if self._release_timer:
                self._release_timer.cancel()
            self._release_timer = threading.Timer(RELEASE_DELAY_S, self._release_if_still_hidden)
            self._release_timer.daemon = True
            self._release_timer.start()

    def _cancel_release(self):
        with self._release_lock:
            if self._release_timer:
                self._release_timer.cancel()
                self._release_timer = None

    def _release_if_still_hidden(self, *_):
        if self._visible or self._quitting or self._released:
            return
        self._release_webview()

    def _on_gui_thread(self, fn):
        """Run fn on the WinForms UI thread and wait for it."""
        from System import Func, Type  # pythonnet, loaded by pywebview's WinForms backend

        form = self.window.native

        def _call():
            fn(form)
            return None

        if form.InvokeRequired:
            form.Invoke(Func[Type](_call))
        else:
            _call()

    def _release_webview(self):
        def _release(form):
            if self._visible or self._released or form.Visible:
                return
            browser = getattr(form, "browser", None)
            control = getattr(browser, "webview", None)
            if control is None:
                return
            self._user_data_folder = browser.user_data_folder
            form.Controls.Remove(control)
            control.Dispose()
            self._released = True

        try:
            self._on_gui_thread(_release)
            if self._released:
                logger.info("Studio hidden: WebView2 shut down to free memory")
        except Exception as e:
            logger.warning("Could not free WebView2 while hidden: %s", e)

    def _restore_webview(self):
        if not self._released:
            return

        def _restore(form):
            from webview.platforms import edgechromium

            browser = edgechromium.EdgeChrome(form, self.window, self._user_data_folder)
            form.browser = browser
            form.webview = browser.webview
            self._released = False

        try:
            self._on_gui_thread(_restore)
        except Exception as e:
            logger.error("Could not rebuild WebView2: %s", e)

    # ------------------------------------------------------- win32 helpers

    def _hwnd(self) -> Optional[int]:
        try:
            return int(self.window.native.Handle.ToInt64())
        except Exception:
            try:
                return ctypes.windll.user32.FindWindowW(None, WINDOW_TITLE) or None
            except Exception:
                return None

    def _apply_dark_title_bar(self):
        """Dark title bar whose colour matches the app background (Windows 10 20H1+ / 11)."""
        hwnd = self._hwnd()
        if not hwnd:
            return
        try:
            dwm = ctypes.windll.dwmapi
            on = ctypes.c_int(1)
            dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 20, ctypes.byref(on), 4)  # DWMWA_USE_IMMERSIVE_DARK_MODE
            r, g, b = (int(BACKGROUND_HEX[i:i + 2], 16) for i in (1, 3, 5))
            colorref = ctypes.c_int(r | (g << 8) | (b << 16))
            dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), 35, ctypes.byref(colorref), 4)  # DWMWA_CAPTION_COLOR (Win 11)
        except Exception:
            pass

    def _bring_to_front(self):
        hwnd = self._hwnd()
        if not hwnd:
            return
        try:
            user32 = ctypes.windll.user32
            if user32.IsIconic(ctypes.c_void_p(hwnd)):
                user32.ShowWindow(ctypes.c_void_p(hwnd), 9)  # SW_RESTORE, only if minimized (keeps maximized state)
            user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        except Exception:
            pass

    def _listen_for_second_instance(self):
        """Create the named event a second launch signals, and show the window whenever it fires."""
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
