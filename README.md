# NYXCORE — RGB Command Center

*Formerly OmenFLUX.* A 4-zone RGB lighting controller for HP OMEN 16 laptops.

<p align="center">
  <img src="docs/images/nyxcore_logo.png" alt="NYXCORE logo" width="100">
</p>

<p align="center">
  <b>A lightweight, high-performance, dark-themed RGB keyboard lighting controller and customization studio engineered for HP OMEN 16 and compatible 4-zone laptops.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011%20(64--bit)-0078D6?logo=windows" alt="Platform">
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Architecture-Win32%20Shared%20Memory-00E5FF" alt="Architecture">
  <img src="https://img.shields.io/badge/RAM%20Usage-~15%20MB-success" alt="RAM">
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
6. [Roadmap: Moving from Chromium to Native Windows App](#roadmap-moving-from-chromium-to-native-windows-app)
7. [CLI Reference](#cli-reference)
8. [Building from Source](#building-from-source)
9. [Project Structure](#project-structure)
10. [License](#license)

---

## Overview

Official gaming hub software suites often consume over **1 GB of system RAM** across dozens of telemetry and background services just to control keyboard lighting.

**NYXCORE** was created as an ultra-lightweight alternative (~15 MB RAM) that interacts directly with low-level Win32 Shared Memory buffers (`FourZoneLightingData`) and the ACPI WMI BIOS. It is designed to **coexist seamlessly** with official manufacturer background services without conflicts, service crashes, or restarts.

---

## How to Install & Run (Current Release)

### Method 1: Standalone Windows Executable (Recommended)

No Python installation required.

1. **Download**:
   - Clone or download this repository.
   - The compiled standalone executable is located in `dist\NYXCORE.exe`.
2. **Setup Desktop & Start Menu Shortcuts**:
   - Run the included shortcut utility to create clean Windows Desktop and Start Menu entries:
     ```powershell
     py -3.11 setup_shortcuts.py
     ```
   - Alternatively, right-click `dist\NYXCORE.exe` and select **Pin to Taskbar** or **Create Shortcut**.
3. **Launch**:
   - Double-click `NYXCORE.exe` (or the desktop shortcut).
   - NYXCORE automatically discovers the running background helper service, takes ownership, and presents the studio UI.
4. **Startup & Background Controls**:
   - Click **[ 🗕 BACKGROUND ]** in the header to minimize to the Windows System Tray.
   - Click **[ 🚀 STARTUP: ON ]** to enable or disable automatic launch on Windows boot.
   - Click **[ ✖ EXIT ]** to close NYXCORE and automatically hand lighting control back to default system services.

---

### Method 2: Running from Source

**Prerequisites**:
- Windows 10 or 11 (64-bit)
- Python 3.10+ (tested on Python 3.11)
- Microsoft Edge WebView2 Runtime (built into Windows 10 and 11)

```powershell
# 1. Clone the repository
git clone https://github.com/Abhay-K04/OmenFLUX.git
cd OmenFLUX

# 2. Install dependencies
py -3.11 -m pip install -r requirements.txt

# 3. Launch NYXCORE Studio
py -3.11 main.py

# Or launch directly in silent System Tray background mode
py -3.11 main.py --background
```

---

## Key Features

- **Coexistence Mode**: One-click handover between NYXCORE and manufacturer lighting services with zero process crashes.
- **30 Procedural Lighting Effects**: Smooth animation routines including wave sweeps, breathing, cardiac pulses, plasma, lightning, Morse code and more, each one visibly different from the rest. Five react to your typing: *Reactive Ripple*, *Shockwave* (a ring of light spreads out from the zone you type in), *Typing Heat* (glows hotter the faster you type), *Key Heatmap* (zones you use most glow brightest) and *Chameleon* (every key press shifts your colours around the wheel).
- **5 Signature Effects** (free to use with any profile, in its colours): *Newton's Cradle* (the end zones swing and clack, kicking a flash through the middle), *Orbit* (your colours travel zone to zone around the keyboard), *Beat Sequencer* (a drum-machine pattern with kick, clap, snare and hi-hat on their own zones), *Charge Up* (fills left to right, flashes at full charge, drains) and *Echo Chamber* (each key press echoes back and forth across the keyboard). The *Bass Drop* profile shows off the Beat Sequencer.
- **30 Curated Preset Profiles**: Distinct themes from esports setups to calm pastels (*Apex Vanguard*, *Sakura Blossom*, *Cyberpunk 2077*, *Typewriter*, *Sonar Ping*, *Speed Demon*, *Mood Ring*, *Golden Hour*, and more). Look-alike presets were removed; old profiles that used a merged effect switch to the closest one automatically.
- **Recent First**: The Studio tab shows your 14 most recently used effects and 20 most recently used profiles (starting from the classics). Its search boxes search the whole Library.
- **Swap a profile's effect**: With a profile loaded, pick any effect on Studio or in the Library. The profile's colours, speed and brightness are kept, and the Library lets you save the change to your profile, save it as a new one, or revert.
- **Library Tab**: Browse every effect and profile, filter by mood (Calm, Flow, Energetic, Nature, Reactive) or by Classic / New / Yours, and search.
- **Custom Effects and Profiles**: Build your own effect from a pattern (pulse, wave, chase, flash, cycle, twinkle) and 2-6 colours, or a profile from any effect with four zone colours, speed and brightness. Copy a built-in profile to tweak it. Custom effects are saved in `%APPDATA%\OmenFLUX\custom_effects.json`.
- **Chroma Studio with Lighter Colors**: Circular HSV color canvas with an intelligent palette randomizer that generates pastel, tint, accent, and neon colorways.
- **Photorealistic Virtual Keyboard**: Interactive 3D keycaps with physical typing feedback, WASD cluster callout, and translucent underglow diffusion.
- **Deep Power Optimization**: Dynamic sleep throttling (100 ms) during static states to allow CPU C-states and preserve laptop battery life.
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

Five built-in profiles run a signature effect with its own colours that you can't pick anywhere else. These effects don't appear in the effect lists, the Library's effects, the profile editor or the randomizer. Find them under **Library → Profiles → Exclusive**, or in the tray menu's **Exclusive** submenu.

| Profile | Effect | What it does |
| --- | --- | --- |
| Apex Vanguard | Apex Overdrive | Kinetic combo engine that heats up as you type (details below). |
| Phantom Eclipse | Eclipse Protocol | A dark moon drifts across the keyboard. Uncovered zones burn with a violet-gold corona, a magenta rim tracks the moon's edge, and a diamond-ring flash fires at totality. Key presses throw corona flares. |
| Dimension Rift | Rift Engine | Teal and infrared dimensions interfere across the zones. Every 5 seconds the rift collapses to violet-white and reopens with the dimensions swapped. A key press tears its zone open between both worlds. |
| Dragon's Breath | Dragonfire | The dragon breathes in (a jade ember glow builds) and out (a gold-white flame front sweeps from WASD to the arrow keys). Key presses throw gold sparks. |
| Zone Hunter | Target Lock | A typing game across the four zones. One zone locks on as the target and pulses. Type a key in it to score: it bursts, the target jumps elsewhere, and your combo climbs from cyan to green, violet, gold and then rainbow. A key in the wrong zone flashes red and resets the combo, and so does waiting more than 4 s between hits. |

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

## Roadmap: Moving from Chromium to Native Windows App

### Current Implementation (Native WebView2 Window)
NYXCORE runs a local Flask backend (`127.0.0.1:54321`) and shows the Studio in its **own native window** hosted by the Evergreen **Microsoft Edge WebView2** runtime (through `pywebview`). No browser window is launched.

- **Close to tray**: closing the window keeps lighting running from the tray icon. Change this in **Settings → When I close the window**.
- **Single instance**: launching NYXCORE again (or *Open Studio* in the tray) brings the existing window back instead of starting a second copy.
- **`--background`** starts with the window hidden; the tray's *Open Studio* shows it.
- Dark title bar that matches the app on Windows 10/11.
- If `pywebview` or the WebView2 runtime is missing, NYXCORE falls back to the previous Edge/Chrome `--app` window (errors are logged to `%APPDATA%\OmenFLUX\native_window_error.log`), and then to the legacy CustomTkinter UI.

### Planned Transition to a Pure Native Windows App

To make NYXCORE a 100% native Windows desktop application, the following architectural upgrades are planned:

| Approach | Technology Stack | Benefits | Status |
|:---|:---|:---|:---:|
| **Option A (Short-Term)** | **Native WebView2 Wrapper** (`pywebview`) | Uses Windows' built-in Evergreen WebView2 runtime. Eliminates external browser window launches; native window, snap layouts and tray behaviour. | Done |
| **Option B (Long-Term)** | **Tauri v2 (Rust Backend + Native Webview)** | Replaces Python + Flask with a compiled Rust binary communicating directly with Win32 Shared Memory. Drops executable size to ~4 MB and RAM usage to under 10 MB with instantaneous cold start. | Researching |
| **Option C (Full Native)** | **C++ / WinUI 3 / DirectX 12** | Complete pure-native rewrite with Direct2D/DirectX keycap rendering and zero web runtime dependencies. | Under Consideration |

### Additional Planned Features
- [ ] **WASAPI Audio Loopback Visualizer**: Direct Windows Core Audio capture for real-time sound-reactive spectrum visualization.
- [ ] **External Peripheral Support (OpenRGB Integration)**: Synchronize lighting with external USB keyboards (ASUS TUF, Razer, Corsair) and mice.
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

# Silent background execution (tray only, Studio window starts hidden)
py main.py --background
```

---

## Building from Source

To compile the standalone `.exe` using PyInstaller:

```powershell
py -3.11 -m pip install -r requirements.txt
py -3.11 -m PyInstaller --noconfirm NYXCORE.spec
```

The compiled binary will be placed at `dist\NYXCORE.exe`.

---

## Project Structure

```text
OmenFLUX/
├── main.py                     # Primary entrypoint & CLI dispatcher
├── setup_shortcuts.py          # Windows Desktop, Start Menu & Registry setup
├── NYXCORE.spec               # PyInstaller standalone build configuration
├── requirements.txt            # Python package dependencies
├── README.md                   # Project documentation
├── LICENSE                     # MIT License
├── docs/
│   └── images/                 # Documentation screenshots and previews
└── omenglow/                   # Core application package
    ├── assets/                 # Icons, emblems, and graphic assets
    ├── effects/
    │   ├── engine.py           # 60 FPS animation engine & effects routines
    │   └── custom.py           # Custom (user-made) effects storage and validation
    ├── hardware/
    │   ├── shared_memory.py    # Win32 Memory-Mapped File IPC pipeline
    │   ├── handover.py         # Process suspension and handover controller
    │   └── wmi_bios.py         # Fallback WMI ACPI BIOS communication
    ├── profiles/
    │   └── manager.py          # Profile JSON persistence and preset manager
    ├── native_window.py        # Native WebView2 Studio window (pywebview), tray/close behaviour
    ├── ui/                     # Fallback desktop GUI components
    └── web/                    # Modern Studio Web UI
        ├── server.py           # Flask REST API and live state broadcaster
        ├── templates/
        │   └── index.html      # Desktop studio interface
        └── static/
            ├── css/            # Studio theme (dark, system fonts)
            └── js/             # Frontend logic, Library tab, keyboard model, and color wheel
```

---

## License

This project is licensed under the [MIT License](LICENSE).
All product and company names are trademarks™ or registered® trademarks of their respective holders. Use of them does not imply any affiliation with or endorsement by them.
