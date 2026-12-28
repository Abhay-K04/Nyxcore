"""
Showpieces: Neon Core, Flip Board, RGB Split, Ink Drop, Cold Start and Shatter.

Designed for how they look at a glance on four big zones. The first four are made to be left on
and stay lit; Cold Start and Shatter play a sequence and restart. All are pure functions of time
(numbered slots seed the random choices), so any frame can be computed on its own.

A frame is four (colour, level, white) tuples: level 0..1 scales the colour, white 0..1 washes it
toward white. OMEN's helper reads colours only 7-8 times a second, so nothing that matters at
1.0x is shorter than about 0.15 s.
"""

import math
from typing import List, Sequence, Tuple

Colour = Tuple[int, int, int]
Cell = Tuple[Colour, float, float]

WHITE: Colour = (255, 255, 255)

# Seconds per slot at 1.0x (a slot is one colour change, flip, drop or full sequence).
CORE_SLOT = 14.0
FLIP_SLOT = 6.0
SPLIT_SLOT = 9.0
INK_SLOT = 5.0
START_SLOT = 14.0
SHATTER_SLOT = 10.0


def rnd(a: int, b: int = 0, c: int = 0) -> float:
    """A repeatable 0..1 'random' value (integer maths only, so it is the same everywhere)."""
    x = (a * 374761393 + b * 668265263 + c * 1274126177 + 144665) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    x = ((x ^ (x >> 15)) * 2246822519) & 0xFFFFFFFF
    return (x ^ (x >> 16)) / 4294967296.0


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def mix(a: Colour, b: Colour, t: float) -> Colour:
    t = max(0.0, min(1.0, t))
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def neon_core(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """WASD burns white-hot like the inside of a neon tube, and the other zones are its halo,
    deeper with distance. Every 14 s the core flares and a new halo colour spreads out from it."""
    n = int(t // CORE_SLOT)
    u = t - n * CORE_SLOT
    cells: List[Cell] = [(zc[0], 0.92 + 0.03 * math.sin(t * 1.1) + 0.05 * math.exp(-u * 1.5),
                          0.62 + 0.33 * math.exp(-u * 1.5))]
    for i in range(1, 4):
        since = u - 0.35 * i
        col = mix(zc[1 + (n + 2) % 3], zc[1 + n % 3], smooth(since / 0.9))
        surge = smooth(since / 0.25) * math.exp(-max(0.0, since) * 1.3)
        glow = (0.86, 0.64, 0.46)[i - 1] + 0.05 * math.sin(t * 1.1 - i * 0.7)
        cells.append((col, glow + (1.0 - glow) * 0.6 * surge, 0.35 * surge))
    return cells


# Flip Board layouts: which of the profile's colours each zone shows (rotated by a random step).
FLIP_LAYOUTS = ((0, 0, 0, 0), (0, 0, 1, 1), (0, 1, 0, 1), (0, 1, 1, 0), (0, 1, 2, 3), (0, 2, 2, 2))


def flip_face(n: int, zone: int) -> int:
    """The colour index zone shows after flip n. Two boards in a row never use the same layout."""
    layout = n * 5 % 6
    return (FLIP_LAYOUTS[layout][zone] + int(rnd(n, 2) * 4)) % 4


def flip_board(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """Bold blocks of solid colour. Every 6 s they flip over one after another, like the tiles of
    an old departure board, and show a new layout: one colour, halves, stripes or all four."""
    n = int(t // FLIP_SLOT)
    u = t - n * FLIP_SLOT
    cells: List[Cell] = []
    for i in range(4):
        order = i if rnd(n, 3) < 0.5 else 3 - i
        x = max(0.0, min(1.0, (u - 0.24 * order) / 0.5))             # 0 old face .. 1 new face
        face = flip_face(n if x >= 0.5 else n - 1, i)
        opened = abs(math.cos(math.pi * x))
        land = math.exp(-max(0.0, u - 0.24 * order - 0.5) * 5.0) if x >= 1.0 else 0.0
        cells.append((zc[face], 0.25 + 0.60 * opened + 0.15 * land, 0.45 * land))
    return cells


def rgb_split(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """White light pulled apart like a 3D-glasses picture: one side leans to your first colour,
    the other to your last, with a clean white seam gliding between them. Now and then the
    picture tears, jumps, and snaps back together."""
    n = int(t // SPLIT_SLOT)
    u = t - n * SPLIT_SLOT
    seam = 1.5 + 1.25 * math.sin(t * 0.45)
    at = 3.0 + 3.0 * rnd(n, 1)
    tear = u - at
    torn = 0.0 <= tear < 1.6
    if torn:
        seam = 4.0 * rnd(n, 2, int(tear / 0.2)) - 0.5                # the seam jumps every 0.2 s
    snap = math.exp(-(tear - 1.6) * 3.0) if tear >= 1.6 else 0.0
    cells: List[Cell] = []
    for i in range(4):
        d = i - seam
        apart = (1.0 - math.exp(-d * d * 1.6)) * (1.0 - snap)
        side = zc[0] if d < 0 else zc[3]
        lvl = 0.80 + 0.04 * math.sin(t * 0.9 + i)
        if torn and rnd(n, 10 + i, int(tear / 0.2)) < 0.45:          # torn strips show the middle colours
            side = zc[1] if d < 0 else zc[2]
            apart = 1.0
            lvl = 0.95
        cells.append((mix(WHITE, side, apart), lvl + (1.0 - lvl) * snap, 0.0))
    return cells


def _ink(m: int) -> int:
    return (m + m // 4) % 4                                          # never the same colour twice in a row


def ink_drop(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """Drops of colour land on the keyboard and soak outward through whatever was there before.
    A new drop falls before the last one has dried, so two or three colours are always meeting."""
    n = int(t // INK_SLOT)
    cells: List[Cell] = []
    for i in range(4):
        col, lvl, white = zc[_ink(n + 95)], 0.66, 0.0
        for m in range(n - 4, n + 1):
            since = t - m * INK_SLOT
            dist = abs(i - int(rnd(m, 1) * 4))
            soak = smooth((since - 1.7 * dist) / 2.6)
            col = mix(col, zc[_ink(m + 100)], soak)
            lvl += 0.26 * 4.0 * soak * (1.0 - soak) * (0.8 ** dist)  # the wet edge glows
            if dist == 0:
                splash = smooth(since / 0.08) * math.exp(-since * 3.0)
                lvl += 0.30 * splash
                white = max(white, 0.60 * splash)
        cells.append((col, min(1.0, lvl), white))
    return cells


def cold_start(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    """A supercar waking up: headlights strike, the needles sweep to the red and back, the engine
    catches, idles with a couple of throttle blips, and shuts down."""
    cells: List[Cell] = []
    blips = (6.6 + 1.0 * rnd(k, 1), 9.0 + 1.5 * rnd(k, 2))
    for i in range(4):
        if u < 1.5:                                                  # xenon strike, outer zones first
            step = int(u / 0.16)
            on = u > 0.25 * min(i, 3 - i) and rnd(k, 3 + i, step) < 0.25 + 0.55 * u
            cells.append((mix(zc[i], (200, 225, 255), 0.85), 0.85 if on else 0.05, 0.0))
        elif u < 4.6:                                                # needle sweep
            needle = 4.4 * smooth((u - 1.7) / 1.2) * (1.0 - smooth((u - 3.2) / 1.2))
            fill = smooth(needle - i)
            tip = math.exp(-((needle - i - 0.5) ** 2) * 3.0) * smooth(needle)
            cells.append((mix(zc[i], zc[3], fill if needle > 3.6 else 0.0), 0.06 + 0.80 * fill, 0.55 * tip * fill))
        else:
            since = u - 4.6 - 0.09 * i
            lit = smooth(since / 0.12)
            rev = 0.0
            for at in blips:
                a = u - at - 0.10 * i
                if a > 0.0:
                    rev += smooth(a / 0.18) * math.exp(-a * 2.2)
            lvl = 0.62 + 0.05 * math.sin(u * 9.0 + i) + 0.35 * rev
            off = 1.0 - smooth((u - 12.4 - 0.25 * (3 - i)) / 0.6)
            kick = math.exp(-max(0.0, since) * 2.5)
            cells.append((zc[i], (0.06 + (lvl + (1.0 - lvl) * kick - 0.06) * lit) * off, (0.8 * kick + 0.35 * rev) * lit))
    return cells


def shatter(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    """One solid colour, like a sheet of glass. Cracks flash through it, it bursts into splinters
    of every colour, and the pieces snap back together as the next colour."""
    whole, after = zc[k % 4], zc[(k + 1) % 4]
    cells: List[Cell] = []
    for i in range(4):
        if u < 3.6:
            step = int(u / 0.18)
            crack = rnd(k, 1 + i, step) < 0.45 * smooth((u - 1.8) / 1.8)
            cells.append((whole, 0.98 if crack else 0.76 - 0.16 * smooth((u - 1.8) / 1.8), 0.75 if crack else 0.0))
            continue
        since = u - 3.6
        back = 6.2 + 0.34 * sorted(range(4), key=lambda z: rnd(k, 20, z)).index(i)
        if u < back:                                                 # splinters, tumbling ever slower
            spin = int(9.0 * (1.0 - math.exp(-since * 0.75)))
            col = zc[int(rnd(k, 30 + i, spin) * 4)]
            burst = math.exp(-since * 3.5)
            lvl = 0.35 + 0.55 * rnd(k, 40 + i, spin)
            cells.append((col, lvl + (1.0 - lvl) * burst, burst))
        else:
            click = math.exp(-(u - back) * 4.0)
            cells.append((after, 0.76 + 0.24 * click, 0.6 * click))
    return cells
