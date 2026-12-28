"""
NYXCORE local API
Flask on 127.0.0.1 for the native Studio: lighting state, effects, profiles,
the custom effect builder, OMEN Light Studio handover and a live stream (SSE).
"""

import json
import logging
import os
import hmac
import queue
import secrets
import sys
import threading
import time

if sys.stdout is None:
    try:
        sys.stdout = open(os.devnull, "w")
    except Exception:
        pass
if sys.stderr is None:
    try:
        sys.stderr = open(os.devnull, "w")
    except Exception:
        pass
from typing import Dict, List, Optional, Tuple
from flask import Flask, Response, jsonify, request

from ..hardware.shared_memory import SharedMemoryLighting
from .. import game_mode
from ..hardware import realtime
from ..hardware.handover import OlsHandoverManager, ControlOwner
from ..effects.engine import (AnimationEngine, CUSTOM_PATTERNS, EFFECT_INFO, EVENT_DRIVEN_EFFECTS, EXCLUSIVE_EFFECTS,
                              EXCLUSIVE_EFFECT_NAMES, OWN_COLOR_EFFECTS, STUDIO_EFFECTS,
                              EffectType, parse_effect_type)
from ..effects.custom import CustomEffectError, CustomEffectManager
from ..profiles.manager import BUILTIN_PRESET_NAMES, DEFAULT_PRESETS, LIBRARY_PRESET_NAMES, Profile, ProfileManager
from ..recents import RecentSlots
from ..state import StateManager, OWNER_OLS

# Silence standard werkzeug HTTP request logs for ultra-clean console output
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

app = Flask(__name__, static_folder=None)

# -------------------------------------------------------------
# Local API lockdown
# -------------------------------------------------------------
# Only the native Studio (NyxcoreStudio.exe) talks to this API. No web page is
# served, so any request that comes from a browser page (it carries an Origin
# header) is refused, and no CORS headers are ever sent.
#
# On top of that, every /api/* call must carry a secret generated fresh on
# each launch. The token is handed only to the Studio process, through its
# environment, so a random website or local process can't drive the
# keyboard, suspend OMEN Light Studio or quit the app.
API_TOKEN = secrets.token_urlsafe(32)
TOKEN_HEADER = "X-Nyxcore-Token"
_server_port = 54321


def _allowed_hosts() -> set:
    return {f"127.0.0.1:{_server_port}", f"localhost:{_server_port}"}


@app.before_request
def enforce_local_access():
    # Block DNS-rebinding: a page on evil.example resolving to 127.0.0.1 sends Host: evil.example.
    if request.host not in _allowed_hosts():
        return jsonify({"error": "Forbidden host"}), 403

    # Browsers send Origin on cross-origin requests; the native Studio never does.
    if request.headers.get("Origin"):
        return jsonify({"error": "Forbidden origin"}), 403

    if request.path.startswith("/api/"):
        supplied = request.headers.get(TOKEN_HEADER) or ""
        if not hmac.compare_digest(supplied.encode(), API_TOKEN.encode()):
            return jsonify({"error": "Unauthorized"}), 401
    return None

# Global State & Controllers
shm = SharedMemoryLighting()
profiles_mgr = ProfileManager()
custom_effects = CustomEffectManager()
state_mgr = StateManager()

# Event queues for Server-Sent Events (SSE)
sse_subscribers: List[queue.Queue] = []
sse_lock = threading.Lock()
latest_colors: List[Tuple[int, int, int]] = [(255, 0, 80), (0, 200, 255), (140, 0, 255), (0, 255, 170)]

class AppState:
    def __init__(self):
        self.should_exit: bool = False
        # Set together with should_exit, so whoever waits for the quit wakes at once
        self.exit_event = threading.Event()

app_state = AppState()


def on_handover_state_changed(owner: ControlOwner):
    broadcast_sse({"type": "owner", "owner": owner.value})


handover = OlsHandoverManager(on_state_changed=on_handover_state_changed, shm=shm)


def on_engine_frame(colors: List[Tuple[int, int, int]]):
    global latest_colors
    latest_colors = colors
    broadcast_sse({"type": "frame", "colors": colors})


engine = AnimationEngine(shm=shm, on_frame=on_engine_frame)


def _effect_exists(name: str) -> Optional[str]:
    custom = custom_effects.get(name)
    if custom:
        return custom["name"]
    for e in EffectType:
        if e.value.lower() == str(name).lower() and e != EffectType.CUSTOM and e.value not in EXCLUSIVE_EFFECT_NAMES:
            return e.value
    return None


def _profile_exists(name: str) -> Optional[str]:
    return {p.lower(): p for p in profiles_mgr.list_profiles()}.get(str(name).lower())


# The Studio tab shows the 14 most recently used effects and the 20 most recently used profiles.
effect_slots = RecentSlots(state_mgr, "studio_effects", "recent_effects", 14,
                           defaults=lambda: list(STUDIO_EFFECTS), exists=_effect_exists)
profile_slots = RecentSlots(state_mgr, "studio_profiles", "recent_profiles", 20,
                            defaults=lambda: sorted(p.name for p in DEFAULT_PRESETS), exists=_profile_exists)


def studio_lists() -> dict:
    return {"effects_list": effect_slots.slots(), "studio_profiles": profile_slots.slots()}


# Exclusive effect -> the profile it belongs to. While one runs, its effect is locked:
# loading another profile is the only way to switch to a different effect.
EXCLUSIVE_OWNERS = {e.value: owner for e, owner in EXCLUSIVE_EFFECTS.items()}


def colors_locked_response():
    """A 409 while an exclusive profile runs: its colours are part of the profile, like its effect."""
    owner = exclusive_lock_owner()
    if not owner:
        return None
    return jsonify({
        "success": False, "locked": True, "zone_colors": engine.zone_colors,
        "error": f"{owner} is an exclusive profile, so its colours are locked. Load another profile to change colours.",
    }), 409


def exclusive_lock_owner() -> Optional[str]:
    """The exclusive profile whose effect is running now, if any."""
    return EXCLUSIVE_OWNERS.get(engine.effect_name)


def apply_effect_by_name(name: str) -> None:
    """Run a built-in effect, or a custom one from the Library, by its name."""
    custom = custom_effects.get(name)
    if custom:
        engine.set_custom_effect(custom)
    else:
        engine.set_effect(parse_effect_type(name))


def broadcast_sse(data: dict):
    if not sse_subscribers:
        return  # window closed/hidden: nobody to send to (new clients get a fresh "init" payload)
    payload = f"data: {json.dumps(data)}\n\n"
    is_frame = data.get("type") == "frame"
    with sse_lock:
        for q in sse_subscribers:
            # A client that falls behind (window busy for a moment) keeps its subscription: removing it
            # here used to leave the stream open but silent for good. A full queue skips a preview frame (the next one replaces it); a status message evicts the oldest entry.
            for _ in range(3):
                try:
                    q.put_nowait(payload)
                    break
                except queue.Full:
                    if is_frame:
                        break
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        pass


@app.route("/api/exit", methods=["POST"])
@app.route("/api/app/quit", methods=["POST"])
def api_exit():
    request_exit()
    return jsonify({"status": "exiting"})


@app.route("/api/status")
def get_status():
    all_profiles_data = profiles_mgr.get_all_profiles_data()
    all_profiles = [p["name"] for p in all_profiles_data]
    active_colors = shm.read_current_colors() or engine.zone_colors

    ols_pid = handover.get_ols_pid()  # one process scan, not two
    return jsonify({
        "owner": handover.current_owner.value,
        "ols_running": ols_pid is not None,
        "ols_pid": ols_pid,
        "ols_helper": handover.is_helper_running(),
        "effect": engine.effect_name,
        "speed": engine.speed,
        "brightness": engine.brightness,
        "zone_colors": engine.zone_colors,
        "live_colors": latest_colors,
        "profiles": all_profiles,
        "profiles_data": all_profiles_data,
        "active_profile": state_mgr.state.get("active_profile", ""),
        "autostart": state_mgr.is_autostart_registered(),
        "close_to_tray": bool(state_mgr.state.get("close_to_tray", True)),
        "exclusive_effects": sorted(EXCLUSIVE_EFFECT_NAMES),
        "exclusive_owners": EXCLUSIVE_OWNERS,
        **studio_lists(),
    })


@app.route("/api/perf")
def get_perf():
    """Power source, current pacing and hardware write statistics (for tuning and debugging)."""
    p = engine.pacing
    power = engine._power.get()
    return jsonify({
        "power": {"on_ac": power.on_ac, "battery_saver": power.battery_saver,
                  "battery_percent": power.battery_percent},
        "pacing": {"mode": p.name, "anim_fps": p.anim_fps, "transition_fps": p.transition_fps,
                   "transition_ms": int(p.transition_s * 1000), "key_poll_ms": round(p.key_poll_s * 1000, 1),
                   "min_delta": p.min_delta, "preview_fps": p.ui_fps},
        "stats": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in engine.stats.items()},
        "realtime": dict(realtime.status),
        "game_mode": bool(game_mode.watcher and game_mode.watcher.active),
        "memory_mb": round(game_mode.memory_mb(), 1),
    })


@app.route("/api/settings/autostart", methods=["GET", "POST"])
def api_autostart():
    if request.method == "POST":
        data = request.json or {}
        enabled = bool(data.get("enabled", True))
        success = state_mgr.set_autostart(enabled)
        return jsonify({"success": success, "autostart": state_mgr.is_autostart_registered()})
    return jsonify({"autostart": state_mgr.is_autostart_registered()})


@app.route("/api/settings/close-to-tray", methods=["GET", "POST"])
def api_close_to_tray():
    """Whether closing the Studio window keeps NYXCORE running in the tray (True) or quits it."""
    if request.method == "POST":
        data = request.json or {}
        state_mgr.save_state({"close_to_tray": bool(data.get("enabled", True))})
    return jsonify({"success": True, "close_to_tray": bool(state_mgr.state.get("close_to_tray", True))})


@app.route("/api/handover/take", methods=["POST"])
def handover_take():
    success = handover.take_control()
    if success:
        engine.resume()
    state_mgr.save_state({"owner": "NYXCORE"})
    broadcast_sse({
        "type": "owner",
        "owner": handover.current_owner.value,
        "ols_pid": handover.get_ols_pid(),
        "ols_running": handover.is_ols_running()
    })
    return jsonify({
        "success": success,
        "owner": handover.current_owner.value,
        "ols_pid": handover.get_ols_pid(),
        "ols_running": handover.is_ols_running(),
    })


@app.route("/api/handover/release", methods=["POST"])
def handover_release():
    # If Light Studio's background process is gone, start it first. If it can't be
    # started, keep NYXCORE driving the keyboard instead of leaving nobody in control.
    success = False
    if handover.ensure_ols_started():
        engine.pause()
        success = handover.handover_to_ols()
        if success:
            state_mgr.save_state({"owner": "OMEN Light Studio"})
        else:
            handover.take_control()
            engine.resume()
    broadcast_sse({
        "type": "owner",
        "owner": handover.current_owner.value,
        "ols_pid": handover.get_ols_pid(),
        "ols_running": handover.is_ols_running()
    })
    return jsonify({
        "success": success,
        "owner": handover.current_owner.value,
        "ols_pid": handover.get_ols_pid(),
        "ols_running": handover.is_ols_running(),
        **({} if success else {"error": "OMEN Light Studio isn't running and couldn't be started, so NYXCORE kept control."}),
    })


@app.route("/api/color/zone", methods=["POST"])
def set_zone_color():
    locked = colors_locked_response()
    if locked:
        return locked
    data = request.json or {}
    zone = int(data.get("zone", 0))
    r = int(data.get("r", 255))
    g = int(data.get("g", 255))
    b = int(data.get("b", 255))

    engine.set_zone_color(zone, (r, g, b))
    if handover.current_owner != ControlOwner.NYXCORE:
        handover.take_control()
        engine.resume()

    state_mgr.save_state({"zone_colors": engine.zone_colors, "owner": "NYXCORE"})
    return jsonify({"success": True, "zone_colors": engine.zone_colors})


@app.route("/api/color/all", methods=["POST"])
def set_all_colors():
    locked = colors_locked_response()
    if locked:
        return locked
    data = request.json or {}
    colors = data.get("colors", [])
    if colors and len(colors) >= 4:
        parsed = [(int(c[0]), int(c[1]), int(c[2])) for c in colors[:4]]
        engine.set_all_colors(parsed)
        if handover.current_owner != ControlOwner.NYXCORE:
            handover.take_control()
            engine.resume()

        state_mgr.save_state({"zone_colors": engine.zone_colors, "owner": "NYXCORE"})
        return jsonify({"success": True, "zone_colors": engine.zone_colors})
    return jsonify({"success": False, "error": "Invalid colors payload"}), 400


@app.route("/api/reactive/trigger", methods=["POST"])
def api_reactive_trigger():
    data = request.json or {}
    zone = int(data.get("zone", 0))
    engine.trigger_key_press(zone)
    return jsonify({"success": True, "zone": zone})


@app.route("/api/effect", methods=["POST"])
def set_effect():
    data = request.json or {}
    if "effect" in data:
        name = str(data["effect"])
        owner = exclusive_lock_owner()
        if owner and name.lower() != engine.effect_name.lower():
            return jsonify({
                "success": False, "locked": True, "effect": engine.effect_name,
                "error": f"{owner} is an exclusive profile, so its effect is locked. Load another profile to change effects.",
            }), 409
        custom = custom_effects.get(name)
        apply_effect_by_name(name)
        if custom and "speed" not in data:
            engine.speed = custom["speed"]
        effect_slots.use(name)

    if "speed" in data:
        engine.speed = max(0.1, min(5.0, float(data["speed"])))

    if "brightness" in data:
        engine.brightness = max(0.0, min(1.0, float(data["brightness"])))

    if handover.current_owner != ControlOwner.NYXCORE:
        handover.take_control()
        engine.resume()

    state_mgr.save_state({
        "effect": engine.effect_name,
        "speed": engine.speed,
        "brightness": engine.brightness,
        "owner": "NYXCORE"
    })
    return jsonify({
        "success": True,
        "effect": engine.effect_name,
        "speed": engine.speed,
        "brightness": engine.brightness,
        **studio_lists(),
    })


@app.route("/api/profile/load", methods=["POST"])
def load_profile():
    data = request.json or {}
    name = data.get("name", "")
    profile = profiles_mgr.load_profile(name)
    if not profile:
        return jsonify({"success": False, "error": "Profile not found"}), 404

    engine.set_all_colors(profile.zone_colors)
    apply_effect_by_name(profile.effect)
    engine.speed = profile.speed
    engine.brightness = profile.brightness

    if handover.current_owner != ControlOwner.NYXCORE:
        handover.take_control()
        engine.resume()

    state_mgr.save_state({
        "active_profile": name,
        "effect": engine.effect_name,
        "speed": engine.speed,
        "brightness": engine.brightness,
        "zone_colors": engine.zone_colors,
        "owner": "NYXCORE"
    })
    profile_slots.use(profile.name)
    return jsonify({
        "success": True,
        "profile": profile.to_dict(),
        **studio_lists(),
    })


def _valid_profile_name(name: str) -> bool:
    """Profile names become file names in the profiles folder: keep each to one plain file."""
    return 0 < len(name) <= 48 and not any(ch in name for ch in '\\/:*?"<>|') and not name.startswith(".")


@app.route("/api/profile/save", methods=["POST"])
def save_profile():
    data = request.json or {}
    name = data.get("name", "").strip()
    if not name:
        return jsonify({"success": False, "error": "Name required"}), 400
    if not _valid_profile_name(name):
        return jsonify({"success": False, "error": "Use up to 48 characters, without \\ / : * ? \" < > |"}), 400

    if name in BUILTIN_PRESET_NAMES or name in LIBRARY_PRESET_NAMES:
        return jsonify({"success": False, "error": f"'{name}' is a built-in profile. Pick another name."}), 400

    # The Library's profile editor sends its own settings; the Studio's "Save current" sends none.
    try:
        effect = str(data["effect"]) if "effect" in data else engine.effect_name
        speed = max(0.1, min(5.0, float(data["speed"]))) if "speed" in data else engine.speed
        brightness = max(0.0, min(1.0, float(data["brightness"]))) if "brightness" in data else engine.brightness
        if "zone_colors" in data:
            raw = data["zone_colors"]
            if not isinstance(raw, list) or len(raw) != 4:
                raise ValueError
            zone_colors = [tuple(max(0, min(255, int(v))) for v in c) for c in raw]
            if any(len(c) != 3 for c in zone_colors):
                raise ValueError
        else:
            zone_colors = engine.zone_colors
    except (TypeError, ValueError):
        return jsonify({"success": False, "error": "Those profile settings aren't valid."}), 400
    if parse_effect_type(effect).value in EXCLUSIVE_EFFECT_NAMES and not custom_effects.get(effect):
        return jsonify({"success": False, "error": f"{parse_effect_type(effect).value} is exclusive to its own profile."}), 400
    if not custom_effects.get(effect) and parse_effect_type(effect).value.lower() != effect.lower() \
            and parse_effect_type(effect) == EffectType.STATIC:
        return jsonify({"success": False, "error": f"Unknown effect '{effect}'."}), 400

    original = str(data.get("original_name", "")).strip()
    if original and original != name and _valid_profile_name(original) \
            and original not in BUILTIN_PRESET_NAMES and original not in LIBRARY_PRESET_NAMES:
        profiles_mgr.delete_profile(original)
        profile_slots.rename(original, name)
        if state_mgr.state.get("active_profile") == original:
            state_mgr.save_state({"active_profile": name})

    profile = Profile(
        name=name,
        effect=effect,
        speed=speed,
        brightness=brightness,
        zone_colors=zone_colors,
    )
    profiles_mgr.save_profile(profile)
    # "Save current" on the Studio saves what is running, so it counts as using the profile.
    if not any(k in data for k in ("effect", "zone_colors", "speed", "brightness")):
        profile_slots.use(name)
    return jsonify({
        "success": True,
        "profile": profile.to_dict(),
        "profiles": profiles_mgr.list_profiles(),
        "profiles_data": profiles_mgr.get_all_profiles_data(),
        **studio_lists(),
    })


@app.route("/api/profile/delete", methods=["POST"])
def delete_profile():
    data = request.json or {}
    name = data.get("name", "")
    deleted = (_valid_profile_name(name) and name not in BUILTIN_PRESET_NAMES
               and name not in LIBRARY_PRESET_NAMES and profiles_mgr.delete_profile(name))
    if deleted:
        profile_slots.forget(name)
    return jsonify({
        "success": deleted,
        "profiles": profiles_mgr.list_profiles(),
        "profiles_data": profiles_mgr.get_all_profiles_data(),
        **studio_lists(),
    })


def _library_payload() -> dict:
    effects = []
    for e in EffectType:
        if e == EffectType.CUSTOM or e.value in EXCLUSIVE_EFFECT_NAMES:
            continue
        category, description = EFFECT_INFO.get(e.value, ("Flow", ""))
        effects.append({
            "name": e.value,
            "category": category,
            "description": description,
            "studio": e.value in STUDIO_EFFECTS,
            "own_colors": e.value in OWN_COLOR_EFFECTS,
        })
    return {
        "effects": effects,
        "custom_effects": custom_effects.list(),
        "patterns": [{"id": k, "description": v} for k, v in CUSTOM_PATTERNS.items()],
        "categories": ["Signature", "Calm", "Flow", "Energetic", "Nature", "Reactive"],
        "exclusive_effects": sorted(EXCLUSIVE_EFFECT_NAMES),
        "exclusive_owners": EXCLUSIVE_OWNERS,
        # Dark until a key is pressed: Surprise me skips these.
        "event_driven_effects": sorted(e.value for e in EVENT_DRIVEN_EFFECTS),
    }


@app.route("/api/library")
def get_library():
    return jsonify(_library_payload())


@app.route("/api/custom-effect/save", methods=["POST"])
def save_custom_effect():
    data = request.json or {}
    original = str(data.get("original_name", "")).strip()
    try:
        saved = custom_effects.save(data, replace=original or None)
    except CustomEffectError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except OSError:
        return jsonify({"success": False, "error": "Couldn't write the custom effects file."}), 500

    # Keep profiles (and the Studio slot) that used the old name working after a rename.
    if original and original.lower() != saved["name"].lower():
        effect_slots.rename(original, saved["name"])
        for prof_data in profiles_mgr.get_all_profiles_data():
            if prof_data["effect"].lower() == original.lower() and not prof_data["builtin"]:
                prof = profiles_mgr.load_profile(prof_data["name"])
                if prof:
                    prof.effect = saved["name"]
                    profiles_mgr.save_profile(prof)

    # If the edited effect is running, show the change straight away.
    running = engine.effect == EffectType.CUSTOM and engine.custom_effect and \
        engine.custom_effect.get("name", "").lower() in (saved["name"].lower(), original.lower())
    if running:
        engine.set_custom_effect(saved)
        state_mgr.save_state({"effect": engine.effect_name})
    payload = _library_payload()
    payload.update({"success": True, "effect": saved, "profiles_data": profiles_mgr.get_all_profiles_data(),
                    **studio_lists()})
    return jsonify(payload)


@app.route("/api/custom-effect/delete", methods=["POST"])
def delete_custom_effect():
    data = request.json or {}
    name = str(data.get("name", "")).strip()
    deleted = custom_effects.delete(name)
    if deleted:
        effect_slots.forget(name)
        # Profiles that used it now run Static (as the delete dialog says), so show and save them that way.
        for pdata in profiles_mgr.get_all_profiles_data():
            if str(pdata.get("effect", "")).lower() == name.lower() and not pdata.get("builtin"):
                prof = profiles_mgr.load_profile(pdata["name"])
                if prof:
                    prof.effect = "Static"
                    profiles_mgr.save_profile(prof)
    if deleted and engine.effect == EffectType.CUSTOM and engine.custom_effect \
            and engine.custom_effect.get("name", "").lower() == name.lower():
        engine.set_effect(EffectType.STATIC)
        state_mgr.save_state({"effect": engine.effect_name})
    payload = _library_payload()
    payload.update({"success": deleted, "effect": engine.effect_name,
                    "profiles_data": profiles_mgr.get_all_profiles_data(), **studio_lists()})
    return jsonify(payload)


@app.route("/api/stream")
def sse_stream():
    """Server-Sent Events pushing live 35-60 FPS frames and status changes to the native Studio."""
    q = queue.Queue(maxsize=10)
    with sse_lock:
        sse_subscribers.append(q)

    def event_stream():
        # Send initial full status payload
        initial_status = {
            "type": "init",
            "owner": handover.current_owner.value,
            "ols_running": handover.is_ols_running(),
            "effect": engine.effect_name,
            "speed": engine.speed,
            "brightness": engine.brightness,
            "zone_colors": engine.zone_colors,
            "live_colors": latest_colors,
        }
        yield f"data: {json.dumps(initial_status)}\n\n"

        try:
            while True:
                try:
                    data = q.get(timeout=15)
                except queue.Empty:
                    data = ": keepalive\n\n"  # also finds clients that went away without closing
                yield data
        except GeneratorExit:
            with sse_lock:
                if q in sse_subscribers:
                    sse_subscribers.remove(q)

    return Response(event_stream(), mimetype="text/event-stream")


def start_server(port: int = 54321, take_control: bool = False):
    """Start background animation engine, restore options chosen before shutdown, and launch Flask server.
    take_control: NYXCORE drives the keyboard whoever had it last (Start with Windows)."""
    global _server_port
    _server_port = port

    # 0. The profile that was active may have been replaced by a new built-in: carry on with that one
    replacement = profiles_mgr.replacement_for(state_mgr.state.get("active_profile", ""))
    if replacement:
        state_mgr.save_state({
            "active_profile": replacement.name,
            "effect": replacement.effect,
            "speed": replacement.speed,
            "brightness": replacement.brightness,
            "zone_colors": replacement.zone_colors,
        })

    # 1. Restore saved zone colors
    saved_colors = state_mgr.state.get("zone_colors")
    if saved_colors and len(saved_colors) == 4:
        engine.set_all_colors([(int(c[0]), int(c[1]), int(c[2])) for c in saved_colors])

    # 2. Restore saved effect
    saved_effect = state_mgr.state.get("effect", "Static")
    custom = custom_effects.get(saved_effect)
    if custom:
        engine.effect = EffectType.CUSTOM
        engine.custom_effect = custom
    else:
        # parse_effect_type also maps effects that were merged into or replaced by another one.
        engine.effect = parse_effect_type(saved_effect)

    # 3. Restore saved speed & brightness
    engine.speed = float(state_mgr.state.get("speed", 1.0))
    engine.brightness = float(state_mgr.state.get("brightness", 1.0))

    # 4. Restore control ownership: whoever had the keyboard when NYXCORE last ran
    #    (older builds saved NYXCORE under the app's former names). The engine starts
    #    paused: no NYXCORE frame reaches the keyboard while Light Studio has it.
    saved_owner = state_mgr.state.get("owner", OWNER_OLS)
    nyxcore_owns = take_control or saved_owner in ("NYXCORE", "OmenFLUX", "OmenPulse", "OmenGlow")
    engine.start(paused=True)
    if nyxcore_owns:
        # Light Studio stops first; the WMI step below can be slow while Windows is still starting
        handover.take_control()

        # Hardware WMI BIOS pre-initialization (if elevated) to prevent static freeze on cold boot
        try:
            from ..hardware.wmi_bios import WmiBiosLighting
            wmi = WmiBiosLighting()
            if wmi.is_available() and saved_colors:
                wmi.set_zone_colors([(int(c[0]), int(c[1]), int(c[2])) for c in saved_colors])
        except Exception:
            pass

        engine.resume()
        if saved_owner != "NYXCORE":
            state_mgr.save_state({"owner": "NYXCORE"})
    else:
        handover.handover_to_ols()

    # 5. Keep Start with Windows as the user left it (only the Settings switch turns it off)
    state_mgr.sync_autostart()

    app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)


_release_lock = threading.Lock()
_released = False


def release_lighting():
    """Stop the effects and give the keyboard back to OMEN Light Studio, once.

    Runs first when NYXCORE quits (before the Studio window and the tray close), so the
    keyboard switches the moment Quit is chosen instead of after the rest has shut down.
    """
    global _released
    with _release_lock:
        if _released:
            return
        _released = True
        try:
            engine.stop()
        except Exception as e:
            print(f"[WARN] Stopping the effects on quit: {e}")
        try:
            handover.handover_to_ols()
        except Exception as e:
            print(f"[WARN] Handing the keyboard back on quit: {e}")


def request_exit():
    """Quit NYXCORE (tray Exit, the Studio's Quit, `NYXCORE.exe --quit`): lighting first, then the rest."""
    release_lighting()
    app_state.should_exit = True
    app_state.exit_event.set()


def stop_server():
    """Clean exit."""
    release_lighting()
    shm.close()
