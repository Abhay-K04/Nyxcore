"""
NYXCORE — Main Entry Point

(Formerly OmenFLUX. Settings stay in %APPDATA%\\OmenFLUX so nothing is lost.)
Runs the lighting engine, local API and tray, and opens the native
WinUI 3 Studio (studio\\NyxcoreStudio.exe). Also has a small CLI.
"""

import argparse
import ctypes
import os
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

from nyxcore.hardware.shared_memory import SharedMemoryLighting
from nyxcore.hardware.handover import OlsHandoverManager
from nyxcore.profiles.manager import ProfileManager


STUDIO_MISSING_TEXT = (
    "The NYXCORE Studio app (studio\\NyxcoreStudio.exe) wasn't found.\n\n"
    "NYXCORE keeps running in the tray. Reinstall NYXCORE, or in a source checkout "
    "build the Studio with tools\\build_studio.ps1."
)


def _show_studio_missing():
    """Tell the user the Studio app isn't there (non-blocking)."""
    def _box():
        try:
            ctypes.windll.user32.MessageBoxW(None, STUDIO_MISSING_TEXT, "NYXCORE", 0x30 | 0x40000)  # warning, topmost
        except Exception:
            print("[WARN] " + STUDIO_MISSING_TEXT)
    threading.Thread(target=_box, daemon=True).start()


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


def run_studio(background: bool = False):
    """Launch NYXCORE: engine, local API, tray, and the native Studio window (WinUI 3)."""
    from nyxcore import winui_studio

    try:
        # Register AppUserModelID so Windows Taskbar pins and displays NYXCORE's custom icon
        myappid = "nyxcore.keyboard.rgb.studio.v1"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
    except Exception:
        pass

    port = 54321

    # Already running? Ask it to show its Studio through a named event.
    if winui_studio.signal_running_instance(show=not background):
        print("[INFO] NYXCORE is already running. Showing its Studio window...")
        return

    from nyxcore.api.server import start_server, stop_server, request_exit, app_state, handover, engine, profiles_mgr, state_mgr, apply_effect_by_name, profile_slots, API_TOKEN
    from nyxcore.tray import OmenSystemTray

    # Start with Windows: that entry launches with --background, and at sign-in NYXCORE drives
    # the keyboard whoever had it last. Any other launch restores the last owner.
    windows_startup = background and state_mgr.is_autostart_registered()

    # Start Flask API & animation engine in background thread
    def run_server_safe():
        try:
            start_server(port=port, take_control=windows_startup)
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
    if winui_studio.is_available():
        studio = winui_studio.WinUIStudio(
            exe_path=winui_studio.find_studio_exe(),
            port=port,
            token=API_TOKEN,
            should_exit=lambda: app_state.should_exit,
            request_exit=request_exit,
            exit_event=app_state.exit_event,
            close_to_tray=lambda: bool(state_mgr.state.get("close_to_tray", True)),
        )

    # Tray action callbacks
    def on_open_studio():
        if studio:
            studio.show()
        else:
            _show_studio_missing()

    def on_take_control():
        handover.take_control()
        engine.resume()
        state_mgr.save_state({"owner": "NYXCORE"})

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
                "owner": "NYXCORE",
            })
            profile_slots.use(prof.name)

    def on_tray_exit():
        # Hands the keyboard back to OMEN Light Studio right away, then lets the rest close.
        request_exit()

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

    # While a fullscreen game runs: close the Studio window behind it and keep the engine's RAM small
    from nyxcore import game_mode
    game_mode.watcher = game_mode.GameMode(
        close_studio=studio.close_ui if studio else None,
        studio_pid=studio.ui_pid if studio else None,
    )
    game_mode.watcher.start()

    try:
        if studio:
            # The Studio wrapper owns the main thread until the app quits.
            studio.run(start_hidden=background)
        else:
            if not background:
                _show_studio_missing()
            while not app_state.should_exit:
                app_state.exit_event.wait(1.0)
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


def _engine_is_running() -> bool:
    """True if a NYXCORE engine is running (its quit event exists)."""
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.OpenEventW.restype = ctypes.c_void_p
        h = kernel32.OpenEventW(0x00100000, False, ENGINE_QUIT_EVENT)  # SYNCHRONIZE
        if not h:
            return False
        kernel32.CloseHandle(ctypes.c_void_p(h))
        return True
    except Exception:
        return False


def _running_owner_name(handover) -> str:
    """Who drives the keyboard. A fresh OlsHandoverManager only knows its own default,
    so while the engine runs report the owner it saved; otherwise nobody but OLS can."""
    if not _engine_is_running():
        return "OMEN Light Studio" if handover.is_ols_running() else "None (NYXCORE is not running)"
    from nyxcore.state import StateManager
    owner = str(StateManager().state.get("owner", "NYXCORE"))
    return "OMEN Light Studio" if owner == "OMEN Light Studio" else "NYXCORE"


def run_cli_status():
    handover = OlsHandoverManager()
    shm = SharedMemoryLighting()
    print("=" * 45)
    print("  NYXCORE Hardware & Handover Status")
    print("=" * 45)
    print(f"  OLS Running:      {handover.is_ols_running()} (PID: {handover.get_ols_pid()})")
    print(f"  OLS Helper:       {handover.is_helper_running()}")
    print(f"  Control Owner:    {_running_owner_name(handover)}")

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
    parser.add_argument("--background", action="store_true", help="Run silently in the background (tray & engine only, Studio window starts hidden)")
    parser.add_argument("--quit", action="store_true", help="Quit a running NYXCORE (like Quit in the tray menu)")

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
    else:
        run_studio(background=args.background)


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