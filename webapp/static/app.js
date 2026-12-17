"use strict";
// Controls -> query string -> /plot.png. The URL hash holds the same query string, so a link reproduces a plot.
(async function () {
  const $ = (s, el = document) => el.querySelector(s);
  const el = (tag, attrs = {}, ...kids) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v; else if (k === "text") n.textContent = v;
      else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
    }
    for (const c of kids.flat()) if (c != null) n.append(c);
    return n;
  };

  const opts = await (await fetch("/api/options")).json();
  const D = opts.defaults, R = opts.ranges;
  const limitBy = Object.fromEntries(opts.limits.map(l => [l.key, l]));
  const presetBy = Object.fromEntries(opts.presets.map(p => [p.key, p]));
  const setBy = Object.fromEntries(opts.marker_sets.map(s => [s.key, s]));
  const clone = o => JSON.parse(JSON.stringify(o));
  let state = clone(D);

  // ---- state <-> URL -------------------------------------------------------------------------------------------
  const LISTS = ["bands", "markers", "solar"];
  function toParams(st, extra = {}) {
    const p = new URLSearchParams();
    for (const [k, v] of Object.entries(st)) {
      if (JSON.stringify(v) === JSON.stringify(D[k]) && !LISTS.includes(k)) continue;
      if (LISTS.includes(k)) {
        if (JSON.stringify(v) === JSON.stringify(D[k])) continue;
        if (v.length === 0) p.append(k, ""); else v.forEach(x => p.append(k, x));
      } else p.set(k, typeof v === "boolean" ? (v ? "1" : "0") : String(v));
    }
    for (const [k, v] of Object.entries(extra)) p.set(k, v);
    return p;
  }
  function fromParams(q) {
    const p = new URLSearchParams(q), st = clone(D);
    for (const k of Object.keys(D)) {
      if (!p.has(k)) continue;
      if (LISTS.includes(k)) st[k] = p.getAll(k).filter(Boolean);
      else if (typeof D[k] === "boolean") st[k] = ["1", "true", "on"].includes(p.get(k));
      else if (typeof D[k] === "number") { const v = parseFloat(p.get(k)); if (!isNaN(v)) st[k] = v; }
      else st[k] = p.get(k);
    }
    return st;
  }
  if (location.hash.length > 1) state = fromParams(location.hash.slice(1));

  // ---- widgets: each registers a refresh() so reset / load-from-URL can re-sync it -----------------------------
  const refreshers = [];
  const sync = () => refreshers.forEach(f => f());
  let timer = null, inflight = null;
  const changed = () => { clearTimeout(timer); timer = setTimeout(render, 250); updateLinks(); };

  function slider(key, label, { log = false, fmt = v => String(v), min, max, step } = {}) {
    const [lo, hi] = [min ?? R[key][0], max ?? R[key][1]];
    const f = log ? Math.log10 : (x => x), inv = log ? (x => Math.pow(10, x)) : (x => x);
    const out = el("span", { class: "val" });
    const inp = el("input", { type: "range", min: f(lo), max: f(hi), step: step ?? (log ? 0.01 : (hi - lo) / 200), "aria-label": label });
    inp.addEventListener("input", () => { state[key] = +inv(+inp.value).toPrecision(3); out.textContent = fmt(state[key]); changed(); });
    refreshers.push(() => { inp.value = f(state[key]); out.textContent = fmt(state[key]); });
    return el("div", { class: "row col" }, el("div", { class: "head" }, el("label", { text: label }), out), inp);
  }
  function check(key, label, hint) {
    const inp = el("input", { type: "checkbox", id: "c-" + key });
    inp.addEventListener("change", () => { state[key] = inp.checked; changed(); });
    refreshers.push(() => { inp.checked = !!state[key]; });
    return el("div", { class: "row" }, inp, el("label", { for: "c-" + key, text: label }), hint ? el("span", { class: "hint", text: hint }) : null);
  }
  function text(key, label, ph) {
    const inp = el("input", { type: "text", id: "t-" + key, placeholder: ph || "", maxlength: 300 });
    inp.addEventListener("input", () => { state[key] = inp.value; changed(); });
    refreshers.push(() => { inp.value = state[key]; });
    return el("div", { class: "row col" }, el("label", { for: "t-" + key, text: label }), inp);
  }
  function section(title, open, ...kids) { return el("details", { class: "sec", open }, el("summary", { text: title }), kids); }
  function groupedSelect(items, placeholder, id) {
    const sel = el("select", { id }, el("option", { value: "", text: placeholder }));
    const groups = {};
    for (const it of items) (groups[it.group] ||= []).push(it);
    for (const [g, arr] of Object.entries(groups)) sel.append(el("optgroup", { label: g }, arr.map(it => el("option", { value: it.key, text: it.label }))));
    return sel;
  }
  function chipList(key, nameOf) {
    const box = el("div", { class: "chips" });
    refreshers.push(() => {
      box.replaceChildren(...state[key].map((v, i) => el("div", { class: "chip" }, el("span", { text: nameOf(v) }),
        el("button", { type: "button", "aria-label": "Remove " + nameOf(v), text: "×", onclick: () => { state[key].splice(i, 1); sync(); changed(); } }))));
      if (!state[key].length) box.replaceChildren(el("div", { class: "hint", text: "none" }));
    });
    return box;
  }
  const bandName = s => presetBy[s] ? presetBy[s].label : (() => {
    const [a, b, lab] = s.split(":"); return lab || `${limitBy[a]?.label ?? a} → ${limitBy[b]?.label ?? b}`; })();
  const markerName = s => setBy[s] ? "Set: " + setBy[s].label : (limitBy[s]?.label ?? s);

  // ---- bands ---------------------------------------------------------------------------------------------------
  const bandPreset = groupedSelect(opts.presets, "Add a preset band…", "band-preset");
  bandPreset.addEventListener("change", () => {
    if (bandPreset.value && !state.bands.includes(bandPreset.value)) { state.bands.push(bandPreset.value); sync(); changed(); }
    bandPreset.value = "";
  });
  const edges = opts.limits.map(l => ({ ...l, label: l.label + (l.single ? " (single value)" : "") }));
  const inner = groupedSelect(edges, "Inner edge…", "band-inner"), outer = groupedSelect(edges, "Outer edge…", "band-outer");
  const bandLabel = el("input", { type: "text", placeholder: "Legend label (optional)", maxlength: 80, "aria-label": "Custom band label" });
  const bandMsg = el("div", { class: "hint" });
  const addBand = el("button", { type: "button", text: "Add custom band", onclick: () => {
    if (!inner.value || !outer.value) { bandMsg.textContent = "Choose an inner and an outer edge."; return; }
    if (inner.value === outer.value) { bandMsg.textContent = "The two edges must differ."; return; }
    const lab = bandLabel.value.trim().replace(/[:\n]/g, " ");
    state.bands.push(inner.value + ":" + outer.value + (lab ? ":" + lab : ""));
    bandMsg.textContent = ""; bandLabel.value = ""; sync(); changed(); } });

  // ---- markers -------------------------------------------------------------------------------------------------
  const markerBoxes = opts.marker_sets.map(s => {
    const inp = el("input", { type: "checkbox", id: "ms-" + s.key });
    inp.addEventListener("change", () => {
      state.markers = state.markers.filter(m => m !== s.key); if (inp.checked) state.markers.push(s.key); sync(); changed(); });
    refreshers.push(() => { inp.checked = state.markers.includes(s.key); });
    return el("label", {}, inp, el("span", { text: s.label }));
  });
  const markerOne = groupedSelect(opts.limits.filter(l => l.single), "Add an individual limit…", "marker-one");
  markerOne.addEventListener("change", () => {
    if (markerOne.value && !state.markers.includes(markerOne.value)) { state.markers.push(markerOne.value); sync(); changed(); }
    markerOne.value = "";
  });

  // ---- planets -------------------------------------------------------------------------------------------------
  const solarBoxes = opts.solar.map(n => {
    const inp = el("input", { type: "checkbox", id: "sp-" + n });
    inp.addEventListener("change", () => { state.solar = state.solar.filter(x => x !== n); if (inp.checked) state.solar.push(n); changed(); });
    refreshers.push(() => { inp.checked = state.solar.includes(n); });
    return el("label", {}, inp, el("span", { text: n }));
  });
  const wm2 = v => `${v >= 1000 ? Math.round(v) : v} W/m² (${(v / 1366).toFixed(2)} × Earth)`;

  // ---- assemble ------------------------------------------------------------------------------------------------
  const C = $("#controls"); C.replaceChildren(
    section("Habitable-zone bands", true,
      el("p", { class: "hint", text: "Each band is shaded between an inner (high-flux) and an outer (low-flux) limit." }),
      chipList("bands", bandName), bandPreset,
      el("div", { class: "hint", text: "Or build your own from any two limits:" }), inner, outer, bandLabel, addBand, bandMsg,
      slider("extrap", "Extend fits past their validity range", { fmt: v => v + " K" }),
      check("legend", "Show band legend")),
    section("Single-value limits (markers)", false,
      el("p", { class: "hint", text: "Sun-only results from 3-D and other models, drawn as ticks on the Sun's row (5780 K)." }),
      el("div", { class: "checks" }, markerBoxes), chipList("markers", markerName), markerOne),
    section("Planets", true,
      el("div", { class: "checks" }, solarBoxes),
      check("archive", "NASA Exoplanet Archive planets"),
      slider("rmax", "Maximum radius", { fmt: v => v + " Earth radii" }),
      slider("smin", "Minimum instellation", { log: true, fmt: wm2 }),
      slider("smax", "Maximum instellation", { log: true, fmt: wm2 }),
      text("exclude", "Exclude (comma-separated names)", "GJ 3323 c"),
      slider("ptre", "Marker size per Earth radius", { fmt: v => v + " pt" }),
      check("labels", "Label planets"), check("archive_labels", "…including archive planets"),
      check("sizelegend", "Show planet-size key")),
    section("Axes", false,
      slider("tmin", "Temperature, minimum", { fmt: v => v + " K" }), slider("tmax", "Temperature, maximum", { fmt: v => v + " K" }),
      slider("xmin", "Instellation, low-flux edge", { log: true, fmt: v => v + " × Earth" }),
      slider("xmax", "Instellation, high-flux edge", { log: true, fmt: v => v + " × Earth" }),
      check("log", "Logarithmic instellation axis"), check("invert", "High flux on the left"),
      check("wm2", "W/m² axis on top"), check("spt", "Spectral-type axis on the right")),
    section("Appearance", false,
      check("dark", "Dark theme"), check("stars", "Example stars (to scale)"), text("title", "Title", "optional"),
      slider("w", "Width", { fmt: v => v + " in" }), slider("h", "Height", { fmt: v => v + " in" })));
  sync();

  // ---- rendering -----------------------------------------------------------------------------------------------
  const img = $("#plot"), status = $("#status"), err = $("#error");
  function updateLinks() {
    const hash = toParams(state).toString();
    history.replaceState(null, "", hash ? "#" + hash : location.pathname);
    $("#dl-png").href = "/plot.png?" + toParams(state, { download: 1, dpi: 300 });
    $("#dl-svg").href = "/plot.svg?" + toParams(state, { download: 1 });
    renderRefs();
  }
  function renderRefs() {
    const keys = new Set();
    for (const b of state.bands) {
      if (presetBy[b]) { const lim = opts.presets.find(p => p.key === b); keys.add(lim.group); }
      else b.split(":").slice(0, 2).forEach(k => limitBy[k] && keys.add(limitBy[k].group));
    }
    for (const m of state.markers) (setBy[m] ? setBy[m].limits : [m]).forEach(k => limitBy[k] && keys.add(limitBy[k].group));
    const seen = new Map();
    for (const l of opts.limits) if (keys.has(l.group) && !seen.has(l.group)) seen.set(l.group, l);
    $("#reflist").replaceChildren(...[...seen.values()].map(l => el("li", {}, l.citation + " ",
      l.doi && !l.citation.includes(l.doi) ? el("a", { href: "https://doi.org/" + l.doi, target: "_blank", rel: "noopener noreferrer", text: "doi:" + l.doi }) : null)));
    $("#refs").hidden = seen.size === 0;
  }
  async function render() {
    inflight?.abort(); inflight = new AbortController();
    status.textContent = "Rendering…"; img.classList.add("stale");
    try {
      const r = await fetch("/plot.png?" + toParams(state), { signal: inflight.signal });
      if (!r.ok) { let m = "request failed"; try { m = (await r.json()).error; } catch (e) {} throw new Error(m); }
      const blob = await r.blob(); const old = img.src;
      img.src = URL.createObjectURL(blob); img.hidden = false; if (old.startsWith("blob:")) URL.revokeObjectURL(old);
      err.hidden = true;
      const n = r.headers.get("X-HZ-Planets"), note = r.headers.get("X-HZ-Notes");
      status.textContent = `${n} planets plotted` + (note ? " — " + note : "");
    } catch (e) {
      if (e.name === "AbortError") return;
      err.textContent = e.message; err.hidden = false; status.textContent = "";
    } finally { img.classList.remove("stale"); }
  }
  $("#reset").addEventListener("click", () => { state = clone(D); sync(); changed(); });
  $("#copylink").addEventListener("click", async (ev) => {
    try { await navigator.clipboard.writeText(location.href); ev.target.textContent = "Copied"; }
    catch (e) { ev.target.textContent = "Press Ctrl+C on the address bar"; }
    setTimeout(() => ev.target.textContent = "Copy link", 1800);
  });
  window.addEventListener("hashchange", () => { state = fromParams(location.hash.slice(1)); sync(); changed(); });
  updateLinks(); render();
})();
