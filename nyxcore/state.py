"""
NYXCORE state and settings persistence
Persists active lighting profile, custom colors, effect parameters, and autostart configuration.
"""

import copy
import json
import logging
import os
import sys
import threading
from typing import Dict, List, Optional, Tuple
import winreg

logger = logging.getLogger("nyxcore.state")

REG_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "NYXCORE"
# Earlier names of the app: their Windows startup entries are migrated to APP_NAME.
LEGACY_APP_NAMES = ["OmenFLUX", "OmenPulse", "OmenGlow", "OmenSpectrix"]
# Task Manager's Startup tab keeps its on/off switch here (first byte odd = turned off).
STARTUP_APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"

OWNER_NYXCORE = "NYXCORE"
OWNER_OLS = "OMEN Light Studio"


class StateManager:
    def __init__(self):
        appdata = os.getenv("APPDATA") or os.path.expanduser("~")
        self.config_dir = os.path.join(appdata, "OmenFLUX")
        legacy_dirs = [os.path.join(appdata, "OmenPulse"), os.path.join(appdata, "OmenGlow")]
        os.makedirs(self.config_dir, exist_ok=True)
        self.state_file = os.path.join(self.config_dir, "config.json")
        # The copy before the last save: used if config.json is ever unreadable
        self.backup_file = self.state_file + ".bak"
        # The API saves from several threads at once: one writer at a time
        self._save_lock = threading.RLock()

        # Migrate legacy config if present and new config does not exist
        if not os.path.exists(self.state_file):
            for ldir in legacy_dirs:
                src = os.path.join(ldir, "config.json")
                if os.path.exists(src):
                    try:
                        import shutil
                        shutil.copy2(src, self.state_file)
                        break
                    except Exception:
                        pass

        self.state = self.load_state()

    def get_default_state(self) -> dict:
        return {
            "active_profile": "Cyberpunk 2077",
            "effect": "Static",
            "speed": 1.0,
            "brightness": 1.0,
            "zone_colors": [
                [255, 0, 110],
                [0, 240, 255],
                [255, 220, 0],
                [140, 0, 255]
            ],
            # A first launch leaves the keyboard with OMEN Light Studio until the user picks something
            "owner": OWNER_OLS,
            "autostart": False,
            "close_to_tray": True
        }

    def load_state(self) -> dict:
        defaults = self.get_default_state()
        for path in (self.state_file, self.backup_file):
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("not a settings object")
                for k, v in defaults.items():
                    if k not in data:
                        data[k] = v
                if path != self.state_file:
                    logger.warning("config.json was unreadable: using the copy from before the last save")
                return data
            except Exception as e:
                logger.warning("Failed to load %s: %s", os.path.basename(path), e)
        return defaults

    def save_state(self, updates: Optional[dict] = None) -> bool:
        """Save the settings. Written to a temporary file and swapped in, so a crash, a power cut
        or two saves at once can never leave config.json half written (which used to reset
        every setting, Start with Windows included, on the next launch)."""
        with self._save_lock:
            if updates:
                self.state.update(updates)
            snapshot = copy.deepcopy(self.state)
            tmp = self.state_file + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(snapshot, f, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                if os.path.exists(self.state_file):
                    try:
                        os.replace(self.state_file, self.backup_file)
                    except OSError:
                        pass
                os.replace(tmp, self.state_file)
                return True
            except Exception as e:
                logger.error("Failed to save config.json: %s", e)
                return False

    def _run_command(self) -> Optional[str]:
        """NYXCORE's Start with Windows command, or None if it has none."""
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, APP_NAME)
                return str(val) if val else None
        except Exception:
            return None

    def _turned_off_in_task_manager(self) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_APPROVED_KEY, 0, winreg.KEY_READ) as key:
                val, _ = winreg.QueryValueEx(key, APP_NAME)
                return bool(val) and isinstance(val, (bytes, bytearray)) and bool(val[0] & 1)
        except Exception:
            return False

    def is_autostart_registered(self) -> bool:
        """True if Windows will start NYXCORE at sign-in."""
        return self._run_command() is not None and not self._turned_off_in_task_manager()

    def sync_autostart(self) -> bool:
        """At launch: keep Start with Windows exactly as the user left it.

        The Windows startup entry itself is the record, so quitting NYXCORE, a crash, a
        shutdown or a damaged config.json can't turn it off; only the Settings switch (and
        uninstalling) does. A new install has no entry, so it starts off. An entry that is
        there is pointed at this copy of NYXCORE, in case it moved.
        """
        enabled = self._run_command() is not None
        if enabled:
            return self.set_autostart(True, clear_task_manager_off=False)
        self._remove_legacy_entries()
        if self.state.get("autostart"):
            self.save_state({"autostart": False})
        return True

    def _remove_legacy_entries(self):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                for legacy_app in LEGACY_APP_NAMES:
                    try:
                        winreg.DeleteValue(key, legacy_app)
                    except Exception:
                        pass
        except Exception:
            pass

    def set_autostart(self, enable: bool, executable_path: Optional[str] = None,
                      clear_task_manager_off: bool = True) -> bool:
        """Turn Start with Windows on or off. Turning it on from NYXCORE's own switch also undoes
        a Task Manager "Disabled" (clear_task_manager_off), since the user just asked for it."""
        if not executable_path:
            if getattr(sys, "frozen", False):
                executable_path = sys.executable
            else:
                script_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                main_py = os.path.join(script_dir, "main.py")
                pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if not os.path.exists(pythonw):
                    pythonw = sys.executable
                executable_path = f'"{pythonw}" "{main_py}"'

        clean_path = executable_path.strip()
        if clean_path.startswith('"') and clean_path.endswith('"'):
            cmd = f'{clean_path} --background'
        elif " " in clean_path and not clean_path.startswith('"'):
            cmd = f'"{clean_path}" --background'
        else:
            cmd = f'{clean_path} --background'

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
                # Always remove legacy autostart entries if present
                for legacy_app in LEGACY_APP_NAMES:
                    try:
                        winreg.DeleteValue(key, legacy_app)
                    except Exception:
                        pass

                if enable:
                    winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
                    logger.info("Registered Windows startup: %s", cmd)
                    if clear_task_manager_off and self._turned_off_in_task_manager():
                        try:
                            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_APPROVED_KEY, 0,
                                                winreg.KEY_SET_VALUE) as approved:
                                winreg.DeleteValue(approved, APP_NAME)  # no value = on
                        except Exception:
                            pass
                else:
                    try:
                        winreg.DeleteValue(key, APP_NAME)
                        logger.info("Removed Windows startup registry key")
                    except FileNotFoundError:
                        pass
            self.save_state({"autostart": enable})
            return True
        except Exception as e:
            logger.error("Error setting Windows autostart: %s", e)
            return False