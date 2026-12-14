"""Pacing tests for the animation loop. Run with: python -m pytest tests

Windows-only modules are stubbed, so these run on any OS.
"""

import ctypes
import os
import sys
import time
import types
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()

from omenglow.effects import engine as eng  # noqa: E402
from omenglow.hardware.power import PowerMonitor, PowerStatus  # noqa: E402
from omenglow.hardware.shared_memory import SharedMemoryLighting  # noqa: E402

eng.user32 = mock.MagicMock()
eng.user32.GetAsyncKeyState.return_value = 0  # no keys held


class FakeShm(SharedMemoryLighting):
    """Real dedup logic, no Windows calls: counts the writes that would reach the helper."""

    def __init__(self):
        super().__init__()
        self.real_writes = []
        self._shm = types.SimpleNamespace(seek=lambda *_: None, write=lambda *_: None, flush=lambda: None)

    def _get_mutex(self):
        return None

    def write_colors(self, colors, **kw):
        ok = super().write_colors(colors, **kw)
        if not self.last_skipped:
            self.real_writes.append((time.perf_counter(), list(colors)))
        return ok

    def read_current_colors(self):
        return None


def make_engine(status):
    shm = FakeShm()
    frames = []
    e = eng.AnimationEngine(shm, on_frame=frames.append)
    e._power = PowerMonitor(refresh_s=0.0, reader=lambda: status)
    e.pacing = eng.pacing_for(status)
    return e, shm, frames


def run_for(e, seconds):
    e.start()
    try:
        time.sleep(seconds)
    finally:
        e.stop()


AC = PowerStatus(True, False, 100)
BATT = PowerStatus(False, False, 35)  # low battery
SAVER = PowerStatus(False, True, 60)  # Battery Saver on


def test_profiles_follow_power_source():
    assert eng.pacing_for(AC) is eng.PACING_AC
    assert eng.pacing_for(BATT) is eng.PACING_BATTERY
    assert eng.pacing_for(SAVER) is eng.PACING_SAVER


def test_full_speed_on_battery_until_40_percent():
    assert eng.pacing_for(PowerStatus(False, False, 95)) is eng.PACING_FULL
    assert eng.pacing_for(PowerStatus(False, False, 41)) is eng.PACING_FULL
    assert eng.pacing_for(PowerStatus(False, False, 40)) is eng.PACING_BATTERY
    assert eng.pacing_for(PowerStatus(False, False, 21)) is eng.PACING_BATTERY
    assert eng.pacing_for(PowerStatus(False, False, 20)) is eng.PACING_SAVER
    assert eng.pacing_for(PowerStatus(False, False, -1)) is eng.PACING_FULL  # unknown level
    assert eng.pacing_for(PowerStatus(True, False, 10)) is eng.PACING_FULL  # charging


def test_static_idles_without_writing_every_frame():
    e, shm, frames = make_engine(BATT)
    run_for(e, 1.5)
    # One initial write plus keepalives (~every 0.6s), not 30+ per second
    assert len(shm.real_writes) <= 5
    assert e.stats["frames"] <= 12


def test_color_change_reaches_hardware_quickly_from_idle():
    e, shm, frames = make_engine(BATT)
    e.start()
    try:
        time.sleep(0.4)  # let it go idle
        t0 = time.perf_counter()
        e.set_uniform_color((10, 200, 30))
        time.sleep(0.05)
        after = [w for w in shm.real_writes if w[0] >= t0]
        assert after, "no write after the colour change"
        assert after[0][0] - t0 < 0.03  # loop woke at once instead of waiting out its idle sleep
        time.sleep(eng.PACING_BATTERY.transition_s + 0.7)  # crossfade + keepalive
        assert shm.real_writes[-1][1] == [(10, 200, 30)] * 4
    finally:
        e.stop()


def test_animation_frame_rate_depends_on_power():
    rates = {}
    for name, status in (("ac", AC), ("batt", BATT), ("saver", SAVER)):
        e, shm, frames = make_engine(status)
        e.set_effect(eng.EffectType.SPECTRUM)
        run_for(e, 1.0)
        rates[name] = e.stats["frames"]
    assert rates["ac"] > rates["batt"] > rates["saver"]
    assert 40 <= rates["ac"] <= 65
    assert 15 <= rates["batt"] <= 42  # includes the 40 fps crossfade at the start


def test_battery_skips_invisible_writes():
    e, shm, frames = make_engine(BATT)
    e.set_effect(eng.EffectType.BREATHING)
    e.speed = 0.1  # very slow: most frames change by 0-1 per channel
    run_for(e, 1.5)
    assert e.stats["skipped"] > 0
    assert len(shm.real_writes) < e.stats["frames"]


def test_preview_frames_are_capped_and_deduplicated():
    e, shm, frames = make_engine(BATT)
    e.set_effect(eng.EffectType.SPECTRUM)
    run_for(e, 1.0)
    assert len(frames) <= eng.PACING_BATTERY.ui_fps + 2
    assert all(a != b for a, b in zip(frames, frames[1:]))


def test_reactive_idles_until_a_key_press():
    e, shm, frames = make_engine(AC)
    e.set_effect(eng.EffectType.REACTIVE)
    e.start()
    try:
        time.sleep(0.8)
        idle_frames = e.stats["frames"]
        time.sleep(0.6)
        assert e.stats["frames"] - idle_frames <= 4  # idle: only keepalive wake-ups
        t0 = time.perf_counter()
        e.trigger_key_press(2)
        time.sleep(0.03)
        lit = [w for w in shm.real_writes if w[0] >= t0 and w[1][2] != (0, 0, 0)]
        assert lit and lit[0][0] - t0 < 0.02
    finally:
        e.stop()


def test_min_delta_dedup_and_keepalive():
    shm = FakeShm()
    shm.write_colors([(100, 100, 100)] * 4, min_delta=2)
    shm.write_colors([(102, 101, 100)] * 4, min_delta=2)
    assert shm.last_skipped
    shm.write_colors([(103, 100, 100)] * 4, min_delta=2)
    assert not shm.last_skipped
    shm.write_colors([(103, 100, 100)] * 4, min_delta=0, keepalive_s=0.0)
    assert not shm.last_skipped
