"""
Animation and Lighting Effects Engine for NYXCORE.
Generates real-time color frames for all 4 keyboard zones with 14 distinct
procedural lighting effects, cross-fade transition smoothing, and deep power optimization.
"""

import atexit
import colorsys
import ctypes
from enum import Enum
import math
import random
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Tuple

from ..hardware import realtime
from ..hardware.power import PowerMonitor, PowerStatus
from ..hardware.shared_memory import SharedMemoryLighting

# Python 3.11+ sleeps on a high-resolution waitable timer on Windows, so frame pacing
# is precise without raising the system timer resolution (which keeps the CPU waking
# up 1000 times a second and costs battery). Older Pythons still need timeBeginPeriod.
if sys.version_info < (3, 11):
    winmm = ctypes.windll.winmm
    try:
        winmm.timeBeginPeriod(1)
        atexit.register(lambda: winmm.timeEndPeriod(1))
    except Exception:
        pass

user32 = ctypes.windll.user32
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short


class EffectType(Enum):
    STATIC = "Static"
    BREATHING = "Breathing"
    COLOR_WAVE = "Color Wave"
    SPECTRUM = "Spectrum Cycle"
    LAST_STAND = "Last Stand"
    LIQUID_METAL = "Liquid Metal"
    AURORA = "Prismatic Aurora"
    PLASMA = "Plasma Pulse"
    GLITCH = "Cyber Glitch"
    STARLIGHT = "Cosmic Starlight"
    CASCADE = "Binary Cascade"
    SOLAR_FLARE = "Solar Flare"
    GHOST_REPLAY = "Ghost Replay"
    APEX_OVERDRIVE = "Apex Overdrive"  # Exclusive high-octane kinetic combo engine for Apex Vanguard
    # Library effects (added with the Library tab)
    LAVA_LAMP = "Lava Lamp"
    TUG_OF_WAR = "Tug of War"
    THUNDERSTORM = "Thunderstorm"
    SUPERNOVA = "Supernova"
    DATA_HEIST = "Data Heist"
    DUAL_TONE = "Dual Tone"
    # Keystroke-driven effects (they react to what you type)
    SHOCKWAVE = "Shockwave"
    TYPING_HEAT = "Typing Heat"
    HEATMAP = "Key Heatmap"
    CHAMELEON = "Chameleon"
    # Rhythm effects
    CENTER_BURST = "Center Burst"
    MORSE = "Morse Code"
    # Signature effects: standout effects free to use with any profile, in its colours
    CRADLE = "Newton's Cradle"
    ORBIT = "Orbit"
    SEQUENCER = "Beat Sequencer"
    CHARGE_UP = "Charge Up"
    ECHO = "Echo Chamber"
    # Exclusive signature effects: each belongs to one built-in profile and is never listed on its own
    ECLIPSE = "Eclipse Protocol"
    RIFT = "Rift Engine"
    DRAGONFIRE = "Dragonfire"
    TARGET_LOCK = "Target Lock"
    # A user-made effect from the Library; its definition lives in AnimationEngine.custom_effect
    CUSTOM = "Custom"


# The original 14 effects shown on the Studio tab (the Library shows every effect).
STUDIO_EFFECTS: Tuple[str, ...] = (
    "Static", "Breathing", "Color Wave", "Spectrum Cycle", "Last Stand", "Liquid Metal",
    "Prismatic Aurora", "Plasma Pulse", "Cyber Glitch", "Cosmic Starlight", "Binary Cascade",
    "Solar Flare", "Shockwave", "Ghost Replay",
)

# Library metadata: category and a one-line description for every built-in effect.
EFFECT_INFO: Dict[str, Tuple[str, str]] = {
    "Static": ("Calm", "Solid colour on each zone. Uses almost no CPU."),
    "Breathing": ("Calm", "Slow fade in and out, like breathing."),
    "Color Wave": ("Flow", "A wave of brightness travels across the zones."),
    "Spectrum Cycle": ("Flow", "Cycles through every hue of the rainbow."),
    "Last Stand": ("Energetic", "A pulse that races faster and faster, flatlines, then surges back to life."),
    "Liquid Metal": ("Flow", "Heavy chrome highlights roll across your colours and merge when they meet."),
    "Prismatic Aurora": ("Nature", "Shimmering northern-lights ribbons that drift around each zone's colour."),
    "Plasma Pulse": ("Flow", "Your colours ripple and shift like plasma."),
    "Cyber Glitch": ("Energetic", "Glitchy strobes and digital snaps."),
    "Cosmic Starlight": ("Calm", "Zones twinkle at random like stars."),
    "Binary Cascade": ("Energetic", "Fast falling data streams."),
    "Solar Flare": ("Nature", "Turbulent flickering flames in the profile's colours, flaring white-hot at the peaks."),
    "Ghost Replay": ("Reactive", "Lights up as you type. Stop, and a ghost replays your last few seconds of rhythm."),
    "Lava Lamp": ("Calm", "Your colours slowly blend into each other like wax in a lava lamp."),
    "Tug of War": ("Energetic", "Your left and right colours push the border back and forth until one side wins."),
    "Thunderstorm": ("Nature", "Dim storm clouds in the profile's colours, broken by sudden lightning strikes."),
    "Supernova": ("Nature", "Light collapses into the centre, goes dark, explodes white-hot, then cools like embers."),
    "Data Heist": ("Energetic", "Zones scramble like a cracked code and lock in one by one, then an access-granted sweep."),
    "Dual Tone": ("Flow", "Zones 1-2 and 3-4 swap colours with a smooth crossfade."),
    "Shockwave": ("Reactive", "Each key press sends a ring of light out from its zone across the keyboard."),
    "Typing Heat": ("Reactive", "The faster you type, the hotter it glows: a dim ember of your colours at rest, white-hot at full speed."),
    "Key Heatmap": ("Reactive", "Zones you type in most glow brighter and slowly cool down when you stop."),
    "Chameleon": ("Reactive", "Every key press nudges all your colours a step around the colour wheel."),
    "Center Burst": ("Energetic", "Light bursts from the middle of the keyboard out to both edges."),
    "Morse Code": ("Energetic", "Blinks O-M-E-N in Morse code, over and over."),
    "Newton's Cradle": ("Signature", "The end zones swing out and clack back like a Newton's cradle, kicking a flash through the middle."),
    "Orbit": ("Signature", "Your colours travel around the keyboard zone to zone, each one handing over smoothly to the next."),
    "Beat Sequencer": ("Signature", "A drum-machine pattern: kick, clap, snare and hi-hat each play on their own zone."),
    "Charge Up": ("Signature", "Energy fills the keyboard left to right, flashes at full charge, then drains away."),
    "Echo Chamber": ("Signature", "Every key press rings out and echoes back and forth across the keyboard, fading each time."),
}
SIGNATURE_EFFECTS = frozenset({"Newton's Cradle", "Orbit", "Beat Sequencer", "Charge Up", "Echo Chamber"})

# Beat Sequencer: a 16-step bar. Zone -> steps it plays on, and how fast its hit decays.
SEQ_PATTERN = (
    ((0, 4, 8, 11, 12), 7.0),      # WASD: kick
    ((3, 6, 10, 14), 10.0),        # left: clap
    ((4, 12), 6.0),                # middle: snare
    ((0, 2, 4, 6, 8, 10, 12, 14, 15), 18.0),  # right: hi-hat
)

# Effects that were merged into a similar one or replaced by a new one. Old profiles that use them keep working.
RETIRED_EFFECTS: Dict[str, str] = {
    "Audio Pulse (Ambient)": "Last Stand",
    "Ocean Tide": "Prismatic Aurora",
    "Candlelight": "Solar Flare",
    "Rainbow Chase": "Spectrum Cycle",
    "Comet Trail": "Liquid Metal",
    "Heartbeat": "Last Stand",
    "Knight Rider Scanner": "Liquid Metal",
    "Reactive Ripple": "Ghost Replay",
    "Police Lights": "Tug of War",
    "Sunrise Drift": "Supernova",
    "Neon Sign": "Data Heist",
}

# Patterns a custom effect can be built from, with descriptions for the Library.
CUSTOM_PATTERNS: Dict[str, str] = {
    "pulse": "All zones breathe together, moving through your colours.",
    "wave": "Your colours flow across the zones as a moving gradient.",
    "chase": "One lit zone runs across the keyboard, changing colour each lap.",
    "flash": "Sharp flashes that step through your colours.",
    "cycle": "Every zone fades smoothly through your colours, slightly offset.",
    "twinkle": "Zones twinkle at random in your colours.",
}


# Backward compatibility aliases for legacy profile configurations
EFFECT_ALIASES: Dict[str, EffectType] = {
    "Rainbow Cycle": EffectType.SPECTRUM,
    "Fire & Embers": EffectType.SOLAR_FLARE,
    "Fire  Embers": EffectType.SOLAR_FLARE,
    "Northern Lights": EffectType.AURORA,
    "Emergency Strobe": EffectType.GLITCH,
    "Starfield Twinkle": EffectType.STARLIGHT,
    "Matrix Green": EffectType.CASCADE,
    "Reactive Typing": EffectType.GHOST_REPLAY,
    "Vanguard Protocol": EffectType.APEX_OVERDRIVE,
    "Apex Protocol": EffectType.APEX_OVERDRIVE,
    "Vanguard": EffectType.APEX_OVERDRIVE,
    "Apex Overdrive": EffectType.APEX_OVERDRIVE,
    "Audio Pulse (Ambient)": EffectType.LAST_STAND,
    "Audio Pulse": EffectType.LAST_STAND,
    "Ocean Tide": EffectType.AURORA,
    "Candlelight": EffectType.SOLAR_FLARE,
    "Rainbow Chase": EffectType.SPECTRUM,
    "Comet Trail": EffectType.LIQUID_METAL,
    "Heartbeat": EffectType.LAST_STAND,
    "Knight Rider Scanner": EffectType.LIQUID_METAL,
    "Reactive Ripple": EffectType.GHOST_REPLAY,
    "Police Lights": EffectType.TUG_OF_WAR,
    "Sunrise Drift": EffectType.SUPERNOVA,
    "Neon Sign": EffectType.DATA_HEIST,
}

# Effects that need the keyboard watcher running.
KEY_EFFECTS = frozenset({
    EffectType.GHOST_REPLAY, EffectType.APEX_OVERDRIVE, EffectType.SHOCKWAVE,
    EffectType.TYPING_HEAT, EffectType.HEATMAP, EffectType.CHAMELEON,
    EffectType.ECLIPSE, EffectType.RIFT, EffectType.DRAGONFIRE, EffectType.TARGET_LOCK,
    EffectType.ECHO,
})

# Exclusive effects and the one profile each belongs to. They stay out of the effect lists,
# the Library, custom profiles and the randomizer, and use their own fixed colours.
EXCLUSIVE_EFFECTS: Dict[EffectType, str] = {
    EffectType.APEX_OVERDRIVE: "Apex Vanguard",
    EffectType.ECLIPSE: "Phantom Eclipse",
    EffectType.RIFT: "Dimension Rift",
    EffectType.DRAGONFIRE: "Dragon's Breath",
    EffectType.TARGET_LOCK: "Zone Hunter",
}
EXCLUSIVE_EFFECT_NAMES = frozenset(e.value for e in EXCLUSIVE_EFFECTS)

# Signature palettes used only by the exclusive effects.
ECLIPSE_UMBRA = (22, 0, 54)
ECLIPSE_VIOLET = (110, 0, 255)
ECLIPSE_CORONA = (255, 226, 170)
ECLIPSE_FLARE = (255, 0, 170)
RIFT_ALPHA = (0, 255, 190)      # teal dimension
RIFT_OMEGA = (255, 0, 60)       # infrared dimension
RIFT_TEAR = (205, 160, 255)
DRAGON_SMOKE = (6, 34, 20)
DRAGON_JADE = (0, 255, 110)
DRAGON_GOLD = (255, 190, 0)
# Target Lock combo tiers: every 3 hits in a row moves up a tier; 12+ goes rainbow.
TARGET_TIERS = [(0, 200, 255), (0, 255, 120), (170, 0, 255), (255, 190, 0)]
TARGET_MISS = (255, 0, 20)
TARGET_COMBO_TIMEOUT = 4.0      # seconds without a hit before the combo resets

# Effects that draw from their own palette instead of the profile's zone colours.
# Only the rainbow, whose look *is* its palette, keeps it; the rest run on the profile's colours.
OWN_COLOR_EFFECTS = frozenset({"Spectrum Cycle"})

# Ghost Replay: how long after the last key the replay starts, how much of the typing it repeats,
# and how bright each pass is. Only zones and times are kept, never which keys were pressed.
GHOST_PAUSE_S = 1.2
GHOST_WINDOW_S = 6.0
GHOST_MAX_GAP_S = 0.8
GHOST_PASSES = (0.85, 0.5, 0.25)
GHOST_TAIL_S = 0.9

# O-M-E-N in Morse code as on/off units: dot = 1 on, dash = 3 on, 1 off inside a letter,
# 3 off between letters and 7 off before it repeats.
_MORSE = {"O": "---", "M": "--", "E": ".", "N": "-."}


def _morse_units(word: str) -> List[bool]:
    units: List[bool] = []
    for li, letter in enumerate(word):
        for si, sym in enumerate(_MORSE[letter]):
            units += [True] * (3 if sym == "-" else 1)
            if si < len(_MORSE[letter]) - 1:
                units.append(False)
        units += [False] * (3 if li < len(word) - 1 else 7)
    return units


MORSE_UNITS = _morse_units("OMEN")


def parse_effect_type(name: str) -> EffectType:
    """Parse effect string into EffectType with legacy alias fallback."""
    for e in EffectType:
        if e.value.lower() == name.lower():
            return e
    if name in EFFECT_ALIASES:
        return EFFECT_ALIASES[name]
    for alias_name, eff in EFFECT_ALIASES.items():
        if alias_name.lower() == name.lower():
            return eff
    return EffectType.STATIC


def hsv_to_rgb255(h: float, s: float, v: float) -> Tuple[int, int, int]:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return (int(r * 255), int(g * 255), int(b * 255))


def rgb_to_hsv(r: int, g: int, b: int) -> Tuple[float, float, float]:
    return colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def hash01(a: int, b: int = 0) -> float:
    """A repeatable 0..1 'random' value, so an effect stays a pure function of time."""
    x = math.sin(a * 127.1 + b * 311.7) * 43758.5453
    return x - math.floor(x)


def vivid(c: Tuple[int, int, int]) -> Tuple[float, float, float]:
    """The same hue at full strength (brightest channel 255), so dim profile colours still glow."""
    m = max(c)
    if m <= 0:
        return (0.0, 0.0, 0.0)
    k = 255.0 / m
    return (c[0] * k, c[1] * k, c[2] * k)


def interpolate_rgb(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class PacingProfile:
    """How hard the animation loop works for one power state."""

    def __init__(self, name: str, anim_fps: int, transition_fps: int, transition_s: float,
                 key_poll_s: float, min_delta: int, ui_fps: int):
        self.name = name
        self.anim_fps = anim_fps            # frames/s while an effect is animating
        self.transition_fps = transition_fps  # frames/s during a colour/effect crossfade
        self.transition_s = transition_s    # crossfade length
        self.key_poll_s = key_poll_s        # keyboard polling interval for reactive effects
        self.min_delta = min_delta          # skip hardware writes that change no channel by more than this
        self.ui_fps = ui_fps                # cap on live preview frames sent to the window


# Full speed: plugged in, or on battery above LOW_BATTERY_PCT. Measured on an OMEN 16, the
# HP helper costs the same CPU at 10 or 90 updates a second, so 60 fps is nearly free.
PACING_FULL = PacingProfile("full", anim_fps=60, transition_fps=60, transition_s=0.22,
                            key_poll_s=0.008, min_delta=0, ui_fps=60)
PACING_AC = PACING_FULL  # backward-compatible name
# Battery at or below LOW_BATTERY_PCT: fewer wake-ups and no invisible writes.
PACING_BATTERY = PacingProfile("low-battery", anim_fps=24, transition_fps=40, transition_s=0.18,
                               key_poll_s=0.016, min_delta=2, ui_fps=20)
# Battery at or below CRITICAL_BATTERY_PCT, or Windows Battery Saver on: lowest cost that still animates.
PACING_SAVER = PacingProfile("saver", anim_fps=15, transition_fps=30, transition_s=0.15,
                             key_poll_s=0.025, min_delta=3, ui_fps=12)

LOW_BATTERY_PCT = 40
CRITICAL_BATTERY_PCT = 20

# Effects that read the keyboard (see KEY_EFFECTS). The key thread polls only while one of these runs.
KEY_DRIVEN_EFFECTS = KEY_EFFECTS
# Effects that are dark/still until a key is pressed: the loop idles once their frame stops changing.
EVENT_DRIVEN_EFFECTS = (EffectType.GHOST_REPLAY, EffectType.SHOCKWAVE, EffectType.ECHO)

# Static colours are re-sent this often so the helper never drifts from them.
KEEPALIVE_S = 0.6


def pacing_for(status: PowerStatus) -> PacingProfile:
    """Full speed until the battery runs low; then step down to save power."""
    if status.on_ac:
        return PACING_FULL
    pct = status.battery_percent
    if status.battery_saver or 0 <= pct <= CRITICAL_BATTERY_PCT:
        return PACING_SAVER
    if 0 <= pct <= LOW_BATTERY_PCT:
        return PACING_BATTERY
    return PACING_FULL  # battery above 40% (or level unknown)


# Mapping of Windows Virtual Key (VK) codes to HP 4-Zone Hardware Architecture:
#   Zone 0: WASD Only (W, A, S, D)
#   Zone 1: Left Section non-WASD (Esc, F1-F4, `~, 1-4, Tab, Q, E, Caps, LShift, Z-C, LCtrl, LWin, LAlt)
#   Zone 2: Center / Middle Section (F5-F10, 5-0, R-O, F-L, V-M, Comma, Period, Spacebar, RAlt, Menu)
#   Zone 3: Right / Nav / Arrows (F11-F12, - =, Backspace, P, [ ], \, ; ', Enter, /, RShift, RCtrl, Nav, Arrows)
KEY_ZONE_MAP: Dict[int, int] = {
    # Zone 0: WASD KEYS ONLY
    0x57: 0,  # W
    0x41: 0,  # A
    0x53: 0,  # S
    0x44: 0,  # D

    # Zone 1: Left Section (Leaving WASD)
    0x1B: 1,  # VK_ESCAPE
    0x70: 1, 0x71: 1, 0x72: 1, 0x73: 1,  # F1 - F4
    0xC0: 1,  # ` ~ (Tilde/Backtick)
    0x31: 1, 0x32: 1, 0x33: 1, 0x34: 1,  # 1, 2, 3, 4
    0x09: 1,  # VK_TAB
    0x51: 1, 0x45: 1,  # Q, E (W is in Zone 0)
    0x14: 1,  # VK_CAPITAL (Caps Lock)
    0xA0: 1,  # VK_LSHIFT (Left Shift only - avoids generic VK_SHIFT bleed)
    0x5A: 1, 0x58: 1, 0x43: 1,  # Z, X, C
    0xA2: 1,  # VK_LCONTROL (Left Ctrl only)
    0x5B: 1, 0x5C: 1,  # VK_LWIN, VK_RWIN
    0xA4: 1,  # VK_LMENU (Left Alt only)
    0xE2: 1,  # VK_OEM_102 (<> on ISO keyboards)

    # Zone 2: Center / Middle (F5-F10, 5-0, R-O, F-L, V-M, Comma, Period, Spacebar, RAlt, Menu)
    0x74: 2, 0x75: 2, 0x76: 2,  # F5, F6, F7
    0x77: 2, 0x78: 2, 0x79: 2,  # F8, F9, F10
    0x35: 2, 0x36: 2, 0x37: 2,  # 5, 6, 7
    0x38: 2, 0x39: 2, 0x30: 2,  # 8, 9, 0
    0x52: 2, 0x54: 2, 0x59: 2,  # R, T, Y
    0x55: 2, 0x49: 2, 0x4F: 2,  # U, I, O
    0x46: 2, 0x47: 2, 0x48: 2,  # F, G, H
    0x4A: 2, 0x4B: 2, 0x4C: 2,  # J, K, L
    0x56: 2, 0x42: 2,  # V, B
    0x4E: 2, 0x4D: 2,  # N, M
    0xBC: 2,  # VK_OEM_COMMA (,<)
    0xBE: 2,  # VK_OEM_PERIOD (.>)
    0x20: 2,  # VK_SPACE (Spacebar)
    0xA5: 2,  # VK_RMENU (Right Alt only)
    0x5D: 2,  # VK_APPS (Context Menu)

    # Zone 3: Right / Navigation / Enter / Arrows
    0x7A: 3, 0x7B: 3,  # F11, F12
    0xBD: 3, 0xBB: 3,  # -_, =+
    0x08: 3,  # VK_BACK (Backspace)
    0x50: 3,  # P
    0xDB: 3, 0xDD: 3, 0xDC: 3,  # [{, ]}, \|
    0xBA: 3, 0xDE: 3,  # ;:, '"
    0x0D: 3,  # VK_RETURN (Enter) - BOTH MAIN & NUMPAD ENTER
    0xBF: 3,  # /?
    0xA1: 3,  # VK_RSHIFT (Right Shift only)
    0xA3: 3,  # VK_RCONTROL (Right Control only)
    0x26: 3, 0x28: 3, 0x25: 3, 0x27: 3,  # Up, Down, Left, Right Arrows
    0x21: 3, 0x22: 3, 0x23: 3, 0x24: 3,  # PgUp, PgDn, End, Home
    0x2C: 3, 0x2D: 3, 0x2E: 3,  # PrtSc, Insert, Delete
    0x13: 3,  # Pause
    # Numpad 0-9, multiply, add, separator, subtract, decimal, divide
    **{vk: 3 for vk in range(0x60, 0x70)},
}

REACTIVE_VIRTUAL_KEYS: Tuple[int, ...] = tuple(KEY_ZONE_MAP.keys())


class AnimationEngine:
    """Background animation thread computing and streaming 4-zone lighting."""

    def __init__(
        self,
        shm: SharedMemoryLighting,
        on_frame: Optional[Callable[[List[Tuple[int, int, int]]], None]] = None,
    ):
        self._shm = shm
        self._on_frame = on_frame

        self._active = False
        self._paused = False
        self._thread: Optional[threading.Thread] = None
        self._key_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        # Set whenever something visible changes, so an idle loop reacts at once
        self._wake = threading.Event()

        # Power-aware pacing (AC / battery / Battery Saver), re-read every few seconds
        self._power = PowerMonitor()
        self.pacing: PacingProfile = pacing_for(self._power.get())

        # Engine settings
        self._effect: EffectType = EffectType.STATIC
        self._speed: float = 1.0  # Multiplier 0.1 - 5.0
        self._brightness: float = 1.0  # 0.0 - 1.0
        self.zone_colors: List[Tuple[int, int, int]] = [
            (255, 0, 80),   # Zone 0: Left / WASD (Neon Red/Pink)
            (0, 200, 255),  # Zone 1: Mid-Left (Cyan)
            (140, 0, 255),  # Zone 2: Mid-Right (Purple)
            (0, 255, 170),  # Zone 3: Right (Mint)
        ]
        # Live preview pacing and write statistics
        self._last_ui_frame: Optional[List[Tuple[int, int, int]]] = None
        self._last_ui_time: float = 0.0
        self._frame_dt: float = 1.0 / 30
        self.stats = {"frames": 0, "writes": 0, "skipped": 0, "dropped": 0,
                      "write_ms_avg": 0.0, "write_ms_max": 0.0,
                      # Frame rate actually reached while animating, and frames that came
                      # more than a frame late (the CPU was taken away, e.g. by a game)
                      "fps_actual": 0.0, "late_frames": 0, "lag_ms_max": 0.0}

        # Transition Smoothing State
        self._last_rendered_frame: List[Tuple[int, int, int]] = [c for c in self.zone_colors]
        self._transition_start_frame: List[Tuple[int, int, int]] = [c for c in self.zone_colors]
        self._transition_start_time: float = 0.0
        self._transition_duration: float = self.pacing.transition_s  # Hermite smoothstep crossfade

        # Effect internal states
        self._zone_press_times: List[float] = [0.0, 0.0, 0.0, 0.0]
        self._last_key_press_time: float = 0.0
        self._last_key_check_time: float = 0.0
        self._last_key_zone: int = 1
        self._star_intensities: List[float] = [0.1, 0.1, 0.1, 0.1]
        self._star_targets: List[float] = [0.1, 0.1, 0.1, 0.1]
        self._next_star_tick: float = 0.0
        self._cascade_positions: List[float] = [0.0, 0.25, 0.5, 0.75]
        self._overdrive_heat: float = 0.0
        self._last_heat_tick: float = time.perf_counter()
        self._flash_until: List[float] = [0.0, 0.0, 0.0, 0.0]
        self._next_flash_tick: float = 0.0
        self._ghost_log: List[Tuple[float, int]] = []           # Ghost Replay: (time, zone) of recent presses

        # Keystroke effects: individual presses (not holds) recorded by _register_press
        self._keys_down: set = set()
        self._press_log: List[float] = []                       # press times, last few seconds
        self._shock_waves: List[Tuple[float, int]] = []         # (time, zone) of recent presses
        self._zone_heat: List[float] = [0.0, 0.0, 0.0, 0.0]      # Key Heatmap level per zone
        self._typing_heat: float = 0.0                           # Typing Heat level, smoothed
        self._hue_target: float = 0.0                            # Chameleon hue shift target
        self._hue_shift: float = 0.0                             # Chameleon hue shift, eased
        self._last_key_fx_tick: float = time.perf_counter()
        # Target Lock (Zone Hunter) game state
        self._tl_target: int = 0
        self._tl_target_since: float = 0.0
        self._tl_combo: int = 0
        self._tl_last_hit: float = 0.0
        self._tl_hit: Tuple[float, int] = (-10.0, 0)
        self._tl_miss: Tuple[float, int] = (-10.0, 0)

        # Definition of the active custom effect: {"name", "pattern", "colors": [(r, g, b), ...]}
        self.custom_effect: Optional[dict] = None

    # Settings that callers assign directly; each one wakes the loop so it shows at once.
    @property
    def effect(self) -> EffectType:
        return self._effect

    @effect.setter
    def effect(self, value: EffectType):
        self._effect = value
        self._wake.set()

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float):
        self._speed = value
        self._wake.set()

    @property
    def brightness(self) -> float:
        return self._brightness

    @brightness.setter
    def brightness(self, value: float):
        self._brightness = value
        self._wake.set()

    @property
    def fps(self) -> int:
        """Current animation frame rate (depends on the power source)."""
        return self.pacing.anim_fps

    @property
    def effect_name(self) -> str:
        """Display/save name of the running effect (a custom effect's own name)."""
        if self.effect == EffectType.CUSTOM and self.custom_effect:
            return self.custom_effect.get("name", "Custom")
        return self.effect.value

    def set_custom_effect(self, definition: dict):
        """Run a user-made effect from the Library."""
        with self._lock:
            self.custom_effect = definition
            self.effect = EffectType.CUSTOM
            self.trigger_transition()

    def trigger_transition(self):
        """Initiate a smooth Hermite cubic cross-fade from current rendered frame."""
        with self._lock:
            if self._last_rendered_frame:
                self._transition_start_frame = [c for c in self._last_rendered_frame]
            else:
                self._transition_start_frame = [c for c in self.zone_colors]
            self._transition_duration = self.pacing.transition_s
            self._transition_start_time = time.perf_counter()
        self._wake.set()

    def set_effect(self, effect: EffectType):
        """Switch effect mode with smooth transition cross-fade."""
        with self._lock:
            if effect != EffectType.CUSTOM:
                self.custom_effect = None
            if self.effect != effect:
                self.effect = effect
                self.trigger_transition()

    def set_zone_color(self, zone_idx: int, color: Tuple[int, int, int]):
        """Set a single zone's color (0-3) with smooth transition."""
        with self._lock:
            if 0 <= zone_idx < 4:
                self.zone_colors[zone_idx] = color
                self.trigger_transition()

    def set_all_colors(self, colors: List[Tuple[int, int, int]]):
        """Set all 4 zone colors with smooth transition."""
        with self._lock:
            self.zone_colors = [c for c in colors[:4]]
            while len(self.zone_colors) < 4:
                self.zone_colors.append((255, 255, 255))
            self.trigger_transition()

    def set_uniform_color(self, color: Tuple[int, int, int]):
        """Set all 4 zones to the same color with smooth transition."""
        with self._lock:
            self.zone_colors = [color] * 4
            self.trigger_transition()

    def start(self, paused: bool = False):
        """Start the animation loop and dedicated high-frequency key detection thread.
        paused: start without writing to the keyboard (OMEN Light Studio is in control)."""
        if self._active:
            return
        self._active = True
        self._paused = paused
        # Keep the lighting on time while a fullscreen game runs (priority, no power throttling)
        realtime.boost_process()
        self._thread = threading.Thread(target=self._run_loop, daemon=True, name="NyxcoreAnimation")
        self._thread.start()
        self._key_thread = threading.Thread(target=self._run_key_loop, daemon=True, name="NyxcoreKeyDetection")
        self._key_thread.start()

    def stop(self):
        """Stop the animation loop and key listener thread."""
        self._active = False
        self._wake.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)
        self._thread = None
        if self._key_thread and self._key_thread.is_alive():
            self._key_thread.join(timeout=1.0)
        self._key_thread = None

    def pause(self):
        """Temporarily pause hardware writes (e.g. when handed over to OLS)."""
        self._paused = True
        self._wake.set()

    def resume(self):
        """Resume hardware writes."""
        self._paused = False
        self.trigger_transition()

    def _run_key_loop(self):
        """Dedicated high-rate key polling thread (125 Hz) for instantaneous typing reactivity.
        Checks st & 0x8000 (key currently held down) across dedicated per-key zones,
        ensuring keys illuminate strictly their own zone with zero cross-zone bleed.
        """
        realtime.ThreadBoost(mmcss=False, priority=realtime.THREAD_PRIORITY_ABOVE_NORMAL)
        sleeper = realtime.PreciseSleeper()
        try:
            self._key_loop(sleeper)
        finally:
            sleeper.close()

    def _key_loop(self, sleeper):
        while self._active:
            if self._paused or self.effect not in KEY_EFFECTS:
                time.sleep(0.04)
                continue
            now = time.perf_counter()
            for vk in REACTIVE_VIRTUAL_KEYS:
                st = user32.GetAsyncKeyState(vk)
                if not st & 0x8000:
                    self._keys_down.discard(vk)
                if st & 0x8000:
                    z = KEY_ZONE_MAP.get(vk)
                    if vk not in self._keys_down and z is not None and 0 <= z < 4:
                        self._keys_down.add(vk)
                        self._register_press(z, now)
                    if z is not None and 0 <= z < 4:
                        self._zone_press_times[z] = now
                        self._last_key_press_time = now
                        self._last_key_zone = z
                        self._transition_start_time = 0.0
                        if self.effect == EffectType.APEX_OVERDRIVE:
                            self._overdrive_heat = min(1.0, self._overdrive_heat + 0.18)
                        self._wake.set()
            # 125 Hz on AC, slower on battery (still well under a frame of lag)
            sleeper.sleep(self.pacing.key_poll_s)

    def _register_press(self, zone: int, now: float):
        """Record one key press (a new press, not a held key) for the keystroke effects."""
        self._press_log.append(now)
        if len(self._press_log) > 64:
            del self._press_log[:-64]
        self._shock_waves.append((now, zone))
        if len(self._shock_waves) > 8:
            del self._shock_waves[:-8]
        self._zone_heat[zone] = min(1.0, self._zone_heat[zone] + 0.10)
        self._hue_target += 0.06
        if self.effect == EffectType.TARGET_LOCK:
            self._target_press(zone, now)
        elif self.effect == EffectType.GHOST_REPLAY:
            # Typing again after a pause starts a new recording. Held keys count as still typing.
            if now - self._last_key_press_time > GHOST_PAUSE_S:
                self._ghost_log = []
            self._ghost_log = [(t0, z) for (t0, z) in self._ghost_log[-39:] if now - t0 < GHOST_WINDOW_S]
            self._ghost_log.append((now, zone))

    def _target_press(self, zone: int, now: float):
        """Target Lock: a press in the lit zone is a hit (combo up, new target); any other zone is a miss."""
        if now - self._tl_last_hit > TARGET_COMBO_TIMEOUT:
            self._tl_combo = 0
        if zone == self._tl_target:
            self._tl_combo += 1
            self._tl_last_hit = now
            self._tl_hit = (now, zone)
            self._tl_target = random.choice([z for z in range(4) if z != zone])
            self._tl_target_since = now
        else:
            self._tl_combo = 0
            self._tl_miss = (now, zone)

    def trigger_key_press(self, zone: int):
        """Trigger an immediate reactive illumination for the specified zone (0-3)."""
        if 0 <= zone < 4:
            now = time.perf_counter()
            self._register_press(zone, now)
            self._zone_press_times[zone] = now
            self._last_key_press_time = now
            self._last_key_zone = zone
            self._transition_start_time = 0.0
            if self.effect == EffectType.APEX_OVERDRIVE:
                self._overdrive_heat = min(1.0, self._overdrive_heat + 0.25)
            self._wake.set()

    def _is_transitioning(self, now: float) -> bool:
        return self._transition_start_time > 0 and (now - self._transition_start_time) < self._transition_duration

    def _refresh_pacing(self):
        pacing = pacing_for(self._power.get())
        if pacing is not self.pacing:
            self.pacing = pacing

    def _write(self, colors: List[Tuple[int, int, int]]):
        t0 = time.perf_counter()
        result = self._shm.write_colors(colors, min_delta=self.pacing.min_delta, keepalive_s=KEEPALIVE_S)
        st = self.stats
        st["frames"] += 1
        if self._shm.last_skipped:
            st["skipped"] += 1
            return
        if not result:
            st["dropped"] += 1
            return
        ms = (time.perf_counter() - t0) * 1000.0
        st["writes"] += 1
        st["write_ms_avg"] += (ms - st["write_ms_avg"]) * 0.05
        st["write_ms_max"] = max(st["write_ms_max"] * 0.999, ms)

    def _push_ui(self, colors: List[Tuple[int, int, int]], now: float):
        """Send a frame to the window preview, only when it changed and within the preview frame cap."""
        if not self._on_frame or colors == self._last_ui_frame:
            return
        if now - self._last_ui_time < 1.0 / self.pacing.ui_fps:
            return  # a later frame (or the idle wake-up) delivers the newest colours
        self._last_ui_frame = colors
        self._last_ui_time = now
        try:
            self._on_frame(colors)
        except Exception:
            pass

    def _run_loop(self):
        # Frame work gets MMCSS ("Games") and a high thread priority, and frames are paced on
        # a high-resolution timer, so a game in front can't starve the lighting.
        boost = realtime.ThreadBoost(mmcss=True)
        pacer = realtime.FramePacer()
        try:
            self._render_loop(pacer)
        finally:
            pacer.close()
            boost.release()

    def _render_loop(self, pacer: "realtime.FramePacer"):
        start_time = time.perf_counter()
        last_frame = start_time
        prev_colors: Optional[List[Tuple[int, int, int]]] = None
        st = self.stats

        while self._active:
            loop_start = time.perf_counter()
            elapsed = loop_start - start_time
            self._frame_dt = max(0.001, min(0.1, loop_start - last_frame))
            last_frame = loop_start
            self._refresh_pacing()
            self._wake.clear()

            if not self._paused:
                with self._lock:
                    colors = self._compute_frame(elapsed)
                self._write(colors)
                self._push_ui(colors, loop_start)
                unchanged = colors == prev_colors
                prev_colors = colors
            else:
                # OLS in control: mirror its colours into the preview a few times a second
                ols_colors = self._shm.read_current_colors()
                if ols_colors:
                    self._push_ui(ols_colors, loop_start)
                pacer.reset()
                self._wake.wait(0.25)
                continue

            now = time.perf_counter()
            transitioning = self._is_transitioning(now)
            idle = not transitioning and (
                self.effect == EffectType.STATIC
                or (self.effect in EVENT_DRIVEN_EFFECTS and unchanged and not self._ghost_pending(now)))
            if idle:
                # Nothing is moving: sleep until something changes or the keepalive is due.
                # Uses no CPU in between, so the processor can stay in deep idle states.
                # If the preview is still behind (frame cap), catch it up sooner.
                ui_behind = self._on_frame is not None and colors != self._last_ui_frame
                pacer.reset()
                self._wake.wait(1.0 / self.pacing.ui_fps if ui_behind else KEEPALIVE_S / 2)
                continue

            # Achieved frame rate while animating (smoothed over about a second)
            st["fps_actual"] += (1.0 / self._frame_dt - st["fps_actual"]) * 0.05
            fps = self.pacing.transition_fps if transitioning else self.pacing.anim_fps
            # Sleep to the next frame deadline on a high-resolution timer; no busy-wait spinning.
            pacer.wait(1.0 / fps)
            st["late_frames"] = pacer.late
            st["lag_ms_max"] = pacer.lag_max_ms

    def _ease(self, per_frame_at_30fps: float) -> float:
        """Convert a per-frame smoothing factor tuned at 30 fps into one for the current frame time."""
        return 1.0 - (1.0 - per_frame_at_30fps) ** (self._frame_dt * 30.0)

    def _compute_frame(self, t: float) -> List[Tuple[int, int, int]]:
        """Calculate RGB for all 4 zones at time t with Hermite cross-fade smoothing."""
        raw_frame = self._compute_raw_frame(t)

        now = time.perf_counter()
        if self._transition_start_time > 0:
            elapsed_trans = now - self._transition_start_time
            if elapsed_trans < self._transition_duration:
                p = max(0.0, min(1.0, elapsed_trans / self._transition_duration))
                # Hermite cubic smoothstep: 3p^2 - 2p^3
                ease = p * p * (3.0 - 2.0 * p)
                blended = []
                for i in range(4):
                    sc = self._transition_start_frame[i]
                    tc = raw_frame[i]
                    blended.append((
                        int(sc[0] + (tc[0] - sc[0]) * ease),
                        int(sc[1] + (tc[1] - sc[1]) * ease),
                        int(sc[2] + (tc[2] - sc[2]) * ease),
                    ))
                self._last_rendered_frame = blended
                return blended
            else:
                self._transition_start_time = 0.0

        self._last_rendered_frame = raw_frame
        return raw_frame

    def _compute_raw_frame(self, t: float) -> List[Tuple[int, int, int]]:
        """Compute procedural animation frame based on active effect type."""
        scaled_t = t * self.speed
        bri = max(0.0, min(1.0, self.brightness))

        # 1. STATIC: Solid per-zone custom colors
        if self.effect == EffectType.STATIC:
            return [(int(r * bri), int(g * bri), int(b * bri)) for (r, g, b) in self.zone_colors]

        # 2. BREATHING: Smooth sinusoidal lumen oscillation
        elif self.effect == EffectType.BREATHING:
            factor = (math.sin(scaled_t * math.pi) + 1.0) / 2.0
            curve = 0.05 + 0.95 * (factor ** 1.6)
            final_bri = curve * bri
            return [(int(r * final_bri), int(g * final_bri), int(b * final_bri))
                    for (r, g, b) in self.zone_colors]

        # 3. COLOR WAVE: Smooth traveling chromatic sinusoidal wave across zones
        elif self.effect == EffectType.COLOR_WAVE:
            frames = []
            for i in range(4):
                phase = (scaled_t * 2.5 - i * 1.1)
                intensity = (math.sin(phase) + 1.0) / 2.0
                curve = 0.1 + 0.9 * (intensity ** 2.0)
                r, g, b = self.zone_colors[i]
                frames.append((int(r * curve * bri), int(g * curve * bri), int(b * curve * bri)))
            return frames

        # 4. SPECTRUM CYCLE: Full 360-degree HSV gamut sweep
        elif self.effect == EffectType.SPECTRUM:
            frames = []
            for i in range(4):
                hue = (scaled_t * 0.22 + i * 0.14) % 1.0
                frames.append(hsv_to_rgb255(hue, 1.0, bri))
            return frames

        # 7. PRISMATIC AURORA: Dual-layer drifting sinusoidal waves
        elif self.effect == EffectType.AURORA:
            frames = []
            for i in range(4):
                wave1 = (math.sin(scaled_t * 1.2 + i * 0.8) + 1.0) / 2.0
                wave2 = (math.sin(scaled_t * 0.7 - i * 1.3) + 1.0) / 2.0
                # Ribbons shimmer around each zone's own hue instead of a fixed green-violet band.
                h0, s0, _ = rgb_to_hsv(*self.zone_colors[i])
                hue = (h0 + (wave1 - 0.5) * 0.12 + (wave2 - 0.5) * 0.10) % 1.0
                sat = max(0.55, min(1.0, s0 * (0.85 + 0.15 * wave2)))
                crest = wave1 * 0.6 + wave2 * 0.4
                val = (0.15 + 0.85 * crest ** 1.4) * bri
                frames.append(hsv_to_rgb255(hue, sat, val))
            return frames

        # 8. PLASMA PULSE: Deep harmonic plasma flux with phase-shifted resonance
        elif self.effect == EffectType.PLASMA:
            frames = []
            for i in range(4):
                v1 = math.sin(scaled_t * 1.5 + i * 1.2)
                v2 = math.sin(scaled_t * 2.3 - i * 1.7)
                v3 = math.sin((scaled_t * 1.8 + i * 0.9) * 0.7)
                plasma = (v1 + v2 + v3 + 3.0) / 6.0
                r, g, b = self.zone_colors[i]
                h, s, v = rgb_to_hsv(r, g, b)
                hue = (h + (plasma - 0.5) * 0.25) % 1.0
                val = (0.25 + 0.75 * (plasma ** 1.5)) * bri
                frames.append(hsv_to_rgb255(hue, max(0.8, s), val))
            return frames

        # 9. CYBER GLITCH: Polyrhythmic digital strobe with chromatic snap
        elif self.effect == EffectType.GLITCH:
            beat = int(scaled_t * 8) % 16
            is_strobe = beat in (0, 2, 7, 8, 13)
            frames = []
            for i in range(4):
                if is_strobe:
                    if (beat + i) % 2 == 0:
                        frames.append((int(255 * bri), int(255 * bri), int(255 * bri)))
                    else:
                        r, g, b = self.zone_colors[i]
                        frames.append((int(r * bri), int(g * bri), int(b * bri)))
                else:
                    r, g, b = self.zone_colors[i]
                    frames.append((int(r * 0.2 * bri), int(g * 0.2 * bri), int(b * 0.2 * bri)))
            return frames

        # 10. COSMIC STARLIGHT: Asynchronous organic celestial twinkling
        elif self.effect == EffectType.STARLIGHT:
            now = time.perf_counter()
            if now > self._next_star_tick:
                self._next_star_tick = now + random.uniform(0.12, 0.32)
                target_zone = random.randint(0, 3)
                self._star_targets[target_zone] = random.choice([0.15, 0.85, 1.0])

            frames = []
            for i in range(4):
                self._star_intensities[i] += (self._star_targets[i] - self._star_intensities[i]) * self._ease(0.16)
                lvl = max(0.08, min(1.0, self._star_intensities[i]))
                base_r, base_g, base_b = self.zone_colors[i]
                glint = max(0.0, (lvl - 0.7) / 0.3)
                r = int(min(255, base_r * lvl + 255 * glint) * bri)
                g = int(min(255, base_g * lvl + 255 * glint) * bri)
                b = int(min(255, base_b * lvl + 255 * glint) * bri)
                frames.append((r, g, b))
                if self._star_targets[i] > 0.5 and self._star_intensities[i] > 0.75:
                    self._star_targets[i] = 0.12
            return frames

        # 11. BINARY CASCADE: Digital waterfall / matrix data cascade
        elif self.effect == EffectType.CASCADE:
            frames = []
            for i in range(4):
                pos = (scaled_t * 1.8 + i * 0.35) % 1.0
                intensity = math.exp(-pos * 4.0)
                curve = 0.1 + 0.9 * intensity
                base_r, base_g, base_b = self.zone_colors[i]
                # High energy tip glint
                glint = max(0.0, 1.0 - pos * 5.0)
                r = int(min(255, base_r * curve + 200 * glint) * bri)
                g = int(min(255, base_g * curve + 255 * glint) * bri)
                b = int(min(255, base_b * curve + 220 * glint) * bri)
                frames.append((r, g, b))
            return frames

        # 12. SOLAR FLARE: Turbulent solar convection flares with randomized bursts
        elif self.effect == EffectType.SOLAR_FLARE:
            frames = []
            for i in range(4):
                flicker = (
                    0.50
                    + 0.28 * math.sin(scaled_t * 8.5 + i * 2.4)
                    + 0.15 * math.sin(scaled_t * 14.2 - i * 1.8)
                    + 0.07 * math.sin(scaled_t * 24.6 + i * 4.1)
                )
                heat = max(0.1, min(1.0, flicker))
                # The zone's colour burns brighter with the heat and flares toward white at the peaks.
                col = interpolate_rgb(vivid(self.zone_colors[i]), (255, 250, 230),
                                      max(0.0, heat - 0.72) / 0.28 * 0.5)
                lvl = (0.08 + 0.92 * heat ** 1.5) * bri
                frames.append((int(col[0] * lvl), int(col[1] * lvl), int(col[2] * lvl)))
            return frames

        # 15. APEX OVERDRIVE: Exclusive high-octane kinetic combo engine for Apex Vanguard
        elif self.effect == EffectType.APEX_OVERDRIVE:
            now = time.perf_counter()

            # Heat dissipation: decays smoothly over ~2.8 seconds
            dt_heat = max(0.001, min(0.1, now - self._last_heat_tick))
            self._last_heat_tick = now
            self._overdrive_heat = max(0.0, self._overdrive_heat - dt_heat * 0.35)
            heat = self._overdrive_heat  # 0.0 (idle arcade) to 1.0 (MAX GOD MODE)

            # Dynamic tempo scaling: accelerates dramatically as combo heat builds up
            # Base idle tempo is a punchy 2.6 rad/s; at max heat it surges to 8.5 rad/s!
            speed_mult = 1.0 + heat * 2.5
            eff_t = scaled_t * speed_mult

            frames = []

            # Signature vibrant arcade palette:
            # Zone 0: Solar Amber-Gold (255, 215, 0)
            # Zone 1: Neon Electro-Violet (225, 0, 190)
            # Zone 2: Electric Cyber Cyan (0, 240, 255)
            # Zone 3: Blazing Plasma Coral (255, 35, 85)
            base_palette = [
                (255, 215, 0),
                (225, 0, 190),
                (0, 240, 255),
                (255, 35, 85)
            ]

            # High-speed kinetic particle bouncing 0 -> 1 -> 2 -> 3 -> 2 -> 1 -> 0
            laser_pos = (math.sin(eff_t * 2.8) + 1.0) / 2.0 * 3.0

            # Secondary counter-phase shockwave for hyper-activity
            laser_pos2 = (math.cos(eff_t * 3.6 + 0.5) + 1.0) / 2.0 * 3.0

            for i in range(4):
                base_r, base_g, base_b = self.zone_colors[i] if (self.zone_colors and len(self.zone_colors) > i) else base_palette[i]

                # 1. Vibrant ambient breathing floor: NEVER drops to black, stays colorful & luminous
                amb_wave = (math.sin(eff_t * 1.8 + i * 1.3) + 1.0) / 2.0
                ambient_floor = 0.42 + 0.38 * amb_wave

                # 2. Primary laser particle beam hit
                dist1 = abs(i - laser_pos)
                beam1 = max(0.0, 1.0 - dist1 * 0.75) ** 2.0

                # 3. Secondary laser particle beam (more prominent as heat rises)
                dist2 = abs(i - laser_pos2)
                beam2 = (max(0.0, 1.0 - dist2 * 0.85) ** 2.2) * (0.3 + 0.7 * heat)

                # 4. Immediate keypress kinetic surge for this specific zone
                dt_press = now - self._zone_press_times[i]
                press_surge = math.exp(-dt_press * 5.0) if 0.0 <= dt_press < 0.6 else 0.0

                # 5. Overdrive Strobe (active during combo heat > 0.4)
                strobe = 0.0
                if heat > 0.35:
                    strobe_freq = 14.0 + heat * 18.0
                    is_on = math.sin(eff_t * strobe_freq + i * 2.1) > 0.0
                    strobe = (0.35 if is_on else 0.0) * ((heat - 0.35) / 0.65)

                # Total combined luminosity
                total_lumen = ambient_floor + beam1 * 0.70 + beam2 * 0.50 + press_surge * 0.90
                total_lumen = min(1.8, total_lumen + strobe)

                # Chromatic white-hot tip glint on high peaks
                glint = max(0.0, total_lumen - 0.90) / 0.70

                if i == 0:
                    # Zone 0 (WASD): Radiant Golden Core -> Supernova Flash on keypress / max heat
                    r = int(min(255, (base_r * total_lumen + 80 * glint)) * bri)
                    g = int(min(255, (base_g * total_lumen + 70 * glint + 30 * heat * press_surge)) * bri)
                    b = int(min(255, (base_b * total_lumen + 200 * glint + 160 * heat * press_surge)) * bri)
                else:
                    # Other zones: Rich vibrant neon with laser spark glints
                    spark_boost = 180 * glint * (0.4 + 0.6 * heat)
                    r = int(min(255, (base_r * total_lumen + spark_boost)) * bri)
                    g = int(min(255, (base_g * total_lumen + spark_boost)) * bri)
                    b = int(min(255, (base_b * total_lumen + spark_boost + 50 * press_surge)) * bri)

                frames.append((r, g, b))

            return frames

        # ---- Library effects -------------------------------------------------

        elif self.effect == EffectType.LAVA_LAMP:
            frames = []
            for i in range(4):
                a = (math.sin(scaled_t * 0.35 + i * 1.7) + 1.0) / 2.0
                bmix = (math.sin(scaled_t * 0.23 - i * 0.9 + 1.0) + 1.0) / 2.0
                c1 = self.zone_colors[i]
                c2 = self.zone_colors[(i + 1) % 4]
                c3 = self.zone_colors[(i + 2) % 4]
                col = interpolate_rgb(interpolate_rgb(c1, c2, a), c3, bmix * 0.5)
                lvl = (0.55 + 0.45 * a) * bri
                frames.append((int(col[0] * lvl), int(col[1] * lvl), int(col[2] * lvl)))
            return frames

        elif self.effect == EffectType.THUNDERSTORM:
            now = time.perf_counter()
            if now > self._next_flash_tick:
                self._next_flash_tick = now + random.uniform(1.2, 4.0) / max(0.3, self.speed)
                hit = random.sample(range(4), random.randint(1, 4))
                for z in hit:
                    self._flash_until[z] = now + random.uniform(0.05, 0.18)
            frames = []
            for i in range(4):
                cloud = 0.12 + 0.08 * (math.sin(scaled_t * 0.6 + i * 1.4) + 1.0) / 2.0
                c = vivid(self.zone_colors[i])
                if now < self._flash_until[i]:
                    # Lightning is near-white with a hint of the cloud colour.
                    f = interpolate_rgb(c, (235, 240, 255), 0.8)
                    frames.append((int(f[0] * bri), int(f[1] * bri), int(f[2] * bri)))
                else:
                    frames.append((int(c[0] * cloud * bri), int(c[1] * cloud * bri), int(c[2] * cloud * bri)))
            return frames

        elif self.effect == EffectType.DUAL_TONE:
            mix = (math.sin(scaled_t * 0.9) + 1.0) / 2.0
            ca = self.zone_colors[0]
            cb = self.zone_colors[3]
            frames = []
            for i in range(4):
                t_mix = mix if i < 2 else 1.0 - mix
                col = interpolate_rgb(ca, cb, t_mix)
                frames.append((int(col[0] * bri), int(col[1] * bri), int(col[2] * bri)))
            return frames

        elif self.effect in (EffectType.SHOCKWAVE, EffectType.TYPING_HEAT, EffectType.HEATMAP, EffectType.CHAMELEON):
            return self._compute_key_frame(scaled_t, bri)

        elif self.effect == EffectType.CENTER_BURST:
            phase = (scaled_t / 1.6) % 1.0
            frames = []
            for i in range(4):
                dist = 0.0 if i in (1, 2) else 1.0          # middle zones first, then the edges
                front = phase * 3.0 - dist
                lvl = math.exp(-(front ** 2) * 4.0) if front > -0.6 else 0.0
                lvl = max(0.05, min(1.0, lvl))
                r, g, b = self.zone_colors[i]
                frames.append((int(r * lvl * bri), int(g * lvl * bri), int(b * lvl * bri)))
            return frames

        elif self.effect == EffectType.MORSE:
            unit = int(scaled_t / 0.16) % len(MORSE_UNITS)
            lvl = (1.0 if MORSE_UNITS[unit] else 0.06) * bri
            return [(int(r * lvl), int(g * lvl), int(b * lvl)) for (r, g, b) in self.zone_colors]

        elif self.effect in (EffectType.LAST_STAND, EffectType.LIQUID_METAL, EffectType.TUG_OF_WAR,
                             EffectType.SUPERNOVA, EffectType.DATA_HEIST):
            return self._compute_story_frame(scaled_t, bri)

        elif self.effect == EffectType.GHOST_REPLAY:
            return self._compute_ghost_frame(bri)

        elif self.effect in (EffectType.CRADLE, EffectType.ORBIT, EffectType.SEQUENCER,
                             EffectType.CHARGE_UP, EffectType.ECHO):
            return self._compute_signature_frame(scaled_t, bri)

        elif self.effect in (EffectType.ECLIPSE, EffectType.RIFT, EffectType.DRAGONFIRE, EffectType.TARGET_LOCK):
            return self._compute_exclusive_frame(scaled_t, bri)

        elif self.effect == EffectType.CUSTOM:
            return self._compute_custom_frame(scaled_t, bri)

        return self.zone_colors

    def _compute_story_frame(self, st: float, bri: float) -> List[Tuple[int, int, int]]:
        """Last Stand, Liquid Metal, Tug of War, Supernova and Data Heist. Pure functions of time.
        OMEN's helper picks colours up only about 7-8 times a second, so at 1.0x every beat and
        flash lasts long enough to be seen on the keyboard."""
        zc = self.zone_colors

        def out(c, lvl, white=0.0):
            if white > 0.0:
                c = interpolate_rgb(c, (255, 255, 255), white)
            lvl = max(0.0, min(1.0, lvl)) * bri
            return (int(c[0] * lvl), int(c[1] * lvl), int(c[2] * lvl))

        if self.effect == EffectType.LAST_STAND:
            # 7.5 s of beats speeding up from 0.8 to 2.8 a second, 1.6 s of flatline, then a surge
            # that bursts out of WASD and settles back to a resting pulse.
            u = st % 12.0
            frames = []
            for i in range(4):
                lvl, white = 0.08, 0.0
                if u < 7.5:
                    beats = 0.8 * u + u * u / 7.5
                    beat = beats % 1.0
                    urgency = u / 7.5
                    hit = beat / 0.12 if beat < 0.12 else math.exp(-(beat - 0.12) * 4.0)
                    lvl = 0.08 + (0.62 + 0.30 * urgency) * hit
                    white = 0.30 * urgency * urgency * hit
                    lvl += (0.08 - lvl) * smoothstep((u - 7.2) / 0.3)
                elif u >= 9.1:
                    age = u - 9.1 - i * 0.14                   # WASD first, then outward
                    if age > 0.0:
                        lvl = 0.08 + 0.92 * smoothstep(age / 0.1) * (1.0 - smoothstep((age - 0.9) / 1.5))
                        white = 0.75 * math.exp(-age * 3.5)
                frames.append(out(zc[i], lvl, white))
            return frames

        if self.effect == EffectType.LIQUID_METAL:
            # Two heavy blobs of light slosh at different speeds; where they meet they flare.
            a = 1.5 + 1.9 * math.sin(st * 0.95 + 0.6 * math.sin(st * 0.41))
            b = 1.5 + 1.7 * math.sin(st * 0.58 + 2.1 + 0.5 * math.sin(st * 0.33))
            frames = []
            for i in range(4):
                sa = math.exp(-((i - a) ** 2) * 1.5)
                sb = math.exp(-((i - b) ** 2) * 1.1)
                shine = min(1.0, sa + 0.55 * sb)
                # The metal mirrors a little of the next zone's colour as the surface tilts.
                col = interpolate_rgb(zc[i], zc[(i + 1) % 4], 0.35 * sb)
                frames.append(out(col, 0.20 + 0.80 * shine, 0.55 * shine ** 2.5))
            return frames

        if self.effect == EffectType.TUG_OF_WAR:
            # An 8 s round. The border (in zones, 2.0 is the middle) starts where the last winner
            # left it, returns to the middle, swings harder and harder, then one side takes it all.
            k = int(st // 8.0)
            u = st - k * 8.0

            def goal(n):
                return 4.8 if hash01(n, 7) < 0.5 else -0.8     # left wins / right wins

            swing = 0.35 + 1.05 * smoothstep(u / 6.0)
            fight = 2.0 + swing * (0.7 * math.sin(u * 2.1 + 6.0 * hash01(k, 1)) + 0.3 * math.sin(u * 4.3))
            border = goal(k - 1) + (fight - goal(k - 1)) * smoothstep(u / 1.2)
            border += (goal(k) - border) * smoothstep((u - 6.0) / 0.6)
            won = u - 6.6
            cheer = math.exp(-won * 2.8) if won > 0.0 else 0.0
            frames = []
            for i in range(4):
                left = smoothstep(border - i)                  # 1 = held by the left side
                # Each side brings both its colours, and every zone gets its own when its side holds it.
                col = interpolate_rgb(zc[(3, 2, 2, 3)[i]], zc[(0, 1, 1, 0)[i]], left)
                clash = math.exp(-((i + 0.5 - border) ** 2) * 3.0)
                frames.append(out(col, 0.62 + 0.38 * max(clash, cheer), max(0.30 * clash, 0.65 * cheer)))
            return frames

        if self.effect == EffectType.SUPERNOVA:
            # A 7 s cycle: collapse (0-2.6 s), dark (to 3.1 s), explosion and cooling embers.
            u = st % 7.0

            def embers(i, age):
                glow = 0.92 + 0.08 * math.sin(age * 5.0 + i * 2.3)
                return (0.03 + 0.97 * math.exp(-age * 0.85)) * glow

            frames = []
            for i in range(4):
                d = abs(i - 1.5)                                # 0.5 in the middle, 1.5 at the edges
                delay = 0.18 * (d - 0.5)
                age = u - 3.1 - delay
                if age >= 0.0:
                    rise = smoothstep(age / 0.08)
                    frames.append(out(zc[i], embers(i, age) * rise, 0.9 * math.exp(-age * 2.6)))
                    continue
                gather = smoothstep(u / 1.0)
                star = smoothstep(2.2 * (1.0 - u / 2.6) + 0.9 - d)   # the edges go out first
                core = smoothstep(u / 2.4) if d < 1.0 else 0.0
                lvl = (0.30 + 0.70 * core) * star
                last = embers(i, 3.9 - delay)                   # continue from the previous embers
                lvl = last + (lvl - last) * gather
                frames.append(out(zc[i], lvl * (1.0 - smoothstep((u - 2.5) / 0.2)), 0.35 * core * core))
            return frames

        # DATA HEIST, an 8 s job: every zone scrambles through your colours, one lock cracks every
        # 1.2 s in a random order, then a white "access granted" sweep crosses the keyboard twice.
        k = int(st // 8.0)
        u = st - k * 8.0
        order = sorted(range(4), key=lambda z: hash01(k, z + 11))
        step = st / 0.22
        n, f = int(step), smoothstep(step - int(step))
        frames = []
        for i in range(4):
            ca, cb = zc[int(hash01(n, i) * 4) % 4], zc[int(hash01(n + 1, i) * 4) % 4]
            la, lb = 0.12 + 0.40 * hash01(n, i + 20), 0.12 + 0.40 * hash01(n + 1, i + 20)
            scramble = interpolate_rgb(ca, cb, f)
            s_lvl = la + (lb - la) * f
            since = u - 1.2 * (order.index(i) + 1)
            locked = smoothstep(since / 0.1) * (1.0 - smoothstep((u - 7.5) / 0.5))
            col = interpolate_rgb(scramble, zc[i], locked)
            lvl = s_lvl + (0.70 - s_lvl) * locked
            white = 0.7 * math.exp(-since * 4.0) * locked if since > 0.0 else 0.0
            if u > 5.4:
                head = (u - 5.4) * 6.0 - 1.0                    # zones per second
                sweep = max(math.exp(-((i - head) ** 2) * 0.9), math.exp(-((i - head + 6.0) ** 2) * 0.9))
                lvl += (1.0 - lvl) * sweep
                white = max(white, 0.6 * sweep)
            frames.append(out(col, lvl + (1.0 - lvl) * white, white))
        return frames

    def _ghost_beats(self) -> Tuple[List[Tuple[float, int]], float]:
        """The recorded presses as (seconds from the start, zone), and the length of one pass.
        Long gaps (a held key) are shortened so the ghost never seems to have stopped."""
        beats: List[Tuple[float, int]] = []
        at, prev = 0.0, None
        for (t0, z) in list(self._ghost_log):
            if prev is not None:
                at += min(GHOST_MAX_GAP_S, t0 - prev)
            prev = t0
            beats.append((at, z))
        return beats, at + GHOST_TAIL_S

    def _ghost_pending(self, now: float) -> bool:
        """True while a Ghost Replay is waiting to start or playing: the loop must not idle between
        its beats, or it would wake up late for the next one."""
        if self.effect != EffectType.GHOST_REPLAY or not self._ghost_log:
            return False
        _, length = self._ghost_beats()
        total = GHOST_PAUSE_S + length * len(GHOST_PASSES) / max(0.2, self.speed)
        return now - self._last_key_press_time < total

    def _compute_ghost_frame(self, bri: float) -> List[Tuple[int, int, int]]:
        """Ghost Replay: pressed zones light up; once you stop, your rhythm plays back three times,
        paler and fainter each time, then the keyboard goes quiet."""
        now = time.perf_counter()
        spd = max(0.2, self.speed)
        levels = [0.05] * 4
        ghosts = [0.0] * 4
        for i in range(4):
            dt = now - self._zone_press_times[i]
            if 0.0 <= dt < 1.5:
                levels[i] = max(levels[i], math.exp(-dt * 3.6))
        since = now - self._last_key_press_time - GHOST_PAUSE_S
        if since >= 0.0 and self._ghost_log:
            beats, length = self._ghost_beats()
            n, at = divmod(since * spd, length)
            if n < len(GHOST_PASSES):
                for (t0, z) in beats:
                    dt = at - t0
                    if dt >= 0.0:
                        ghosts[z] = max(ghosts[z], GHOST_PASSES[int(n)] * math.exp(-dt * 4.5))
        frames = []
        for i in range(4):
            col = interpolate_rgb(self.zone_colors[i], (225, 235, 255), 0.45 if ghosts[i] > levels[i] else 0.0)
            lvl = max(levels[i], ghosts[i]) * bri
            frames.append((int(col[0] * lvl), int(col[1] * lvl), int(col[2] * lvl)))
        return frames

    def _compute_signature_frame(self, st: float, bri: float) -> List[Tuple[int, int, int]]:
        """Signature effects: Newton's Cradle, Orbit, Beat Sequencer, Charge Up and Echo Chamber."""
        zc = self.zone_colors

        def out(c, lvl, white=0.0):
            if white > 0.0:
                c = interpolate_rgb(c, (255, 255, 255), white)
            lvl = max(0.0, min(1.0, lvl)) * bri
            return (int(c[0] * lvl), int(c[1] * lvl), int(c[2] * lvl))

        if self.effect == EffectType.CRADLE:
            # One swing per half cycle: the left ball, then the right one. Middle balls hang still
            # and flash as the impact passes through them.
            p = (st / 1.6) % 1.0
            half = p % 0.5
            swing = math.sin(half / 0.5 * math.pi)        # 0 at impact, 1 at the top of the swing
            left_up = p < 0.5
            since_hit = min(half, 0.5 - half) * 1.6        # seconds from the nearest impact
            kick = math.exp(-since_hit * 14.0)
            frames = []
            for i in range(4):
                if i in (0, 3):
                    up = swing if (i == 0) == left_up else 0.0
                    frames.append(out(zc[i], 0.22 + 0.78 * up, 0.25 * kick if up < 0.2 else 0.0))
                else:
                    frames.append(out(zc[i], 0.22 + 0.7 * kick, 0.35 * kick))
            return frames

        if self.effect == EffectType.ORBIT:
            # Each zone shows the colour passing through it; a soft highlight laps at twice the speed.
            pos = st * 0.45
            glow = (st * 0.9) % 4.0
            frames = []
            for i in range(4):
                u = (i - pos) % 4.0
                k = int(u)
                f = u - k
                f = f * f * (3.0 - 2.0 * f)
                col = interpolate_rgb(zc[k % 4], zc[(k + 1) % 4], f)
                d = min(abs(i - glow), 4.0 - abs(i - glow))
                frames.append(out(col, 0.7 + 0.3 * math.exp(-d * d * 2.0)))
            return frames

        if self.effect == EffectType.SEQUENCER:
            step_len = 0.125                                # a 16th note at 120 BPM (1.0x)
            pos = st / step_len
            frames = []
            for i, (steps, decay) in enumerate(SEQ_PATTERN):
                lvl = 0.06
                white = 0.0
                for s0 in steps:
                    age = ((pos - s0) % 16.0) * step_len      # seconds since this step last played
                    hit = math.exp(-age * decay)
                    lvl = max(lvl, hit)
                    if i == 2:
                        white = max(white, 0.4 * hit)          # the snare cracks white
                frames.append(out(zc[i], lvl, white))
            return frames

        if self.effect == EffectType.CHARGE_UP:
            p = (st / 3.2) % 1.0
            frames = []
            for i in range(4):
                if p < 0.62:                               # charging, left to right
                    fill = p / 0.62 * 4.0 - i
                    lvl = 0.05 + 0.7 * max(0.0, min(1.0, fill))
                    if 0.0 < fill < 1.0:                   # the charging front crackles
                        lvl += 0.15 * math.sin(st * 40.0 + i * 2.0)
                    frames.append(out(zc[i], lvl))
                elif p < 0.70:                             # full charge: flash
                    k = 1.0 - (p - 0.62) / 0.08
                    frames.append(out(zc[i], 1.0, 0.6 * k))
                else:                                      # drain
                    frames.append(out(zc[i], 0.05 + 0.95 * math.exp(-(p - 0.70) * 14.0)))
            return frames

        # ECHO CHAMBER: each press flashes its zone, then echoes off the far side and back,
        # every echo weaker and a little later than the one before.
        now = time.perf_counter()
        spd = max(0.2, self.speed)
        gap = 0.32 / spd
        levels = [0.05] * 4
        whites = [0.0] * 4
        for (t0, z) in self._shock_waves:
            age = now - t0
            if age > gap * 5:
                continue
            for k in range(5):
                dt = age - k * gap
                if dt < 0.0:
                    break
                zone = z if k % 2 == 0 else 3 - z
                hit = (0.62 ** k) * math.exp(-dt * 9.0)
                levels[zone] = min(1.0, levels[zone] + hit)
                if k == 0:
                    whites[zone] = max(whites[zone], 0.3 * hit)
        return [out(zc[i], levels[i], whites[i]) for i in range(4)]

    def _compute_key_frame(self, st: float, bri: float) -> List[Tuple[int, int, int]]:
        """Keystroke effects: Shockwave, Typing Heat, Key Heatmap and Chameleon."""
        now = time.perf_counter()
        dt = max(0.0, min(0.25, now - self._last_key_fx_tick))
        self._last_key_fx_tick = now
        spd = max(0.2, self.speed)

        def scale(c, lvl):
            return (int(min(255, c[0] * lvl) * bri), int(min(255, c[1] * lvl) * bri), int(min(255, c[2] * lvl) * bri))

        if self.effect == EffectType.SHOCKWAVE:
            frames = []
            self._shock_waves = [(t0, z) for (t0, z) in self._shock_waves if now - t0 < 1.6 / spd]
            for i in range(4):
                lvl = 0.06
                white = 0.0
                for (t0, z) in self._shock_waves:
                    age = (now - t0) * spd
                    radius = age * 6.0                           # zones per second
                    ring = math.exp(-((abs(i - z) - radius) ** 2) * 2.5) * math.exp(-age * 1.2)
                    lvl += ring
                    white += ring * 0.35 if abs(i - z) < 0.5 else 0.0
                lvl, white = min(1.0, lvl), min(0.5, white)
                r, g, b = self.zone_colors[i]
                frames.append((int(min(255, r * lvl + 255 * white) * bri),
                               int(min(255, g * lvl + 255 * white) * bri),
                               int(min(255, b * lvl + 255 * white) * bri)))
            return frames

        if self.effect == EffectType.TYPING_HEAT:
            window = 2.0
            self._press_log = [t0 for t0 in self._press_log if now - t0 < window]
            rate = len(self._press_log) / window                # key presses per second
            target = min(1.0, rate / (7.0 * spd))               # ~7 presses/s is full heat at 1.0x
            ease = 1.0 - math.exp(-dt * (4.0 if target > self._typing_heat else 0.8))
            self._typing_heat += (target - self._typing_heat) * ease
            h = self._typing_heat
            # Each zone glows in its own colour: a dim ember at rest, brighter and faster-shimmering
            # as you speed up, and white-hot at full speed.
            white = max(0.0, h - 0.7) / 0.3 * 0.65
            frames = []
            for i in range(4):
                col = interpolate_rgb(vivid(self.zone_colors[i]), (255, 240, 225), white)
                shimmer = 0.85 + 0.15 * math.sin(st * (2.0 + 10.0 * h) + i * 1.3)
                frames.append(scale(col, (0.22 + 0.78 * h) * shimmer))
            return frames

        if self.effect == EffectType.HEATMAP:
            cool = 0.07 * spd                                    # heat lost per second
            frames = []
            for i in range(4):
                self._zone_heat[i] = max(0.0, self._zone_heat[i] - cool * dt)
                h = self._zone_heat[i]
                base = self.zone_colors[i]
                if h < 0.7:
                    frames.append(scale(base, 0.08 + 0.92 * (h / 0.7)))
                else:
                    frames.append(scale(interpolate_rgb(base, (255, 255, 255), (h - 0.7) / 0.3 * 0.7), 1.0))
            return frames

        # CHAMELEON
        self._hue_shift += (self._hue_target - self._hue_shift) * (1.0 - math.exp(-dt * 6.0 * spd))
        frames = []
        for i in range(4):
            h0, s0, v0 = rgb_to_hsv(*self.zone_colors[i])
            breathe = 0.85 + 0.15 * math.sin(st * 1.2 + i)
            frames.append(hsv_to_rgb255((h0 + self._hue_shift) % 1.0, max(0.6, s0), max(0.5, v0) * breathe * bri))
        return frames

    def _press_flash(self, zone: int, now: float, length: float) -> float:
        """0..1 glow for a zone pressed in the last `length` seconds (time-based, any frame rate)."""
        dt = now - self._zone_press_times[zone]
        return math.exp(-dt * 4.0 / length) if 0.0 <= dt < length else 0.0

    def _compute_exclusive_frame(self, st: float, bri: float) -> List[Tuple[int, int, int]]:
        """Exclusive signature effects. Pure functions of time and key presses, so they look
        the same at any frame rate. Zone colours are ignored: each has its own palette."""
        now = time.perf_counter()

        def out(c, lvl=1.0):
            return (int(min(255, c[0] * lvl) * bri), int(min(255, c[1] * lvl) * bri), int(min(255, c[2] * lvl) * bri))

        if self.effect == EffectType.ECLIPSE:
            # A dark moon drifts across the keyboard. Uncovered zones burn with a violet-gold
            # corona, the covered zone drops to umbra with a magenta rim, and a diamond-ring
            # flash fires at totality. Key presses throw a corona flare from their zone.
            phase = (st / 7.0) % 1.0
            moon = -1.2 + 5.4 * phase
            totality = math.exp(-((moon - 1.5) ** 2) * 60.0)
            frames = []
            for i in range(4):
                d = abs(i - moon)
                cover = max(0.0, min(1.0, 1.15 - d)) ** 1.5
                shimmer = 0.5 + 0.5 * math.sin(st * 2.3 + i * 1.7)
                corona = interpolate_rgb(ECLIPSE_VIOLET, ECLIPSE_CORONA, 0.35 + 0.45 * shimmer)
                col = interpolate_rgb(corona, ECLIPSE_UMBRA, cover)
                rim = math.exp(-((d - 0.9) ** 2) * 18.0)
                col = interpolate_rgb(col, ECLIPSE_FLARE, 0.65 * rim)
                edge = 3 if moon < 1.5 else 0
                if i == edge:
                    col = interpolate_rgb(col, (255, 255, 255), totality)
                col = interpolate_rgb(col, ECLIPSE_FLARE, 0.5 * self._press_flash(i, now, 0.5))
                col = interpolate_rgb(col, (255, 255, 255), 0.45 * self._press_flash(i, now, 0.25))
                frames.append(out(col))
            return frames

        if self.effect == EffectType.RIFT:
            # Two dimensions, teal and infrared, interfere across the zones. Every few seconds
            # the rift collapses to violet-white and reopens with the dimensions swapped.
            # A key press tears its zone open: it flickers between both worlds.
            cycle = st / 5.0
            k = int(cycle)
            into = cycle - k
            a, b = (RIFT_ALPHA, RIFT_OMEGA) if k % 2 == 0 else (RIFT_OMEGA, RIFT_ALPHA)
            collapse = math.exp(-(into / 0.035) ** 2) + math.exp(-((1.0 - into) / 0.02) ** 2)
            frames = []
            for i in range(4):
                v = math.sin(st * 1.7 + i * 2.1) * math.sin(st * 0.43 - i * 0.7)
                mix = 1.0 / (1.0 + math.exp(-v * 6.0))       # sharpen toward one side
                col = interpolate_rgb(a, b, mix)
                lvl = 0.55 + 0.45 * abs(v)
                tear = self._press_flash(i, now, 0.45)
                if tear > 0.05:
                    col = b if int(now * 24) % 2 else a
                    lvl = 1.0
                col = interpolate_rgb(col, RIFT_TEAR, min(1.0, collapse))
                frames.append(out(col, max(lvl, min(1.0, collapse))))
            return frames

        if self.effect == EffectType.TARGET_LOCK:
            return self._compute_target_lock(now, bri)

        # DRAGONFIRE: the dragon breathes in (a jade ember glow builds) and out (a gold-white
        # flame front sweeps from WASD to the arrows, leaving jade fire behind). Keys spark gold.
        phase = (st / 4.0) % 1.0
        frames = []
        for i in range(4):
            flicker = 0.85 + 0.15 * math.sin(st * 11.0 + i * 2.7) * math.sin(st * 5.3 - i)
            if phase < 0.62:
                build = (phase / 0.62) ** 2
                col = interpolate_rgb(DRAGON_SMOKE, DRAGON_JADE, 0.15 + 0.55 * build)
                lvl = (0.35 + 0.45 * build) * flicker
            else:
                p = (phase - 0.62) / 0.38
                front = p * 5.0 - 0.5
                dist = front - i
                if dist < 0:
                    col, lvl = interpolate_rgb(DRAGON_SMOKE, DRAGON_JADE, 0.7), 0.8 * flicker
                else:
                    tip = math.exp(-dist * 2.2)
                    col = interpolate_rgb(DRAGON_JADE, DRAGON_GOLD, tip)
                    col = interpolate_rgb(col, (255, 255, 230), max(0.0, tip - 0.6) * 1.6)
                    lvl = max(0.5, tip) * flicker * (1.0 - 0.4 * p)
            spark = self._press_flash(i, now, 0.35)
            col = interpolate_rgb(col, DRAGON_GOLD, spark)
            frames.append(out(col, max(lvl, spark)))
        return frames

    def _compute_target_lock(self, now: float, bri: float) -> List[Tuple[int, int, int]]:
        """Zone Hunter: one zone is locked as the target and pulses. Type a key in it to score:
        it bursts, the target jumps elsewhere and your combo climbs through cyan, green,
        violet and gold to rainbow. Type in the wrong zone and it flashes red, combo lost.
        Wait more than 4 s between hits and the combo drops back to zero."""
        spd = max(0.2, self.speed)
        if self._tl_combo and now - self._tl_last_hit > TARGET_COMBO_TIMEOUT:
            self._tl_combo = 0
        combo = self._tl_combo
        if combo >= 12:
            tier = hsv_to_rgb255((now * 0.35) % 1.0, 1.0, 1.0)
        else:
            tier = TARGET_TIERS[min(3, combo // 3)]
        # The target pulses faster as the combo grows.
        rate = (3.0 + min(combo, 12) * 0.5) * spd
        lock = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(now * rate * math.pi))
        # Within the last second before the combo times out, the target blinks as a warning.
        if combo and TARGET_COMBO_TIMEOUT - (now - self._tl_last_hit) < 1.0:
            lock *= 1.0 if int(now * 10) % 2 else 0.35
        hit_t, hit_z = self._tl_hit
        miss_t, miss_z = self._tl_miss
        sweep = max(0.0, 1.0 - (now - hit_t) / 0.45)          # whole-keyboard colour wash on a hit
        frames = []
        for i in range(4):
            if i == self._tl_target:
                col = interpolate_rgb(tier, (255, 255, 255), 0.35)
                lvl = lock
            else:
                col = tier
                lvl = 0.10 + 0.05 * math.sin(now * 1.3 + i)
            if sweep > 0:
                dist = abs(i - hit_z)
                wave = max(0.0, sweep - dist * 0.18)
                lvl = max(lvl, wave * 0.9)
                if i == hit_z:
                    col = interpolate_rgb(col, (255, 255, 255), sweep)
            miss = max(0.0, 1.0 - (now - miss_t) / 0.4)
            if i == miss_z and miss > 0:
                col = interpolate_rgb(col, TARGET_MISS, miss)
                lvl = max(lvl, miss)
            frames.append((int(min(255, col[0] * lvl) * bri), int(min(255, col[1] * lvl) * bri),
                           int(min(255, col[2] * lvl) * bri)))
        return frames

    def _compute_custom_frame(self, st: float, bri: float) -> List[Tuple[int, int, int]]:
        """Render a user-made effect from its pattern and colour list."""
        defn = self.custom_effect or {}
        colors = [tuple(int(v) for v in c) for c in (defn.get("colors") or [])][:8] or list(self.zone_colors)
        if len(colors) == 1:
            colors = colors * 2
        pattern = defn.get("pattern", "cycle")
        n = len(colors)

        def along(pos: float) -> Tuple[int, int, int]:
            """Colour at a position on the looped colour list (0..n)."""
            pos %= n
            i = int(pos)
            return interpolate_rgb(colors[i], colors[(i + 1) % n], pos - i)

        def scale(c, lvl):
            return (int(c[0] * lvl * bri), int(c[1] * lvl * bri), int(c[2] * lvl * bri))

        if pattern == "pulse":
            beat = st * 0.5
            lvl = 0.06 + 0.94 * ((math.sin(beat * 2 * math.pi - math.pi / 2) + 1.0) / 2.0) ** 1.5
            c = colors[int(beat) % n]
            return [scale(c, lvl)] * 4
        if pattern == "wave":
            return [scale(along(st * 0.8 - i * 0.45), 1.0) for i in range(4)]
        if pattern == "chase":
            lap = st * 1.5
            head = lap % 4.0
            c = colors[int(lap / 4.0) % n]
            out = []
            for i in range(4):
                d = (head - i) % 4.0
                lvl = max(0.04, math.exp(-d * 2.2)) if d < 3.5 else 0.04
                out.append(scale(c, lvl))
            return out
        if pattern == "flash":
            step = int(st * 3.0)
            on = (st * 3.0) % 1.0 < 0.35
            c = colors[step % n]
            return [scale(c, 1.0 if on else 0.03)] * 4
        if pattern == "twinkle":
            now = time.perf_counter()
            if now > self._next_star_tick:
                self._next_star_tick = now + random.uniform(0.1, 0.3) / max(0.3, self.speed)
                z = random.randint(0, 3)
                self._star_targets[z] = random.choice([0.2, 0.9, 1.0])
            out = []
            for i in range(4):
                self._star_intensities[i] += (self._star_targets[i] - self._star_intensities[i]) * self._ease(0.16)
                if self._star_targets[i] > 0.5 and self._star_intensities[i] > 0.8:
                    self._star_targets[i] = 0.15
                out.append(scale(colors[i % n], max(0.08, min(1.0, self._star_intensities[i]))))
            return out
        # "cycle" (default)
        return [scale(along(st * 0.35 + i * 0.25), 1.0) for i in range(4)]

