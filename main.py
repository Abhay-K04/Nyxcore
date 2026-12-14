"""
NYXCORE — Main Entry Point

(Formerly OmenFLUX. Settings stay in %APPDATA%\\OmenFLUX so nothing is lost.)
Launches the next-generation Cyber-Stealth RGB Studio by default,
with fallback to legacy Tkinter GUI, and complete CLI command support.
"""

import argparse
import ctypes
import os
import subprocess
import sys
import threading
import time

# Ensure sys.stdout and sys.stderr exist for windowed/no-console PyInstaller builds
if sys.stdout is None:
    try:
        sys.stdout = open(os.devnull, "w")
    except Exception:
        pass
if sys.stderr is None:
    try:
        sys.stderr = open(os.devnull, "w")
    except Exception:
        pass

from omenglow.hardware.shared_memory import SharedMemoryLighting
from omenglow.hardware.handover import OlsHandoverManager, ControlOwner
from omenglow.profiles.manager import ProfileManager


user32 = ctypes.windll.user32
SW_MAXIMIZE = 3
SW_RESTORE = 9

def find_studio_hwnd():
    """Find the HWND of the active NYXCORE window."""
    target_hwnd = None
    def enum_cb(hwnd, lparam):
        nonlocal target_hwnd
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buff = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buff, length + 1)
                val = buff.value.lower()
                if "nyxcore" in val or "omenflux" in val or "omenglow" in val or "omenpulse" in val:
                    target_hwnd = hwnd
                    return False
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    return target_hwnd


def is_window_open(title_substring="NYXCORE"):
    """Check if any visible desktop window has title_substring in its title."""
    return find_studio_hwnd() is not None


def maximize_studio_window():
    """Find and maximize the NYXCORE window, bringing it to the foreground."""
    hwnd = find_studio_hwnd()
    if hwnd:
        try:
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
            user32.SetForegroundWindow(hwnd)
            return True
        except Exception:
            pass
    return False


def ensure_window_maximized_async():
    """Asynchronously monitor for the newly spawned window and maximize it."""
    def _worker():
        for _ in range(40):  # poll every 100ms for up to 4 seconds
            time.sleep(0.1)
            if maximize_studio_window():
                break

    threading.Thread(target=_worker, daemon=True).start()


def ensure_profile_maximized(user_data_dir: str):
    """Ensure Chromium Preferences file defaults to maximized=True for window placements."""
    pref_path = os.path.join(user_data_dir, "Default", "Preferences")
    if not os.path.exists(pref_path):
        return
    try:
        import json
        with open(pref_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        changed = False
        browser_pref = data.get("browser", {})
        if "window_placement" in browser_pref:
            if not browser_pref["window_placement"].get("maximized"):
                browser_pref["window_placement"]["maximized"] = True
                changed = True

        app_placements = browser_pref.get("app_window_placement", {})
        def recurse_set_maximized(d):
            nonlocal changed
            if isinstance(d, dict):
                if "maximized" in d and not d["maximized"]:
                    d["maximized"] = True
                    changed = True
                for v in d.values():
                    if isinstance(v, dict):
                        recurse_set_maximized(v)

        recurse_set_maximized(app_placements)

        if changed:
            with open(pref_path, "w", encoding="utf-8") as f:
                json.dump(data, f)
    except Exception:
        pass


def find_chromium_browser():
    """Locate Microsoft Edge or Google Chrome for standalone app-mode execution."""
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def launch_studio_window(browser_bin: str, port: int = 54321):
    """Launch Microsoft Edge or Chrome in standalone app mode (always opened maximized)."""
    user_data = os.path.expandvars(r"%LOCALAPPDATA%\OmenFLUX\StudioProfile")
    os.makedirs(user_data, exist_ok=True)
    ensure_profile_maximized(user_data)

    cmd = [
        browser_bin,
        f"--app=http://127.0.0.1:{port}",
        "--start-maximized",
        "--app-id=NYXCORERGBStudio",
        f"--user-data-dir={user_data}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-features=Translate,OptimizationHints,MediaRouter",
        "--disable-component-update",
        "--disable-background-networking",
        "--disable-sync",
        "--disable-default-apps",
        "--hide-crash-restore-bubble",
    ]
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        ensure_window_maximized_async()
        return proc
    except Exception as e:
        import traceback
        appdata = os.getenv("APPDATA") or os.path.expanduser("~")
        log_dir = os.path.join(appdata, "OmenFLUX")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "browser_launch_error.log"), "a", encoding="utf-8") as f:
            f.write(f"\n--- BROWSER LAUNCH ERROR AT {time.ctime()} ---\n")
            traceback.print_exc(file=f)
        return None


def _resource_path(*parts: str) -> str:
    """Path of a bundled resource, both from source and inside a PyInstaller build."""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, *parts)


def _wait_for_server(port: int, timeout: float = 10.0) -> bool:
    """Wait until the local API answers (any HTTP status counts: /api needs a token)."""
    import urllib.error
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=0.5)
            return True
        except urllib.error.HTTPError:
            return True
        except Exception:
            time.sleep(0.1)
    return False


def run_web_studio(background: bool = False, ui: str = "auto"):
    """Launch NYXCORE: engine, local API, tray, and the Studio window.

    The Studio is the native WinUI 3 app when it is installed or built (ui "winui"),
    else the WebView2 window (ui "webview"), else Edge/Chrome in app mode."""
    import ctypes
    import urllib.error
    import urllib.request
    from omenglow import native_window, winui_studio

    try:
        # Register AppUserModelID so Windows Taskbar pins and displays NYXCORE's custom icon
        myappid = "nyxcore.keyboard.rgb.studio.v1"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except Exception:
        pass

    port = 54321
    ui = (ui or os.environ.get("NYXCORE_UI") or "auto").lower()
    use_winui = ui in ("auto", "winui") and winui_studio.is_available()
    if ui == "winui" and not use_winui:
        print("[WARN] The WinUI Studio isn't built (build/studio/NyxcoreStudio.exe). Using the WebView2 window.")
    use_native = use_winui or (ui != "browser" and native_window.is_available())
    browser_bin = None if use_native else find_chromium_browser()
    if not use_native and not browser_bin and not background:
        print("[WARN] Neither WebView2 (pywebview) nor Edge/Chrome found, launching legacy GUI...")
        run_legacy_gui()
        return

    # Already running? A native instance is asked to show its window through a named event.
    if native_window.signal_running_instance(show=not background):
        print("[INFO] NYXCORE is already running. Showing its Studio window...")
        return

    # Fallback check for an older, browser-based instance that is already serving the API.
    try:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=0.6)
        except urllib.error.HTTPError:
            # The API requires a per-launch token, so a 401 here still means
            # a NYXCORE instance is up and answering.
            pass
        if not background:
            print("[INFO] NYXCORE is already running in the background. Opening Studio window...")
            if not maximize_studio_window() and not use_native:
                b_bin = browser_bin or find_chromium_browser()
                if b_bin:
                    launch_studio_window(b_bin, port)
        return
    except Exception:
        pass

    from omenglow.web.server import start_server, stop_server, app_state, handover, engine, profiles_mgr, state_mgr, apply_effect_by_name, profile_slots, API_TOKEN
    from omenglow.effects.engine import EffectType, parse_effect_type
    from omenglow.tray import OmenSystemTray

    # Start Flask API & animation engine in background thread (starts with default control)
    def run_server_safe():
        try:
            start_server(port=port)
        except Exception as e:
            import traceback
            appdata = os.getenv("APPDATA") or os.path.expanduser("~")
            log_dir = os.path.join(appdata, "OmenFLUX")
            os.makedirs(log_dir, exist_ok=True)
            with open(os.path.join(log_dir, "server_error.log"), "a", encoding="utf-8") as f:
                f.write(f"\n--- SERVER ERROR AT {time.ctime()} ---\n")
                traceback.print_exc(file=f)

    server_thread = threading.Thread(target=run_server_safe, daemon=True)
    server_thread.start()
    _wait_for_server(port)

    studio = None
    if use_winui:
        studio = winui_studio.WinUIStudio(
            exe_path=winui_studio.find_studio_exe(),
            port=port,
            token=API_TOKEN,
            should_exit=lambda: app_state.should_exit,
            request_exit=lambda: setattr(app_state, "should_exit", True),
            close_to_tray=lambda: bool(state_mgr.state.get("close_to_tray", True)),
        )
    elif use_native:
        studio = native_window.StudioWindow(
            url=f"http://127.0.0.1:{port}/",
            should_exit=lambda: app_state.should_exit,
            request_exit=lambda: setattr(app_state, "should_exit", True),
            close_to_tray=lambda: bool(state_mgr.state.get("close_to_tray", True)),
            icon_path=_resource_path("omenglow", "assets", "omenglow.ico"),
            storage_path=os.path.expandvars(r"%LOCALAPPDATA%\OmenFLUX\WebView2"),
        )

    # Tray action callbacks
    def on_open_studio():
        if studio:
            studio.show()
            return
        if not maximize_studio_window():
            b_bin = browser_bin or find_chromium_browser()
            if b_bin:
                launch_studio_window(b_bin, port)

    def on_take_control():
        handover.take_control()
        engine.resume()
        state_mgr.save_state({"owner": "OmenFLUX"})

    def on_release_ols():
        if not handover.ensure_ols_started():
            return  # Light Studio can't be started: keep NYXCORE driving the keyboard
        engine.pause()
        if handover.handover_to_ols():
            state_mgr.save_state({"owner": "OMEN Light Studio"})
        else:
            handover.take_control()
            engine.resume()

    def on_load_preset(preset_name: str):
        prof = profiles_mgr.load_profile(preset_name)
        if prof:
            engine.set_all_colors(prof.zone_colors)
            apply_effect_by_name(prof.effect)
            engine.speed = prof.speed
            engine.brightness = prof.brightness
            handover.take_control()
            engine.resume()
            state_mgr.save_state({
                "active_profile": preset_name,
                "effect": engine.effect_name,
                "speed": engine.speed,
                "brightness": engine.brightness,
                "zone_colors": engine.zone_colors,
                "owner": "OmenFLUX",
            })
            profile_slots.use(prof.name)

    def on_tray_exit():
        app_state.should_exit = True

    # `main.py --quit` sets this named event: quit exactly like Quit in the tray menu.
    _listen_for_quit_request(on_tray_exit)

    # Start system tray icon
    tray = OmenSystemTray(
        on_open_studio=on_open_studio,
        on_take_control=on_take_control,
        on_release_ols=on_release_ols,
        on_load_preset=on_load_preset,
        on_exit=on_tray_exit,
        get_owner_name=lambda: handover.current_owner.value,
    )
    tray.start()

    try:
        if studio:
            # Native window: the GUI loop owns the main thread until the app quits.
            try:
                studio.run(start_hidden=background)
            except Exception:
                # e.g. the WebView2 runtime or pythonnet is missing: log it and fall back to the browser window.
                import traceback
                appdata = os.getenv("APPDATA") or os.path.expanduser("~")
                log_dir = os.path.join(appdata, "OmenFLUX")
                os.makedirs(log_dir, exist_ok=True)
                with open(os.path.join(log_dir, "native_window_error.log"), "a", encoding="utf-8") as f:
                    f.write(f"\n--- NATIVE WINDOW ERROR AT {time.ctime()} ---\n")
                    traceback.print_exc(file=f)
                studio = None
                browser_bin = find_chromium_browser()
        if not studio:
            # Browser fallback: open an app-mode window unless running silently in the background.
            if not background and browser_bin:
                launch_studio_window(browser_bin, port)
            while not app_state.should_exit:
                time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        tray.stop()
        stop_server()


ENGINE_QUIT_EVENT = "Local\\NYXCORE.Engine.Quit"


def _listen_for_quit_request(on_quit):
    """Create ENGINE_QUIT_EVENT and call on_quit when another process sets it."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateEventW.restype = ctypes.c_void_p
        handle = kernel32.CreateEventW(None, True, False, ENGINE_QUIT_EVENT)  # manual reset
        if not handle:
            return
    except Exception:
        return

    def _wait():
        if kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 0xFFFFFFFF) == 0:
            on_quit()

    threading.Thread(target=_wait, name="engine-quit-listener", daemon=True).start()


def request_running_quit(timeout: float = 20.0) -> bool:
    """Ask a running NYXCORE to quit (as from the tray) and wait for it to exit. True if one was running."""
    kernel32 = ctypes.windll.kernel32
    kernel32.OpenEventW.restype = ctypes.c_void_p
    EVENT_MODIFY_STATE, SYNCHRONIZE = 0x0002, 0x00100000
    handle = kernel32.OpenEventW(EVENT_MODIFY_STATE | SYNCHRONIZE, False, ENGINE_QUIT_EVENT)
    if not handle:
        return False
    try:
        kernel32.SetEvent(ctypes.c_void_p(handle))
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(handle))
    deadline = time.time() + timeout
    while time.time() < deadline:
        h = kernel32.OpenEventW(SYNCHRONIZE, False, ENGINE_QUIT_EVENT)
        if not h:
            return True  # the engine process is gone (its event went with it)
        kernel32.CloseHandle(ctypes.c_void_p(h))
        time.sleep(0.25)
    return True


def run_legacy_gui():
    """Launch legacy CustomTkinter GUI."""
    import ctypes
    try:
        myappid = "nyxcore.keyboard.rgb.studio.v1"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except Exception:
        pass

    from omenglow.ui.app import OmenGlowApp
    app = OmenGlowApp()
    app.mainloop()


def run_cli_status():
    handover = OlsHandoverManager()
    shm = SharedMemoryLighting()
    print("=" * 45)
    print("  NYXCORE Hardware & Handover Status")
    print("=" * 45)
    print(f"  OLS Running:      {handover.is_ols_running()} (PID: {handover.get_ols_pid()})")
    print(f"  OLS Helper:       {handover.is_helper_running()}")
    print(f"  Control Owner:    {handover.current_owner.value}")

    colors = shm.read_current_colors()
    if colors:
        print("  Active Colors:")
        for i, (r, g, b) in enumerate(colors):
            print(f"    Zone {i+1}: RGB({r}, {g}, {b})  Hex: #{r:02X}{g:02X}{b:02X}")
    else:
        print("  Active Colors:    Unavailable")
    print("=" * 45)


def run_cli_set_colors(colors_str_list):
    handover = OlsHandoverManager()
    shm = SharedMemoryLighting()

    handover.take_control()
    colors = []
    for s in colors_str_list:
        parts = [int(p.strip()) for p in s.split(",")]
        colors.append((parts[0], parts[1], parts[2]))
    while len(colors) < 4:
        colors.append(colors[-1] if colors else (255, 255, 255))

    shm.write_colors(colors[:4])
    print(f"[OK] Applied colors to 4 zones: {colors[:4]}")


def main():
    parser = argparse.ArgumentParser(description="NYXCORE — RGB Command Center for HP OMEN 16 4-zone keyboards")
    parser.add_argument("--status", action="store_true", help="Print current hardware and handover status")
    parser.add_argument("--take-control", action="store_true", help="Take control of keyboard from OLS")
    parser.add_argument("--release", action="store_true", help="Release control back to OLS")
    parser.add_argument("--set-colors", nargs=4, metavar=("Z1", "Z2", "Z3", "Z4"),
                        help="Set colors directly: 'R,G,B' 'R,G,B' 'R,G,B' 'R,G,B'")
    parser.add_argument("--profile", type=str, help="Apply a saved profile by name")
    parser.add_argument("--legacy-ui", action="store_true", help="Launch older CustomTkinter GUI instead of modern Web Studio")
    parser.add_argument("--background", action="store_true", help="Run silently in the background (tray & engine only, Studio window starts hidden)")
    parser.add_argument("--quit", action="store_true", help="Quit a running NYXCORE (like Quit in the tray menu)")
    parser.add_argument("--ui", choices=["auto", "winui", "webview", "browser"], default=None,
                        help="Studio window: native WinUI app, WebView2 window or browser app mode (default: auto)")

    args = parser.parse_args()

    if args.quit:
        if request_running_quit():
            print("[OK] NYXCORE has quit.")
        else:
            print("[INFO] NYXCORE isn't running.")
    elif args.status:
        run_cli_status()
    elif args.take_control:
        handover = OlsHandoverManager()
        if handover.take_control():
            print("[OK] NYXCORE has taken control of the keyboard.")
        else:
            print("[ERROR] Failed to take control.")
    elif args.release:
        handover = OlsHandoverManager()
        handover.handover_to_ols()
        print("[OK] Control released back to OMEN Light Studio.")
    elif args.set_colors:
        run_cli_set_colors(args.set_colors)
    elif args.profile:
        pm = ProfileManager()
        prof = pm.load_profile(args.profile)
        if prof:
            run_cli_set_colors([f"{r},{g},{b}" for (r, g, b) in prof.zone_colors])
        else:
            print(f"[ERROR] Profile '{args.profile}' not found.")
    elif args.legacy_ui:
        run_legacy_gui()
    else:
        run_web_studio(background=args.background, ui=args.ui)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        appdata = os.getenv("APPDATA") or os.path.expanduser("~")
        log_dir = os.path.join(appdata, "OmenFLUX")
        os.makedirs(log_dir, exist_ok=True)
        with open(os.path.join(log_dir, "crash.log"), "a", encoding="utf-8") as f:
            f.write(f"\n--- FATAL CRASH AT {time.ctime()} ---\n")
            traceback.print_exc(file=f)
        raise