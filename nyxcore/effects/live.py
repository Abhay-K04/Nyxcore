"""
What the signature effects in signature.py and the exclusive effects in exclusives.py share.

A live effect is a small object that keeps its own clock and state. The key thread queues presses
with press(), and the render thread calls frame() once per frame. All state changes happen in
frame(), so no locks are needed.

A frame is four (colour, level, white) cells, as in showpieces.py. OMEN's helper reads colours
only 7-8 times a second, so nothing that matters at 1.0x is shorter than about 0.15 s.
"""

from collections import deque
import math
from typing import Deque, List, Optional, Sequence, Tuple

from .showpieces import WHITE, Cell, Colour, mix, rnd, smooth  # noqa: F401  (shared with the effect modules)

LONG_AGO = -99.0


def decay(since: float, rate: float) -> float:
    """1 at the moment something happens, fading after it; 0 before it."""
    return math.exp(-since * rate) if since >= 0.0 else 0.0


class LiveEffect:
    def __init__(self, seed: int = 0):
        self.seed = seed
        self.t = 0.0                                  # seconds played, at the set speed
        self.zc: Sequence[Colour] = (WHITE,) * 4      # the profile's colours (signature effects only)
        self.last_press = LONG_AGO                    # on the effect's own clock
        self._last: Optional[float] = None
        self._queue: Deque[int] = deque(maxlen=32)

    def press(self, zone: int):
        self._queue.append(zone)

    def frame(self, now: float, speed: float = 1.0) -> List[Cell]:
        dt = 0.0 if self._last is None else max(0.0, min(0.25, now - self._last)) * speed
        self._last = now
        self.t += dt
        while self._queue:
            self.last_press = self.t
            self.on_press(self._queue.popleft())
        return self.draw(dt)

    def on_press(self, zone: int):
        pass

    def draw(self, dt: float) -> List[Cell]:
        raise NotImplementedError


def lights(*sources: Tuple[Colour, float]) -> Cell:
    """Add coloured lights together like real LEDs, so colours stay vivid where they meet."""
    total = [0.0, 0.0, 0.0]
    for colour, amount in sources:
        if amount > 0.0:
            for j in range(3):
                total[j] += colour[j] * amount
    return (tuple(int(min(255.0, v)) for v in total), 1.0, 0.0)
