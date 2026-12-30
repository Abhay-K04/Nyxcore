"""
Signature effects: Shell Game, Metronomes, Chaos Pendulum, Crosstalk and Popcorn.

Free to use with any profile, and always in its four zone colours.
"""

import math
from math import cos, exp, pi, sin
from typing import List

from .live import LONG_AGO, LiveEffect, mix, rnd, smooth


class ShellGame(LiveEffect):
    """Cups and a ball. One zone shows the ball, the zones trade places in pairs, faster and faster,
    one cup lifts empty and the real one gives it away. The ball's cup shines very slightly throughout."""

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.order = [0, 1, 2, 3]                     # the colour on each zone
        self.ball = int(rnd(seed, 1) * 4)             # the colour that hides it
        self.round = 0
        self.since = 0.0
        self._plan()

    def _plan(self):
        r, at = self.seed + self.round, 1.6
        self.moves: List[tuple] = []                  # (start, length, front zone, back zone)
        for k in range(8):
            a = int(rnd(r, k, 1) * 4)
            b = (a + 1 + int(rnd(r, k, 2) * 3)) % 4
            length = 0.62 - 0.035 * k
            self.moves.append((at, length, a, b))
            at += length + 0.08
        self.end = at + 0.5

    def draw(self, dt):
        t, u = self.t, self.t - self.since
        if u > self.end + 3.2:
            self.round += 1
            self.since, u = t, 0.0
            self.ball = int(rnd(self.seed + self.round, 9) * 4)
            self._plan()
        o = self.order
        while self.moves and u >= self.moves[0][0] + self.moves[0][1]:
            _, _, a, b = self.moves.pop(0)
            o[a], o[b] = o[b], o[a]
        move = self.moves[0] if self.moves else None
        r = u - self.end
        home = o.index(self.ball)
        decoy = (home + 1 + int(rnd(self.seed + self.round, 7) * 3)) % 4
        cells = []
        for i in range(4):
            col = self.zc[o[i]]
            lvl = 0.68 + 0.03 * sin(t * 2.0 + i)
            white = 0.1 if o[i] == self.ball else 0.0
            if u < 1.4 and i == home:                                    # here is the ball
                p = smooth(u / 0.12) * (1.0 - smooth((u - 1.0) / 0.35))
                white = max(white, 0.85 * p)
                lvl += (1.0 - lvl) * p
            if move and u >= move[0] and i in move[2:]:                  # one cup passes in front of the other
                x, front = (u - move[0]) / move[1], i == move[2]
                arc = sin(pi * x)
                col = mix(col, self.zc[o[move[3] if front else move[2]]], smooth(x))
                lvl += (0.3 if front else -0.36) * arc
                white = 0.2 * arc if front else 0.0
            if 0.0 < r < 0.9 and i == decoy:                             # empty
                lvl = 0.68 - 0.42 * sin(pi * r / 0.9)
            if r >= 1.0:                                                 # there it is
                s = r - 1.0 - 0.15 * abs(i - home)
                if s > 0.0:
                    f = exp(-s * (1.5 if i == home else 4.0))
                    white = max(white, (0.95 if i == home else 0.5) * f)
                    lvl += (1.0 - lvl) * f
            cells.append((col, min(1.0, lvl), white))
        return cells


class Metronomes(LiveEffect):
    """Four metronomes on a shared shelf. Each tick nudges the shelf, so they pull each other into step
    (the Kuramoto model), strike as one for a while, and are knocked apart again."""

    PACE = (1.02, 1.12, 1.07, 1.18)

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.th = [rnd(seed, i, 1) for i in range(4)]
        self.since = 0.0
        self.held = 0.0
        self.unison = 0.0

    def scatter(self):
        self.since, self.held = self.t, 0.0
        self.th = [(x + 0.13 + 0.25 * i) % 1.0 for i, x in enumerate(self.th)]

    def draw(self, dt):
        turn = 2.0 * pi
        pull = min(1.1, (self.t - self.since) * 0.075)
        sx = sum(cos(turn * x) for x in self.th) / 4.0
        sy = sum(sin(turn * x) for x in self.th) / 4.0
        r, mean = math.hypot(sx, sy), math.atan2(sy, sx)                 # r = 1 when all are in step
        self.th = [(x + dt * (self.PACE[i] * 0.95 + pull * r * sin(mean - turn * x) / turn * 4.0) + 1.0) % 1.0
                   for i, x in enumerate(self.th)]
        self.unison = smooth((r - 0.9) / 0.09)
        if r > 0.985:
            self.held += dt
        if self.held > 5.0:
            self.scatter()
        cells = []
        for i in range(4):
            p = self.th[i]
            arm = 0.5 + 0.5 * cos(turn * p)
            cells.append((mix(self.zc[i], self.zc[(i + 1) % 4], 0.35 * (1.0 - arm) * (1.0 - self.unison)),
                          0.34 + 0.3 * arm + 0.36 * exp(-p * 5.0), (0.35 + 0.5 * self.unison) * exp(-p * 7.0)))
        return cells


class ChaosPendulum(LiveEffect):
    """The tip of a double pendulum, worked out with the real physics, so its path never repeats.
    Fast swings burn white and leave a trail of mixed colour. It is dropped again every 24 s."""

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.glow = [0.0] * 4
        self.drops = -1
        self._drop()

    def _drop(self):
        self.drops += 1
        self.y = (2.2 + rnd(self.seed, self.drops, 1), 1.9 + 1.2 * rnd(self.seed, self.drops, 2), 0.0, 0.0)
        self.since = self.t

    @staticmethod
    def _slope(y):
        a, b, p, q = y                                # two angles and how fast they turn
        g, d = 9.8, a - b
        den = 3.0 - cos(2.0 * d)
        return (p, q,
                (-g * 3.0 * sin(a) - g * sin(a - 2.0 * b) - 2.0 * sin(d) * (q * q + p * p * cos(d))) / den,
                2.0 * sin(d) * (2.0 * p * p + 2.0 * g * cos(a) + q * q * cos(d)) / den)

    def draw(self, dt):
        if self.t - self.since > 24.0:
            self._drop()
        steps = max(1, math.ceil(dt * 0.85 / 0.006))
        h = dt * 0.85 / steps

        def ahead(y, k, s):
            return tuple(v + k[j] * s for j, v in enumerate(y))

        for _ in range(steps):                                           # Runge-Kutta
            y = self.y
            k1 = self._slope(y)
            k2 = self._slope(ahead(y, k1, h / 2.0))
            k3 = self._slope(ahead(y, k2, h / 2.0))
            k4 = self._slope(ahead(y, k3, h))
            self.y = tuple(v + h / 6.0 * (k1[j] + 2.0 * k2[j] + 2.0 * k3[j] + k4[j]) for j, v in enumerate(y))
        a, b, p, q = self.y
        tip = (sin(a) + sin(b) + 2.0) / 4.0 * 3.0
        arm = (sin(a) + 1.0) / 2.0 * 3.0
        fast = min(1.0, math.hypot(p * cos(a) + q * cos(b), p * sin(a) + q * sin(b)) / 9.0)
        near = self.zc[max(0, min(3, int(arm + 0.5)))]
        cells = []
        for i in range(4):
            g = exp(-((i - tip) ** 2) * 2.6)
            self.glow[i] = max(g, self.glow[i] * exp(-dt * 2.2))
            cells.append((mix(self.zc[i], near, 0.45 * self.glow[i] * (1.0 - g)),
                          0.36 + 0.5 * self.glow[i] + 0.12 * exp(-((i - arm) ** 2) * 2.0), 0.75 * g * fast))
        return cells


class Crosstalk(LiveEffect):
    """The zones talk. One speaks in syllables while the others lean toward its colour, sometimes two
    talk over each other, and now and then they all laugh."""

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.turns = 0
        self.who, self.other = 1, -1
        self.start, self.till = 0.0, 1.6
        self.laugh = False
        self.mouth = [0.0] * 4

    def _next(self):
        self.turns += 1
        n = self.turns
        self.laugh = n % 6 == 5
        self.start = self.t + (0.35 if rnd(self.seed, n, 1) < 0.3 else 0.08)
        self.who = (self.who + 1 + int(rnd(self.seed, n, 2) * 3)) % 4
        self.other = (self.who + 1 + int(rnd(self.seed, n, 3) * 3)) % 4 if n % 6 == 3 else -1
        self.till = self.start + (2.4 if self.laugh else 2.6 if self.other >= 0 else 0.9 + 1.7 * rnd(self.seed, n, 4))

    def draw(self, dt):
        if self.t >= self.till:
            self._next()
        u = self.t - self.start
        on, step = u >= 0.0, int(u / 0.18)
        cells = []
        for i in range(4):
            say = 0.0
            if on and self.laugh:
                say = max(0.0, 1.0 - 0.3 * u / 2.4) * (1.0 if (step + (0 if i % 2 else 1)) % 2 else 0.15)
            elif on and (i == self.who or (i == self.other and u > 0.7)):
                r = rnd(self.seed + i, self.turns, step)
                say = 0.05 if r < 0.18 else 0.4 + 0.6 * r
            self.mouth[i] += (say - self.mouth[i]) * (1.0 - exp(-dt * 22.0))
            m = self.mouth[i]
            talks = i in (self.who, self.other) or self.laugh
            lean = 0.38 * smooth(u / 0.8) if on and not talks else 0.0
            cells.append((mix(self.zc[i], self.zc[self.who], lean),
                          (0.46 if talks else 0.42 + 0.05 * sin(self.t * 1.5 + i * 2.0)) + 0.54 * m, 0.55 * m * m))
        return cells


class Popcorn(LiveEffect):
    """The pan heats and rattles, then one pop, another, a wild rush and the last stragglers. Every pop
    bursts white and swaps two colours. Then the pan is tipped out for the next batch."""

    BATCH = 16.0

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.since = 0.0
        self.order = [0, 1, 2, 3]                     # the colour on each zone
        self.pop = [LONG_AGO] * 4
        self.tick = 0

    def draw(self, dt):
        t, u = self.t, self.t - self.since
        if u > self.BATCH:
            self.since, u = t, 0.0
        rate = 8.0 * exp(-((u - 8.5) ** 2) / 7.0)                        # pops a second
        k = int(t / 0.09)
        if k != self.tick and 2.5 < u < 13.6:
            self.tick = k
            if rnd(self.seed, k, 1) < rate * 0.09:
                z = int(rnd(self.seed, k, 2) * 4)
                if t - self.pop[z] > 0.17:
                    self.pop[z] = t
                    o = (z + 1 + int(rnd(self.seed, k, 3) * 3)) % 4
                    self.order[z], self.order[o] = self.order[o], self.order[z]
        heat = smooth(u / 7.0) * (1.0 - smooth((u - 12.0) / 2.0))
        cells = []
        for i in range(4):
            s = t - self.pop[i]
            bounce = 0.16 * exp(-s * 3.0) * abs(sin(s * 11.0))
            rattle = 0.13 * heat * rnd(self.seed + 5, i, int(t / 0.15))
            pour = u - 14.2 - 0.18 * i
            tipped = exp(-pour * 3.2) * smooth(pour / 0.06) if pour > 0.0 else 0.0
            f = max(exp(-s * 5.5), 0.8 * tipped)
            lvl = 0.46 + 0.14 * heat + rattle + bounce
            cells.append((self.zc[self.order[i]], min(1.0, lvl + (1.0 - lvl) * f), 0.9 * f))
        return cells
