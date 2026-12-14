"""
User-made effects for the Library tab.

A custom effect is a name, one of the built-in patterns (see CUSTOM_PATTERNS)
and 2-6 colours. They are kept in %APPDATA%/OmenFLUX/custom_effects.json.
"""

import json
import os
import re
import threading
from typing import Dict, List, Optional, Tuple

from .engine import CUSTOM_PATTERNS, EFFECT_ALIASES, EffectType

MAX_CUSTOM_EFFECTS = 64
_HEX_RE = re.compile(r"^#?([0-9a-fA-F]{6})$")


class CustomEffectError(ValueError):
    """A custom effect definition that cannot be saved; the message is shown to the user."""


def _builtin_names() -> set:
    names = {e.value.lower() for e in EffectType}
    names.update(a.lower() for a in EFFECT_ALIASES)
    return names


def _parse_color(value) -> Tuple[int, int, int]:
    if isinstance(value, str):
        m = _HEX_RE.match(value.strip())
        if not m:
            raise CustomEffectError(f"'{value}' is not a colour like #22D3EE.")
        h = m.group(1)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    if isinstance(value, (list, tuple)) and len(value) == 3:
        try:
            return tuple(max(0, min(255, int(v))) for v in value)  # type: ignore[return-value]
        except (TypeError, ValueError):
            pass
    raise CustomEffectError("Each colour must be a hex code or an [r, g, b] list.")


def validate_definition(data: dict) -> dict:
    """Return a clean definition, or raise CustomEffectError with a message for the user."""
    name = str(data.get("name", "")).strip()
    if not 0 < len(name) <= 32:
        raise CustomEffectError("Give the effect a name of up to 32 characters.")
    if any(ch in name for ch in '\\/:*?"<>|') or name.startswith("."):
        raise CustomEffectError('Names can\'t contain \\ / : * ? " < > |')
    if name.lower() in _builtin_names():
        raise CustomEffectError(f"'{name}' is already a built-in effect. Pick another name.")

    pattern = str(data.get("pattern", "")).lower()
    if pattern not in CUSTOM_PATTERNS:
        raise CustomEffectError("Pick one of the patterns.")

    raw_colors = data.get("colors") or []
    if not isinstance(raw_colors, list) or not 2 <= len(raw_colors) <= 6:
        raise CustomEffectError("Use between 2 and 6 colours.")
    colors = [list(_parse_color(c)) for c in raw_colors]

    try:
        speed = max(0.1, min(5.0, float(data.get("speed", 1.0))))
    except (TypeError, ValueError):
        speed = 1.0

    return {"name": name, "pattern": pattern, "colors": colors, "speed": round(speed, 2)}


class CustomEffectManager:
    """Loads and saves custom effects."""

    def __init__(self, path: Optional[str] = None):
        if path is None:
            appdata = os.getenv("APPDATA") or os.path.expanduser("~")
            path = os.path.join(appdata, "OmenFLUX", "custom_effects.json")
        self.path = path
        self._lock = threading.Lock()
        self._effects: Dict[str, dict] = {}
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                items = json.load(f)
        except Exception:
            return
        if not isinstance(items, list):
            return
        for item in items:
            try:
                clean = validate_definition(item)
            except CustomEffectError:
                continue
            self._effects[clean["name"].lower()] = clean

    def _write(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.list(), f, indent=2)
        os.replace(tmp, self.path)

    def list(self) -> List[dict]:
        return sorted((dict(e) for e in self._effects.values()), key=lambda e: e["name"].lower())

    def get(self, name: str) -> Optional[dict]:
        if not name:
            return None
        found = self._effects.get(str(name).strip().lower())
        return dict(found) if found else None

    def save(self, data: dict, replace: Optional[str] = None) -> dict:
        """Add or update an effect. `replace` is the old name when an effect is renamed."""
        clean = validate_definition(data)
        key = clean["name"].lower()
        with self._lock:
            old_key = (replace or "").strip().lower()
            if key not in self._effects and old_key not in self._effects and len(self._effects) >= MAX_CUSTOM_EFFECTS:
                raise CustomEffectError(f"You can keep up to {MAX_CUSTOM_EFFECTS} custom effects.")
            if old_key and old_key != key:
                self._effects.pop(old_key, None)
            self._effects[key] = clean
            self._write()
        return dict(clean)

    def delete(self, name: str) -> bool:
        with self._lock:
            removed = self._effects.pop(str(name).strip().lower(), None)
            if removed:
                self._write()
            return bool(removed)
