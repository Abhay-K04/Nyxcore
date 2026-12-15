"""Frame pacing under load (the Warzone slowdown). Run with: python -m pytest tests

Windows-only calls are skipped off Windows, so these test the pacing logic anywhere.
"""

import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import test_pacing as tp  # noqa: E402  (stubs Windows modules, gives make_engine)
from nyxcore.hardware import realtime  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class FakeSleeper:
    def __init__(self, clock):
        self.clock = clock
        self.slept = []

    def sleep(self, s):
        self.slept.append(s)
        self.clock.t += s

    def close(self):
        pass


def make_pacer():
    clock = FakeClock()
    sleeper = FakeSleeper(clock)
    return realtime.FramePacer(sleeper, clock=clock), clock, sleeper


def test_pacer_keeps_absolute_deadlines():
    """Work time is absorbed: 1 ms or 10 ms of work still gives frames every 16.7 ms."""
    pacer, clock, _ = make_pacer()
    period = 1 / 60
    starts = []
    for i in range(120):
        starts.append(clock.t)
        clock.t += 0.001 if i % 2 else 0.010  # frame work
        pacer.wait(period)
    gaps = [b - a for a, b in zip(starts[1:], starts[2:])]  # schedule starts after frame 1
    assert all(abs(g - period) < 1e-9 for g in gaps)
    assert pacer.late == 0


def test_pacer_resyncs_after_a_stall_without_a_burst():
    """A 200 ms stall counts as late once, then frames continue at the normal spacing."""
    pacer, clock, sleeper = make_pacer()
    period = 1 / 60
    for _ in range(10):
        pacer.wait(period)
    clock.t += 0.2  # CPU taken away
    pacer.wait(period)
    assert pacer.late == 1
    assert pacer.lag_max_ms > 150
    sleeper.slept.clear()
    for _ in range(5):
        pacer.wait(period)
    assert all(abs(s - period) < 1e-9 for s in sleeper.slept)


def test_pacer_reset_after_idle_is_not_late():
    pacer, clock, _ = make_pacer()
    pacer.wait(1 / 60)
    pacer.reset()
    clock.t += 5.0  # idle wait on a static colour
    pacer.wait(1 / 60)
    assert pacer.late == 0


def test_boosts_are_safe_off_windows():
    realtime.boost_process()
    realtime.ThreadBoost().release()
    s = realtime.PreciseSleeper()
    t0 = time.perf_counter()
    s.sleep(0.01)
    assert time.perf_counter() - t0 >= 0.009
    s.close()
    assert realtime.helper_booster.ensure() is False


def _burn(stop):
    x = 0
    while not stop.is_set():
        x = (x * 31 + 7) % 1000003


def test_holds_60fps_with_every_core_busy():
    """Every core pegged by other processes (a stand-in for a game): still ~60 fps, few late frames."""
    ctx = mp.get_context("spawn")
    stop = ctx.Event()
    burners = [ctx.Process(target=_burn, args=(stop,), daemon=True) for _ in range(os.cpu_count() or 2)]
    for p in burners:
        p.start()
    try:
        e, shm, _ = tp.make_engine(tp.AC)
        e.effect = tp.eng.EffectType.COLOR_WAVE
        tp.run_for(e, 3.0)
    finally:
        stop.set()
        for p in burners:
            p.join(timeout=2)
    frames = len(shm.real_writes)
    assert frames >= 0.85 * 60 * 3.0, frames
    assert e.stats["fps_actual"] > 50


def test_game_mode_closes_studio_and_trims_while_a_game_runs():
    from nyxcore.game_mode import GameMode
    state = {"game": False, "front": 999}
    calls = {"close": 0, "trim": 0}
    gm = GameMode(close_studio=lambda: calls.__setitem__("close", calls["close"] + 1) or True,
                  studio_pid=lambda: 42, detect=lambda: state["game"], front_pid=lambda: state["front"],
                  trim=lambda: calls.__setitem__("trim", calls["trim"] + 1), trim_every_s=60)
    gm.tick(0)
    assert not gm.active
    state["game"] = True
    gm.tick(2)              # one sighting is not enough (alt-tab)
    assert not gm.active and calls == {"close": 0, "trim": 0}
    gm.tick(4)
    assert gm.active and calls == {"close": 1, "trim": 1}
    gm.tick(30)
    assert calls["trim"] == 1
    gm.tick(70)             # trims again every minute, Studio closed only once
    assert calls == {"close": 1, "trim": 2}
    state["game"] = False
    gm.tick(72)
    assert not gm.active


def test_game_mode_ignores_our_own_fullscreen_studio():
    from nyxcore.game_mode import GameMode
    calls = []
    gm = GameMode(close_studio=lambda: calls.append("close"), studio_pid=lambda: 42,
                  detect=lambda: True, front_pid=lambda: 42, trim=lambda: calls.append("trim"))
    for t in range(5):
        gm.tick(t * 2)
    assert not gm.active and calls == []
