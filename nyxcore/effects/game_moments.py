"""
Game Moments: Loot Drop, Final Circle, Shield Up, Prestige, Squad Comms and Power Shift.

Loot Drop and Final Circle play rounds that end and restart. A round's number seeds its random
choices, so every round differs. The other four are made to be left on: every zone stays lit all
the time, and small events pass through the light. All but Power Shift, which follows your key
presses, are pure functions of time, so any frame can be computed on its own, at any frame rate.

A frame is four (colour, level, white) tuples: level 0..1 scales the colour, white 0..1 washes it
toward white. OMEN's helper reads colours only 7-8 times a second, so nothing that matters at
1.0x is shorter than about 0.15 s.
"""

import math
from typing import List, Sequence, Tuple

Colour = Tuple[int, int, int]
Cell = Tuple[Colour, float, float]

# Round length in seconds at 1.0x.
LOOT_ROUND = 9.0
CIRCLE_ROUND = 12.0

# Loot Drop's rarities: common, uncommon, rare, epic, legendary, and the chance of each.
RARITY: Tuple[Colour, ...] = ((150, 165, 180), (40, 220, 60), (0, 110, 255), (170, 0, 255), (255, 165, 0))
RARITY_ODDS = (0.42, 0.28, 0.17, 0.09, 0.04)
CRATE: Colour = (150, 120, 90)
LOOT_STEPS = 16          # items that pass by before it stops
LOOT_ZONE = 2            # the item that stops here is the one you win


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


# ---------------------------------------------------------------- Loot Drop

def _rarity(roll: float) -> int:
    total = 0.0
    for tier, odds in enumerate(RARITY_ODDS):
        total += odds
        if roll < total:
            return tier
    return 0


def loot_result(k: int) -> int:
    """The rarity round k lands on: 0 common .. 4 legendary."""
    return _rarity(rnd(k, 1))


def _loot_item(k: int, idx: int) -> int:
    win = LOOT_STEPS + LOOT_ZONE
    if idx == win:
        return loot_result(k)
    if idx == win + 1 and rnd(k, 2) < 0.3:
        return 4                                     # the legendary that got away
    return _rarity(rnd(k, 3, idx) ** 0.6)            # the reel shows more of the good stuff


def loot_drop(k: int, u: float) -> List[Cell]:
    cells: List[Cell] = []
    if u < 1.6:                                      # the crate rattles from side to side
        shake = math.sin(u * 20.0)
        for i in range(4):
            side = shake if i < 2 else -shake
            cells.append((CRATE, smooth(u / 0.4) * (0.22 + 0.33 * (u / 1.6) * max(0.0, side)), 0.0))
        return cells
    tier = loot_result(k)
    x = min(1.0, (u - 1.6) / 4.2)
    p = LOOT_STEPS * (1.0 - (1.0 - x) ** 3)
    base = int(p)
    f = smooth((p - base - 0.25) / 0.5)
    settle = smooth((u - 5.7) / 0.5)
    age = u - 6.4
    for i in range(4):
        a, b = RARITY[_loot_item(k, base + i)], RARITY[_loot_item(k, base + i + 1)]
        # Each item dims as it slips past, so the reel is felt as clicks.
        lvl = 0.62 * (1.0 - 0.55 * math.sin(math.pi * f)) * smooth((u - 1.6) / 0.2)
        dist = abs(i - LOOT_ZONE)
        if dist:
            lvl *= 1.0 - 0.85 * settle
        else:
            lvl += 0.25 * settle
        col, white = mix(a, b, f), 0.0
        since = age - 0.13 * dist
        if since > 0.0:                              # the reveal: rarer loot reaches further and lasts
            reach = (0.10, 0.35, 0.65, 0.90, 1.0)[tier] if dist else 1.0
            burst = smooth(since / 0.1)
            shine = 0.0
            if tier == 4:
                shine = max(0.0, math.sin(since * 7.0 - i * 1.6)) ** 2
            col = mix(col, RARITY[tier], burst)
            lvl += (reach * (0.80 + 0.20 * shine) - lvl) * burst
            white = (0.25 + 0.16 * tier) * math.exp(-since * 2.4) * reach + 0.40 * shine * burst
        out = 1.0 - smooth((u - 8.4) / 0.6)
        cells.append((col, lvl * out, white))
    return cells


# ------------------------------------------------------------- Final Circle

CIRCLE_SHRINKS = (3.2, 5.6, 7.6)
CIRCLE_WIN = 9.0


def circle_order(k: int) -> Tuple[int, List[int]]:
    """The zone that wins round k, and the zones the storm takes, in order."""
    winner = int(rnd(k, 1) * 4)
    lo, hi, taken = 0, 3, []
    while lo < hi:
        left = hi == winner or (lo != winner and rnd(k, 2, len(taken)) < 0.5)
        if left:
            taken.append(lo)
            lo += 1
        else:
            taken.append(hi)
            hi -= 1
    return winner, taken


def final_circle(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    winner, taken = circle_order(k)
    cells: List[Cell] = []
    won = u - CIRCLE_WIN
    out = 1.0 - smooth((u - 11.2) / 0.6)
    for i in range(4):
        land = u - 0.15 - 0.22 * int(rnd(k, 4, i) * 4)            # squads land one after another
        lvl = 0.72 * smooth(land / 0.12)
        white = 0.5 * math.exp(-land * 5.0) if land > 0.0 else 0.0
        col = zc[i]
        if i != winner:
            hit = CIRCLE_SHRINKS[taken.index(i)]
            if u > hit - 1.4:                                       # the storm warning
                lvl *= 0.55 + 0.45 * math.cos((u - hit + 1.4) / 1.4 * 3.0 * 2.0 * math.pi)
            if u > hit:                                             # taken: dark, with distant lightning
                step = int(u / 0.2)
                flash = 0.35 if rnd(k, 50 + i, step) < 0.08 else 0.0
                swallow = math.exp(-(u - hit) * 3.0)
                lvl, white = 0.04 + 0.66 * swallow + flash, 0.7 * swallow + flash
        elif CIRCLE_SHRINKS[2] < u < CIRCLE_WIN:                   # alone: the last seconds
            lvl = 0.45 + 0.35 * abs(math.sin((u - CIRCLE_SHRINKS[2]) * 2.0 * math.pi / 0.93))
        since = won - 0.16 * abs(i - winner)
        if since > 0.0:                                             # victory washes over the keyboard
            burst = smooth(since / 0.1)
            col = mix(col, zc[winner], burst)
            lvl += (0.95 - lvl) * burst
            white += (0.85 * math.exp(-since * 2.2) - white) * burst
        cells.append((col, lvl * out, white))
    return cells


# ---------------------------------------------------------------- Shield Up

SHIELD_SLOT = 7.0        # one impact somewhere in every 7 s


def shield_hit(n: int) -> Tuple[float, int, bool]:
    """Impact n: when it lands inside its slot, on which zone, and whether it is a heavy one."""
    return 1.5 + 3.0 * rnd(n, 1), int(rnd(n, 2) * 4), rnd(n, 3) < 0.2


def shield_up(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """A humming energy shield. Now and then something hits it: a flash, a ripple through the
    other zones, a short dip, and the shield charges back up."""
    n = int(t // SHIELD_SLOT)
    at, zone, heavy = shield_hit(n)
    age = t - n * SHIELD_SLOT - at
    cells: List[Cell] = []
    for i in range(4):
        lvl, white = 0.74 + 0.06 * math.sin(t * 1.3 + i * 0.9), 0.0
        dist = abs(i - zone)
        since = age - 0.12 * dist
        if since > 0.0:
            force = 1.0 if heavy else (1.0, 0.5, 0.25, 0.12)[dist]
            flash = force * smooth(since / 0.06) * math.exp(-since * 4.5)
            dip = (0.31 if heavy else 0.28 * force) * smooth(since / 0.3) * (1.0 - smooth((since - 0.9) / 1.0))
            charge = 0.22 * force * math.exp(-((since - 1.75) ** 2) * 30.0)
            lvl += (1.0 - lvl) * flash - dip + charge
            white = 0.85 * flash + charge
        cells.append((zc[i], lvl, white))
    return cells


# ----------------------------------------------------------------- Prestige

# Seconds until each rank: 3, 10, 20 and 40 minutes with the effect left on.
PRESTIGE_AT = (180.0, 600.0, 1200.0, 2400.0)
# Which of the profile's colours each zone wears, rank by rank.
PRESTIGE_LOOK = ((0, 0, 0, 0), (0, 0, 3, 3), (0, 1, 3, 3), (0, 1, 2, 3), (0, 1, 2, 3))


def prestige_rank(t: float) -> int:
    return sum(t >= at for at in PRESTIGE_AT)


def prestige(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """The longer it stays on, the better it looks: one colour at first, then a new colour or
    finish with every rank, each announced by a burst of light."""
    rank = prestige_rank(t)
    since = t - PRESTIGE_AT[rank - 1] if rank else t
    cells: List[Cell] = []
    for i in range(4):
        col = zc[PRESTIGE_LOOK[rank][i]]
        if rank == 4:                                               # top rank: the colours tour the keyboard
            turn = since / 12.0
            step = int(turn)
            col = mix(zc[(i + step) % 4], zc[(i + step + 1) % 4], smooth((turn - step - 0.75) / 0.25))
        lvl = 0.70 + (0.05 + 0.02 * rank) * math.sin(t * 0.8 - i * 0.9)
        # Polish: a glint slides across, brighter and more often with every rank.
        head = (t % (15.0, 12.0, 10.0, 8.0, 6.0)[rank]) * 3.5 - 1.5
        glint = math.exp(-((i - head) ** 2) * 1.4)
        lvl += 0.25 * glint
        white = (0.21 + 0.06 * rank) * glint
        up = since - 0.18 * i
        if rank and up < 4.0:                                       # rank up
            old = zc[PRESTIGE_LOOK[rank - 1][i]]
            col = mix(old, col, smooth(up / 0.25))
            burst = smooth(up / 0.12) * math.exp(-max(0.0, up) * 1.6)
            lvl += (1.0 - lvl) * burst
            white += (0.90 - white) * burst
        cells.append((col, lvl, white))
    return cells


# -------------------------------------------------------------- Squad Comms

COMMS_SLOT = 2.6
COMMS_ALL = 4


def comms_speaker(n: int) -> int:
    """Who talks in slot n: a zone, COMMS_ALL when everyone laughs, or -1 for a quiet moment."""
    roll = rnd(n, 1)
    if roll < 0.22:
        return -1
    if roll > 0.93:
        return COMMS_ALL
    return int(rnd(n, 2) * 4)


def squad_comms(t: float, zc: Sequence[Colour]) -> List[Cell]:
    """Four squadmates on voice chat, one per zone. Each zone glows steadily and lights up in the
    rhythm of speech when it is that player's turn; sometimes everybody laughs at once."""
    n = int(t // COMMS_SLOT)
    u = t - n * COMMS_SLOT
    who = comms_speaker(n)
    length = 1.5 + 0.9 * rnd(n, 3)
    cells: List[Cell] = []
    for i in range(4):
        lvl = 0.55 + 0.05 * math.sin(t * 0.9 + i * 1.9)
        white = 0.0
        on_air = smooth((u - 0.1) / 0.2) * (1.0 - smooth((u - length) / 0.2))
        if who == i or who == COMMS_ALL:
            pace = 0.24 if who == COMMS_ALL else 0.32               # seconds per syllable
            word = int(u / pace)
            loud = 0.35 + 0.65 * rnd(n * 5 + i, 4, word)
            voice = loud * math.sin(math.pi * (u / pace - word)) * on_air
            lvl += 0.10 * on_air + 0.35 * voice
            white = 0.40 * voice
        elif who >= 0:
            lvl -= 0.08 * on_air                                    # the others listen
        cells.append((zc[i], lvl, white))
    return cells


# -------------------------------------------------------------- Power Shift

class PowerGrid:
    """Power Shift: the keyboard runs on a fixed amount of power. Press keys and it is routed to
    that zone, which burns brighter while the others drop to a low glow, then it flows back."""

    def __init__(self) -> None:
        self.demand = [0.0] * 4
        self.share = [1.0] * 4               # always adds up to 4
        self.last = -1.0

    def press(self, zone: int) -> None:
        self.demand[zone] = min(1.5, self.demand[zone] + 0.35)

    def frame(self, now: float, t: float, zc: Sequence[Colour], held: Sequence[bool] = ()) -> List[Cell]:
        dt = max(0.0, min(0.1, now - self.last)) if self.last >= 0.0 else 0.0
        self.last = now
        want = []
        for z in range(4):
            self.demand[z] *= math.exp(-dt / 1.2)
            if held and held[z]:                                    # a held key (W to run) keeps drawing
                self.demand[z] = max(self.demand[z], 0.8)
            want.append(1.0 + 0.35 * math.sin(t * 0.7 + z * math.pi / 2.0) + 6.0 * self.demand[z])
        total = sum(want)
        ease = 1.0 - math.exp(-dt * 9.0)
        cells: List[Cell] = []
        for z in range(4):
            self.share[z] += (4.0 * want[z] / total - self.share[z]) * ease
            s = self.share[z]
            cells.append((zc[z], min(1.0, 0.30 + 0.32 * s), 0.45 * smooth((s - 1.4) / 1.6)))
        return cells
