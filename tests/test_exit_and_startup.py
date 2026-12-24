"""Quitting hands the keyboard back cleanly; launch keeps the last owner and Start with Windows.

Windows-only modules are stubbed, so this runs on any OS.
"""

import json
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import test_api_access  # noqa: E402,F401  (stubs ctypes.windll and winreg before nyxcore imports)
from nyxcore import state as state_mod  # noqa: E402
from nyxcore.hardware import handover as handover_mod  # noqa: E402
from nyxcore.hardware.shared_memory import is_lighting_payload  # noqa: E402


# ------------------------------------------------------------------ fake registry

class FakeWinreg:
    HKEY_CURRENT_USER = "HKCU"
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.keys = {}

    class _Key:
        def __init__(self, store):
            self.store = store

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def OpenKey(self, root, path, reserved=0, access=0):
        return self._Key(self.keys.setdefault(path, {}))

    def QueryValueEx(self, key, name):
        if name not in key.store:
            raise FileNotFoundError(name)
        return key.store[name], 1

    def SetValueEx(self, key, name, reserved, kind, value):
        key.store[name] = value

    def DeleteValue(self, key, name):
        if name not in key.store:
            raise FileNotFoundError(name)
        del key.store[name]

    def run_value(self):
        return self.keys.get(state_mod.REG_RUN_KEY, {}).get(state_mod.APP_NAME)


def make_state(tmp_path, monkeypatch, reg=None):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    reg = reg or FakeWinreg()
    monkeypatch.setattr(state_mod, "winreg", reg)
    return state_mod.StateManager(), reg


# ------------------------------------------------------------------ settings file

def test_new_install_starts_with_light_studio_and_no_startup(tmp_path, monkeypatch):
    sm, reg = make_state(tmp_path, monkeypatch)
    assert sm.state["owner"] == state_mod.OWNER_OLS
    assert sm.state["autostart"] is False
    sm.sync_autostart()
    assert reg.run_value() is None
    assert sm.is_autostart_registered() is False


def test_save_is_whole_and_keeps_a_backup(tmp_path, monkeypatch):
    sm, _ = make_state(tmp_path, monkeypatch)
    sm.save_state({"effect": "Wave"})
    sm.save_state({"effect": "Breathing"})
    with open(sm.state_file, encoding="utf-8") as f:
        assert json.load(f)["effect"] == "Breathing"
    with open(sm.backup_file, encoding="utf-8") as f:
        assert json.load(f)["effect"] == "Wave"
    assert not os.path.exists(sm.state_file + ".tmp")


def test_damaged_settings_fall_back_to_the_backup(tmp_path, monkeypatch):
    sm, _ = make_state(tmp_path, monkeypatch)
    sm.save_state({"owner": "NYXCORE", "effect": "Wave"})
    sm.save_state({"effect": "Breathing"})
    with open(sm.state_file, "w", encoding="utf-8") as f:
        f.write('{"effect": "Brea')  # cut off mid-write
    again = state_mod.StateManager()
    assert again.state["effect"] == "Wave"
    assert again.state["owner"] == "NYXCORE"


# ------------------------------------------------------------------ Start with Windows

def test_startup_survives_quit_and_a_reset_settings_file(tmp_path, monkeypatch):
    sm, reg = make_state(tmp_path, monkeypatch)
    assert sm.set_autostart(True, executable_path=r"C:\NYXCORE\NYXCORE.exe")
    assert reg.run_value() == r"C:\NYXCORE\NYXCORE.exe --background"

    # Settings lost (old bug: a half-written config.json came back as defaults, autostart False)
    for p in (sm.state_file, sm.backup_file):
        if os.path.exists(p):
            os.remove(p)
    fresh = state_mod.StateManager()
    assert fresh.state["autostart"] is False
    fresh.sync_autostart()  # what every launch does
    assert reg.run_value() is not None
    assert fresh.state["autostart"] is True
    assert fresh.is_autostart_registered()


def test_only_the_switch_turns_startup_off(tmp_path, monkeypatch):
    sm, reg = make_state(tmp_path, monkeypatch)
    sm.set_autostart(True, executable_path=r"C:\NYXCORE\NYXCORE.exe")
    sm.set_autostart(False)
    assert reg.run_value() is None
    sm.sync_autostart()
    assert reg.run_value() is None and sm.state["autostart"] is False


def test_task_manager_off_is_respected_at_launch_but_the_switch_undoes_it(tmp_path, monkeypatch):
    sm, reg = make_state(tmp_path, monkeypatch)
    sm.set_autostart(True, executable_path=r"C:\NYXCORE\NYXCORE.exe")
    reg.keys.setdefault(state_mod.STARTUP_APPROVED_KEY, {})[state_mod.APP_NAME] = bytes([3]) + bytes(11)
    assert sm.is_autostart_registered() is False
    sm.sync_autostart()
    assert state_mod.APP_NAME in reg.keys[state_mod.STARTUP_APPROVED_KEY]  # left as the user set it
    sm.set_autostart(True, executable_path=r"C:\NYXCORE\NYXCORE.exe")
    assert sm.is_autostart_registered() is True


def test_old_names_dont_count_and_are_cleaned_up(tmp_path, monkeypatch):
    sm, reg = make_state(tmp_path, monkeypatch)
    reg.keys.setdefault(state_mod.REG_RUN_KEY, {})["OmenFLUX"] = r"C:\old\OmenFLUX.exe"
    assert sm.is_autostart_registered() is False
    sm.sync_autostart()
    assert "OmenFLUX" not in reg.keys[state_mod.REG_RUN_KEY]


# ------------------------------------------------------------------ handing the keyboard back

def frame(*zones):
    return json.dumps({"FourZoneColors": [f"{r}, {g}, {b}" for r, g, b in zones], "Type": -1}).encode("ascii")


class FakeShm:
    """The FourZoneLightingData buffer, as Light Studio and NYXCORE share it."""

    def __init__(self, content=None):
        self.content = content
        self.last_payload = None
        self.forgot = 0

    def read_raw(self):
        return self.content if self.content and is_lighting_payload(self.content) else None

    def write_raw(self, payload):
        self.content = payload
        return True

    def nyxcore_writes(self, payload):
        self.content = payload
        self.last_payload = payload

    def forget_last_write(self):
        self.forgot += 1


OLS = frame((255, 0, 0), (255, 0, 0), (255, 0, 0), (255, 0, 0))
OURS = frame((0, 255, 255), (0, 255, 255), (0, 255, 255), (0, 255, 255))


def make_handover(shm):
    with mock.patch.object(handover_mod.OlsHandoverManager, "start_watchdog"), \
            mock.patch.object(handover_mod.atexit, "register"):
        h = handover_mod.OlsHandoverManager(shm=shm)
    h.get_ols_pid = lambda: None  # nothing to suspend or resume in a test
    h.is_ols_running = lambda: True
    return h


def test_release_puts_light_studios_lighting_back():
    shm = FakeShm(OLS)
    h = make_handover(shm)            # remembers Light Studio's frame before NYXCORE draws
    h.take_control()
    shm.nyxcore_writes(OURS)          # NYXCORE drives the keyboard
    h.handover_to_ols()               # Quit: a static Light Studio profile would never rewrite it
    assert shm.content == OLS
    assert shm.forgot == 1            # the next NYXCORE frame is written even if unchanged


def test_nyxcores_own_frame_is_never_taken_for_light_studios():
    shm = FakeShm(OLS)
    h = make_handover(shm)
    shm.nyxcore_writes(OURS)
    h._remember_ols_frame()           # e.g. the watchdog taking control while NYXCORE already draws
    h.handover_to_ols()
    assert shm.content == OLS


def test_a_newer_light_studio_frame_replaces_the_old_one():
    shm = FakeShm(OLS)
    h = make_handover(shm)
    newer = frame((0, 0, 255), (0, 0, 255), (0, 0, 255), (0, 0, 255))
    shm.content = newer               # the user changed Light Studio while it was in control
    h._remember_ols_frame()
    shm.nyxcore_writes(OURS)
    h.handover_to_ols()
    assert shm.content == newer


def test_quit_releases_the_keyboard_once_and_first(monkeypatch):
    from nyxcore.api import server
    calls = []
    monkeypatch.setattr(server, "_released", False)
    monkeypatch.setattr(server.engine, "stop", lambda: calls.append("stop"))
    monkeypatch.setattr(server.handover, "handover_to_ols", lambda: calls.append("handover"))
    monkeypatch.setattr(server.app_state, "should_exit", False)
    server.app_state.exit_event.clear()

    r = server.app.test_client().post("/api/app/quit", headers={
        "Host": "127.0.0.1:54321", server.TOKEN_HEADER: server.API_TOKEN})
    assert r.status_code == 200
    # The keyboard is already back with Light Studio when the Studio gets its answer
    assert calls == ["stop", "handover"]
    assert server.app_state.should_exit and server.app_state.exit_event.is_set()

    server.request_exit()  # tray Exit as well, or stop_server afterwards: nothing twice
    assert calls == ["stop", "handover"]
    server.app_state.exit_event.clear()
    server.app_state.should_exit = False


# ------------------------------------------------------------------ launch keeps the last owner

def launch_with_owner(monkeypatch, owner, saved=None, **kw):
    from nyxcore.api import server
    calls = []
    monkeypatch.setitem(server.state_mgr.state, "owner", owner)
    monkeypatch.setattr(server.engine, "start", lambda paused=False: calls.append(("start", paused)))
    monkeypatch.setattr(server.engine, "resume", lambda: calls.append("resume"))
    monkeypatch.setattr(server.handover, "take_control", lambda: calls.append("take"))
    monkeypatch.setattr(server.handover, "handover_to_ols", lambda: calls.append("handover"))
    monkeypatch.setattr(server.state_mgr, "sync_autostart", lambda: True)
    monkeypatch.setattr(server.state_mgr, "save_state", lambda updates=None: (saved if saved is not None else {}).update(updates or {}))
    monkeypatch.setattr(server.app, "run", lambda **kw: None)
    server.start_server(**kw)
    return calls


def test_launch_leaves_light_studio_in_control_if_it_was_last(monkeypatch):
    calls = launch_with_owner(monkeypatch, "OMEN Light Studio")
    assert calls == [("start", True), "handover"]  # not one NYXCORE frame reaches the keyboard


def test_launch_takes_control_if_nyxcore_was_last(monkeypatch):
    calls = launch_with_owner(monkeypatch, "NYXCORE")
    assert calls == [("start", True), "take", "resume"]


# ------------------------------------------------------------------ Start with Windows takes control

def test_windows_startup_takes_control_even_if_light_studio_was_last(monkeypatch):
    saved = {}
    calls = launch_with_owner(monkeypatch, "OMEN Light Studio", saved, take_control=True)
    assert calls == [("start", True), "take", "resume"]
    assert saved == {"owner": "NYXCORE"}


def run_studio_launch(tmp_path, monkeypatch, background, startup_on):
    """Run main.run_studio and return what it passed to start_server."""
    import main
    from nyxcore import game_mode, winui_studio
    from nyxcore.api import server
    tray = mock.MagicMock()
    monkeypatch.setitem(sys.modules, "nyxcore.tray", tray)
    sm, _ = make_state(tmp_path, monkeypatch)
    if startup_on:
        sm.set_autostart(True, executable_path=r"C:\NYXCORE\NYXCORE.exe")
    seen = []
    monkeypatch.setattr(server, "state_mgr", sm)
    monkeypatch.setattr(server, "start_server", lambda **kw: seen.append(kw["take_control"]))
    monkeypatch.setattr(server, "stop_server", lambda: None)
    monkeypatch.setattr(server.app_state, "should_exit", True)
    monkeypatch.setattr(winui_studio, "signal_running_instance", lambda show: False)
    monkeypatch.setattr(winui_studio, "is_available", lambda: False)
    monkeypatch.setattr(game_mode, "GameMode", mock.MagicMock())
    monkeypatch.setattr(game_mode, "watcher", None)
    monkeypatch.setattr(main, "_wait_for_server", lambda port: True)
    monkeypatch.setattr(main, "_show_studio_missing", lambda: None)
    monkeypatch.setattr(main, "_listen_for_quit_request", lambda cb: None)
    main.run_studio(background=background)
    return seen


def test_only_the_windows_startup_launch_forces_control(tmp_path, monkeypatch):
    assert run_studio_launch(tmp_path / "a", monkeypatch, background=True, startup_on=True) == [True]
    assert run_studio_launch(tmp_path / "b", monkeypatch, background=False, startup_on=True) == [False]
    assert run_studio_launch(tmp_path / "c", monkeypatch, background=True, startup_on=False) == [False]


class FakeNt:
    def __init__(self, monkeypatch):
        self.suspended = 0
        monkeypatch.setattr(handover_mod, "kernel32", mock.MagicMock(OpenProcess=lambda *a: 7))
        monkeypatch.setattr(handover_mod, "ntdll", mock.MagicMock(NtSuspendProcess=self._suspend))

    def _suspend(self, handle):
        self.suspended += 1
        return 0


def late_light_studio(monkeypatch, age_s):
    """NYXCORE has control; Light Studio starts afterwards, without its helper yet."""
    nt = FakeNt(monkeypatch)
    h = make_handover(FakeShm(None))
    h.helper = False
    h.is_helper_running = lambda: h.helper
    assert h.take_control() and h.current_owner == handover_mod.ControlOwner.STANDALONE
    h.get_ols_pid = lambda: 42
    monkeypatch.setattr(handover_mod.psutil, "Process",
                        lambda pid: mock.Mock(create_time=lambda: handover_mod.time.time() - age_s))
    return h, nt


def test_late_light_studio_is_suspended_once_its_helper_runs(monkeypatch):
    h, nt = late_light_studio(monkeypatch, age_s=1)
    h._enforce_control()
    assert nt.suspended == 0 and h.current_owner == handover_mod.ControlOwner.NYXCORE
    h.helper = True
    h._enforce_control()
    h._enforce_control()
    assert nt.suspended == 1


def test_light_studio_without_a_helper_is_suspended_after_the_grace_time(monkeypatch):
    h, nt = late_light_studio(monkeypatch, age_s=handover_mod.OLS_STARTUP_GRACE_S + 1)
    h._enforce_control()
    assert nt.suspended == 1


def test_watchdog_never_undoes_a_release(monkeypatch):
    h, nt = late_light_studio(monkeypatch, age_s=60)
    h.handover_to_ols()
    h._enforce_control()
    assert nt.suspended == 0 and h.current_owner == handover_mod.ControlOwner.OLS
