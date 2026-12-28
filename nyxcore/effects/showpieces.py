"""
Showpieces: Neon Core, Flip Board, RGB Split, Ink Drop, Cold Start and Shatter.

Designed for how they look at a glance on four big zones. The first four are made to be left on
and stay lit, with a different one of the profile's colours on every zone; Cold Start and Shatter play a sequence and restart. All are pure functions of time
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
SPLIT_SLOT = 7.0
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
    """Four neon tubes, one colour each, with WASD burning hottest. Every few seconds an electric
    arc jumps from WASD down the row and makes the tubes stutter. Every 14 s WASD flares and the
    other three zones trade colours."""
    n = int(t // CORE_SLOT)
    u = t - n * CORE_SLOT
    cells: List[Cell] = [(zc[0], 0.92 + 0.03 * math.sin(t * 1.1) + 0.05 * math.exp(-u * 1.5),
                          0.42 + 0.50 * math.exp(-u * 1.5))]
    for i in range(1, 4):
        since = u - 0.22 * i
        col = mix(zc[1 + (i + n + 1) % 3], zc[1 + (i + n + 2) % 3], smooth(since / 0.7))
        surge = smooth(since / 0.25) * math.exp(-max(0.0, since) * 1.3)
        glow = 0.74 + 0.07 * math.sin(t * 1.1 - i * 1.3)
        cells.append((col, glow + (1.0 - glow) * 0.6 * surge, 0.35 * surge))
    for j in range(3):                                               # the arcs
        at = 3.2 + 3.5 * j + 1.2 * rnd(n, 1, j)
        for i in range(4):
            since = u - at - 0.16 * i
            if since <= 0.0:
                continue
            col, lvl, white = cells[i]
            if i and 0.25 < since < 0.95 and rnd(n * 3 + j, 10 + i, int(since / 0.17)) < 0.5:
                lvl *= 0.58
            spark = smooth(since / 0.04) * math.exp(-since * 6.0)
            cells[i] = (col, lvl + (1.0 - lvl) * spark, white + (0.90 - white) * spark)
    return cells


# Flip Board layouts: the profile colour each zone shows. All four are always there, and every
# tile gets a new colour from one layout to the next.
FLIP_LAYOUTS = ((0, 1, 2, 3), (1, 0, 3, 2), (3, 2, 1, 0), (2, 3, 0, 1), (1, 2, 3, 0), (3, 0, 1, 2))


def flip_face(n: int, zone: int) -> int:
    """The colour index zone shows after flip n."""
    return FLIP_LAYOUTS[n % 6][zone]


def flip_board(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """Four bold tiles, each a different solid colour. Every 6 s they riffle through the colours one
    after another, like an old departure board, and slam down in new places. In between, one tile
    lifts, catches the light and drops back."""
    n = int(t // FLIP_SLOT)
    u = t - n * FLIP_SLOT
    cells: List[Cell] = []
    for i in range(4):
        order = i if rnd(n, 3) < 0.5 else 3 - i
        x = max(0.0, min(4.0, (u - 0.20 * order) / 0.25))            # four quick flips per tile
        board = n + (-1, 1, 3, 4, 0)[int(x + 0.5)]
        opened = abs(math.cos(math.pi * x))
        land = 0.0
        if x >= 4.0:
            land = math.exp(-(u - 0.20 * order - 1.0) * 4.0)
            lift = (u - 3.3 - 0.8 * rnd(n, 4)) / 0.5
            if i == int(rnd(n, 5) * 4) and lift > 0.0:
                opened = 1.0 - 0.6 * math.sin(math.pi * min(1.0, lift))
                land = math.exp(-(lift - 1.0) * 2.0) if lift >= 1.0 else 0.0
        cells.append((zc[flip_face(board, i)], 0.25 + 0.55 * opened + 0.20 * land, 0.65 * land))
    return cells


def rgb_split(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """White light split into your four colours, one per zone. A white seam sweeps back and forth
    with coloured fringes at its edges. Every 7 s the picture tears: the colours jump between
    zones, collapse into pure white, and fan out again from the middle."""
    n = int(t // SPLIT_SLOT)
    u = t - n * SPLIT_SLOT
    seam = 1.5 + 2.3 * math.sin(t * 0.8)
    tear = u - 1.5 - 2.5 * rnd(n, 1)
    torn = 0.0 <= tear < 1.6
    cells: List[Cell] = []
    for i in range(4):
        d = i - seam
        fringe = 0.35 * math.exp(-((abs(d) - 0.9) ** 2) * 6.0)
        col = mix(zc[i], zc[(i + 1) % 4] if d < 0.0 else zc[(i + 3) % 4], fringe)
        wash = 0.85 * math.exp(-d * d * 3.0)
        lvl = 0.76 + 0.24 * wash
        snap = 0.0
        if tear >= 1.6:                                              # white, then the colours fan out
            snap = math.exp(-max(0.0, tear - 1.65 - 0.16 * abs(i - 1.5)) * 3.0)
        if torn:                                                     # a new jumble every 0.2 s
            step = int(tear / 0.2)
            col = zc[flip_face(1 + step + int(rnd(n, 2) * 6), i)]
            wash = 0.6 if int(rnd(n, 3, step) * 4) == i else 0.0
            lvl = 0.95
        cells.append((mix(col, WHITE, max(wash, 0.9 * snap)), lvl + (1.0 - lvl) * snap, 0.0))
    return cells


# Ink Drop: each drop moves three of the four colours round one place, so no two zones ever match.
# The zones that take part, in the order the ink reaches them.
INK_MOVES = ((0, 1, 2), (3, 2, 1), (1, 0, 3), (2, 3, 0), (0, 2, 3), (3, 1, 0))


def _ink_faces() -> List[Tuple[int, ...]]:
    """The colour on each zone before every drop, over one full cycle back to the start."""
    faces = [(0, 1, 2, 3)]
    while len(faces) == 1 or faces[-1] != faces[0] or (len(faces) - 1) % len(INK_MOVES):
        now = list(faces[-1])
        a, b, c = INK_MOVES[(len(faces) - 1) % len(INK_MOVES)]
        now[a], now[b], now[c] = faces[-1][c], faces[-1][a], faces[-1][b]
        faces.append(tuple(now))
    return faces[:-1]


INK_FACES = _ink_faces()


def ink_drop(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """Four colours, one per zone, that soak into each other. Every 5 s a drop lands with a splash,
    two bright ripples run across the keyboard and the colours it touches move one zone along.
    Smaller drips sparkle until the next one."""
    n = int(t // INK_SLOT)
    u = t - n * INK_SLOT
    here, there = INK_FACES[n % len(INK_FACES)], INK_FACES[(n + 1) % len(INK_FACES)]
    move = INK_MOVES[n % len(INK_MOVES)]
    cells: List[Cell] = []
    for i in range(4):
        lvl, white, soak = 0.72 + 0.05 * math.sin(t * 0.8 + i * 1.7), 0.0, 0.0
        if i in move:
            soak = smooth((u - 0.20 * move.index(i)) / 2.2)
            wet = 4.0 * soak * (1.0 - soak)                          # the wet edge glows and bubbles
            lvl += wet * (0.16 + 0.07 * math.sin(t * 9.0 + i * 2.0))
        dist = abs(i - move[0])
        for delay, force in ((0.0, 0.85), (0.6, 0.5)):               # splash and ripples
            since = u - delay - 0.20 * dist
            if since > 0.0:
                white = max(white, force * (0.85 ** dist) * smooth(since / 0.05) * math.exp(-since * 4.5))
        for j in range(2):                                           # drips
            since = u - 2.5 - 0.9 * j - 0.6 * rnd(n, 1, j)
            if since > 0.0 and int(rnd(n, 2, j) * 4) == i:
                white = max(white, 0.6 * smooth(since / 0.05) * math.exp(-since * 5.0))
        lvl += (1.0 - lvl) * white
        cells.append((mix(zc[here[i]], zc[there[i]], soak), min(1.0, lvl), white))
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
