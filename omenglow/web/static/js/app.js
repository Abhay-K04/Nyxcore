/**
 * NYXCORE — Studio controller
 * Live stream (SSE), REST calls, zones, colour, effects, profiles, settings.
 * Every /api call gets the per-launch token from the fetch wrapper in index.html.
 */

let keyboard = null;
let colorWheel = null;

let selectedZones = new Set([0, 1, 2, 3]);
let currentZoneColors = [
    [255, 0, 80],
    [0, 200, 255],
    [140, 0, 255],
    [0, 255, 170]
];
let currentOwner = "OmenFLUX";
let currentOlsRunning = true;
let currentOlsPid = null;
let currentEffect = "Static";
let currentSpeed = 1.0;
let currentBrightness = 1.0;
let activeProfileName = "";
let cachedEffectsList = [];
let cachedProfilesData = [];
let profileFilter = "";
let effectFilter = "";
let cachedStudioProfiles = [];   // names of the 20 most recently used profiles, in card order
let closeToTray = true;

// Signature effects that belong to one profile each; the server sends the current list.
let EXCLUSIVE_EFFECTS = ["Apex Overdrive", "Vanguard Protocol", "Eclipse Protocol", "Rift Engine", "Dragonfire", "Target Lock"];
// Effects that stay dark until a key is pressed (Surprise me skips them); the Library payload sends the current list.
let EVENT_DRIVEN_EFFECTS = ["Echo Chamber", "Reactive Ripple", "Shockwave"];
// Exclusive effect -> its profile. While one runs, the effect is locked until another profile loads.
let EXCLUSIVE_OWNERS = {
    "Apex Overdrive": "Apex Vanguard", "Eclipse Protocol": "Phantom Eclipse", "Rift Engine": "Dimension Rift",
    "Dragonfire": "Dragon's Breath", "Target Lock": "Zone Hunter",
};

/** Name of the exclusive profile whose effect is running (its effect can't be swapped), or "". */
function exclusiveLockOwner() {
    if (!EXCLUSIVE_EFFECTS.includes(currentEffect)) return "";
    return EXCLUSIVE_OWNERS[currentEffect] || activeProfileName || currentEffect;
}

/** True (and tells the user why) when an exclusive profile is running and the effect can't change. */
function effectChangeLocked(name) {
    const owner = exclusiveLockOwner();
    if (!owner || name === currentEffect) return false;
    toast(`${owner} is an exclusive profile, so its effect is locked. Load another profile to change effects.`);
    return true;
}

// Icons shown on the effect cards.
const EFFECT_ICONS = {
    "Static": "💡",
    "Breathing": "🫁",
    "Color Wave": "🌊",
    "Spectrum Cycle": "🌈",
    "Rainbow Cycle": "🌈",
    "Heartbeat": "💓",
    "Knight Rider Scanner": "🚨",
    "Prismatic Aurora": "🌌",
    "Northern Lights": "🌌",
    "Plasma Pulse": "🔮",
    "Cyber Glitch": "⚡",
    "Cosmic Starlight": "✨",
    "Starlight Twinkle": "✨",
    "Starfield Twinkle": "✨",
    "Solar Flare": "🔥",
    "Fire & Embers": "🔥",
    "Emergency Glitch": "🚨",
    "Emergency Strobe": "🚨",
    "Binary Cascade": "🟢",
    "Digital Cascade": "🟢",
    "Matrix Green": "🟢",
    "Reactive Ripple": "⌨️",
    "Reactive Typing": "⌨️",
    "Apex Overdrive": "⚡",
    "Eclipse Protocol": "🌘",
    "Rift Engine": "🌀",
    "Dragonfire": "🐉",
    "Target Lock": "🎯",
    "Lava Lamp": "🫧",
    "Police Lights": "🚓",
    "Thunderstorm": "⛈️",
    "Sunrise Drift": "🌅",
    "Neon Sign": "🔆",
    "Dual Tone": "🌗",
    "Shockwave": "📡",
    "Typing Heat": "🌡️",
    "Key Heatmap": "🗺️",
    "Chameleon": "🦎",
    "Center Burst": "💥",
    "Morse Code": "📶",
    "Newton's Cradle": "🎱",
    "Orbit": "🪐",
    "Beat Sequencer": "🥁",
    "Charge Up": "🔋",
    "Echo Chamber": "🔁"
};
const CUSTOM_EFFECT_ICON = "🎛️";

/**
 * Profiles the Studio tab shows: the 20 most recently used, in their card order.
 * While searching, every profile in the Library is searched instead.
 */
function studioProfiles(list) {
    list = list || [];
    if (!cachedStudioProfiles.length) return list.filter(p => !p || p.collection !== "library");
    const byName = new Map(list.map(p => [String(p.name).toLowerCase(), p]));
    return cachedStudioProfiles.map(n => byName.get(n.toLowerCase())).filter(Boolean);
}

/** Take the Studio lists (recent effects and profiles) from any API answer that carries them. */
function applyStudioLists(data) {
    if (!data) return;
    let changed = false;
    if (Array.isArray(data.effects_list) && data.effects_list.join("|") !== cachedEffectsList.join("|")) {
        cachedEffectsList = data.effects_list;
        renderEffectsList(cachedEffectsList, currentEffect);
    }
    if (Array.isArray(data.studio_profiles) && data.studio_profiles.join("|") !== cachedStudioProfiles.join("|")) {
        cachedStudioProfiles = data.studio_profiles;
        changed = true;
    }
    if (Array.isArray(data.profiles_data) && data.profiles_data.length) cachedProfilesData = data.profiles_data;
    if (changed || data.profiles_data) renderProfilesList(cachedProfilesData);
}

function getProfileIcon(name) {
    const n = (name || "").toLowerCase();
    const NEW_PRESET_ICONS = {
        "retro lava": "🫧", "night patrol": "🚓", "storm chaser": "⛈️", "golden hour": "🌅",
        "vegas strip": "🎰", "yin & yang": "☯️", "mood ring": "💍", "big bang": "💥",
        "omen signal": "📶", "royal velvet": "👑", "typewriter": "📝", "sonar ping": "📡",
        "speed demon": "🏎️", "daylight": "🌤️",
        "bass drop": "🎧", "phantom eclipse": "🌘", "dimension rift": "🌀", "dragon's breath": "🐉", "zone hunter": "🎯",
    };
    if (NEW_PRESET_ICONS[n]) return NEW_PRESET_ICONS[n];
    if (n.includes("apex") || n.includes("vanguard")) return "🛡️";
    if (n.includes("sakura") || n.includes("blossom")) return "🌸";
    if (n.includes("quantum") || n.includes("prism")) return "🔮";
    if (n.includes("crimson") || n.includes("omen")) return "💎";
    if (n.includes("cyberpunk")) return "🌆";
    if (n.includes("tokyo")) return "🗼";
    if (n.includes("abyssal") || n.includes("trench") || n.includes("ocean")) return "🦑";
    if (n.includes("inferno") || n.includes("forge")) return "🌋";
    if (n.includes("glacial") || n.includes("tundra") || n.includes("ice") || n.includes("frost")) return "❄️";
    if (n.includes("acid") || n.includes("wasteland") || n.includes("toxic") || n.includes("biohazard")) return "☣️";
    if (n.includes("synthwave") || n.includes("1984") || n.includes("sunset") || n.includes("vaporwave")) return "🌇";
    if (n.includes("horizon") || n.includes("event")) return "🕳️";
    if (n.includes("bioluminescence")) return "🌿";
    if (n.includes("blood moon") || n.includes("blood")) return "🌑";
    if (n.includes("chrome") || n.includes("symphony")) return "🎼";
    if (n.includes("ghost") || n.includes("recon")) return "🎯";
    if (n.includes("hyperdrive") || n.includes("jump") || n.includes("space")) return "🚀";
    if (n.includes("valkyrie")) return "⚔️";
    if (n.includes("solar") || n.includes("corona")) return "☀️";
    if (n.includes("deep space")) return "🚀";
    if (n.includes("reactive") || n.includes("typing") || n.includes("ripple")) return "⌨️";
    if (n.includes("strobe") || n.includes("emergency")) return "🚨";
    if (n.includes("rainbow") || n.includes("spectrum")) return "🌈";
    if (n.includes("stealth") || n.includes("off") || n.includes("dark")) return "🌑";
    return "🎨";
}


document.addEventListener("DOMContentLoaded", () => {
    initApp();
    setupHeartbeat();
});

function $(id) { return document.getElementById(id); }

function isNative() {
    return !!(window.pywebview && window.pywebview.api);
}

function setupHeartbeat() {
    setInterval(() => {
        fetch("/api/heartbeat", { method: "POST" }).catch(() => {});
    }, 2000);
}

function initApp() {
    keyboard = new OmenKeyboardWidget("keyboardContainer", (clickedZone) => {
        selectSingleZone(clickedZone);
    });

    colorWheel = new ColorWheel("colorWheelCanvas", (r, g, b) => {
        handleColorWheelChange(r, g, b);
    });

    setupEventListeners();
    setupDialogs();
    updateNativeUi();
    window.addEventListener("pywebviewready", updateNativeUi);

    if (!document.hidden) connectSseStream();
    fetchStatus();
}

// -------------------------------------------------------------
// Toasts
// -------------------------------------------------------------

function toast(message, kind = "info") {
    const region = $("toastRegion");
    if (!region) return;
    // The same message already showing (e.g. clicking a locked effect again) isn't stacked twice.
    if ([...region.children].some(t => t.textContent === message && t.classList.contains("show"))) return;
    const el = document.createElement("div");
    el.className = `toast toast-${kind}`;
    el.textContent = message;
    region.appendChild(el);
    requestAnimationFrame(() => el.classList.add("show"));
    setTimeout(() => {
        el.classList.remove("show");
        setTimeout(() => el.remove(), 250);
    }, 2600);
}

// -------------------------------------------------------------
// Dialogs
// -------------------------------------------------------------

function setupDialogs() {
    document.querySelectorAll("dialog").forEach(dlg => {
        dlg.querySelectorAll("[data-close]").forEach(btn => {
            btn.addEventListener("click", () => dlg.close("cancel"));
        });
        // Click on the backdrop closes the dialog.
        dlg.addEventListener("click", (e) => {
            if (e.target === dlg) dlg.close("cancel");
        });
    });

    $("formSaveProfile").addEventListener("submit", async (e) => {
        e.preventDefault();
        const name = $("inputProfileName").value.trim();
        if (!name) return;
        const err = await saveCurrentProfile(name);
        if (err) {
            const errEl = $("saveProfileError");
            errEl.textContent = err;
            errEl.hidden = false;
            return;
        }
        $("dlgSaveProfile").close("ok");
    });
}

/** Promise-based replacement for window.confirm(). */
function confirmDialog({ title, text, okLabel = "OK", danger = true }) {
    const dlg = $("dlgConfirm");
    $("dlgConfirmTitle").textContent = title;
    $("dlgConfirmText").textContent = text;
    const ok = $("dlgConfirmOk");
    ok.textContent = okLabel;
    ok.className = `btn ${danger ? "btn-danger" : "btn-primary"}`;
    dlg.returnValue = "";
    return new Promise(resolve => {
        dlg.addEventListener("close", () => resolve(dlg.returnValue === "ok"), { once: true });
        dlg.showModal();
        ok.focus();
    });
}

function openSaveProfileDialog() {
    const input = $("inputProfileName");
    input.value = activeProfileName && !isBuiltinProfile(activeProfileName) ? activeProfileName : "";
    $("saveProfileError").hidden = true;
    $("dlgSaveProfile").showModal();
    input.focus();
    input.select();
}

// -------------------------------------------------------------
// Event wiring
// -------------------------------------------------------------

function setupEventListeners() {
    $("btnTakeControl").addEventListener("click", takeControl);
    $("btnReleaseOls").addEventListener("click", releaseToOls);
    // Arrow keys move between the two owner options, like a native radio group.
    $("btnTakeControl").closest("[role=radiogroup]").addEventListener("keydown", (e) => {
        if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"].includes(e.key)) {
            e.preventDefault();
            const toOls = isOmenFluxOwner(currentOwner);
            (toOls ? releaseToOls : takeControl)();
            $(toOls ? "btnReleaseOls" : "btnTakeControl").focus();
        }
    });

    document.querySelectorAll(".zone-pill").forEach(btn => {
        btn.addEventListener("click", () => {
            const z = btn.dataset.zone;
            if (z === "all") selectAllZones();
            else selectSingleZone(parseInt(z, 10));
        });
    });

    $("sliderSpeed").addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        currentSpeed = val;
        $("valSpeed").textContent = `${val.toFixed(1)}x`;
        setRangeFill(e.target);
        postEffectUpdateThrottled({ speed: val });
    });

    $("sliderBrightness").addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        currentBrightness = val;
        $("valBrightness").textContent = `${Math.round(val * 100)}%`;
        setRangeFill(e.target);
        postEffectUpdateThrottled({ brightness: val });
    });

    $("sliderWheelValue").addEventListener("input", (e) => {
        const val = parseFloat(e.target.value);
        $("labelWheelValue").textContent = `${Math.round(val * 100)}%`;
        colorWheel.setValue(val);
    });

    const hexInput = $("inputHex");
    hexInput.addEventListener("input", (e) => {
        const hex = normaliseHex(e.target.value);
        if (hex) $("hexSwatchPreview").style.backgroundColor = hex;
    });
    hexInput.addEventListener("change", (e) => {
        const hex = normaliseHex(e.target.value);
        if (!hex) {
            toast("Enter a colour like #FF0055", "error");
            return;
        }
        const r = parseInt(hex.slice(1, 3), 16);
        const g = parseInt(hex.slice(3, 5), 16);
        const b = parseInt(hex.slice(5, 7), 16);
        colorWheel.setColorRgb(r, g, b);
        updateHexInput(r, g, b);
        applyRgbToSelectedZones(r, g, b);
    });
    hexInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") hexInput.dispatchEvent(new Event("change"));
    });

    document.querySelectorAll(".palette-chip").forEach(chip => {
        chip.addEventListener("click", () => {
            applyHarmoniousPalette(JSON.parse(chip.dataset.palette));
            clearActiveProfile();
            toast(`${chip.dataset.name} palette applied`);
        });
    });

    $("btnRandomizePalette").addEventListener("click", randomizePalette);
    $("btnRandomizeFull").addEventListener("click", randomizeFull);
    $("btnSaveProfile").addEventListener("click", openSaveProfileDialog);

    $("effectSearch").addEventListener("input", (e) => {
        effectFilter = e.target.value.trim().toLowerCase();
        if (effectFilter && typeof lib !== "undefined" && !lib.loaded) loadLibrary();
        renderEffectsList(cachedEffectsList, currentEffect);
    });
    $("profileSearch").addEventListener("input", (e) => {
        profileFilter = e.target.value.trim().toLowerCase();
        renderProfilesList(cachedProfilesData);
    });

    // Settings
    $("btnSettings").addEventListener("click", () => {
        updateNativeUi();
        $("dlgSettings").showModal();
    });

    $("btnToggleAutostart").addEventListener("change", async (e) => {
        const want = e.target.checked;
        try {
            const res = await fetch("/api/settings/autostart", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ enabled: want })
            });
            const data = await res.json();
            updateAutostartDisplay(data.autostart);
            if (data.success === false) toast("Couldn't change the startup setting", "error");
            else toast(data.autostart ? "NYXCORE will start with Windows" : "NYXCORE won't start with Windows");
        } catch (err) {
            console.error("Failed to toggle autostart:", err);
            updateAutostartDisplay(!want);
            toast("Couldn't change the startup setting", "error");
        }
    });

    document.querySelectorAll('input[name="closeAction"]').forEach(radio => {
        radio.addEventListener("change", async () => {
            const enabled = document.querySelector('input[name="closeAction"]:checked').value === "tray";
            try {
                const res = await fetch("/api/settings/close-to-tray", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ enabled })
                });
                const data = await res.json();
                updateCloseBehaviour(data.close_to_tray);
            } catch (err) {
                console.error("Failed to save close behaviour:", err);
            }
        });
    });

    // Window actions
    $("btnRunBackground").addEventListener("click", hideToTray);

    $("btnExitApp").addEventListener("click", async () => {
        const ok = await confirmDialog({
            title: "Quit NYXCORE?",
            text: "Lighting effects stop and control goes back to OMEN Light Studio.",
            okLabel: "Quit"
        });
        if (!ok) return;
        try {
            await fetch("/api/app/quit", { method: "POST" });
        } catch (e) {}
        // The native window is closed by the app itself; a browser window closes here.
        if (!isNative()) window.close();
    });
}

function hideToTray() {
    if (isNative()) {
        window.pywebview.api.hide_to_tray();
    } else {
        window.close();
    }
}

function updateNativeUi() {
    const native = isNative();
    const row = $("closeBehaviourRow");
    if (row) row.hidden = !native;
    const about = $("aboutLine");
    if (about) about.textContent = native ? "NYXCORE · native window (WebView2)" : "NYXCORE · browser window";
}

function normaliseHex(value) {
    let v = (value || "").trim();
    if (!v.startsWith("#")) v = "#" + v;
    if (/^#[0-9A-Fa-f]{3}$/.test(v)) v = "#" + v.slice(1).split("").map(c => c + c).join("");
    return /^#[0-9A-Fa-f]{6}$/.test(v) ? v.toUpperCase() : null;
}

/** Paint the filled part of a range input (Chromium has no ::-webkit-slider-runnable-track progress). */
function setRangeFill(input) {
    const min = parseFloat(input.min || 0);
    const max = parseFloat(input.max || 1);
    const pct = ((parseFloat(input.value) - min) / (max - min)) * 100;
    input.style.setProperty("--fill", `${pct}%`);
}

// -------------------------------------------------------------
// Handover & System Status
// -------------------------------------------------------------

function isOmenFluxOwner(owner) {
    if (!owner) return false;
    const str = String(owner).toUpperCase();
    return str.includes("OMENFLUX") || str.includes("OMENPULSE") || str.includes("OMENGLOW") || str.includes("STANDALONE");
}

async function fetchStatus() {
    try {
        const res = await fetch("/api/status");
        const data = await res.json();
        if (data.active_profile && !activeProfileName) activeProfileName = data.active_profile;
        updateFullUiState(data);
    } catch (err) {
        console.warn("Status fetch failed:", err);
    }
}

function updateFullUiState(data) {
    if (!data) return;

    if (data.owner !== undefined) currentOwner = data.owner;
    if (data.ols_running !== undefined) currentOlsRunning = data.ols_running;
    if (data.ols_pid !== undefined) currentOlsPid = data.ols_pid || currentOlsPid;
    if (data.zone_colors) currentZoneColors = data.zone_colors;
    if (data.effect) currentEffect = data.effect;
    if (data.speed !== undefined) currentSpeed = data.speed;
    if (data.brightness !== undefined) currentBrightness = data.brightness;

    updateHandoverDisplay(currentOwner, currentOlsRunning, currentOlsPid);

    if (data.speed !== undefined) {
        const s = $("sliderSpeed");
        s.value = data.speed;
        setRangeFill(s);
        $("valSpeed").textContent = `${Number(data.speed).toFixed(1)}x`;
    }
    if (data.brightness !== undefined) {
        const s = $("sliderBrightness");
        s.value = data.brightness;
        setRangeFill(s);
        $("valBrightness").textContent = `${Math.round(data.brightness * 100)}%`;
    }

    if (Array.isArray(data.exclusive_effects) && data.exclusive_effects.length) {
        EXCLUSIVE_EFFECTS = data.exclusive_effects.concat(["Vanguard Protocol"]);
        if (data.exclusive_owners) EXCLUSIVE_OWNERS = data.exclusive_owners;
    }
    if (data.effects_list && data.effects_list.length > 0) {
        cachedEffectsList = data.effects_list;
    }
    if (data.studio_profiles && data.studio_profiles.length > 0) {
        cachedStudioProfiles = data.studio_profiles;
    }
    if (cachedEffectsList.length > 0) {
        renderEffectsList(cachedEffectsList, currentEffect);
    }

    if (data.profiles_data && data.profiles_data.length > 0) {
        cachedProfilesData = data.profiles_data;
    } else if (data.profiles && data.profiles.length > 0 && cachedProfilesData.length === 0) {
        cachedProfilesData = data.profiles.map(p => (typeof p === "string" ? { name: p } : p));
    }
    if (cachedProfilesData.length > 0) {
        renderProfilesList(cachedProfilesData);
    }

    if (currentZoneColors) {
        updateZoneSwatches(currentZoneColors);
        const activeColor = (selectedZones.size === 1)
            ? currentZoneColors[[...selectedZones][0]]
            : currentZoneColors[0];
        if (activeColor && colorWheel) {
            const [r, g, b] = activeColor;
            colorWheel.setColorRgb(r, g, b);
            updateHexInput(r, g, b);
        }
    }

    if (data.autostart !== undefined) updateAutostartDisplay(data.autostart);
    if (data.close_to_tray !== undefined) updateCloseBehaviour(data.close_to_tray);

    if (keyboard) keyboard.updateLighting(data.live_colors || currentZoneColors);
}

function updateHandoverDisplay(owner, olsRunning, olsPid) {
    currentOwner = owner;
    if (olsPid) currentOlsPid = olsPid;
    if (olsRunning !== undefined) currentOlsRunning = olsRunning;

    const inControl = isOmenFluxOwner(owner);
    const btnTake = $("btnTakeControl");
    const btnRelease = $("btnReleaseOls");
    btnTake.classList.toggle("active", inControl);
    btnRelease.classList.toggle("active", !inControl);
    btnTake.setAttribute("aria-checked", String(inControl));
    btnRelease.setAttribute("aria-checked", String(!inControl));
    btnTake.tabIndex = inControl ? 0 : -1;
    btnRelease.tabIndex = inControl ? -1 : 0;

    const pill = $("olsStatusPill");
    const label = $("badgeOlsStatus");
    const pidText = currentOlsPid ? ` (PID ${currentOlsPid})` : "";
    pill.classList.remove("is-paused", "is-active", "is-off");
    if (owner && String(owner).toUpperCase().includes("STANDALONE")) {
        pill.classList.add("is-off");
        label.textContent = "Light Studio not running";
        pill.title = "OMEN Light Studio isn't running, so NYXCORE drives the keyboard on its own.";
    } else if (inControl) {
        pill.classList.add("is-paused");
        label.textContent = "Light Studio paused";
        pill.title = `OMEN Light Studio's background service is paused while NYXCORE is in control${pidText}.`;
    } else {
        pill.classList.add("is-active");
        label.textContent = "Light Studio in control";
        pill.title = `OMEN Light Studio is driving the keyboard${pidText}.`;
    }
}

function updateAutostartDisplay(enabled) {
    const box = $("btnToggleAutostart");
    if (box) box.checked = !!enabled;
}

function updateCloseBehaviour(enabled) {
    closeToTray = !!enabled;
    const radio = document.querySelector(`input[name="closeAction"][value="${closeToTray ? "tray" : "quit"}"]`);
    if (radio) radio.checked = true;
}

async function takeControl() {
    try {
        const res = await fetch("/api/handover/take", { method: "POST" });
        const data = await res.json();
        updateHandoverDisplay(data.owner, true, data.ols_pid || currentOlsPid);
        toast("NYXCORE is in control");
    } catch (e) {
        console.error("Take control failed:", e);
        toast("Couldn't take control of the keyboard", "error");
    }
}

async function releaseToOls() {
    try {
        if (!currentOlsRunning) toast("Starting OMEN Light Studio…");
        const res = await fetch("/api/handover/release", { method: "POST" });
        const data = await res.json();
        updateHandoverDisplay(data.owner, data.ols_running ?? currentOlsRunning, data.ols_pid || currentOlsPid);
        if (data.success) toast("Handed control to OMEN Light Studio");
        else toast(data.error || "OMEN Light Studio couldn't take over, so NYXCORE kept control.", "error");
    } catch (e) {
        console.error("Release to OLS failed:", e);
        toast("Couldn't hand control back", "error");
    }
}

// -------------------------------------------------------------
// Real-time SSE Stream
// -------------------------------------------------------------

// The live preview stream is dropped while the window is hidden or minimized (no frames to
// draw, so no CPU spent on them) and reopened when it is shown; the reconnect's "init"
// message brings the UI back in sync.
let sseStream = null;

function connectSseStream() {
    if (sseStream) return;
    const sse = new EventSource("/api/stream?token=" + encodeURIComponent(window.OMENFLUX_TOKEN || ""));
    sseStream = sse;

    sse.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.type === "frame" && data.colors) {
                keyboard.updateLighting(data.colors);
            } else if (data.type === "owner") {
                if (data.ols_pid) currentOlsPid = data.ols_pid;
                updateHandoverDisplay(data.owner, data.ols_running ?? currentOlsRunning, data.ols_pid || currentOlsPid);
            } else if (data.type === "init") {
                updateFullUiState(data);
            }
        } catch (e) {
            console.error("SSE parse error:", e);
        }
    };

    sse.onerror = () => {
        console.warn("SSE reconnecting...");
    };
}

function disconnectSseStream() {
    if (!sseStream) return;
    sseStream.close();
    sseStream = null;
}

document.addEventListener("visibilitychange", () => {
    if (document.hidden) disconnectSseStream();
    else connectSseStream();
});

// -------------------------------------------------------------
// Zone Selection & Colour Handling
// -------------------------------------------------------------

function selectAllZones() {
    selectedZones = new Set([0, 1, 2, 3]);
    keyboard.setSelectedZones(selectedZones);
    updateZonePillStyles();
}

function selectSingleZone(z) {
    selectedZones = new Set([z]);
    keyboard.setSelectedZones(selectedZones);
    updateZonePillStyles();

    const [r, g, b] = currentZoneColors[z];
    colorWheel.setColorRgb(r, g, b);
    updateHexInput(r, g, b);
}

const ZONE_NAMES = ["WASD", "Left", "Middle", "Right"];

function updateZonePillStyles() {
    document.querySelectorAll(".zone-pill").forEach(pill => {
        const z = pill.dataset.zone;
        const on = (z === "all")
            ? selectedZones.size === 4
            : selectedZones.size === 1 && selectedZones.has(parseInt(z, 10));
        pill.classList.toggle("active", on);
        pill.setAttribute("aria-pressed", String(on));
    });
    $("keyboardContainer").classList.toggle("single-zone", selectedZones.size < 4);
    const target = $("colorTarget");
    if (target) {
        target.textContent = selectedZones.size === 4
            ? "Editing all zones"
            : `Editing ${ZONE_NAMES[[...selectedZones][0]]} zone`;
    }
}

function handleColorWheelChange(r, g, b) {
    updateHexInput(r, g, b);
    applyRgbToSelectedZones(r, g, b);
}

function updateHexInput(r, g, b) {
    const hex = "#" + [r, g, b].map(x => x.toString(16).padStart(2, "0")).join("").toUpperCase();
    const hexEl = $("inputHex");
    if (hexEl && document.activeElement !== hexEl) hexEl.value = hex;
    $("valRgb").textContent = `RGB ${r}, ${g}, ${b}`;
    $("hexSwatchPreview").style.backgroundColor = hex;
    if (colorWheel) {
        const sliderVal = $("sliderWheelValue");
        sliderVal.value = colorWheel.value;
        setRangeFill(sliderVal);
        $("labelWheelValue").textContent = `${Math.round(colorWheel.value * 100)}%`;
        const [hr, hg, hb] = colorWheel.hsvToRgb(colorWheel.hue, colorWheel.saturation, 1);
        sliderVal.style.setProperty("--hue-color", `rgb(${hr}, ${hg}, ${hb})`);
    }
}

// Colour writes are coalesced: while one request is in flight only the newest colour is kept.
let pendingColor = null;
let colorInFlight = false;

function applyRgbToSelectedZones(r, g, b) {
    for (const z of selectedZones) currentZoneColors[z] = [r, g, b];
    updateZoneSwatches(currentZoneColors);
    keyboard.updateLighting(currentZoneColors);
    pendingColor = { zones: [...selectedZones], rgb: [r, g, b] };
    clearActiveProfile();
    flushColorWrites();
}

async function flushColorWrites() {
    if (colorInFlight || !pendingColor) return;
    colorInFlight = true;
    const job = pendingColor;
    pendingColor = null;
    try {
        if (job.zones.length === 4) {
            await fetch("/api/color/all", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ colors: currentZoneColors })
            });
        } else {
            const [r, g, b] = job.rgb;
            for (const z of job.zones) {
                await fetch("/api/color/zone", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ zone: z, r, g, b })
                });
            }
        }
        updateHandoverDisplay("OmenFLUX", true, currentOlsPid);
    } catch (e) {
        console.error("Colour update failed:", e);
    } finally {
        colorInFlight = false;
        if (pendingColor) flushColorWrites();
    }
}

function updateZoneSwatches(colors) {
    for (let z = 0; z < 4; z++) {
        const [r, g, b] = colors[z];
        const css = `rgb(${r}, ${g}, ${b})`;
        const el = $(`swatchZone${z}`);
        if (el) el.style.backgroundColor = css;
        document.querySelectorAll(`[data-dot="${z}"]`).forEach(d => { d.style.backgroundColor = css; });
        document.documentElement.style.setProperty(`--c${z}`, css);
    }
}

// -------------------------------------------------------------
// Palettes & Randomisers
// -------------------------------------------------------------

async function applyHarmoniousPalette(palette) {
    if (!palette || palette.length < 4) return;
    currentZoneColors = palette.map(c => [...c]);
    updateZoneSwatches(currentZoneColors);
    if (keyboard) keyboard.updateLighting(currentZoneColors);
    if (colorWheel) {
        const first = currentZoneColors[selectedZones.size === 1 ? [...selectedZones][0] : 0];
        colorWheel.setColorRgb(...first);
        updateHexInput(...first);
    }
    try {
        const res = await fetch("/api/color/all", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ colors: currentZoneColors })
        });
        if (!res.ok) {
            for (let z = 0; z < 4; z++) {
                const [r, g, b] = currentZoneColors[z];
                await fetch("/api/color/zone", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ zone: z, r, g, b })
                });
            }
        }
    } catch (e) {
        console.error("applyHarmoniousPalette error:", e);
    }
    updateHandoverDisplay("OmenFLUX", true, currentOlsPid);
}

function generateHarmonicPalette() {
    const baseH = Math.random() * 360;
    const mode = Math.floor(Math.random() * 5);

    // Tone styles: pastel (35%), radiant tint (25%), WASD accent (15%), vivid neon (25%)
    const styleRoll = Math.random();
    let style = "vivid";
    if (styleRoll < 0.35) style = "pastel";
    else if (styleRoll < 0.60) style = "radiant_tint";
    else if (styleRoll < 0.75) style = "zone_accent";

    const palette = [];
    for (let i = 0; i < 4; i++) {
        let h = baseH;
        if (mode === 0) h = (baseH + i * 35) % 360;             // Analogous
        else if (mode === 1) h = (baseH + (i % 3) * 120) % 360; // Triadic
        else if (mode === 2) h = (baseH + (i % 2 === 0 ? 0 : 180) + (i >= 2 ? 30 : 0)) % 360; // Complementary split
        else if (mode === 3) h = (baseH + i * 90) % 360;        // Tetradic / Square
        else h = (baseH + (i === 0 ? 0 : (i === 1 ? 150 : (i === 2 ? 210 : 35)))) % 360; // Split complementary

        let s, v;
        if (style === "pastel") {
            s = 0.20 + Math.random() * 0.28;
            v = 0.95 + Math.random() * 0.05;
        } else if (style === "radiant_tint") {
            s = 0.40 + Math.random() * 0.25;
            v = 0.92 + Math.random() * 0.08;
        } else if (style === "zone_accent") {
            if (i === 0) {
                s = 0.85 + Math.random() * 0.15;
                v = 0.95 + Math.random() * 0.05;
            } else {
                s = 0.22 + Math.random() * 0.28;
                v = 0.94 + Math.random() * 0.06;
            }
        } else {
            s = 0.80 + Math.random() * 0.20;
            v = 0.90 + Math.random() * 0.10;
        }

        palette.push(colorWheel.hsvToRgb(h, s, v));
    }
    return palette;
}

function spin(btn, ms) {
    if (!btn) return;
    btn.classList.add("is-spinning");
    setTimeout(() => btn.classList.remove("is-spinning"), ms);
}

function randomizePalette() {
    spin($("btnRandomizePalette"), 600);
    applyHarmoniousPalette(generateHarmonicPalette());
    clearActiveProfile();
}

async function randomizeFull() {
    if (effectChangeLocked("")) return;
    spin($("btnRandomizeFull"), 800);
    // Pick from the whole Library: load it first if the Library view hasn't been opened yet.
    if (typeof lib !== "undefined" && !lib.loaded) await loadLibrary();
    const pick = (list) => list[Math.floor(Math.random() * list.length)];

    // About 1 in 3: load a whole profile. Exclusive ones are skipped: they lock effects, so the next press would be refused.
    const profiles = (cachedProfilesData || []).filter(p => p && p.name && p.name !== activeProfileName &&
        !p.exclusive && !EXCLUSIVE_EFFECTS.includes(p.effect));
    if (profiles.length > 0 && Math.random() < 1 / 3) {
        const p = pick(profiles);
        await loadProfile(p.name);
        if (activeProfileName === p.name) {
            renderProfilesList(cachedProfilesData);
            toast(`Surprise: ${p.name}`);
            return;
        }
    }

    // Otherwise a random effect from the whole list, minus still, dark-until-a-key and exclusive effects.
    const skip = new Set(["Static", "Stealth", "Off", ...EXCLUSIVE_EFFECTS, ...EVENT_DRIVEN_EFFECTS]);
    let dynamicEffects = allEffectNames().filter(e => !skip.has(e));
    if (dynamicEffects.length === 0) {
        dynamicEffects = ["Breathing", "Color Wave", "Spectrum Cycle", "Prismatic Aurora", "Plasma Pulse", "Cyber Glitch", "Cosmic Starlight", "Solar Flare", "Binary Cascade"];
    }
    if (dynamicEffects.length > 1) dynamicEffects = dynamicEffects.filter(e => e !== currentEffect);
    const chosenEffect = pick(dynamicEffects);
    const randomSpeed = parseFloat((0.8 + Math.random() * 1.5).toFixed(1)); // 0.8x to 2.3x

    // Colours: a generated harmony, one of the Chroma palette chips, or a random profile's colours.
    let palette = generateHarmonicPalette();
    let colorSource = "Random harmony";
    const chips = Array.from(document.querySelectorAll(".palette-chip"));
    const colorProfiles = (cachedProfilesData || []).filter(p => Array.isArray(p.zone_colors) && p.zone_colors.length === 4);
    const roll = Math.floor(Math.random() * 3);
    if (roll === 1 && chips.length > 0) {
        const chip = pick(chips);
        palette = JSON.parse(chip.dataset.palette);
        colorSource = `${chip.dataset.name} palette`;
    } else if (roll === 2 && colorProfiles.length > 0) {
        const p = pick(colorProfiles);
        palette = p.zone_colors.map(c => c.slice(0, 3));
        colorSource = `${p.name} colours`;
    }

    await applyHarmoniousPalette(palette);

    currentEffect = chosenEffect;
    currentSpeed = randomSpeed;
    const s = $("sliderSpeed");
    s.value = randomSpeed;
    setRangeFill(s);
    $("valSpeed").textContent = `${randomSpeed.toFixed(1)}x`;

    markActiveEffect(chosenEffect, true);
    clearActiveProfile();
    toast(`${chosenEffect} · ${colorSource} · ${randomSpeed.toFixed(1)}x`);

    await postEffectUpdate({ effect: chosenEffect, speed: randomSpeed });
}

// -------------------------------------------------------------
// Effects
// -------------------------------------------------------------

/** Every effect name in the Library (built-in and your own), for the Studio search. */
function allEffectNames() {
    if (typeof lib === "undefined" || !lib.loaded) return cachedEffectsList.slice();
    return lib.effects.map(e => e.name).concat(lib.customEffects.map(e => e.name));
}

function effectSearchText(name) {
    let text = name.toLowerCase();
    if (typeof lib !== "undefined" && lib.loaded) {
        const info = lib.effects.find(e => e.name === name);
        if (info) text += " " + (info.category + " " + info.description).toLowerCase();
        else if (lib.customEffects.some(e => e.name === name)) text += " custom";
    }
    return text;
}

function renderEffectsList(effects, activeEffect) {
    const deck = $("effectsDeck");
    // The exclusive Apex Overdrive has no card: the "Apex Overdrive (exclusive)" badge shows while it runs.
    // While searching, the grid shows matches from the whole Library instead of the recent 14.
    const source = effectFilter ? allEffectNames().filter(n => effectSearchText(n).includes(effectFilter)) : (effects || []);
    const names = source.filter(n => !EXCLUSIVE_EFFECTS.includes(n));
    // More than 14 matches: let the grid scroll while searching.
    deck.classList.toggle("is-searching", names.length > 14);
    const empty = $("effectsEmpty");
    if (empty) empty.hidden = !effectFilter || names.length > 0;

    const signature = names.join("|");
    if (deck.dataset.signature !== signature) {
        deck.dataset.signature = signature;
        deck.innerHTML = "";
        names.forEach(name => deck.appendChild(buildEffectTile(name)));
    }
    markActiveEffect(activeEffect, false);
}

function buildEffectTile(name) {
    const tile = document.createElement("button");
    tile.type = "button";
    tile.className = "effect-tile";
    tile.setAttribute("role", "radio");
    tile.dataset.effect = name;
    if (EXCLUSIVE_EFFECTS.includes(name)) tile.classList.add("is-exclusive");

    const icon = document.createElement("span");
    icon.className = "effect-icon";
    icon.setAttribute("aria-hidden", "true");
    const isCustom = typeof isCustomEffectName === "function" && isCustomEffectName(name);
    icon.textContent = isCustom ? CUSTOM_EFFECT_ICON : (EFFECT_ICONS[name] || "✨");
    tile.appendChild(icon);

    const label = document.createElement("span");
    label.className = "effect-name";
    label.textContent = name;
    tile.appendChild(label);

    tile.addEventListener("click", () => {
        if (EXCLUSIVE_EFFECTS.includes(name) || effectChangeLocked(name)) return;
        // Keep the loaded profile (and its colours): only the effect changes.
        currentEffect = name;
        markActiveEffect(name, false);
        postEffectUpdate({ effect: name });
        renderProfilesList(cachedProfilesData);
    });

    // Arrow keys move through the grid like a radio group.
    tile.addEventListener("keydown", (e) => {
        const tiles = [...document.querySelectorAll(".effect-tile")];
        const i = tiles.indexOf(tile);
        const cols = Math.max(1, Math.round(tile.parentElement.clientWidth / tile.offsetWidth));
        let j = null;
        if (e.key === "ArrowRight") j = i + 1;
        else if (e.key === "ArrowLeft") j = i - 1;
        else if (e.key === "ArrowDown") j = i + cols;
        else if (e.key === "ArrowUp") j = i - cols;
        else if (e.key === "Home") j = 0;
        else if (e.key === "End") j = tiles.length - 1;
        if (j !== null) {
            e.preventDefault();
            const next = tiles[Math.max(0, Math.min(tiles.length - 1, j))];
            next.focus();
            next.click();
        }
    });
    return tile;
}

function markActiveEffect(name, scroll) {
    const tiles = document.querySelectorAll(".effect-tile");
    let any = false;
    tiles.forEach(t => {
        const on = t.dataset.effect === name;
        any = any || on;
        t.classList.toggle("active", on);
        t.setAttribute("aria-checked", String(on));
        t.tabIndex = on ? 0 : -1;
        if (on && scroll) t.scrollIntoView({ behavior: "smooth", block: "nearest" });
    });
    if (!any && tiles[0]) tiles[0].tabIndex = 0;
    const exclusive = EXCLUSIVE_EFFECTS.includes(name);
    document.body.classList.toggle("effect-locked", exclusive);
    $("exclusiveEffectIndicator").hidden = !exclusive;
    if (exclusive) $("exclusiveEffectName").textContent = `${name} (exclusive)`;
    // Effects from the Library have no Studio card: name the running one in the header instead.
    const libBadge = $("libraryEffectIndicator");
    if (libBadge) {
        const inRecent = cachedEffectsList.some(n => n === name);
        libBadge.hidden = any || inRecent || exclusive || !name || tiles.length === 0;
        $("libraryEffectName").textContent = name || "";
    }
    if (typeof libraryRefresh === "function") libraryRefresh();
}

// Slider drags send at most one request per animation frame.
let pendingEffectParams = null;
let effectFrameQueued = false;
function postEffectUpdateThrottled(params) {
    pendingEffectParams = Object.assign(pendingEffectParams || {}, params);
    if (effectFrameQueued) return;
    effectFrameQueued = true;
    setTimeout(() => {
        effectFrameQueued = false;
        const p = pendingEffectParams;
        pendingEffectParams = null;
        if (p) postEffectUpdate(p);
    }, 60);
}

async function postEffectUpdate(params) {
    try {
        const res = await fetch("/api/effect", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(params)
        });
        updateHandoverDisplay("OmenFLUX", true, currentOlsPid);
        if ("effect" in params) {
            const data = await res.json();
            if (data.locked) {
                // The server refused: an exclusive profile is running. Show what is really running.
                toast(data.error);
                currentEffect = data.effect;
                markActiveEffect(data.effect, false);
                renderProfilesList(cachedProfilesData);
                return;
            }
            applyStudioLists(data);
        }
    } catch (e) {
        console.error("Effect update error:", e);
    }
}

// -------------------------------------------------------------
// Profiles
// -------------------------------------------------------------

function isBuiltinProfile(name) {
    const p = cachedProfilesData.find(x => x.name === name);
    return !!(p && p.builtin);
}

/** The loaded profile, and whether its effect has been swapped since it was loaded. */
function activeProfileState() {
    const p = activeProfileName && (cachedProfilesData || []).find(x => x.name === activeProfileName);
    if (!p) return null;
    return { profile: p, edited: (p.effect || "") !== currentEffect };
}

function clearActiveProfile() {
    activeProfileName = "";
    document.querySelectorAll(".profile-card.active").forEach(c => {
        c.classList.remove("active");
        c.setAttribute("aria-pressed", "false");
    });
}

function renderProfilesList(profiles) {
    const listEl = $("profilesVault");
    listEl.innerHTML = "";

    const recent = studioProfiles(profiles);
    $("profilesCountBadge").textContent = String(recent.length);
    // While searching, look through every profile in the Library, not just the recent 20.
    profiles = profileFilter ? (profiles || []) : recent;
    listEl.classList.toggle("is-searching", !!profileFilter);

    const visible = (profiles || []).filter(item => {
        const name = (typeof item === "string" ? item : item.name) || "";
        const effect = (item && item.effect) || "";
        return !profileFilter || name.toLowerCase().includes(profileFilter) || effect.toLowerCase().includes(profileFilter);
    });
    $("profilesEmpty").hidden = visible.length > 0;

    visible.forEach(item => {
        const name = typeof item === "string" ? item : item.name;
        const colors = item.zone_colors || [[255, 255, 255], [255, 255, 255], [255, 255, 255], [255, 255, 255]];
        const effect = item.effect || "Static";
        const exclusive = EXCLUSIVE_EFFECTS.includes(effect) || !!item.exclusive;
        const builtin = !!item.builtin;

        const li = document.createElement("li");
        li.className = "profile-item";

        const card = document.createElement("button");
        card.type = "button";
        card.className = "profile-card";
        if (exclusive) card.classList.add("is-exclusive");
        const isActive = name === activeProfileName;
        card.classList.toggle("active", isActive);
        card.setAttribute("aria-pressed", String(isActive));
        card.title = `${name} · ${effect}${exclusive ? " (exclusive)" : ""}`;

        const body = document.createElement("span");
        body.className = "profile-card-body";
        const icon = document.createElement("span");
        icon.className = "profile-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = getProfileIcon(name);
        body.appendChild(icon);

        const meta = document.createElement("span");
        meta.className = "profile-meta";
        const nameSpan = document.createElement("span");
        nameSpan.className = "profile-name";
        nameSpan.textContent = name;
        meta.appendChild(nameSpan);
        const tag = document.createElement("span");
        tag.className = "profile-effect";
        if (exclusive) {
            tag.classList.add("is-exclusive");
            tag.textContent = `${EFFECT_ICONS[effect] || "⚡"} ${effect}`;
        } else {
            const st = isActive ? activeProfileState() : null;
            if (st && st.edited) {
                tag.textContent = `${currentEffect} · edited`;
                tag.classList.add("is-edited");
                card.title = `${name} · effect swapped to ${currentEffect} (was ${effect})`;
            } else {
                tag.textContent = effect;
            }
        }
        meta.appendChild(tag);
        body.appendChild(meta);
        card.appendChild(body);

        const bar = document.createElement("span");
        bar.className = "profile-bar";
        bar.setAttribute("aria-hidden", "true");
        const cs = [0, 1, 2, 3].map(i => `rgb(${(colors[i] || [255, 255, 255]).join(",")})`);
        bar.style.background = `linear-gradient(90deg, ${cs[0]} 0%, ${cs[1]} 33%, ${cs[2]} 66%, ${cs[3]} 100%)`;
        card.appendChild(bar);

        card.addEventListener("click", () => {
            document.querySelectorAll(".profile-card").forEach(c => {
                c.classList.remove("active");
                c.setAttribute("aria-pressed", "false");
            });
            card.classList.add("active");
            card.setAttribute("aria-pressed", "true");
            activeProfileName = name;
            loadProfile(name);
        });
        li.appendChild(card);

        if (!builtin) {
            const del = document.createElement("button");
            del.type = "button";
            del.className = "btn btn-icon btn-ghost profile-delete";
            del.setAttribute("aria-label", `Delete profile ${name}`);
            del.title = "Delete profile";
            del.innerHTML = '<svg class="icon"><use href="#i-trash"/></svg>';
            del.addEventListener("click", () => requestDeleteProfile(name));
            li.appendChild(del);
            // Right-click still deletes, as before.
            card.addEventListener("contextmenu", (e) => {
                e.preventDefault();
                requestDeleteProfile(name);
            });
            const customTag = document.createElement("span");
            customTag.className = "profile-custom-tag";
            customTag.textContent = " · Custom";
            tag.appendChild(customTag);
        }

        listEl.appendChild(li);
    });
    fitProfilesGrid();
    if (typeof libraryRefresh === "function") libraryRefresh();
}

/** Size the profile grid so every profile is visible at once (no scrolling) in the two-column layout. */
const MIN_PROFILE_ROW = 40;
function fitProfilesGrid() {
    const grid = $("profilesVault");
    if (!grid) return;
    // Size rows for the whole list, so a search doesn't blow the few matches up to fill the panel.
    const n = Math.max(grid.children.length, studioProfiles(cachedProfilesData).length);
    const width = grid.clientWidth;
    const height = grid.clientHeight;
    let cols = Math.max(2, Math.floor((width + 6) / (138 + 6)));
    let rows = Math.max(1, Math.ceil(n / cols));
    // Wide but short panels: add columns (down to ~118px cards) until the rows fit.
    while (rows > 1 && (height - (rows - 1) * 6) / rows < MIN_PROFILE_ROW && (width + 6) / (cols + 1) - 6 >= 118) {
        cols += 1;
        rows = Math.ceil(n / cols);
    }
    grid.style.setProperty("--profile-cols", cols);
    grid.style.setProperty("--profile-rows", rows);
    grid.classList.toggle("is-crowded", height > 0 && (height - (rows - 1) * 6) / rows < MIN_PROFILE_ROW);
}

window.addEventListener("resize", fitProfilesGrid);

async function requestDeleteProfile(name) {
    const ok = await confirmDialog({
        title: `Delete “${name}”?`,
        text: "This custom profile will be removed. This can't be undone.",
        okLabel: "Delete"
    });
    if (ok) deleteProfile(name);
}

async function loadProfile(name) {
    try {
        const res = await fetch("/api/profile/load", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name })
        });
        const data = await res.json();
        if (data.success && data.profile) {
            activeProfileName = name;
            if (data.studio_profiles) cachedStudioProfiles = data.studio_profiles;
            updateFullUiState({
                owner: "OmenFLUX",
                ols_running: true,
                ols_pid: currentOlsPid,
                effect: data.profile.effect,
                speed: data.profile.speed,
                brightness: data.profile.brightness,
                zone_colors: data.profile.zone_colors,
                live_colors: data.profile.zone_colors
            });
            markActiveEffect(data.profile.effect, false);
        } else {
            toast(`Couldn't load ${name}`, "error");
        }
    } catch (e) {
        console.error("Load profile failed:", e);
        toast(`Couldn't load ${name}`, "error");
    }
}

/** Returns an error message, or null on success. */
async function saveCurrentProfile(name) {
    try {
        const res = await fetch("/api/profile/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            // No settings sent: the server saves what is running now.
            body: JSON.stringify({ name })
        });
        const data = await res.json();
        if (!data.success) return data.error || "Couldn't save the profile.";
        activeProfileName = name;
        if (data.profiles_data) cachedProfilesData = data.profiles_data;
        if (data.studio_profiles) cachedStudioProfiles = data.studio_profiles;
        renderProfilesList(cachedProfilesData);
        toast(`Saved “${name}”`, "success");
        return null;
    } catch (e) {
        console.error("Save profile error:", e);
        return "Couldn't save the profile.";
    }
}

async function deleteProfile(name) {
    try {
        const res = await fetch("/api/profile/delete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name })
        });
        const data = await res.json();
        if (data.success) {
            if (data.profiles_data) cachedProfilesData = data.profiles_data;
            else cachedProfilesData = cachedProfilesData.filter(p => p.name !== name);
            if (data.studio_profiles) cachedStudioProfiles = data.studio_profiles;
            if (activeProfileName === name) activeProfileName = "";
            renderProfilesList(cachedProfilesData);
            toast(`Deleted “${name}”`);
        } else {
            toast(`Couldn't delete ${name}`, "error");
        }
    } catch (e) {
        console.error("Delete profile error:", e);
    }
}
