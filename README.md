# NYXCORE — RGB Command Center

*Formerly OmenFLUX.* A native Windows 4-zone RGB lighting controller for HP OMEN 16 laptops.

<p align="center">
  <img src="docs/images/nyxcore_logo.png" alt="NYXCORE logo" width="100">
</p>

<p align="center">
  <b>A lightweight, high-performance, dark-themed RGB keyboard lighting controller and customization studio engineered for HP OMEN 16 and compatible 4-zone laptops.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(64--bit)-0078D6?logo=windows" alt="Platform">
  <img src="https://img.shields.io/badge/UI-WinUI%203-5C2D91?logo=windows" alt="WinUI 3">
  <img src="https://img.shields.io/badge/Engine-Python%203.11-3776AB?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Architecture-Win32%20Shared%20Memory-00E5FF" alt="Architecture">
  <img src="https://img.shields.io/badge/License-MIT-purple" alt="License">
</p>

---

## App Interface Preview

<p align="center">
  <img src="docs/images/nyxcore_studio_ui.png" alt="NYXCORE Desktop Studio Interface" width="900">
</p>

### Physical 4-Zone Hardware Illumination
<p align="center">
  <img src="docs/images/hardware_4zone_keyboard.jpg" alt="Physical HP 4-Zone Keyboard Illumination" width="650">
</p>

---

## Table of Contents

1. [Overview](#overview)
2. [How to Install & Run (Current Release)](#how-to-install--run-current-release)
3. [Key Features](#key-features)
4. [Hardware 4-Zone Mapping](#hardware-4-zone-mapping)
5. [Exclusive Signature Mode: Apex Overdrive](#exclusive-signature-mode-apex-overdrive)
6. [How It Works](#how-it-works)
7. [CLI Reference](#cli-reference)
8. [Building from Source](#building-from-source)
9. [Project Structure](#project-structure)
10. [License](#license)

---

## Overview

Official gaming hub software suites often consume over **1 GB of system RAM** across dozens of telemetry and background services just to control keyboard lighting.

**NYXCORE** is a lightweight alternative: a native Windows Studio app plus a small lighting engine (about 50-60 MB in the tray) that interacts directly with low-level Win32 Shared Memory buffers (`FourZoneLightingData`) and the ACPI WMI BIOS. It is designed to **coexist seamlessly** with official manufacturer background services without conflicts, service crashes, or restarts.

---

## How to Install & Run (Current Release)

### Method 1: Installer (recommended)

1. Download `NYXCORE-Setup-<version>.exe` (or build it, see [Building from Source](#building-from-source)) and run it. It installs for your Windows account only, so it needs no administrator rights; choose "all users" on its first page if you want that instead.
2. Launch **NYXCORE** from the Start menu (or the desktop icon). It takes over the keyboard from OMEN Light Studio and opens the Studio.
3. In the Studio's top bar: **NYXCORE / Light Studio** switches who drives the keyboard, **Hide to tray** keeps the lighting running from the tray, and **Quit** hands the keyboard back to OMEN Light Studio and exits. Start-with-Windows and close-to-tray are in **Settings**.

Upgrading: run the newer installer. It quits a running NYXCORE cleanly first (the keyboard goes back to OMEN Light Studio for a moment) and keeps your profiles and settings.

Uninstalling: **Settings > Apps > NYXCORE > Uninstall**. It quits NYXCORE the same way, removes its Start-with-Windows entry, and asks whether to delete your profiles and settings too (they are kept by default).

You can also run a built `dist\` folder directly: `NYXCORE.exe` and `studio\NyxcoreStudio.exe` must stay together.

---

### Method 2: Running from Source

**Prerequisites**:
- Windows 10 or 11 (64-bit)
- Python 3.10+ (tested on Python 3.11)
- .NET 8 SDK, to build the native Studio (no Visual Studio needed)

```powershell
# 1. Clone the repository
git clone https://github.com/Abhay-K04/Nyxcore.git
cd Nyxcore

# 2. Install dependencies and build the native Studio (build\studio\NyxcoreStudio.exe)
py -3.11 -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File tools\build_studio.ps1

# 3. Launch NYXCORE
py -3.11 main.py

# Or start in the tray with the Studio hidden
py -3.11 main.py --background
```

---

## Key Features

- **Coexistence Mode**: One-click handover between NYXCORE and manufacturer lighting services with zero process crashes.
- **35 Procedural Lighting Effects**: Smooth animation routines including wave sweeps, breathing, plasma, lightning, Morse code and more, each one visibly different from the rest. Four react to your typing: *Shockwave* (a ring of light spreads out from the zone you type in), *Typing Heat* (glows hotter the faster you type), *Key Heatmap* (zones you use most glow brightest) and *Chameleon* (every key press shifts your colours around the wheel).
- **Showpieces**: four effects stay lit with a different colour on every zone, so you can leave them on: *Neon Core* (electric arcs jump along four neon tubes), *Flip Board* (four tiles that riffle and slam down in new places), *RGB Split* (white light that splits, tears and fans out) and *Ink Drop* (splashes and ripples that push the colours along). *Cold Start* (a supercar waking up) and *Shatter* (a solid colour that bursts and reforms) play out and restart.
- **10 Signature Effects** (free to use with any profile, in its colours): *Newton's Cradle* (the end zones swing and clack, kicking a flash through the middle), *Orbit* (your colours travel zone to zone around the keyboard), *Beat Sequencer* (a drum-machine pattern with kick, clap, snare and hi-hat on their own zones), *Charge Up* (fills left to right, flashes at full charge, drains) *Echo Chamber* (each key press echoes back and forth across the keyboard), *Shell Game* (your colours shuffle like cups hiding a ball), *Metronomes* (four beats pull each other into step), *Chaos Pendulum* (a double pendulum that never repeats), *Crosstalk* (the zones talk and laugh) and *Popcorn* (pops that throw your colours around). The *Bass Drop* profile shows off the Beat Sequencer.
- **30 Curated Preset Profiles**: Distinct themes from esports setups to calm pastels (*Apex Vanguard*, *Sakura Blossom*, *Cyberpunk 2077*, *White Hot*, *Sonar Ping*, *Speed Demon*, *Supercar*, *Midnight Ink*, and more). Look-alike presets were removed; old profiles that used a merged or replaced effect switch to the closest one automatically.
- **Recent First**: The Studio tab shows your 14 most recently used effects and 20 most recently used profiles (starting from the classics). Its search boxes search the whole Library.
- **Swap a profile's effect**: With a profile loaded, pick any effect on Studio or in the Library. The profile's colours, speed and brightness are kept, and the Library lets you save the change to your profile, save it as a new one, or revert.
- **Library Tab**: Browse every effect and profile, filter by mood (Calm, Flow, Energetic, Nature, Reactive) or by Classic / New / Yours, and search.
- **Custom Effects and Profiles**: Build your own effect from a pattern (pulse, wave, chase, flash, cycle, twinkle) and 2-6 colours, or a profile from any effect with four zone colours, speed and brightness. Copy a built-in profile to tweak it. Custom effects are saved in `%APPDATA%\OmenFLUX\custom_effects.json`.
- **Chroma**: Circular HSV colour wheel, palette chips and *Random colors*. *Surprise me* picks from the whole Library, the palettes and your profiles.
- **Native Windows Studio**: A WinUI 3 app with Studio and Library tabs, a dark theme and the NYXCORE Orbitron wordmark. It closes itself 15 s after you hide it to the tray, so only the small engine stays in memory.
- **Photorealistic Virtual Keyboard**: Interactive 3D keycaps with physical typing feedback, WASD cluster callout, and translucent underglow diffusion.
- **Battery-aware pacing**: 60 fps on AC and on battery, 24 fps at 40% battery or less, 15 fps at 20% or in Battery Saver. Static lighting sleeps between changes.
- **Smooth while gaming**: with a fullscreen game in front, Windows deprioritises and power-throttles background apps. NYXCORE opts out (above-normal priority, no EcoQoS throttling, MMCSS "Games" scheduling for the animation thread, high-resolution frame timer) and lifts OMEN's LightStudioHelper the same way while it drives the keyboard, so effects keep their speed. `tools/game_load_test.py` checks it under full CPU load.
- **Light on RAM while gaming**: when a fullscreen game is in front, NYXCORE closes the Studio window's process (reopen it from the tray) and hands the engine's idle memory back to Windows, once a minute while the game runs. The lighting keeps running at full speed.
- **System Tray Integration**: Quiet background daemon with quick-access menu for switching profiles, taking control, or exiting.

---

## Hardware 4-Zone Mapping

Through hardware-level reverse engineering of the motherboard LED bus, the 4 lighting zones on the HP OMEN 16 are mapped as:

| Zone Index | Zone Name | Physical Hardware Region Covered |
|:---:|:---|:---|
| **Zone 0** | **WASD Keys** | Dedicated physical `W`, `A`, `S`, `D` movement cluster |
| **Zone 1** | **Left Section** | `Esc`, `F1-F4`, `~`, `1-4`, `Tab`, `Q`, `E`, `Caps`, `Shift`, `Z-C`, `Ctrl`, `Win`, `Alt` |
| **Zone 2** | **Center Section** | `F5-F10`, `5-0`, `R-O`, `F-L`, `V-M`, Spacebar, Menu |
| **Zone 3** | **Right / Nav Section** | `F11-F12`, `- =`, `Backspace`, `P`, `[ ] \`, `Enter`, Arrow keys, Nav cluster |

---

## Exclusive Profiles

Ten built-in profiles run a signature effect with its own colours that you can't pick anywhere else. These effects don't appear in the effect lists, the Library's effects, the profile editor or the randomizer. Find them under **Library → Profiles → Exclusive**, or in the tray menu's **Exclusive** submenu.

| Profile | Effect | What it does |
| --- | --- | --- |
| Apex Vanguard | Apex Overdrive | Kinetic combo engine that heats up as you type (details below). |
| Phantom Eclipse | Eclipse Protocol | A dark moon drifts across the keyboard. Uncovered zones burn with a violet-gold corona, a magenta rim tracks the moon's edge, and a diamond-ring flash fires at totality. Key presses throw corona flares. |
| Dimension Rift | Rift Engine | Teal and infrared dimensions interfere across the zones. Every 5 seconds the rift collapses to violet-white and reopens with the dimensions swapped. A key press tears its zone open between both worlds. |
| Dragon's Breath | Dragonfire | The dragon breathes in (a jade ember glow builds) and out (a gold-white flame front sweeps from WASD to the arrow keys). Key presses throw gold sparks. |
| Zone Hunter | Target Lock | A typing game across the four zones. One zone locks on as the target and pulses. Type a key in it to score: it bursts, the target jumps elsewhere, and your combo climbs from cyan to green, violet, gold and then rainbow. A key in the wrong zone flashes red and resets the combo, and so does waiting more than 4 s between hits. |
| Twin Suns | Solar Duel | An orange and a blue sun swing at each other, clash in the middle in a white flash and send a pink shockwave to both sides. Key presses throw solar flares, and typing speeds up the duel. |
| Venom Helix | Toxin Strand | Acid lime and hot pink strands wind over deep purple, and WASD always shows the opposite strand to the keys around it. Every 6 seconds a toxic flash makes them trade places. A key press mutates its zone. |
| Leviathan's Wake | Maelstrom | The sea drains away, a red eye opens in WASD and blinks, then a wall of foam crashes in from the right. Key presses throw up spray, and typing brings it back sooner. |
| Celestial Throne | Ascension | Gold closes in from both sides of a royal blue keyboard and the crown in WASD ignites, then blue rolls back out. Key presses raise pillars of gold. |
| Phoenix Ascendant | Rebirth | Wings of fire beat out from the middle. Typing evolves the flames from scarlet to golden, azure and ultraviolet. Stop, and they slowly return to scarlet. |

## Exclusive Signature Mode: Apex Overdrive

Exclusive to the **Apex Vanguard** profile, **Apex Overdrive** is an interactive kinetic combo engine:

1. **Ambient Arcade Ricochet (Idle)**:
   - When idling, dual laser energy beams bounce continuously across physical zones with luminous particle reflections.
   - Base palette: Solar Amber-Gold (WASD), Neon Violet (Left), Cyber Cyan (Center), Plasma Coral (Right).
2. **Real-Time Combo Heat Gauge (Typing & Gaming)**:
   - Keystrokes on the physical keyboard (polled at 125 Hz) or virtual keyboard inject heat into an internal accumulator.
   - The pressed zone immediately bursts with a kinetic shockwave, and the laser beams accelerate.
3. **God-Mode Super Overdrive (Frenzy)**:
   - Rapid key strikes push the heat gauge beyond 0.35, accelerating animations up to **3.5x speed**.
   - Multi-zone energy strobes ignite with white-hot spark glints, while the WASD cluster flashes with blinding golden lightning!
   - When typing stops, heat vents smoothly over ~2.8 seconds back to the ambient rhythm.

---

## How It Works

NYXCORE has two parts:

| Part | What it does |
|:---|:---|
| **Engine** (`NYXCORE.exe` / `main.py`, Python) | Animation engine, OMEN Light Studio handover, tray icon, battery pacing, and a local API on `127.0.0.1:54321`. Writes zone colours to the `FourZoneLightingData` shared memory that OMEN's LightStudioHelper applies to the keyboard (WMI BIOS as a fallback). |
| **Studio** (`studio\NyxcoreStudio.exe`, C# / WinUI 3) | The window. The engine starts it and hands it the API port and a per-launch token through its environment. It talks only to that API and shows live state over a Server-Sent Events stream. |

- The API answers only on 127.0.0.1, refuses requests from web pages, and needs the per-launch token on every call.
- **Close to tray**: closing the window keeps the lighting running from the tray icon (change it in **Settings**). The Studio process exits 15 s later and comes back in about a second from the tray's *Open Studio*.
- **Single instance**: launching NYXCORE again brings the existing Studio back.
- Settings and profiles stay in `%APPDATA%\OmenFLUX` (and `%APPDATA%\OmenGlow\profiles`) from before the rename, so nothing is lost.

### Planned
- [ ] **WASAPI Audio Loopback Visualizer**: Direct Windows Core Audio capture for real-time sound-reactive spectrum visualization.
- [ ] **External Peripheral Support (OpenRGB Integration)**: Synchronize lighting with external USB keyboards and mice.
- [ ] **Per-Key RGB Mapping**: Expanded LED array support for flagship OMEN models featuring 100+ addressable keys.
- [ ] **Game State Integration**: Health bar, ammo counter, and Discord mute status lighting alerts.

---

## CLI Reference

NYXCORE supports direct command-line operations for scripting and automation:

```powershell
# Display live hardware and handover status
py main.py --status

# Apply a preset directly from terminal
py main.py --profile "Apex Vanguard"
py main.py --profile "Sakura Blossom"
py main.py --profile "OMEN Crimson"

# Handover controls
py main.py --take-control
py main.py --release

# Silent background execution (tray only, Studio window starts hidden).
# This is what Start with Windows runs: while that setting is on, it also takes control from
# OMEN Light Studio. Opening NYXCORE normally restores whoever had the keyboard last.
py main.py --background

# Quit a running NYXCORE cleanly (like Quit in the tray)
py main.py --quit
```

---

## Building from Source

Build the engine and the Studio into `dist\` (needs Python with `requirements.txt` and the .NET 8 SDK):

```powershell
py -3.11 -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File tools\build_release.ps1
```

This produces `dist\NYXCORE.exe` and `dist\studio\NyxcoreStudio.exe`. To build only the Studio, run `tools\build_studio.ps1` (output: `build\studio\`).

To build the installer as well, install [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`) and run:

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1            # builds dist\ first
powershell -ExecutionPolicy Bypass -File tools\build_installer.ps1 -SkipBuild # reuse the current dist\
```

The installer is `dist\NYXCORE-Setup-<version>.exe`; its version comes from `nyxcore\__init__.py`. The script is `installer\NYXCORE.iss`.

---

## Project Structure

```text
Nyxcore/
├── main.py                     # Entry point & CLI (starts engine, API, tray and the Studio)
├── setup_shortcuts.py          # Shortcuts for a dist\ folder run without the installer
├── NYXCORE.spec                # PyInstaller build of the engine
├── requirements.txt            # Python dependencies
├── LICENSE                     # MIT License
├── docs/images/                # Screenshots
├── installer/NYXCORE.iss       # Inno Setup installer script (+ wizard images)
├── tools/
│   ├── build_studio.ps1        # Builds the native Studio (WinUI 3)
│   ├── build_release.ps1       # Builds engine + Studio into dist\
│   ├── build_installer.ps1     # Builds dist\NYXCORE-Setup-<version>.exe
│   ├── game_load_test.py       # Frame rate under full CPU load (game stand-in)
│   └── perf_probe.py           # Hardware write-cost probe
├── tests/                      # pytest (runs on any OS with stubs)
├── native/NyxcoreStudio/       # Native Studio: C#, .NET 8, WinUI 3 (Windows App SDK 1.8)
└── nyxcore/                    # Engine package
    ├── assets/                 # Logo and icons
    ├── api/server.py           # Local Flask API and live state stream
    ├── effects/                # Animation engine and custom effects
    ├── hardware/               # Shared memory, OLS handover, WMI BIOS, power status
    ├── profiles/manager.py     # Profiles and presets
    ├── recents.py              # Recent effects/profiles slots on Studio
    ├── state.py                # Settings persistence
    ├── tray.py                 # Tray icon and menu
    └── winui_studio.py         # Starts and manages the native Studio process
```

---

## License

This project is licensed under the [MIT License](LICENSE).
All product and company names are trademarks™ or registered® trademarks of their respective holders. Use of them does not imply any affiliation with or endorsement by them.
