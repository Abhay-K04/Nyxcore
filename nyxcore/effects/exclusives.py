"""
Exclusive effects: Solar Duel, Toxin Strand, Maelstrom, Ascension and Rebirth.

Each belongs to one built-in profile, has its own fixed palette and answers to the keyboard. They
follow the first five exclusives: two or three signature colours, one idea that never stops moving,
and a big hit every few seconds.

WASD (zone 0) sits inside the left section (zone 1), so motion runs over three columns, left, middle
and right, and WASD is the heart of each scene rather than an edge.
"""

from math import cos, exp, floor, pi, sin

from .live import LONG_AGO, WHITE, LiveEffect, decay, lights, smooth

COLUMN = (0, 0, 1, 2)                                 # where each zone is, left to right


def bell(x: float, k: float) -> float:
    return exp(-x * x * k)


class Exclusive(LiveEffect):
    """Remembers the last press in each zone, and how hard you have been typing (heat 0..1)."""

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.hit = [LONG_AGO] * 4
        self.heat = 0.0
        self.phase = 0.0

    def on_press(self, zone):
        self.hit[zone] = self.t
        self.heat = min(1.0, self.heat + 0.09)

    def cool(self, dt):
        self.heat = max(0.0, self.heat - dt * 0.22)


class SolarDuel(Exclusive):
    """Twin Suns. An orange and a blue sun swing at each other, clash white in the middle, throw a pink
    shockwave to both sides and trade places. Keys throw flares, and typing speeds up the duel."""

    ORANGE, BLUE, VOID, FLARE = (255, 80, 0), (0, 85, 255), (38, 0, 95), (255, 40, 170)

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.met = LONG_AGO
        self.phase = pi / 2.0

    def draw(self, dt):
        self.cool(dt)
        t, was = self.t, sin(self.phase)
        self.phase += dt * (0.85 + 1.5 * self.heat) * (1.0 + 0.35 * cos(2.0 * self.phase))
        s = sin(self.phase)
        if was * s <= 0.0 and was != s and dt > 0.0:
            self.met = t
        u = t - self.met
        cells = []
        for i in range(4):
            x = COLUMN[i]
            a, b = bell(x - (1.0 - 1.12 * s), 2.6), bell(x - (1.0 + 1.12 * s), 2.6)
            orange = s > 0.0 if x == 1 else a > b                        # the middle is equally near both
            k = decay(t - self.hit[i], 4.5)
            core = max(a, b) ** 2 if i == 0 else 0.0
            flash = decay(u, 3.4) if x == 1 else 0.0
            ring = decay(u - 0.28 - (0.12 if i == 0 else 0.0), 3.0) if x != 1 else 0.0
            cells.append(lights(
                (self.VOID, (1.0 - min(1.0, max(a, b) * 1.1)) * (1.0 - ring) * (0.8 + 0.3 * sin(t * 2.0 + i * 1.9))),
                (self.ORANGE, a * (1.0 - flash)),
                (self.BLUE, 1.1 * b * (1.0 - 0.6 * min(1.0, a)) * (1.0 - flash)),
                ((60, 110, 20) if orange else (70, 150, 0), 0.8 * core),
                (WHITE, flash + 0.35 * ring), (self.FLARE, 1.1 * ring),
                ((255, 140, 0) if orange else (0, 140, 255), 0.9 * k), (WHITE, 0.4 * k ** 3)))
        return cells


class ToxinStrand(Exclusive):
    """Venom Helix. Lime and pink strands wind over deep purple, with WASD always on the opposite strand
    to the keys around it. Every 6 s a flash runs left to right and they trade places. A key press
    snaps its zone to the other strand for a moment."""

    LIME, PINK, DEEP = (120, 255, 0), (255, 0, 150), (60, 0, 150)

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.side = 1.0
        self.strand = [1.0] * 4                       # which way round each zone is, eased
        self.mutated = [0.0] * 4                      # until when a pressed zone stays flipped
        self.zip = 0.0

    def on_press(self, zone):
        super().on_press(zone)
        self.mutated[zone] = self.t + 0.6

    def draw(self, dt):
        self.cool(dt)
        t = self.t
        self.phase += dt * (1.7 + 2.4 * self.heat)
        if t - self.zip > 6.0:
            self.zip, self.side = t, -self.side
        cells = []
        for i in range(4):
            s = t - self.zip - (0.0 if i == 0 else 0.18 + 0.24 * COLUMN[i])
            want = self.side if s >= 0.0 or self.zip == 0.0 else -self.side
            if t < self.mutated[i]:
                want = -want
            self.strand[i] += (want - self.strand[i]) * (1.0 - exp(-dt * 16.0))
            h = sin(self.phase - COLUMN[i] * pi * 0.72 + (pi if i == 0 else 0.0)) * self.strand[i]
            amount = min(1.0, abs(h) * 1.5)
            z = decay(s, 3.0) if self.zip > 0.0 else 0.0
            k = decay(t - self.hit[i], 4.5)
            cells.append(lights(
                (self.DEEP, 0.95 * (1.0 - amount)), (self.LIME if h > 0.0 else self.PINK, amount * (1.0 - 0.8 * z)),
                ((215, 255, 120), z), ((190, 255, 0) if h > 0.0 else (255, 50, 190), 0.6 * k),
                (WHITE, 0.45 * k ** 3 + 0.3 * z * z)))
        return cells


class Maelstrom(Exclusive):
    """Leviathan's Wake. The sea drains away right to left, a red eye opens in WASD, blinks once and
    stares, and a wall of foam crashes in from the right. Typing brings it back sooner."""

    SEA, FOAM, EYE, TRENCH = (0, 120, 255), (190, 250, 255), (255, 0, 25), (12, 0, 70)
    CYCLE = 6.4

    def draw(self, dt):
        self.cool(dt)
        t = self.t
        p = self.phase = (self.phase + dt * (1.0 + 0.7 * self.heat)) % self.CYCLE
        cells = []
        for i in range(4):
            x = COLUMN[i]
            swell = 0.5 + 0.5 * sin(t * 2.6 + x * 1.7 + (0.7 if i == 0 else 0.0))
            drained = smooth((p - 0.1 - 0.5 * (2 - x) - (0.3 if i == 0 else 0.0)) / 0.55)
            since = p - 3.9 - 0.32 * (2 - x) - (0.22 if i == 0 else 0.0)  # since the wave reached this zone
            water = 1.0 if since >= 0.0 else 1.0 - drained
            foam = decay(since, 1.7)
            eye = 0.0
            if since < 0.0 and p > 1.5:
                opened = smooth((p - 1.7) / 0.5)
                if i == 0:
                    eye = opened * (0.12 if 2.75 < p < 2.93 else 1.0) * (0.85 + 0.15 * sin(t * 7.0))
                else:
                    eye = 0.16 * opened * (1.7, 0.7, 0.2)[x]             # its glow on the water
            k = decay(t - self.hit[i], 4.2)
            w = water * (1.0 - 0.75 * foam)
            cells.append(lights(
                (self.TRENCH, (1.0 - water * 0.8) * (1.0 - eye)), (self.SEA, w * (0.42 + 0.68 * swell)),
                ((0, 190, 120), 0.45 * w * (1.0 - swell)), (self.FOAM, 1.05 * foam), (self.EYE, 1.1 * eye),
                ((0, 235, 255), 0.8 * k), (WHITE, 0.6 * k * k)))
        return cells


class Ascension(Exclusive):
    """Celestial Throne. Gold rises at both ends of a royal blue keyboard and closes on the middle, the
    crown in WASD ignites, and blue rolls back out. Keys raise pillars of gold."""

    ROYAL, GOLD, IVORY, DUSK = (20, 10, 255), (255, 140, 0), (255, 235, 190), (95, 0, 230)
    CYCLE = 5.6
    ON = (2.6, 0.4, 1.7, 0.4)                         # when gold reaches each zone, and when it leaves
    OFF = (4.9, 3.75, 3.3, 3.75)

    def draw(self, dt):
        self.cool(dt)
        t = self.t
        p = self.phase = (self.phase + dt * (1.0 + 0.8 * self.heat)) % self.CYCLE
        cells = []
        for i in range(4):
            since = p - self.ON[i]
            sheen = 0.5 + 0.5 * sin(t * 2.6 - abs(COLUMN[i] - 1) * 1.8)
            gold = smooth(since / (0.12 if i == 0 else 0.6)) * (1.0 - smooth((p - self.OFF[i]) / 0.55))
            crown = decay(p - 2.6, 1.3) if i == 0 else 0.75 * decay(p - 2.6, 3.2)
            edge = 0.55 * decay(p - self.OFF[i], 3.2) if p > self.OFF[i] else 0.0
            rise = 0.35 * decay(since - 0.35, 3.5) if since > 0.0 and i else 0.0
            k = decay(t - self.hit[i], 4.0)
            blue = (1.0 - min(1.0, gold * 1.25)) * (1.0 - 0.8 * k)
            cells.append(lights(
                (self.ROYAL, blue * (0.35 + 0.7 * sheen)), (self.DUSK, 0.45 * blue * (1.0 - sheen)),
                (self.GOLD, gold * (0.84 + 0.12 * sin(t * 6.0 + i * 2.0)) * (1.0 - 0.3 * crown)),
                (self.IVORY, crown + edge + rise), (self.GOLD, 0.9 * k), (self.IVORY, 0.7 * k * k)))
        return cells


class Rebirth(Exclusive):
    """Phoenix Ascendant. The body flares in the middle, fire runs out into both wings and WASD flashes
    last. Typing evolves the flames: scarlet, golden, azure, ultraviolet. Left alone, every sixth
    wingbeat is azure."""

    FORMS = (                                         # embers, flame, tips
        ((120, 0, 8), (255, 42, 0), (255, 185, 25)),
        ((150, 45, 0), (255, 135, 0), (255, 240, 150)),
        ((0, 18, 165), (0, 105, 255), (150, 235, 255)),
        ((65, 0, 175), (200, 0, 255), (255, 170, 255)),
    )
    BEAT_AT = (0.36, 0.2, 0.02, 0.2)                  # when the wingbeat reaches each zone
    BIRTH_AT = (0.32, 0.18, 0.0, 0.18)

    def __init__(self, seed: int = 0):
        super().__init__(seed)
        self.form = 0
        self.level = 0.0                              # whole numbers are forms
        self.born = LONG_AGO

    def on_press(self, zone):
        self.hit[zone] = self.t
        self.level = min(3.6, self.level + 0.13)

    def draw(self, dt):
        t, quiet = self.t, self.t - self.last_press
        if quiet > 1.2:
            self.level = max(0.0, self.level - dt * 0.5)
        self.phase += dt * (1.0 + 0.28 * self.level) / 2.2
        beat = self.phase % 1.0
        form = min(3, 2 if quiet > 5.0 and floor(self.phase) % 6 == 5 else floor(self.level))
        if form != self.form:
            if form > self.form:
                self.born = t
            self.form = form
        ember, flame, tips = self.FORMS[form]
        cells = []
        for i in range(4):
            q = (beat - self.BEAT_AT[i]) % 1.0
            opened = smooth(q / 0.1) * (1.0 - smooth((q - 0.3) / 0.34))
            tip = smooth(q / 0.05) * exp(-q * (5.0 if i == 0 else 8.0))
            flicker = 0.88 + 0.08 * sin(t * 7.3 + i * 2.4) + 0.05 * sin(t * 11.7 - i * 1.7)
            k = decay(t - self.hit[i], 5.0)
            z = decay(t - self.born - self.BIRTH_AT[i], 2.6)
            cells.append(lights(
                (ember, 1.0 - 0.7 * opened), (flame, flicker * (0.3 + 0.7 * opened if i == 2 else 0.95 * opened)),
                (tips, 0.95 * tip), (tips, 0.85 * k + z), (WHITE, 0.35 * k * k + 0.7 * z * z)))
        return cells
