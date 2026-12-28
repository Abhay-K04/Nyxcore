"""
Game Moments (Loot Drop, Final Circle, Shield Up, Prestige, Squad Comms, Power Shift) and how saved
profiles and settings move to them from the basic effects and profiles they replaced.

Run with: python -m pytest tests
"""

import colorsys
import ctypes
import json
import os
import sys
from unittest import mock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()

from nyxcore.effects import engine as eng  # noqa: E402
from nyxcore.effects import game_moments as gm  # noqa: E402
from nyxcore.profiles import manager as pm  # noqa: E402

ET = eng.EffectType
ROUNDS = [(ET.LOOT_DROP, 9.0), (ET.FINAL_CIRCLE, 12.0)]
ALWAYS_ON = [ET.SHIELD_UP, ET.PRESTIGE, ET.SQUAD_COMMS, ET.POWER_SHIFT]
MIXED = [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)]
REPLACED = {"Heartbeat": "Squad Comms", "Knight Rider Scanner": "Shield Up", "Reactive Ripple": "Power Shift",
            "Police Lights": "Final Circle", "Sunrise Drift": "Prestige", "Neon Sign": "Loot Drop"}


def _engine(effect, colours=MIXED):
    e = eng.AnimationEngine(mock.MagicMock())
    e.set_all_colors(colours)
    e.effect = effect
    e.brightness = 1.0
    e._moment_last, e._moment_seed = 0.0, 0         # round 0 starts at t = 0
    return e


@pytest.mark.parametrize("effect,length", ROUNDS)
def test_frames_are_valid_and_follow_the_profile(effect, length):
    e = _engine(effect, [(140, 0, 255)] * 4)
    hues = []
    for k in range(int(length * 6 * 30)):
        for c in e._compute_raw_frame(k / 30):
            assert all(isinstance(v, int) and 0 <= v <= 255 for v in c)
            if max(c) - min(c) > 60:
                hues.append(colorsys.rgb_to_hsv(*(v / 255 for v in c))[0])
    follows = all(abs(h - 0.758) < 0.1 for h in hues)
    assert hues and follows == (effect != ET.LOOT_DROP)


@pytest.mark.parametrize("effect,length", ROUNDS)
def test_visible_on_the_keyboard(effect, length):
    """OMEN's helper reads colours about 7.6 times a second: over a few rounds every zone must
    still go bright and dim, wherever its reads happen to fall."""
    e = _engine(effect)
    for phase in (0.0, 0.03, 0.06, 0.09, 0.12):
        seen = [e._compute_raw_frame(phase + k / 7.6) for k in range(int(length * 8 * 7.6))]
        for z in range(4):
            peaks = [max(f[z]) for f in seen]
            assert max(peaks) > 140 and min(peaks) < 40, (effect, z)


@pytest.mark.parametrize("effect,length", ROUNDS)
def test_rounds_start_and_end_dark(effect, length):
    e = _engine(effect)
    for k in range(1, 12):
        for t in (k * length - 1e-4, k * length + 1e-4):
            assert max(max(c) for c in e._compute_raw_frame(t)) <= 14, (effect, k)


def _hour(e, monkeypatch):
    """About 70 minutes of frames, 0.37 s apart, with a burst of typing now and then."""
    clock = [1000.0]
    monkeypatch.setattr(eng.time, "perf_counter", lambda: clock[0])
    for k in range(11400):
        clock[0] = 1000.0 + k * 0.37
        if k % 40 < 8:
            e.trigger_key_press(k // 40 % 4)
        yield e._compute_raw_frame(k * 0.37)


@pytest.mark.parametrize("effect", ALWAYS_ON)
def test_always_on_effects_never_go_dark_and_never_stand_still(effect, monkeypatch):
    e = _engine(effect, [(255, 0, 0)] * 4)                         # red: its channel is the level
    frames = list(_hour(e, monkeypatch))
    for f in frames:
        assert all(0 <= v <= 255 for c in f for v in c)
        assert min(c[0] for c in f) >= 0.35 * 255, f
    for z in range(4):
        assert max(f[z][0] for f in frames) - min(f[z][0] for f in frames) > 40


def test_prestige_ranks_up_while_it_stays_on():
    zc = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
    assert [gm.prestige_rank(m * 60.0) for m in (0, 2, 3, 10, 20, 40, 600)] == [0, 0, 1, 2, 3, 4, 4]
    looks = [len({c for c, _, _ in gm.prestige(m * 60.0 + 7.0, zc)}) for m in (1, 3, 10, 20, 40)]
    assert looks == [1, 2, 3, 4, 4]


def test_power_shift_moves_a_fixed_amount_of_power(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(eng.time, "perf_counter", lambda: clock[0])
    e = _engine(ET.POWER_SHIFT, [(255, 0, 0)] * 4)

    def run(seconds, press=None):
        for k in range(int(seconds * 30)):
            clock[0] += 1 / 30
            if press is not None and k % 6 == 0:
                e.trigger_key_press(press)
            f = e._compute_raw_frame(clock[0] - 1000.0)
            assert abs(sum(e._power_grid.share) - 4.0) < 1e-6
        return [c[0] for c in f]

    idle = run(2)
    busy = run(2, press=0)
    assert busy[0] > 240 and all(busy[z] < idle[z] and busy[z] >= 0.35 * 255 for z in (1, 2, 3))
    after = run(8)
    assert after[0] < 200 and min(after) > 100


def test_picking_the_effect_starts_a_round_and_speed_never_jumps():
    e = eng.AnimationEngine(mock.MagicMock())
    e.effect = ET.FINAL_CIRCLE
    assert max(max(c) for c in e._compute_raw_frame(1234.5)) == 0     # a new round, not mid-way
    e._compute_raw_frame(1236.5)
    assert abs(e._moment_clock - 2.0) < 1e-6
    e.speed = 3.0
    e._compute_raw_frame(1236.6)
    assert abs(e._moment_clock - 2.3) < 1e-6


def test_every_ending_happens():
    rounds = range(400)
    share = [sum(gm.loot_result(k) == tier for k in rounds) / 400 for tier in range(5)]
    assert share[0] > share[1] > share[2] > share[3] > share[4] > 0.01
    assert {gm.circle_order(k)[0] for k in rounds} == {0, 1, 2, 3}
    for k in rounds:
        winner, taken = gm.circle_order(k)
        assert sorted(taken + [winner]) == [0, 1, 2, 3]
    heavy = sum(gm.shield_hit(k)[2] for k in rounds) / 400
    assert 0.1 < heavy < 0.3 and {gm.shield_hit(k)[1] for k in rounds} == {0, 1, 2, 3}
    assert {gm.comms_speaker(k) for k in rounds} == {-1, 0, 1, 2, 3, gm.COMMS_ALL}


def test_old_effect_names_run_the_new_effects():
    for old, new in REPLACED.items():
        assert eng.parse_effect_type(old).value == new
        assert new in eng.EFFECT_INFO and old not in eng.EFFECT_INFO
    listed = {e.value for e in ET} - eng.EXCLUSIVE_EFFECT_NAMES - {"Custom"}
    assert listed == set(eng.EFFECT_INFO) and len(listed) == 30
    assert set(eng.STUDIO_EFFECTS) <= listed
    assert set(eng.RETIRED_EFFECTS.values()) <= listed    # nothing points at a removed effect


def test_builtin_profiles_use_real_effects():
    presets = pm.DEFAULT_PRESETS + pm.LIBRARY_PRESETS
    names = [p.name for p in presets]
    assert len(names) == len(set(names)) == 35
    for p in presets:
        assert eng.parse_effect_type(p.effect).value == p.effect, p.name


def test_saved_profiles_are_migrated(tmp_path):
    def write(p):
        (tmp_path / f"{p.name}.json").write_text(json.dumps(p.to_dict()), encoding="utf-8")

    for old, _ in pm.REPLACED_PRESETS[1:]:
        write(old)
    write(pm.Profile("My Cop Car", "Police Lights", 1.4, 0.8, MIXED))
    mgr = pm.ProfileManager(str(tmp_path))
    names = set(mgr.list_profiles())
    for old, new in pm.REPLACED_PRESETS:
        assert old.name not in names and new in names
        assert mgr.replacement_for(old.name).name == new
    mine = mgr.load_profile("My Cop Car")
    assert (mine.effect, mine.speed, mine.brightness, mine.zone_colors) == ("Final Circle", 1.4, 0.8, MIXED)

    # A profile you make under a freed-up name survives the next launch.
    write(pm.Profile("Typewriter", "Key Heatmap", 1.0, 1.0, MIXED))
    mgr = pm.ProfileManager(str(tmp_path))
    assert mgr.load_profile("Typewriter").zone_colors == MIXED and mgr.replacement_for("Typewriter") is None
