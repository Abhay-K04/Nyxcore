"""
Profile storage and preset management for NYXCORE.
Persists lighting profiles as JSON in %APPDATA%/OmenGlow/profiles/.
Provides 20 distinct, unique aesthetic presets non-overlapping with procedural effects.
"""

import json
import os
from typing import Dict, List, Optional, Tuple

from ..effects.engine import EXCLUSIVE_EFFECT_NAMES, RETIRED_EFFECTS


class Profile:
    def __init__(
        self,
        name: str,
        effect: str = "Static",
        speed: float = 1.0,
        brightness: float = 1.0,
        zone_colors: Optional[List[Tuple[int, int, int]]] = None,
    ):
        self.name = name
        self.effect = effect
        self.speed = speed
        self.brightness = brightness
        self.zone_colors = zone_colors or [
            (255, 0, 80),
            (0, 200, 255),
            (140, 0, 255),
            (0, 255, 170),
        ]

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "effect": self.effect,
            "speed": self.speed,
            "brightness": self.brightness,
            "zone_colors": [list(c) for c in self.zone_colors],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        colors = [tuple(c) for c in data.get("zone_colors", [])]
        while len(colors) < 4:
            colors.append((255, 255, 255))
        return cls(
            name=data.get("name", "Custom"),
            effect=data.get("effect", "Static"),
            speed=float(data.get("speed", 1.0)),
            brightness=float(data.get("brightness", 1.0)),
            zone_colors=colors[:4],
        )


# 20 Distinct, Thematic Presets non-overlapping with the 14 procedural effects
# (keeping only iconic 'OMEN Crimson' and 'Cyberpunk 2077' as requested)
DEFAULT_PRESETS: List[Profile] = [
    Profile(
        name="Apex Vanguard",
        effect="Apex Overdrive",  # Exclusive dynamic kinetic combo engine (only on Apex Vanguard)
        speed=1.0,
        brightness=1.0,
        zone_colors=[
            (255, 215, 0),   # Zone 0 (WASD): Radiant Solar Amber-Gold Reactor
            (225, 0, 190),   # Zone 1 (Left non-WASD): Neon Electro-Violet
            (0, 240, 255),   # Zone 2 (Center): Electric Cyber Cyan
            (255, 35, 85),   # Zone 3 (Right / Nav): Blazing Plasma Coral
        ],
    ),
    Profile(
        name="Sakura Blossom",
        effect="Breathing",
        speed=0.8,
        brightness=1.0,
        zone_colors=[
            (255, 175, 205), # Zone 0 (WASD): Soft Rose Petal Pink
            (255, 235, 242), # Zone 1 (Left non-WASD): Pale Blush White
            (215, 185, 255), # Zone 2 (Center): Pastel Wisteria Lavender
            (175, 235, 250), # Zone 3 (Right / Nav): Misty Spring Azure
        ],
    ),
    Profile(
        name="Quantum Prism",
        effect="Prismatic Aurora",
        speed=1.0,
        brightness=1.0,
        zone_colors=[
            (145, 255, 215), # Zone 0 (WASD): Luminous Mint Tint
            (245, 165, 255), # Zone 1 (Left non-WASD): Holographic Lilac
            (155, 225, 255), # Zone 2 (Center): Crystal Ice Blue
            (255, 225, 165), # Zone 3 (Right / Nav): Champagne Sunlight
        ],
    ),
    Profile(
        name="OMEN Crimson",
        effect="Breathing",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(255, 0, 30), (255, 15, 0), (200, 0, 20), (255, 0, 50)],
    ),
    Profile(
        name="Cyberpunk 2077",
        effect="Color Wave",
        speed=1.2,
        brightness=1.0,
        zone_colors=[(255, 0, 110), (0, 240, 255), (255, 220, 0), (140, 0, 255)],
    ),
    Profile(
        name="Abyssal Trench",
        effect="Plasma Pulse",
        speed=0.9,
        brightness=1.0,
        zone_colors=[(0, 180, 255), (0, 80, 220), (0, 240, 180), (0, 40, 160)],
    ),
    Profile(
        name="Inferno Forge",
        effect="Solar Flare",
        speed=1.2,
        brightness=1.0,
        zone_colors=[(255, 20, 0), (255, 90, 0), (255, 170, 0), (200, 10, 0)],
    ),
    Profile(
        name="Glacial Tundra",
        effect="Breathing",
        speed=0.8,
        brightness=1.0,
        zone_colors=[(220, 245, 255), (0, 200, 255), (80, 160, 255), (180, 230, 255)],
    ),
    Profile(
        name="Acid Wasteland",
        effect="Color Wave",
        speed=1.3,
        brightness=1.0,
        zone_colors=[(160, 255, 0), (80, 255, 20), (220, 255, 0), (30, 220, 40)],
    ),
    Profile(
        name="Synthwave 1984",
        effect="Spectrum Cycle",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(255, 20, 147), (138, 43, 226), (255, 140, 0), (0, 255, 240)],
    ),
    Profile(
        name="Event Horizon",
        effect="Cosmic Starlight",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(20, 0, 70), (90, 0, 180), (0, 180, 255), (130, 0, 255)],
    ),
    Profile(
        name="Bioluminescence",
        effect="Breathing",
        speed=0.9,
        brightness=1.0,
        zone_colors=[(0, 255, 160), (0, 220, 255), (100, 255, 80), (0, 190, 210)],
    ),
    Profile(
        name="Valkyrie Flight",
        effect="Color Wave",
        speed=1.1,
        brightness=1.0,
        zone_colors=[(255, 200, 80), (0, 220, 230), (230, 180, 50), (80, 200, 255)],
    ),
    Profile(
        name="Hyperdrive Jump",
        effect="Binary Cascade",
        speed=1.5,
        brightness=1.0,
        zone_colors=[(255, 255, 255), (0, 230, 255), (0, 140, 255), (180, 100, 255)],
    ),
    Profile(
        name="Wrong Wire",
        effect="Bomb Defuse",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(255, 30, 0), (255, 120, 0), (0, 200, 255), (0, 255, 120)],
    ),
    # Keystroke presets: they react to what you type.
    Profile(
        name="Trigger Discipline",
        effect="Last Mag",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(255, 110, 0), (255, 60, 0), (255, 150, 20), (0, 200, 255)],
    ),
    Profile(
        name="Sonar Ping",
        effect="Shockwave",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(0, 255, 200), (0, 200, 255), (0, 150, 255), (0, 255, 140)],
    ),
    Profile(
        name="Speed Demon",
        effect="Typing Heat",
        speed=1.0,
        brightness=1.0,
        zone_colors=[(255, 60, 0), (255, 140, 0), (255, 200, 0), (255, 30, 0)],
    ),
    Profile(
        name="Daylight",
        effect="Static",
        speed=1.0,
        brightness=0.9,
        zone_colors=[(255, 236, 210), (255, 236, 210), (255, 236, 210), (255, 236, 210)],
    ),
    Profile(
        name="Stealth (Blackout)",
        effect="Static",
        speed=1.0,
        brightness=0.0,
        zone_colors=[(0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0)],
    ),
]

LEGACY_DUPLICATES = [
    "Fire & Embers.json",
    "Fire  Embers.json",
    "Northern Lights.json",
    "Knight Rider.json",
    "Starfield Twinkle.json",
    "Rainbow Cycle.json",
    "Tokyo Cyber Glitch.json",
    "Emergency Strobe.json",
    "Reactive Typing.json",
    "Deep Ocean Abyss.json",
    "Matrix Green.json",
    "Ice Blizzard.json",
    "Toxic Biohazard.json",
    "Vaporwave Sunset.json",
    "Stealth Off.json",
]


# Extra presets that show off the Library effects. They live on the Library tab;
# the Studio tab keeps the original 20 so its grid still fits without scrolling.
LIBRARY_PRESETS: List[Profile] = [
    Profile("Retro Lava", "Lava Lamp", 0.7, 1.0,
            [(255, 60, 0), (255, 0, 120), (255, 170, 0), (190, 0, 255)]),
    Profile("Last One Standing", "Final Circle", 1.0, 1.0,
            [(0, 255, 140), (0, 170, 255), (150, 50, 255), (255, 140, 0)]),
    Profile("Storm Chaser", "Thunderstorm", 1.0, 1.0,
            [(40, 50, 110), (70, 60, 140), (30, 40, 90), (90, 80, 170)]),
    Profile("Ghost Protocol", "Detected", 1.0, 1.0,
            [(0, 220, 190), (255, 210, 0), (255, 100, 0), (255, 0, 20)]),
    Profile("Legendary Pull", "Loot Drop", 1.0, 1.0,
            [(150, 165, 180), (0, 110, 255), (170, 0, 255), (255, 165, 0)]),
    Profile("Yin & Yang", "Dual Tone", 0.8, 1.0,
            [(255, 255, 255), (255, 255, 255), (80, 0, 255), (80, 0, 255)]),
    Profile("Final Boss", "Boss Fight", 1.0, 1.0,
            [(255, 0, 20), (255, 90, 0), (200, 0, 255), (80, 40, 255)]),
    Profile("Big Bang", "Center Burst", 1.0, 1.0,
            [(255, 80, 0), (255, 255, 255), (255, 255, 255), (255, 80, 0)]),
    Profile("OMEN Signal", "Morse Code", 1.0, 1.0,
            [(255, 0, 30), (255, 0, 30), (255, 0, 30), (255, 0, 30)]),
    Profile("Royal Velvet", "Plasma Pulse", 0.8, 1.0,
            [(120, 0, 220), (255, 190, 40), (150, 0, 200), (255, 170, 30)]),
    # Kick on WASD, clap on the left, snare in the middle, hi-hats on the right.
    Profile("Bass Drop", "Beat Sequencer", 1.0, 1.0,
            [(255, 0, 70), (255, 150, 0), (120, 40, 255), (0, 230, 255)]),
]

# Exclusive presets: like Apex Vanguard, each runs a signature effect with its own colours
# that no other profile can use. Shown in the Library (and on Studio once you load one).
EXCLUSIVE_PRESETS: List[Profile] = [
    Profile("Phantom Eclipse", "Eclipse Protocol", 1.0, 1.0,
            [(110, 0, 255), (255, 226, 170), (22, 0, 54), (255, 0, 170)]),
    Profile("Dimension Rift", "Rift Engine", 1.0, 1.0,
            [(0, 255, 190), (205, 160, 255), (255, 0, 60), (0, 255, 190)]),
    Profile("Dragon's Breath", "Dragonfire", 1.0, 1.0,
            [(6, 34, 20), (0, 255, 110), (255, 190, 0), (255, 255, 230)]),
    Profile("Zone Hunter", "Target Lock", 1.0, 1.0,
            [(0, 200, 255), (0, 255, 120), (170, 0, 255), (255, 190, 0)]),
]
LIBRARY_PRESETS = LIBRARY_PRESETS + EXCLUSIVE_PRESETS
# Every profile that owns an exclusive effect (Apex Vanguard included).
EXCLUSIVE_PRESET_NAMES = {"Apex Vanguard"} | {p.name for p in EXCLUSIVE_PRESETS}

BUILTIN_PRESET_NAMES = {p.name for p in DEFAULT_PRESETS}
LIBRARY_PRESET_NAMES = {p.name for p in LIBRARY_PRESETS}

# Presets removed because they looked like another preset under a different name
# (or used an effect that was merged away). Their files are cleared at launch.
RETIRED_PRESETS = [
    "Neon Tokyo", "Solar Corona", "Blood Moon", "Ghost Recon",
    "Coral Reef", "Midnight Lagoon", "Cozy Cabin", "Pride Parade", "Halley's Comet", "Toxic Rave",
]

# Built-ins replaced by a new one: old definition -> its replacement. The file is cleared only while
# it is still exactly the old built-in, so a profile you save under a freed-up name is never touched.
REPLACED_PRESETS: List[Tuple[Profile, str]] = [
    (Profile("Chroma Symphony", "Heartbeat", 1.2, 1.0,
             [(255, 0, 90), (0, 210, 255), (160, 0, 255), (0, 255, 180)]), "Wrong Wire"),
    (Profile("Chroma Symphony", "Audio Pulse (Ambient)", 1.2, 1.0,      # its first release
             [(255, 0, 90), (0, 210, 255), (160, 0, 255), (0, 255, 180)]), "Wrong Wire"),
    (Profile("Typewriter", "Key Heatmap", 1.0, 1.0,
             [(255, 170, 60), (255, 140, 40), (255, 190, 90), (255, 120, 30)]), "Trigger Discipline"),
    (Profile("Night Patrol", "Police Lights", 1.0, 1.0,
             [(255, 0, 20), (255, 0, 20), (0, 60, 255), (0, 60, 255)]), "Last One Standing"),
    (Profile("Golden Hour", "Sunrise Drift", 0.8, 1.0,
             [(255, 120, 40), (255, 180, 60), (255, 80, 90), (120, 60, 200)]), "Ghost Protocol"),
    (Profile("Vegas Strip", "Neon Sign", 1.0, 1.0,
             [(255, 0, 150), (0, 255, 220), (255, 230, 0), (140, 0, 255)]), "Legendary Pull"),
    (Profile("Mood Ring", "Chameleon", 1.0, 1.0,
             [(255, 0, 120), (255, 140, 0), (0, 200, 255), (140, 0, 255)]), "Final Boss"),
]


class ProfileManager:
    """Manages profile loading, saving, listing, and default presets."""

    def __init__(self, profiles_dir: Optional[str] = None):
        if profiles_dir:
            self.profiles_dir = profiles_dir
        else:
            appdata = os.getenv("APPDATA") or os.path.expanduser("~")
            self.profiles_dir = os.path.join(appdata, "OmenGlow", "profiles")

        os.makedirs(self.profiles_dir, exist_ok=True)
        self.ensure_default_presets()

    def ensure_default_presets(self):
        """Clean up legacy duplicate presets and ensure all modern curated presets exist."""
        # 1. Remove legacy duplicate-named profiles that clash with effects deck
        for legacy_file in LEGACY_DUPLICATES:
            fp = os.path.join(self.profiles_dir, legacy_file)
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception:
                    pass

        # 1b. Remove retired look-alike presets
        for name in RETIRED_PRESETS:
            fp = os.path.join(self.profiles_dir, f"{name}.json")
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except Exception:
                    pass

        # 1c. Remove built-ins that a new one replaced
        for old, _ in REPLACED_PRESETS:
            existing = self.load_profile(old.name)
            if existing and existing.to_dict() == old.to_dict():
                self.delete_profile(old.name)

        # 2. Write or update default presets
        for preset in DEFAULT_PRESETS + LIBRARY_PRESETS:
            fp = os.path.join(self.profiles_dir, f"{preset.name}.json")
            if not os.path.exists(fp):
                self.save_profile(preset)
            elif preset.name not in EXCLUSIVE_PRESET_NAMES:
                # A built-in still on a merged-away effect gets its current definition.
                existing = self.load_profile(preset.name)
                if existing and existing.effect in RETIRED_EFFECTS:
                    self.save_profile(preset)
            else:
                # Exclusive presets always run their own signature effect and colours.
                existing = self.load_profile(preset.name)
                if existing and (existing.effect != preset.effect or existing.zone_colors != preset.zone_colors):
                    self.save_profile(preset)

        # 3. Your own profiles on a merged-away effect move to the effect it was merged into.
        for name in self.list_profiles():
            prof = self.load_profile(name)
            if prof and prof.effect in RETIRED_EFFECTS:
                prof.effect = RETIRED_EFFECTS[prof.effect]
                self.save_profile(prof)

    def replacement_for(self, name: str) -> Optional[Profile]:
        """The new built-in for a replaced one that no longer exists, or None."""
        for old, new_name in REPLACED_PRESETS:
            if old.name == name and not self.load_profile(name):
                return self.load_profile(new_name)
        return None

    def list_profiles(self) -> List[str]:
        """Return names of all saved profiles sorted alphabetically."""
        profiles = []
        try:
            for fname in os.listdir(self.profiles_dir):
                if fname.endswith(".json"):
                    profiles.append(fname[:-5])
        except Exception:
            pass
        return sorted(profiles)

    def get_all_profiles_data(self) -> List[dict]:
        """Return full data for all saved profiles."""
        data_list = []
        for name in self.list_profiles():
            prof = self.load_profile(name)
            if prof:
                item = prof.to_dict()
                # Built-in presets are re-created on every launch, so the UI only offers delete for custom ones.
                item["builtin"] = prof.name in BUILTIN_PRESET_NAMES or prof.name in LIBRARY_PRESET_NAMES
                # "studio": the original presets and your own; "library": extra presets shown only in the Library tab.
                item["collection"] = "library" if prof.name in LIBRARY_PRESET_NAMES else "studio"
                item["exclusive"] = prof.name in EXCLUSIVE_PRESET_NAMES
                data_list.append(item)
        return data_list

    def load_profile(self, name: str) -> Optional[Profile]:
        """Load a profile by name."""
        fp = os.path.join(self.profiles_dir, f"{name}.json")
        if not os.path.exists(fp):
            # Try finding case-insensitively
            for fname in os.listdir(self.profiles_dir):
                if fname.lower() == f"{name}.json".lower():
                    fp = os.path.join(self.profiles_dir, fname)
                    break

        if not os.path.exists(fp):
            return None

        try:
            with open(fp, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Profile.from_dict(data)
        except Exception:
            return None

    def save_profile(self, profile: Profile) -> bool:
        """Save a profile to disk."""
        fp = os.path.join(self.profiles_dir, f"{profile.name}.json")
        try:
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(profile.to_dict(), f, indent=2)
            return True
        except Exception:
            return False

    def delete_profile(self, name: str) -> bool:
        """Delete a profile by name."""
        fp = os.path.join(self.profiles_dir, f"{name}.json")
        if os.path.exists(fp):
            try:
                os.remove(fp)
                return True
            except Exception:
                return False
        return False
