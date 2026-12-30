"""Effects that now run on the profile's colours, and the ones that keep their own palette.

Run with: python -m pytest tests
"""

import colorsys
import ctypes
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if not hasattr(ctypes, "windll"):
    ctypes.windll = mock.MagicMock()

from nyxcore.effects import engine as eng  # noqa: E402

eng.user32 = mock.MagicMock()
eng.user32.GetAsyncKeyState.return_value = 0

GREEN = [(0, 255, 0)] * 4
PURPLE = [(140, 0, 255)] * 4
PROFILE_COLOUR_EFFECTS = [eng.EffectType.AURORA, eng.EffectType.SOLAR_FLARE, eng.EffectType.INK_DROP,
                          eng.EffectType.THUNDERSTORM, eng.EffectType.TYPING_HEAT]


def _engine(effect, colours):
    e = eng.AnimationEngine(mock.MagicMock())
    e.set_all_colors(colours)
    e.effect = effect
    e.brightness = 1.0
    return e


def _hues(effect, colours):
    e = _engine(effect, colours)
    hues = []
    for k in range(60):
        t = k * 0.13
        if effect == eng.EffectType.TYPING_HEAT:
            e._press_log = [0.0] * (k % 10)
        for (r, g, b) in e._compute_raw_frame(t):
            if max(r, g, b) > 20:
                hues.append(colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[0])
    return hues


def _near(h, target, tol):
    d = abs(h - target) % 1.0
    return min(d, 1.0 - d) <= tol


def test_profile_colour_effects_follow_the_profile():
    for effect in PROFILE_COLOUR_EFFECTS:
        for colours, hue in ((GREEN, 1 / 3), (PURPLE, 0.758)):
            hues = _hues(effect, colours)
            assert hues, effect
            # Lightning and white-hot peaks wash toward white, which can drift the hue a little.
            share = sum(_near(h, hue, 0.12) for h in hues) / len(hues)
            assert share > 0.9, (effect, colours[0], share)


def test_only_the_rainbow_keeps_its_own_palette():
    assert eng.OWN_COLOR_EFFECTS == {"Spectrum Cycle"}
    hues = _hues(eng.EffectType.SPECTRUM, GREEN)
    assert sum(not _near(h, 1 / 3, 0.12) for h in hues) > len(hues) / 2


SIGNATURE = [eng.EffectType.CRADLE, eng.EffectType.ORBIT, eng.EffectType.SEQUENCER,
             eng.EffectType.CHARGE_UP, eng.EffectType.ECHO,
             eng.EffectType.SHELL_GAME, eng.EffectType.METRONOMES, eng.EffectType.CHAOS_PENDULUM,
             eng.EffectType.CROSSTALK, eng.EffectType.POPCORN]


def test_signature_effects_are_listed_and_follow_the_profile():
    assert {e.value for e in SIGNATURE} == eng.SIGNATURE_EFFECTS
    for e in SIGNATURE:
        assert eng.EFFECT_INFO[e.value][0] == "Signature"
        assert e not in eng.EXCLUSIVE_EFFECTS
        assert e.value not in eng.OWN_COLOR_EFFECTS
    for effect in SIGNATURE[:4]:
        hues = _hues(effect, PURPLE)
        assert sum(_near(h, 0.758, 0.12) for h in hues) / len(hues) > 0.9, effect


def test_animated_signature_effects_move():
    for effect in SIGNATURE[:4]:
        e = _engine(effect, [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)])
        frames = {tuple(e._compute_raw_frame(k * 0.07)) for k in range(80)}
        assert len(frames) > 20, effect


def test_echo_chamber_is_dark_until_a_press_then_echoes_across():
    e = _engine(eng.EffectType.ECHO, GREEN)
    idle = e._compute_raw_frame(0.0)
    assert max(max(c) for c in idle) < 20
    import time as _t
    now = _t.perf_counter()
    e._register_press(0, now - 0.40)       # one echo later it should land on the far zone
    lit = e._compute_raw_frame(0.0)
    assert lit[3][1] > idle[3][1] + 40
