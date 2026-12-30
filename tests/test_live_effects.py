"""The live signature effects and the second five exclusives. Run with: python -m pytest tests"""

import colorsys
import ctypes
import os
import random
import sys
from unittest import mock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()

from nyxcore.effects import engine as eng  # noqa: E402
from nyxcore.effects import exclusives as ex  # noqa: E402
from nyxcore.effects import signature as sig  # noqa: E402
from nyxcore.profiles import manager as pm  # noqa: E402

SIGNATURE = [sig.ShellGame, sig.Metronomes, sig.ChaosPendulum, sig.Crosstalk, sig.Popcorn]
EXCLUSIVE = [ex.SolarDuel, ex.ToxinStrand, ex.Maelstrom, ex.Ascension, ex.Rebirth]
MIXED = [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)]


def play(show, seconds, presses=(), start=0.0, fps=30, colours=MIXED):
    """Frames as RGB, with (time, zone) presses fed in on the way."""
    todo, out = sorted(presses), []
    show.zc = colours
    for k in range(int(seconds * fps)):
        now = start + k / fps
        while todo and todo[0][0] <= now:
            show.press(todo.pop(0)[1])
        out.append(eng.AnimationEngine._light(show.frame(now), 1.0))
    return out


def typing(seconds, rate, seed=1):
    r = random.Random(seed)
    return [(k / rate, r.randrange(4)) for k in range(int(seconds * rate))]


def test_signature_and_exclusive_effects_are_separate_sets():
    assert len(eng.SIGNATURE_EFFECTS) == 10 and len(eng.EXCLUSIVE_EFFECTS) == 10
    assert not eng.SIGNATURE_EFFECTS & eng.EXCLUSIVE_EFFECT_NAMES
    owners = {p.name: p.effect for p in pm.DEFAULT_PRESETS + pm.EXCLUSIVE_PRESETS}
    assert set(eng.EXCLUSIVE_EFFECTS.values()) == pm.EXCLUSIVE_PRESET_NAMES
    for effect, owner in eng.EXCLUSIVE_EFFECTS.items():
        assert owners[owner] == effect.value
        assert effect in eng.KEY_EFFECTS and effect.value not in eng.EFFECT_INFO
        assert [p.name for p in pm.DEFAULT_PRESETS + pm.LIBRARY_PRESETS if p.effect == effect.value] == [owner]


@pytest.mark.parametrize("make,rate", [(m, 0) for m in SIGNATURE] + [(m, r) for m in EXCLUSIVE for r in (0, 2, 9)])
def test_frames_are_valid_lit_and_moving(make, rate):
    frames = play(make(3), 120, typing(120, rate) if rate else ())
    for f in frames:
        for c in f:
            assert all(isinstance(v, int) and 0 <= v <= 255 for v in c)
            assert max(c) >= 40
    seen = frames[::4]                                   # about what OMEN's helper reads
    for z in range(4):
        assert max(max(f[z][c] for f in seen) - min(f[z][c] for f in seen) for c in range(3)) > 100


@pytest.mark.parametrize("make", SIGNATURE)
def test_signature_effects_use_the_profiles_colours(make):
    hues = [colorsys.rgb_to_hsv(*(v / 255 for v in c))[0]
            for f in play(make(3), 40, colours=[(140, 0, 255)] * 4) for c in f if max(c) - min(c) > 90]
    assert hues and all(abs(h - 0.758) < 0.05 for h in hues)


@pytest.mark.parametrize("make", EXCLUSIVE)
def test_a_key_press_shows_at_once(make):
    for zone in range(4):
        quiet, typed = play(make(3), 1.3), play(make(3), 1.3, [(0.9, zone)])
        gap = max(abs(a - b) for f, g in zip(quiet[27:33], typed[27:33]) for a, b in zip(f[zone], g[zone]))
        assert gap > 40, (make, zone)


def test_shell_game_hides_and_keeps_one_ball():
    s = sig.ShellGame(4)
    s.zc = MIXED
    for k in range(30 * 60):
        s.frame(k / 30)
        assert sorted(s.order) == [0, 1, 2, 3]
    assert s.round >= 4


def test_metronomes_fall_into_step_and_apart():
    s = sig.Metronomes(4)
    unison = []
    s.zc = MIXED
    for k in range(30 * 90):
        s.frame(k / 30)
        unison.append(s.unison)
    assert max(unison) > 0.95 and min(unison[1500:]) < 0.3


def test_typing_speeds_up_the_suns_and_it_wears_off():
    def clashes(rate):
        show, n, last = ex.SolarDuel(1), 0, None
        for k in range(30 * 30):
            if rate and k % (30 // rate) == 0:
                show.press(k % 4)
            show.frame(k / 30)
            n, last = n + (show.met != last), show.met
        return n - 1

    idle, busy = clashes(0), clashes(10)
    assert 7 <= idle <= 9 and busy > 2 * idle            # about every 4 s, and twice as often at least

    s = ex.SolarDuel(1)
    play(s, 5, [(k / 8, 0) for k in range(40)])
    assert s.heat > 0.8
    play(s, 5, start=5)
    assert s.heat == 0.0


def test_the_eye_opens_in_wasd():
    f = play(ex.Maelstrom(1), 4)[int(2.5 * 30)]
    assert f[0][0] > 180 and f[0][2] < 90 and all(max(c) < 110 for c in f[1:])


def test_gold_closes_on_the_middle_before_the_crown():
    frames = play(ex.Ascension(1), 4)

    def gold(c):
        return c[0] > 180 and c[2] < 120

    first = [next(k for k, f in enumerate(frames) if gold(f[z]) or min(f[z][:2]) > 200) for z in range(4)]
    assert first[1] == first[3] < first[2] < first[0]


def test_phoenix_evolves_and_returns():
    s = ex.Rebirth(1)
    seen = []
    play(s, 1)
    for k in range(40):
        play(s, 0.1, [(1 + k / 10, k % 4)], 1 + k / 10)
        if s.form not in seen:
            seen.append(s.form)
    assert seen == [0, 1, 2, 3]
    play(s, 9, start=5)
    assert s.form == 0


def test_engine_starts_each_live_effect_fresh_and_feeds_it_keys():
    e = eng.AnimationEngine(mock.MagicMock())
    for effect, make in eng.LIVE_EFFECTS.items():
        e.effect = effect
        live = e._live
        assert type(live) is make
        e.trigger_key_press(2)
        e._compute_raw_frame(0.0)
        assert live.last_press == live.t and live.zc == e.zone_colors
        e.brightness = 0.0
        assert e._compute_raw_frame(0.0) == [(0, 0, 0)] * 4
        e.brightness = 1.0
    e.effect = eng.EffectType.STATIC
    assert e._live is None


def test_your_own_profile_with_a_new_exclusives_name_is_kept(tmp_path):
    mgr = pm.ProfileManager(str(tmp_path))
    mgr.save_profile(pm.Profile("Twin Suns", "Breathing", 1.5, 0.7, [(1, 2, 3)] * 4))
    for _ in range(2):
        mgr = pm.ProfileManager(str(tmp_path))
    assert mgr.load_profile("Twin Suns").effect == "Solar Duel"
    kept = mgr.load_profile("Twin Suns (mine)")
    assert (kept.effect, kept.speed, kept.zone_colors) == ("Breathing", 1.5, [(1, 2, 3)] * 4)
    assert not mgr.load_profile("Twin Suns (mine) 2")
