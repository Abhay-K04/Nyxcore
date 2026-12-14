/**
 * NYXCORE Studio: Library tab.
 * Every effect and profile in one place, plus custom effects and profiles you make yourself.
 * Uses the shared state and helpers from app.js (currentEffect, cachedProfilesData, loadProfile, ...).
 */

const LIB_EFFECT_FILTERS = ["All", "Signature", "Calm", "Flow", "Energetic", "Nature", "Reactive", "Custom"];
const LIB_PROFILE_FILTERS = [
    { id: "all", label: "All" },
    { id: "exclusive", label: "Exclusive" },
    { id: "classic", label: "Classic" },
    { id: "new", label: "New" },
    { id: "yours", label: "Yours" },
];
const MAX_EFFECT_COLORS = 6;
const MIN_EFFECT_COLORS = 2;

const lib = {
    effects: [],
    customEffects: [],
    patterns: [],
    loaded: false,
    effectFilter: "All",
    effectQuery: "",
    profileFilter: "all",
    profileQuery: "",
    dirty: true,
    frameQueued: false,
    editingEffect: null,   // original name of the custom effect being edited
    editingProfile: null,  // original name of the profile being edited
};

function libIsVisible() {
    const view = $("viewLibrary");
    return view && !view.hidden;
}

function rgbToHex(c) {
    return "#" + (c || [255, 255, 255]).map(v => Math.max(0, Math.min(255, v | 0)).toString(16).padStart(2, "0")).join("");
}

function hexToRgb(hex) {
    const h = (hex || "#ffffff").replace("#", "");
    return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

function gradientOf(colors) {
    const cs = (colors || []).map(c => `rgb(${c.join(",")})`);
    if (cs.length === 0) return "var(--surface-3)";
    if (cs.length === 1) return cs[0];
    return `linear-gradient(90deg, ${cs.map((c, i) => `${c} ${Math.round((i / (cs.length - 1)) * 100)}%`).join(", ")})`;
}

function patternLabel(id) {
    return id ? id.charAt(0).toUpperCase() + id.slice(1) : "";
}

function isCustomEffectName(name) {
    return lib.customEffects.some(e => e.name.toLowerCase() === String(name || "").toLowerCase());
}

/** Called by app.js whenever the effect or the profiles change. */
function libraryRefresh() {
    lib.dirty = true;
    if (!libIsVisible() || lib.frameQueued) return;
    lib.frameQueued = true;
    requestAnimationFrame(() => {
        lib.frameQueued = false;
        renderLibrary();
    });
}

function renderLibrary() {
    if (!lib.loaded) return;
    lib.dirty = false;
    renderLibEffects();
    renderLibProfiles();
    renderEditBar();
}

/** Bar over the profiles list: shows the loaded profile and, once its effect is swapped, save/revert. */
function renderEditBar() {
    const bar = $("profileEditBar");
    if (!bar) return;
    const st = activeProfileState();
    if (!st) { bar.hidden = true; return; }
    const p = st.profile;
    const exclusive = p.exclusive || EXCLUSIVE_EFFECTS.includes(p.effect);
    bar.hidden = false;
    bar.classList.toggle("is-edited", st.edited);
    $("editBarText").textContent = st.edited
        ? `${p.name}: effect changed from ${p.effect} to ${currentEffect}. Colours kept.`
        : exclusive
            ? `${p.name} is an exclusive profile. Its effect is locked to ${p.effect}.`
            : `${p.name} is loaded. Pick an effect on the left to try it with these colours.`;
    $("editBarSave").hidden = !st.edited || p.builtin;
    $("editBarSaveNew").hidden = !st.edited || exclusive;
    $("editBarRevert").hidden = !st.edited;
}

async function saveEffectToActiveProfile() {
    const st = activeProfileState();
    if (!st) return;
    const p = st.profile;
    try {
        const res = await fetch("/api/profile/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                name: p.name, original_name: p.name, effect: currentEffect,
                zone_colors: p.zone_colors, speed: p.speed, brightness: p.brightness,
            }),
        });
        const data = await res.json();
        if (!data.success) { toast(data.error || "Couldn't save the profile.", "error"); return; }
        applyStudioLists(data);
        toast(`Saved ${currentEffect} to “${p.name}”`, "success");
    } catch (e) {
        console.error("Save to profile failed:", e);
        toast("Couldn't save the profile.", "error");
    }
}

async function loadLibrary() {
    try {
        const res = await fetch("/api/library");
        applyLibraryPayload(await res.json());
    } catch (e) {
        console.error("Library load failed:", e);
        toast("Couldn't load the Library", "error");
    }
}

function applyLibraryPayload(data) {
    if (!data) return;
    if (data.effects) lib.effects = data.effects;
    if (data.custom_effects) lib.customEffects = data.custom_effects;
    if (data.patterns) lib.patterns = data.patterns;
    if (Array.isArray(data.exclusive_effects)) EXCLUSIVE_EFFECTS = data.exclusive_effects.concat(["Vanguard Protocol"]);
    if (data.exclusive_owners) EXCLUSIVE_OWNERS = data.exclusive_owners;
    if (Array.isArray(data.event_driven_effects)) EVENT_DRIVEN_EFFECTS = data.event_driven_effects;
    lib.loaded = true;
    renderLibrary();
    // Studio lists (recent effects/profiles) may have changed, and its search may be waiting for the Library.
    applyStudioLists(data);
    if (effectFilter) renderEffectsList(cachedEffectsList, currentEffect);
}

// -------------------------------------------------------------
// View tabs
// -------------------------------------------------------------

function setView(view, focus = false) {
    const library = view === "library";
    $("viewStudio").hidden = library;
    $("viewLibrary").hidden = !library;
    document.querySelectorAll(".view-tabs [role=tab]").forEach(tab => {
        const on = tab.dataset.view === view;
        tab.classList.toggle("active", on);
        tab.setAttribute("aria-selected", String(on));
        tab.tabIndex = on ? 0 : -1;
        if (on && focus) tab.focus();
    });
    document.body.dataset.view = view;
    try { localStorage.setItem("omenflux.view", view); } catch (e) { /* storage off */ }
    if (library) {
        if (!lib.loaded) loadLibrary();
        else if (lib.dirty) renderLibrary();
    } else {
        // The Studio grids were measured while hidden: size them again.
        fitProfilesGrid();
    }
}

function setupViewTabs() {
    const tabs = [...document.querySelectorAll(".view-tabs [role=tab]")];
    tabs.forEach((tab, i) => {
        tab.addEventListener("click", () => setView(tab.dataset.view));
        tab.addEventListener("keydown", (e) => {
            let j = null;
            if (e.key === "ArrowRight") j = (i + 1) % tabs.length;
            else if (e.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
            if (j !== null) {
                e.preventDefault();
                setView(tabs[j].dataset.view, true);
            }
        });
    });
    $("libraryEffectIndicator").addEventListener("click", () => {
        lib.effectFilter = isCustomEffectName(currentEffect) ? "Custom" : "All";
        setView("library");
    });

    let saved = "studio";
    try { saved = localStorage.getItem("omenflux.view") || "studio"; } catch (e) { /* storage off */ }
    setView(saved === "library" ? "library" : "studio");
}

// -------------------------------------------------------------
// Filter chips
// -------------------------------------------------------------

function renderChips(container, items, active, onPick) {
    container.innerHTML = "";
    items.forEach(item => {
        const id = typeof item === "string" ? item : item.id;
        const label = typeof item === "string" ? item : item.label;
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "chip";
        chip.textContent = label;
        chip.setAttribute("aria-pressed", String(id === active));
        chip.classList.toggle("active", id === active);
        chip.addEventListener("click", () => onPick(id));
        container.appendChild(chip);
    });
}

// -------------------------------------------------------------
// Effects
// -------------------------------------------------------------

function libEffectItems() {
    // Signature effects lead the list; the rest keep their order.
    const builtins = lib.effects.map(e => ({ ...e, custom: false }))
        .sort((a, b) => (b.category === "Signature") - (a.category === "Signature"));
    const customs = lib.customEffects.map(e => ({
        name: e.name,
        category: "Custom",
        description: `${patternLabel(e.pattern)} pattern · ${e.colors.length} colours`,
        custom: true,
        def: e,
    }));
    return builtins.concat(customs);
}

function renderLibEffects() {
    renderChips($("libEffectFilters"), LIB_EFFECT_FILTERS, lib.effectFilter, (id) => {
        lib.effectFilter = id;
        renderLibEffects();
    });

    const all = libEffectItems();
    $("libEffectsCount").textContent = String(all.length);
    const q = lib.effectQuery;
    const items = all.filter(e =>
        (lib.effectFilter === "All" || e.category === lib.effectFilter) &&
        (!q || e.name.toLowerCase().includes(q) || (e.description || "").toLowerCase().includes(q)));

    const grid = $("libEffectsGrid");
    grid.innerHTML = "";
    items.forEach(e => grid.appendChild(buildLibEffectCard(e)));

    const empty = $("libEffectsEmpty");
    empty.hidden = items.length > 0;
    if (!items.length) {
        empty.textContent = lib.effectFilter === "Custom" && !q
            ? "You haven't made any effects yet. Use Create effect to make one."
            : "No effects match.";
    }
}

function buildLibEffectCard(e) {
    const li = document.createElement("li");
    li.className = "lib-item";
    const active = e.name === currentEffect;
    li.classList.toggle("active", active);

    const main = document.createElement("button");
    main.type = "button";
    main.className = "lib-main";
    main.setAttribute("aria-pressed", String(active));
    main.title = `Apply ${e.name}`;

    const icon = document.createElement("span");
    icon.className = "lib-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = e.custom ? CUSTOM_EFFECT_ICON : (EFFECT_ICONS[e.name] || "✨");
    main.appendChild(icon);

    const text = document.createElement("span");
    text.className = "lib-text";
    const title = document.createElement("span");
    title.className = "lib-title";
    title.textContent = e.name;
    text.appendChild(title);
    const desc = document.createElement("span");
    desc.className = "lib-desc";
    desc.textContent = e.description || "";
    text.appendChild(desc);

    const tags = document.createElement("span");
    tags.className = "lib-tags";
    const cat = document.createElement("span");
    cat.className = `tag tag-${e.category.toLowerCase()}`;
    cat.textContent = e.category;
    tags.appendChild(cat);
    if (e.custom || e.own_colors) {
        const own = document.createElement("span");
        own.className = "tag";
        own.textContent = "Own colours";
        own.title = "This effect uses its own colours, not your zone colours";
        tags.appendChild(own);
    }
    if (!e.custom && e.studio === false) {
        const fresh = document.createElement("span");
        fresh.className = "tag tag-new";
        fresh.textContent = "New";
        tags.appendChild(fresh);
    }
    if (active) {
        const on = document.createElement("span");
        on.className = "tag tag-on";
        on.textContent = "Running";
        tags.appendChild(on);
    }
    text.appendChild(tags);
    main.appendChild(text);

    if (e.custom) {
        const strip = document.createElement("span");
        strip.className = "lib-strip";
        strip.setAttribute("aria-hidden", "true");
        strip.style.background = gradientOf(e.def.colors);
        main.appendChild(strip);
    }
    main.addEventListener("click", () => applyLibEffect(e.name));
    li.appendChild(main);

    if (e.custom) {
        li.appendChild(buildActions([
            { icon: "i-pencil", label: `Edit ${e.name}`, run: () => openEffectEditor(e.def) },
            { icon: "i-trash", label: `Delete ${e.name}`, danger: true, run: () => requestDeleteCustomEffect(e.def) },
        ], li));
    }
    return li;
}

function buildActions(actions, li) {
    if (li) li.classList.add("has-actions");
    const box = document.createElement("span");
    box.className = "lib-actions";
    actions.forEach(a => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-icon btn-ghost" + (a.danger ? " btn-danger-ghost" : "");
        btn.setAttribute("aria-label", a.label);
        btn.title = a.label;
        btn.innerHTML = `<svg class="icon"><use href="#${a.icon}"/></svg>`;
        btn.addEventListener("click", a.run);
        box.appendChild(btn);
    });
    return box;
}

async function applyLibEffect(name) {
    // A loaded profile stays loaded: its colours, speed and brightness are kept, only the effect changes.
    if (effectChangeLocked(name)) return;
    const st = activeProfileState();
    currentEffect = name;
    markActiveEffect(name, false);
    await postEffectUpdate({ effect: name });
    // A custom effect brings its own speed: pick it up.
    if (isCustomEffectName(name)) fetchStatus();
    renderProfilesList(cachedProfilesData);
    const info = lib.effects.find(e => e.name === name);
    const own = isCustomEffectName(name) || (info && info.own_colors);
    if (st) {
        toast(own ? `${name} on ${st.profile.name} (this effect uses its own colours)` : `${name} on ${st.profile.name}, colours kept`);
    } else {
        toast(`${name} applied`);
    }
}

async function requestDeleteCustomEffect(def) {
    const users = cachedProfilesData.filter(p => (p.effect || "").toLowerCase() === def.name.toLowerCase());
    const extra = users.length
        ? ` ${users.length === 1 ? "1 profile uses" : users.length + " profiles use"} it and will show Static instead.`
        : "";
    const ok = await confirmDialog({
        title: `Delete “${def.name}”?`,
        text: `This custom effect will be removed. This can't be undone.${extra}`,
        okLabel: "Delete",
    });
    if (!ok) return;
    try {
        const res = await fetch("/api/custom-effect/delete", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ name: def.name }),
        });
        const data = await res.json();
        applyLibraryPayload(data);
        if (data.success) {
            toast(`Deleted “${def.name}”`);
            if (data.effect && data.effect !== currentEffect) fetchStatus();
        } else {
            toast(`Couldn't delete ${def.name}`, "error");
        }
    } catch (e) {
        console.error("Delete effect error:", e);
        toast(`Couldn't delete ${def.name}`, "error");
    }
}

// -------------------------------------------------------------
// Effect editor
// -------------------------------------------------------------

function openEffectEditor(def) {
    lib.editingEffect = def ? def.name : null;
    $("dlgEffectTitle").textContent = def ? `Edit “${def.name}”` : "Create effect";
    $("effName").value = def ? def.name : "";
    $("effError").hidden = true;

    const pattern = def ? def.pattern : "wave";
    const box = $("effPatterns");
    box.innerHTML = "";
    lib.patterns.forEach(p => {
        const label = document.createElement("label");
        label.className = "pattern-option";
        const input = document.createElement("input");
        input.type = "radio";
        input.name = "effPattern";
        input.value = p.id;
        input.checked = p.id === pattern;
        label.appendChild(input);
        const body = document.createElement("span");
        body.className = "pattern-body";
        body.innerHTML = `<span class="pattern-name"></span><span class="pattern-desc"></span>`;
        body.querySelector(".pattern-name").textContent = patternLabel(p.id);
        body.querySelector(".pattern-desc").textContent = p.description;
        label.appendChild(body);
        box.appendChild(label);
    });

    const colors = def ? def.colors : (currentZoneColors || []).slice(0, 3);
    renderEffectColors(colors.map(rgbToHex));

    const speed = def ? def.speed : 1.0;
    const s = $("effSpeed");
    s.value = speed;
    setRangeFill(s);
    $("effSpeedVal").textContent = `${Number(speed).toFixed(1)}x`;

    $("dlgEffectEditor").showModal();
    $("effName").focus();
}

function readEffectColors() {
    return [...$("effColors").querySelectorAll("input[type=color]")].map(i => i.value);
}

function renderEffectColors(hexes) {
    const box = $("effColors");
    box.innerHTML = "";
    hexes.forEach((hex, i) => {
        const item = document.createElement("span");
        item.className = "color-item";
        const input = document.createElement("input");
        input.type = "color";
        input.value = hex;
        input.setAttribute("aria-label", `Colour ${i + 1}`);
        item.appendChild(input);
        if (hexes.length > MIN_EFFECT_COLORS) {
            const rm = document.createElement("button");
            rm.type = "button";
            rm.className = "color-remove";
            rm.setAttribute("aria-label", `Remove colour ${i + 1}`);
            rm.innerHTML = '<svg class="icon"><use href="#i-x"/></svg>';
            rm.addEventListener("click", () => {
                const list = readEffectColors();
                list.splice(i, 1);
                renderEffectColors(list);
            });
            item.appendChild(rm);
        }
        box.appendChild(item);
    });
    if (hexes.length < MAX_EFFECT_COLORS) {
        const add = document.createElement("button");
        add.type = "button";
        add.className = "color-add";
        add.setAttribute("aria-label", "Add a colour");
        add.title = "Add a colour";
        add.innerHTML = '<svg class="icon"><use href="#i-plus"/></svg>';
        add.addEventListener("click", () => {
            const list = readEffectColors();
            const hue = Math.random() * 360;
            const [r, g, b] = colorWheel.hsvToRgb(hue, 1, 1);
            list.push(rgbToHex([r, g, b]));
            renderEffectColors(list);
            const inputs = $("effColors").querySelectorAll("input[type=color]");
            inputs[inputs.length - 1].focus();
        });
        box.appendChild(add);
    }
}

async function saveEffectFromEditor(apply) {
    const errEl = $("effError");
    const checked = document.querySelector('input[name="effPattern"]:checked');
    const body = {
        name: $("effName").value.trim(),
        pattern: checked ? checked.value : "",
        colors: readEffectColors(),
        speed: parseFloat($("effSpeed").value),
        original_name: lib.editingEffect || "",
    };
    if (!body.name) {
        errEl.textContent = "Give the effect a name.";
        errEl.hidden = false;
        $("effName").focus();
        return;
    }
    try {
        const res = await fetch("/api/custom-effect/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!data.success) {
            errEl.textContent = data.error || "Couldn't save the effect.";
            errEl.hidden = false;
            return;
        }
        $("dlgEffectEditor").close("ok");
        const renamedRunning = lib.editingEffect && currentEffect === lib.editingEffect;
        applyLibraryPayload(data);
        if (apply) {
            await applyLibEffect(data.effect.name);
        } else {
            if (renamedRunning) fetchStatus();
            toast(`Saved “${data.effect.name}”`, "success");
        }
    } catch (e) {
        console.error("Save effect error:", e);
        errEl.textContent = "Couldn't save the effect.";
        errEl.hidden = false;
    }
}

// -------------------------------------------------------------
// Profiles
// -------------------------------------------------------------

function profileGroup(p) {
    if (!p.builtin) return "yours";
    if (p.exclusive || EXCLUSIVE_EFFECTS.includes(p.effect)) return "exclusive";
    return p.collection === "library" ? "new" : "classic";
}

function renderLibProfiles() {
    renderChips($("libProfileFilters"), LIB_PROFILE_FILTERS, lib.profileFilter, (id) => {
        lib.profileFilter = id;
        renderLibProfiles();
    });

    const all = cachedProfilesData || [];
    $("libProfilesCount").textContent = String(all.length);
    const q = lib.profileQuery;
    const order = { exclusive: 0, yours: 1, new: 2, classic: 3 };
    const items = all
        .filter(p => (lib.profileFilter === "all" || profileGroup(p) === lib.profileFilter) &&
            (!q || p.name.toLowerCase().includes(q) || (p.effect || "").toLowerCase().includes(q)))
        .sort((a, b) => (order[profileGroup(a)] - order[profileGroup(b)]) || a.name.localeCompare(b.name));

    const grid = $("libProfilesGrid");
    grid.innerHTML = "";
    items.forEach(p => grid.appendChild(buildLibProfileCard(p)));

    const empty = $("libProfilesEmpty");
    empty.hidden = items.length > 0;
    if (!items.length) {
        empty.textContent = lib.profileFilter === "yours" && !q
            ? "You haven't made any profiles yet. Use Create profile, or copy one you like."
            : "No profiles match.";
    }
}

function buildLibProfileCard(p) {
    const li = document.createElement("li");
    li.className = "lib-item lib-profile";
    const active = p.name === activeProfileName;
    li.classList.toggle("active", active);
    const exclusive = EXCLUSIVE_EFFECTS.includes(p.effect);

    const main = document.createElement("button");
    main.type = "button";
    main.className = "lib-main";
    main.setAttribute("aria-pressed", String(active));
    main.title = `Load ${p.name}`;

    const icon = document.createElement("span");
    icon.className = "lib-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = getProfileIcon(p.name);
    main.appendChild(icon);

    const text = document.createElement("span");
    text.className = "lib-text";
    const title = document.createElement("span");
    title.className = "lib-title";
    title.textContent = p.name;
    text.appendChild(title);
    const desc = document.createElement("span");
    desc.className = "lib-desc";
    const effIcon = isCustomEffectName(p.effect) ? CUSTOM_EFFECT_ICON : (EFFECT_ICONS[p.effect] || "✨");
    desc.textContent = `${effIcon} ${p.effect} · ${Number(p.speed).toFixed(1)}x · ${Math.round(p.brightness * 100)}%`;
    if (exclusive) desc.classList.add("is-exclusive");
    const st = active ? activeProfileState() : null;
    if (st && st.edited) {
        desc.textContent = `${p.effect} → ${currentEffect} (not saved)`;
        desc.classList.add("is-edited");
    }
    text.appendChild(desc);

    const tags = document.createElement("span");
    tags.className = "lib-tags";
    const group = profileGroup(p);
    const tag = document.createElement("span");
    tag.className = `tag tag-${group}`;
    tag.textContent = { yours: "Yours", new: "New", classic: "Classic", exclusive: "Exclusive" }[group];
    li.classList.toggle("is-exclusive", group === "exclusive");
    tags.appendChild(tag);
    if (active) {
        const on = document.createElement("span");
        on.className = "tag tag-on";
        on.textContent = "Running";
        tags.appendChild(on);
    }
    text.appendChild(tags);
    main.appendChild(text);

    const strip = document.createElement("span");
    strip.className = "lib-strip";
    strip.setAttribute("aria-hidden", "true");
    strip.style.background = gradientOf(p.zone_colors);
    main.appendChild(strip);

    main.addEventListener("click", () => {
        activeProfileName = p.name;
        loadProfile(p.name).then(() => toast(`${p.name} loaded`));
    });
    li.appendChild(main);

    const actions = [];
    if (p.builtin) {
        if (!exclusive) {
            actions.push({ icon: "i-copy", label: `Make a copy of ${p.name} to edit`, run: () => openProfileEditor(p, true) });
        }
    } else {
        actions.push({ icon: "i-pencil", label: `Edit ${p.name}`, run: () => openProfileEditor(p, false) });
        actions.push({ icon: "i-trash", label: `Delete ${p.name}`, danger: true, run: () => requestDeleteProfile(p.name) });
    }
    if (actions.length) li.appendChild(buildActions(actions, li));
    return li;
}

// -------------------------------------------------------------
// Profile editor
// -------------------------------------------------------------

function fillEffectSelect(selected) {
    // Exclusive effects belong to their own profile only.
    if (EXCLUSIVE_EFFECTS.includes(selected)) selected = "Static";
    const sel = $("profEffect");
    sel.innerHTML = "";
    const groups = [
        ["Effects", lib.effects.map(e => e.name)],
        ["Your effects", lib.customEffects.map(e => e.name)],
    ];
    let found = false;
    groups.forEach(([label, names]) => {
        if (!names.length) return;
        const og = document.createElement("optgroup");
        og.label = label;
        names.forEach(n => {
            const opt = document.createElement("option");
            opt.value = n;
            opt.textContent = n;
            if (n === selected) { opt.selected = true; found = true; }
            og.appendChild(opt);
        });
        sel.appendChild(og);
    });
    if (selected && !found) {
        const opt = document.createElement("option");
        opt.value = selected;
        opt.textContent = selected;
        opt.selected = true;
        sel.prepend(opt);
    }
}

function setProfileEditorValues({ effect, zone_colors, speed, brightness }) {
    fillEffectSelect(effect || "Static");
    $("profZones").querySelectorAll("input[type=color]").forEach((input, i) => {
        input.value = rgbToHex((zone_colors || [])[i]);
    });
    const s = $("profSpeed");
    s.value = speed ?? 1.0;
    setRangeFill(s);
    $("profSpeedVal").textContent = `${Number(s.value).toFixed(1)}x`;
    const b = $("profBright");
    b.value = brightness ?? 1.0;
    setRangeFill(b);
    $("profBrightVal").textContent = `${Math.round(b.value * 100)}%`;
}

function uniqueCopyName(base) {
    const names = new Set((cachedProfilesData || []).map(p => p.name.toLowerCase()));
    let name = `${base} (copy)`.slice(0, 48);
    for (let i = 2; names.has(name.toLowerCase()); i++) name = `${base} (copy ${i})`.slice(0, 48);
    return name;
}

async function openProfileEditor(profile, isCopy) {
    if (!lib.loaded) await loadLibrary();
    lib.editingProfile = profile && !isCopy ? profile.name : null;
    $("dlgProfileTitle").textContent = !profile ? "Create profile" : isCopy ? `Copy “${profile.name}”` : `Edit “${profile.name}”`;
    $("profName").value = !profile ? "" : isCopy ? uniqueCopyName(profile.name) : profile.name;
    $("profError").hidden = true;
    setProfileEditorValues(profile || {
        effect: currentEffect, zone_colors: currentZoneColors, speed: currentSpeed, brightness: currentBrightness,
    });
    $("dlgProfileEditor").showModal();
    $("profName").focus();
    $("profName").select();
}

async function saveProfileFromEditor(apply) {
    const errEl = $("profError");
    const name = $("profName").value.trim();
    if (!name) {
        errEl.textContent = "Give the profile a name.";
        errEl.hidden = false;
        $("profName").focus();
        return;
    }
    const exists = (cachedProfilesData || []).some(p => p.name.toLowerCase() === name.toLowerCase() &&
        p.name !== lib.editingProfile);
    if (exists) {
        const taken = cachedProfilesData.find(p => p.name.toLowerCase() === name.toLowerCase());
        if (taken && taken.builtin) {
            errEl.textContent = `“${taken.name}” is a built-in profile. Pick another name.`;
            errEl.hidden = false;
            return;
        }
        const ok = await confirmDialog({
            title: `Replace “${taken ? taken.name : name}”?`,
            text: "You already have a profile with this name. Saving replaces it.",
            okLabel: "Replace",
        });
        if (!ok) return;
    }
    const zone_colors = [...$("profZones").querySelectorAll("input[type=color]")].map(i => hexToRgb(i.value));
    const body = {
        name,
        original_name: lib.editingProfile || "",
        effect: $("profEffect").value,
        zone_colors,
        speed: parseFloat($("profSpeed").value),
        brightness: parseFloat($("profBright").value),
    };
    try {
        const res = await fetch("/api/profile/save", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!data.success) {
            errEl.textContent = data.error || "Couldn't save the profile.";
            errEl.hidden = false;
            return;
        }
        $("dlgProfileEditor").close("ok");
        if (lib.editingProfile && activeProfileName === lib.editingProfile) activeProfileName = name;
        applyStudioLists(data);
        if (apply) {
            activeProfileName = name;
            await loadProfile(name);
            toast(`Saved and loaded “${name}”`, "success");
        } else {
            toast(`Saved “${name}”`, "success");
        }
    } catch (e) {
        console.error("Save profile error:", e);
        errEl.textContent = "Couldn't save the profile.";
        errEl.hidden = false;
    }
}

// -------------------------------------------------------------
// Wiring
// -------------------------------------------------------------

function bindRange(inputId, outId, fmt) {
    const input = $(inputId);
    input.addEventListener("input", () => {
        setRangeFill(input);
        $(outId).textContent = fmt(parseFloat(input.value));
    });
}

function setupLibrary() {
    setupViewTabs();
    if (!lib.loaded) loadLibrary();

    $("libEffectSearch").addEventListener("input", (e) => {
        lib.effectQuery = e.target.value.trim().toLowerCase();
        renderLibEffects();
    });
    $("libProfileSearch").addEventListener("input", (e) => {
        lib.profileQuery = e.target.value.trim().toLowerCase();
        renderLibProfiles();
    });

    $("btnNewEffect").addEventListener("click", async () => {
        if (!lib.loaded) await loadLibrary();
        openEffectEditor(null);
    });
    $("btnNewProfile").addEventListener("click", () => openProfileEditor(null, false));
    $("editBarSave").addEventListener("click", saveEffectToActiveProfile);
    $("editBarSaveNew").addEventListener("click", () => {
        const st = activeProfileState();
        if (!st) return;
        openProfileEditor({ ...st.profile, effect: currentEffect }, true);
    });
    $("editBarRevert").addEventListener("click", () => {
        const st = activeProfileState();
        if (st) loadProfile(st.profile.name).then(() => toast(`${st.profile.name} restored`));
    });

    bindRange("effSpeed", "effSpeedVal", v => `${v.toFixed(1)}x`);
    bindRange("profSpeed", "profSpeedVal", v => `${v.toFixed(1)}x`);
    bindRange("profBright", "profBrightVal", v => `${Math.round(v * 100)}%`);

    $("formEffectEditor").addEventListener("submit", (e) => { e.preventDefault(); saveEffectFromEditor(true); });
    $("effSave").addEventListener("click", () => saveEffectFromEditor(false));
    $("formProfileEditor").addEventListener("submit", (e) => { e.preventDefault(); saveProfileFromEditor(true); });
    $("profSave").addEventListener("click", () => saveProfileFromEditor(false));
    $("profUseCurrent").addEventListener("click", () => setProfileEditorValues({
        effect: currentEffect, zone_colors: currentZoneColors, speed: currentSpeed, brightness: currentBrightness,
    }));
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", setupLibrary);
} else {
    setupLibrary();
}
