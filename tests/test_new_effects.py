"""
Showpieces (Neon Core, Flip Board, RGB Split, Ink Drop, Cold Start, Shatter) and how saved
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
from nyxcore.effects import showpieces as sp  # noqa: E402
from nyxcore.profiles import manager as pm  # noqa: E402

ET = eng.EffectType
SEQUENCES = [ET.COLD_START, ET.SHATTER]
ALWAYS_ON = [ET.NEON_CORE, ET.FLIP_BOARD, ET.RGB_SPLIT, ET.INK_DROP]
MIXED = [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)]
REPLACED = {"Heartbeat": "Flip Board", "Knight Rider Scanner": "RGB Split", "Reactive Ripple": "Neon Core",
            "Police Lights": "Shatter", "Sunrise Drift": "Ink Drop", "Neon Sign": "Cold Start"}


def _engine(effect, colours=MIXED):
    e = eng.AnimationEngine(mock.MagicMock())
    e.set_all_colors(colours)
    e.effect = effect
    e.brightness = 1.0
    e._show_last, e._show_seed = 0.0, 0         # starts at t = 0
    return e


@pytest.mark.parametrize("effect", ALWAYS_ON + SEQUENCES)
def test_frames_are_valid_and_follow_the_profile(effect):
    e = _engine(effect, [(140, 0, 255)] * 4)
    hues = []
    for k in range(3000):
        for c in e._compute_raw_frame(k / 30):
            assert all(isinstance(v, int) and 0 <= v <= 255 for v in c)
            if max(c) - min(c) > 90:
                hues.append(colorsys.rgb_to_hsv(*(v / 255 for v in c))[0])
    assert hues and all(abs(h - 0.758) < 0.1 for h in hues)


@pytest.mark.parametrize("effect", ALWAYS_ON)
def test_always_on_effects_stay_lit(effect):
    """20 minutes: every zone keeps glowing. A Flip Board tile may dim for the blink of its flip."""
    e = _engine(effect)
    dim = [0] * 4
    for k in range(20 * 60 * 10):
        for z, c in enumerate(e._compute_raw_frame(k / 10)):
            assert max(c) >= 0.24 * 255
            dim[z] += max(c) < 0.38 * 255
    assert max(dim) < 0.03 * 12000


@pytest.mark.parametrize("effect", ALWAYS_ON + SEQUENCES)
def test_visible_on_the_keyboard(effect):
    """OMEN's helper reads colours about 7.6 times a second: every zone must still visibly change."""
    e = _engine(effect)
    for phase in (0.0, 0.04, 0.09):
        seen = [e._compute_raw_frame(phase + k / 7.6) for k in range(900)]
        for z in range(4):
            assert max(max(max(f[z][c] for f in seen) - min(f[z][c] for f in seen) for c in range(3)),
                       max(max(f[z]) for f in seen) - 230) > 25, (effect, z)


@pytest.mark.parametrize("name", ["White Hot", "Showtime", "Anaglyph", "Midnight Ink"])
def test_every_zone_has_its_own_colour(name):
    """The always-lit effects never settle into one colour: any two zones look different at nearly
    every moment, apart from the second or so it takes a change to pass through."""
    preset = next(p for p in pm.DEFAULT_PRESETS + pm.LIBRARY_PRESETS if p.name == name)
    e = _engine(eng.parse_effect_type(preset.effect), preset.zone_colors)
    alike = 0
    for k in range(6000):
        f = e._compute_raw_frame(k / 10)
        gap = min(max(abs(a - b) for a, b in zip(f[i], f[j])) for i in range(4) for j in range(i))
        alike += gap < 60
    assert alike < 6000 * 0.15, alike             # a Flip Board riffle lasts 1.6 s of every 6


@pytest.mark.parametrize("play,slot", [(sp.neon_core, sp.CORE_SLOT), (sp.flip_board, sp.FLIP_SLOT),
                                       (sp.rgb_split, sp.SPLIT_SLOT), (sp.ink_drop, sp.INK_SLOT)])
def test_colours_carry_over_between_slots(play, slot):
    for n in range(1, 40):
        before, after = play(n * slot - 1e-4, MIXED), play(n * slot + 1e-4, MIXED)
        for (a, _, _), (b, _, _) in zip(before, after):
            assert max(abs(x - y) for x, y in zip(a, b)) <= 10, (play, n)


def test_shatter_reforms_as_the_next_colour():
    for k in range(8):
        end, start = sp.shatter(k, sp.SHATTER_SLOT - 0.01, MIXED), sp.shatter(k + 1, 0.0, MIXED)
        assert [c[0] for c in end] == [c[0] for c in start] == [MIXED[(k + 1) % 4]] * 4


def test_flips_and_drops_use_all_four_colours():
    for boards in ([tuple(sp.flip_face(n, z) for z in range(4)) for n in range(7)], sp.INK_FACES):
        assert all(sorted(b) == [0, 1, 2, 3] for b in boards)
    faces = [tuple(sp.flip_face(n, z) for z in range(4)) for n in range(13)]
    assert all(x != y for a, b in zip(faces, faces[1:]) for x, y in zip(a, b))    # every tile changes
    assert len(set(sp.INK_FACES)) >= 5


def test_picking_the_effect_starts_it_over_and_speed_never_jumps():
    e = eng.AnimationEngine(mock.MagicMock())
    e.effect = ET.COLD_START
    e._compute_raw_frame(1234.5)
    assert e._show_clock == 0.0                       # from the beginning, not mid-way
    e._compute_raw_frame(1236.5)
    assert abs(e._show_clock - 2.0) < 1e-6
    e.speed = 3.0
    e._compute_raw_frame(1236.6)
    assert abs(e._show_clock - 2.3) < 1e-6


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
    assert (mine.effect, mine.speed, mine.brightness, mine.zone_colors) == ("Shatter", 1.4, 0.8, MIXED)

    # A profile you make under a freed-up name survives the next launch.
    write(pm.Profile("Typewriter", "Key Heatmap", 1.0, 1.0, MIXED))
    mgr = pm.ProfileManager(str(tmp_path))
    assert mgr.load_profile("Typewriter").zone_colors == MIXED and mgr.replacement_for("Typewriter") is None
