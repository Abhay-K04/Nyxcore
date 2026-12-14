"""
Recently used effects and profiles for the Studio tab.

The Studio shows a fixed number of slots (14 effects, 20 profiles). They start
as the original defaults. When you use something that isn't in a slot, it takes
the slot of the least recently used item, so the other cards stay where they are.
"""

from typing import Callable, Iterable, List, Optional

RECENCY_LIMIT = 60


class RecentSlots:
    def __init__(
        self,
        state_mgr,
        slots_key: str,
        recency_key: str,
        size: int,
        defaults: Callable[[], List[str]],
        exists: Callable[[str], Optional[str]],
    ):
        """`exists(name)` returns the item's canonical name, or None when it no longer exists."""
        self.state_mgr = state_mgr
        self.slots_key = slots_key
        self.recency_key = recency_key
        self.size = size
        self.defaults = defaults
        self.exists = exists

    def _recency(self) -> List[str]:
        raw = self.state_mgr.state.get(self.recency_key) or []
        return [n for n in raw if isinstance(n, str)]

    def slots(self) -> List[str]:
        """The current Studio list: valid saved slots, topped up from recent items, then defaults."""
        out: List[str] = []
        seen = set()

        def add(names: Iterable[str]):
            for n in names:
                if len(out) >= self.size:
                    return
                canon = self.exists(n) if isinstance(n, str) else None
                if canon and canon.lower() not in seen:
                    seen.add(canon.lower())
                    out.append(canon)

        stored = self.state_mgr.state.get(self.slots_key) or []
        if stored:
            # A slot was freed (deleted item): refill it from recent items first.
            add(stored)
            add(self._recency())
            add(self.defaults())
        else:
            # Nothing saved yet: start from the defaults, in their usual order.
            add(self.defaults())
            add(self._recency())
        return out

    def use(self, name: str) -> None:
        """Record that `name` was just used."""
        canon = self.exists(name)
        if not canon:
            return
        recency = [n for n in self._recency() if n.lower() != canon.lower()]
        recency.insert(0, canon)
        recency = recency[:RECENCY_LIMIT]
        self.state_mgr.state[self.recency_key] = recency

        slots = self.slots()
        if canon.lower() not in (s.lower() for s in slots):
            if len(slots) < self.size:
                slots.append(canon)
            else:
                rank = {n.lower(): i for i, n in enumerate(recency)}
                never = len(recency) + 1
                # Least recently used goes; among never-used ones, the last card goes first.
                victim = max(range(len(slots)), key=lambda i: (rank.get(slots[i].lower(), never), i))
                slots[victim] = canon
        self.state_mgr.save_state({self.slots_key: slots, self.recency_key: recency})

    def rename(self, old: str, new: str) -> None:
        old_l = old.lower()
        slots = [new if s.lower() == old_l else s for s in (self.state_mgr.state.get(self.slots_key) or [])]
        recency = [new if s.lower() == old_l else s for s in self._recency()]
        self.state_mgr.save_state({self.slots_key: slots, self.recency_key: recency})

    def forget(self, name: str) -> None:
        name_l = name.lower()
        slots = [s for s in (self.state_mgr.state.get(self.slots_key) or []) if s.lower() != name_l]
        recency = [s for s in self._recency() if s.lower() != name_l]
        self.state_mgr.save_state({self.slots_key: slots, self.recency_key: recency})
