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

from omenglow.effects import engine as eng  # noqa: E402

eng.user32 = mock.MagicMock()
eng.user32.GetAsyncKeyState.return_value = 0

GREEN = [(0, 255, 0)] * 4
PURPLE = [(140, 0, 255)] * 4
PROFILE_COLOUR_EFFECTS = [eng.EffectType.AURORA, eng.EffectType.SOLAR_FLARE, eng.EffectType.POLICE,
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


def test_rainbow_and_sunrise_keep_their_own_palette():
    assert eng.OWN_COLOR_EFFECTS == {"Spectrum Cycle", "Sunrise Drift"}
    hues = _hues(eng.EffectType.SPECTRUM, GREEN)
    assert sum(not _near(h, 1 / 3, 0.12) for h in hues) > len(hues) / 2
