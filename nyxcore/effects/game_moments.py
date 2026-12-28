"""
Game Moments: Loot Drop, Final Circle, Boss Fight, Bomb Defuse, Detected and Last Mag.

The first five play rounds. Each is a pure function of time: a round's number seeds its random
choices, so every round differs but any frame can be computed on its own, at any frame rate.
Last Mag runs on key presses and keeps a small magazine per zone.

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
BOSS_ROUND = 14.0
BOMB_ROUND = 13.0
DETECTED_ROUND = 14.0

# Loot Drop's rarities: common, uncommon, rare, epic, legendary, and the chance of each.
RARITY: Tuple[Colour, ...] = ((150, 165, 180), (40, 220, 60), (0, 110, 255), (170, 0, 255), (255, 165, 0))
RARITY_ODDS = (0.42, 0.28, 0.17, 0.09, 0.04)
CRATE: Colour = (150, 120, 90)
LOOT_STEPS = 16          # items that pass by before it stops
LOOT_ZONE = 2            # the item that stops here is the one you win

MAG_SIZE = 12
RELOAD_S = 1.6
TOP_UP_S = 3.0           # a half-used magazine reloads after this long without a shot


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


# --------------------------------------------------------------- Boss Fight

def boss_hits(k: int) -> List[Tuple[float, float]]:
    """Round k as (time, health after it) steps, on a 4-zone health bar. Some bosses heal once."""
    heals = rnd(k, 1) < 0.4
    changes = [-0.45] * 7 + [1.35] + [-1.10, -1.10] if heals else [-0.40] * 10
    health, steps = 4.0, []
    for j, change in enumerate(changes):
        health = max(0.0, health + change)
        at = 2.0 + j * 0.92 + 0.3 * rnd(k, 2, j)
        steps.append((at, 0.0 if j == len(changes) - 1 else health))
    return steps


def boss_fight(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    steps = boss_hits(k)
    before, health, hit_at = 4.0, 4.0, -9.0
    for at, after in steps:
        if u >= at:
            before, health, hit_at = health, after, at
    age = u - hit_at
    healing = health > before
    shown = before + (health - before) * smooth(age / (0.7 if healing else 0.12))
    ghost = shown if healing else health + (before - health) * (1.0 - smooth((age - 0.25) / 0.4))
    # The bar wears one of your colours per phase: right zone at full health, WASD when enraged.
    phase = max(0, min(3, int(math.ceil(shown)) - 1))
    col = zc[phase]
    rage = 0.30 * (0.5 + 0.5 * math.sin(u * 2.0 * math.pi * 2.4)) if 0.0 < shown <= 1.0 else 0.0
    dead = u - steps[-1][0]
    cells: List[Cell] = []
    for i in range(4):
        if dead > 0.0:                                              # one last flash, then it crumbles
            fall = 0.5 + 0.9 * rnd(k, 5, i)
            lvl = math.exp(-max(0.0, dead - fall) * 3.5) * (1.0 - smooth((u - 13.4) / 0.6))
            cells.append((zc[0], lvl * (0.35 + 0.65 * math.exp(-dead * 1.5)), 0.95 * math.exp(-dead * 2.2)))
            continue
        fill = max(0.0, min(1.0, shown - i))
        lost = max(0.0, min(1.0, ghost - i)) - fill
        intro = smooth((u - 0.2 - 0.3 * i) / 0.3)
        lvl = (0.05 + 0.75 * fill - rage * fill) * intro + 0.45 * lost
        white = 0.6 * lost
        if hit_at > 0.0:
            white += (0.35 if healing else 0.60) * math.exp(-age * 5.0) * fill
        cells.append((col, lvl, white))
    return cells


# -------------------------------------------------------------- Bomb Defuse

BOMB_CUTS = (3.0, 5.4, 7.6)
BOMB_END = 10.0


def bomb_order(k: int) -> List[int]:
    """The order the wires are cut in; the last one decides everything."""
    return sorted(range(4), key=lambda z: rnd(k, 1, z))


def bomb_defused(k: int) -> bool:
    return rnd(k, 2) < 0.6


def bomb_defuse(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    order = bomb_order(k)
    last = order[3]
    beat = (0.9 * u + 0.085 * u * u) % 1.0                          # the timer: 0.9 to 2.6 ticks a second
    tick = math.exp(-beat * 4.0)
    out = 1.0 - smooth((u - 12.4) / 0.6)
    cells: List[Cell] = []
    for i in range(4):
        if u < BOMB_END:
            lvl = smooth((u - 0.1 * i) / 0.3) * (0.30 + 0.45 * tick)
            white = 0.0
            if i != last:
                since = u - BOMB_CUTS[order.index(i)]
                if since > 0.0:                                     # snip: a spark, then dark
                    lvl, white = 0.02 + 0.95 * math.exp(-since * 6.0), 0.9 * math.exp(-since * 6.0)
            elif u > BOMB_END - 0.6:                                # the last wire: everything holds its breath
                lvl += (0.12 - lvl) * smooth((u - BOMB_END + 0.6) / 0.15)
            cells.append((zc[i], lvl, white))
            continue
        since = u - BOMB_END - (0.35 if bomb_defused(k) else 0.09) * abs(i - last)
        rest = 0.12 if i == last else 0.02
        if since <= 0.0:
            cells.append((zc[i], rest, 0.0))
        elif bomb_defused(k):                                       # safe: your colours come back, slowly
            cells.append((zc[i], (rest + (0.80 - rest) * smooth(since / 0.7)) * out, 0.0))
        else:                                                       # wrong wire
            rumble = 0.75 + 0.25 * math.sin(since * 15.0 + i * 2.0)
            burst = smooth(since / 0.08)
            lvl = (0.05 + 0.95 * math.exp(-max(0.0, since - 0.35) * 1.5) * (rumble if since > 0.35 else 1.0))
            cells.append((mix(zc[i], zc[last], math.exp(-since)), (rest + (lvl - rest) * burst) * out,
                          math.exp(-since * 1.8) * burst))
    return cells


# ----------------------------------------------------------------- Detected

DETECTED_PEAK = 8.6


def detected_caught(k: int) -> bool:
    return rnd(k, 1) < 0.4


def suspicion(k: int, u: float) -> float:
    """How suspicious the guards are, 0 (nobody noticed) to 4 (all zones: full alarm)."""
    scare = 1.0 + 0.9 * rnd(k, 2)
    s = scare * smooth((u - 1.6) / 1.0) * (1.0 - 0.85 * smooth((u - 3.4) / 1.2))
    top = 4.0 if detected_caught(k) else 2.7 + 0.8 * rnd(k, 3)
    s += (top - s) * smooth((u - 5.2) / (DETECTED_PEAK - 5.2))
    if not detected_caught(k):
        s *= 1.0 - smooth((u - 9.4) / 2.2)
    return s


def detected(k: int, u: float, zc: Sequence[Colour]) -> List[Cell]:
    s = suspicion(k, u)
    alarm = u - DETECTED_PEAK if detected_caught(k) else -1.0
    # A guard's torch drifts over the dark zones until somebody is caught.
    torch = 1.5 - 2.3 * math.cos(u * 2.0 * math.pi / DETECTED_ROUND * 3.0)
    edge = smooth(u / 0.5) * (1.0 - smooth((u - 13.4) / 0.6))
    cells: List[Cell] = []
    for i in range(4):
        if alarm > 0.0:
            pulse = 0.5 + 0.5 * math.cos(alarm * 2.0 * math.pi * 1.8)
            hush = 1.0 - smooth((u - 12.4) / 0.5)
            cells.append((zc[3], (0.10 + 0.90 * pulse) * hush * edge, 0.8 * math.exp(-alarm * 3.0)))
            continue
        fill = smooth(s - i)
        # The newest zone trembles while the guards make up their minds.
        if 0.0 < s - i < 1.0:
            fill *= 0.80 + 0.20 * math.sin(u * 14.0)
        beam = 0.16 * math.exp(-((i - torch) ** 2) * 1.6) * (1.0 - fill)
        cells.append((mix(zc[i], (190, 215, 255), 0.7 if beam > fill else 0.0), (0.03 + 0.80 * fill + beam) * edge, 0.0))
    return cells


# ----------------------------------------------------------------- Last Mag

class Magazines:
    """Last Mag: every zone holds 12 rounds and each key press in it fires one. An empty zone goes
    dark, then reloads in three clicks. A half-used one is topped up when you stop shooting."""

    def __init__(self) -> None:
        self.rounds = [MAG_SIZE] * 4
        self.shot_at = [-100.0] * 4
        self.reload_at = [-1.0] * 4          # when the running reload began, or -1
        self.ready_at = [-100.0] * 4         # when the last reload finished

    def fire(self, zone: int, now: float, speed: float = 1.0) -> None:
        self.update(now, speed)
        if self.rounds[zone] <= 0:
            return                            # click: empty, and already reloading
        self.reload_at[zone] = -1.0           # shooting interrupts a top-up
        self.rounds[zone] -= 1
        self.shot_at[zone] = now
        if self.rounds[zone] == 0:
            self.reload_at[zone] = now

    def update(self, now: float, speed: float = 1.0) -> None:
        for z in range(4):
            if self.reload_at[z] < 0.0 and self.rounds[z] < MAG_SIZE and now - self.shot_at[z] >= TOP_UP_S / speed:
                self.reload_at[z] = self.shot_at[z] + TOP_UP_S / speed
            if self.reload_at[z] >= 0.0 and now - self.reload_at[z] >= RELOAD_S / speed:
                self.ready_at[z] = self.reload_at[z] + RELOAD_S / speed
                self.rounds[z] = MAG_SIZE
                self.reload_at[z] = -1.0

    def busy(self) -> bool:
        """True while a zone still has to reload, so the loop keeps running for it."""
        return any(r < MAG_SIZE for r in self.rounds)

    def frame(self, now: float, zc: Sequence[Colour], speed: float = 1.0) -> List[Cell]:
        self.update(now, speed)
        cells: List[Cell] = []
        for z in range(4):
            left = self.rounds[z] / MAG_SIZE
            lvl = 0.12 + 0.73 * left if self.rounds[z] else 0.0
            if self.reload_at[z] >= 0.0:
                x = (now - self.reload_at[z]) * speed / RELOAD_S
                clicks = int(max(0.0, x - 0.25) / 0.25)             # dark first, then three clicks
                lvl = max(lvl, 0.22 * clicks)
            flash = math.exp(-(now - self.shot_at[z]) * 7.0)
            ready = math.exp(-(now - self.ready_at[z]) * 4.0)
            lvl = max(lvl, flash, lvl + 0.15 * ready)
            cells.append((zc[z], lvl, max(0.75 * flash, 0.55 * ready)))
        return cells
