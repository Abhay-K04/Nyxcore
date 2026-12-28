"""
The effects and profiles that replaced the basic ones (Last Stand, Liquid Metal, Ghost Replay,
Tug of War, Supernova, Data Heist), and how saved profiles and settings move to them.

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
from nyxcore.profiles import manager as pm  # noqa: E402

ET = eng.EffectType
STORY = [(ET.LAST_STAND, 12.0), (ET.LIQUID_METAL, 40.0), (ET.TUG_OF_WAR, 40.0),
         (ET.SUPERNOVA, 7.0), (ET.DATA_HEIST, 40.0)]
MIXED = [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)]
REPLACED = {"Heartbeat": "Last Stand", "Knight Rider Scanner": "Liquid Metal", "Reactive Ripple": "Ghost Replay",
            "Police Lights": "Tug of War", "Sunrise Drift": "Supernova", "Neon Sign": "Data Heist"}


def _engine(effect, colours=MIXED):
    e = eng.AnimationEngine(mock.MagicMock())
    e.set_all_colors(colours)
    e.effect = effect
    e.brightness = 1.0
    return e


@pytest.mark.parametrize("effect,length", STORY)
def test_frames_are_valid_and_follow_the_profile(effect, length):
    e = _engine(effect, [(140, 0, 255)] * 4)
    hues = []
    for k in range(int(length * 30)):
        for c in e._compute_raw_frame(k / 30):
            assert all(isinstance(v, int) and 0 <= v <= 255 for v in c)
            if max(c) - min(c) > 40:
                hues.append(colorsys.rgb_to_hsv(*(v / 255 for v in c))[0])
    assert hues and all(abs(h - 0.758) < 0.1 for h in hues)


@pytest.mark.parametrize("effect,length", STORY)
def test_visible_on_the_keyboard(effect, length):
    """OMEN's helper reads colours about 7.6 times a second: every zone must still go bright and dim."""
    e = _engine(effect)
    for phase in (0.0, 0.03, 0.06, 0.09, 0.12):
        seen = [e._compute_raw_frame(phase + k / 7.6) for k in range(int(length * 7.6))]
        for z in range(4):
            peaks = [max(f[z]) for f in seen]
            assert max(peaks) > 200 and max(peaks) - min(peaks) > 60, (effect, z)


@pytest.mark.parametrize("effect,length", [(ET.LAST_STAND, 12.0), (ET.TUG_OF_WAR, 8.0),
                                           (ET.SUPERNOVA, 7.0), (ET.DATA_HEIST, 8.0)])
def test_cycles_join_without_a_jump(effect, length):
    e = _engine(effect)
    for k in range(1, 6):
        before, after = e._compute_raw_frame(k * length - 1e-4), e._compute_raw_frame(k * length + 1e-4)
        assert max(abs(a - b) for x, y in zip(before, after) for a, b in zip(x, y)) <= 14, (effect, k)


def test_ghost_replay_repeats_the_rhythm_then_goes_quiet(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(eng.time, "perf_counter", lambda: clock[0])
    e = _engine(ET.GHOST_REPLAY)
    assert max(max(c) for c in e._compute_raw_frame(0)) < 20 and not e._ghost_pending(clock[0])
    for at, zone in ((1000.0, 0), (1000.5, 3)):
        clock[0] = at
        e.trigger_key_press(zone)
    start = 1000.5 + eng.GHOST_PAUSE_S

    def brightest(at):
        clock[0] = at
        f = e._compute_raw_frame(0)
        return max(range(4), key=lambda z: max(f[z])), max(max(c) for c in f)

    clock[0] = start - 0.1
    assert e._ghost_pending(clock[0])               # the loop stays awake for the first beat
    first, second = brightest(start + 0.02), brightest(start + 0.52)
    assert first[0] == 0 and second[0] == 3 and first[1] > 150
    length = 0.5 + eng.GHOST_TAIL_S
    again = brightest(start + length + 0.02)
    assert again[0] == 0 and again[1] < first[1]    # the second pass is fainter
    over = start + 3 * length + 0.1
    assert brightest(over)[1] < 20 and not e._ghost_pending(over)
    clock[0] = over + 1.0
    e.trigger_key_press(2)                           # typing again starts a new recording
    assert [z for _, z in e._ghost_log] == [2]


def test_ghost_records_only_while_it_runs():
    e = _engine(ET.SHOCKWAVE)
    e.trigger_key_press(1)
    assert e._ghost_log == []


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
    assert (mine.effect, mine.speed, mine.brightness, mine.zone_colors) == ("Tug of War", 1.4, 0.8, MIXED)

    # A profile you make under a freed-up name survives the next launch.
    write(pm.Profile("Typewriter", "Key Heatmap", 1.0, 1.0, MIXED))
    mgr = pm.ProfileManager(str(tmp_path))
    assert mgr.load_profile("Typewriter").zone_colors == MIXED and mgr.replacement_for("Typewriter") is None
