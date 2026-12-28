/* Skyline — frontend (vanilla JS, nessuna dipendenza esterna) */
"use strict";

/* ---------- i18n ---------- */
const LANG_OPTIONS = [["it", "Italiano"], ["en", "English"], ["es", "Español"], ["pt", "Português"], ["de", "Deutsch"], ["fr", "Français"], ["zh-CN", "简体中文"], ["ru", "Русский"]];
const LOCALE_TAGS = { it: "it-IT", en: "en-US", es: "es-ES", pt: "pt-BR", de: "de-DE", fr: "fr-FR", "zh-CN": "zh-CN", ru: "ru-RU" };
let LANG = "it", I18N = {}, nf = new Intl.NumberFormat("it-IT"), DATE_LOCALE = "it-IT";

const t = (key, vars) => {
  let s = Object.prototype.hasOwnProperty.call(I18N, key) ? I18N[key] : key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (Object.prototype.hasOwnProperty.call(vars, k) ? String(vars[k]) : m));
  return s;
};

function applyDocumentLang() {
  document.documentElement.lang = LANG;
  document.title = t("Skyline — CS2 Mod Manager per Linux");
  const pp = $(".pp-label"); if (pp) pp.textContent = t("Profilo");
  const sel = $("#profile-select"); if (sel) sel.title = t("Profilo attivo");
}

async function loadLocale(lang) {
  const tag = Object.prototype.hasOwnProperty.call(LOCALE_TAGS, lang) ? lang : "it";
  let data = null;
  try {
    const r = await fetch("locales/" + tag + ".json", { cache: "no-store" });
    if (r.ok) data = await r.json();
  } catch { /* fallback below */ }
  if (!data || typeof data !== "object") {
    LANG = "it";
    if (tag !== "it") {
      try { const r = await fetch("locales/it.json", { cache: "no-store" }); if (r.ok) data = await r.json(); } catch { data = null; }
    }
  } else LANG = tag;
  I18N = data || {};
  nf = new Intl.NumberFormat(LOCALE_TAGS[LANG] || "it-IT");
  DATE_LOCALE = LOCALE_TAGS[LANG] || "it-IT";
  applyDocumentLang();
}

/* ---------- helpers ---------- */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmtDate = iso => iso ? new Date(iso).toLocaleDateString(DATE_LOCALE, { day: "numeric", month: "short", year: "numeric" }) : "—";
const fmtSize = n => { n = +n || 0; const u = ["B", "KB", "MB", "GB"]; let i = 0; while (n >= 1024 && i < 3) { n /= 1024; i++; } return (i ? n.toFixed(1) : n) + " " + u[i]; };

async function api(path, body) {
  const opts = body !== undefined
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {};
  const r = await fetch(path, opts);
  let j;
  try { j = await r.json(); } catch { throw new Error(t("Risposta non valida dal server")); }
  if (!j.ok) throw new Error(j.error || t("Errore sconosciuto"));
  return j.data;
}

function avatar(name) {
  let h = 0; for (const c of String(name)) h = (h * 31 + c.charCodeAt(0)) % 360;
  const initials = String(name).replace(/[^a-zA-Z0-9 ]/g, "").split(/[\s_-]+/).filter(Boolean)
    .slice(0, 2).map(w => w[0].toUpperCase()).join("") || "?";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="hsl(${h},55%,38%)"/><text x="32" y="41" font-family="system-ui,sans-serif" font-size="24" font-weight="700" fill="#fff" text-anchor="middle">${initials}</text></svg>`;
  return "data:image/svg+xml," + encodeURIComponent(svg);
}
const iconImg = (url, name, cls = "mod-icon") => {
  const fb = avatar(name);
  const src = url && /^https?:\/\//.test(url) ? url : fb;
  return `<img class="${cls}" src="${esc(src)}" loading="lazy" onerror="this.onerror=null;this.src='${fb}'" alt="">`;
};

/* ---------- icone SVG inline ---------- */
const P = {
  dashboard: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
  store: '<path d="M3 9l1.5-5h15L21 9"/><path d="M3 9h18v11a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z"/><path d="M9 13h6"/>',
  puzzle: '<path d="M10 3.5a2 2 0 0 1 4 0V5h3a2 2 0 0 1 2 2v3h1.5a2 2 0 0 1 0 4H19v3a2 2 0 0 1-2 2h-3v1.5a2 2 0 0 1-4 0V19H7a2 2 0 0 1-2-2v-3H3.5a2 2 0 0 1 0-4H5V7a2 2 0 0 1 2-2h3z"/>',
  layers: '<path d="M12 2L2 7l10 5 10-5z"/><path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/>',
  cloud: '<path d="M17.5 19a4.5 4.5 0 0 0 .4-9A7 7 0 0 0 4.3 12.4 4 4 0 0 0 6 19z"/>',
  diag: '<path d="M3 12h4l2.5-7 4 14 2.5-7h5"/>',
  gear: '<circle cx="12" cy="12" r="3.2"/><path d="M19 12a7 7 0 0 0-.14-1.4l2-1.55-2-3.46-2.35.95A7 7 0 0 0 14.1 5.1L13.75 2.6h-3.5L9.9 5.1a7 7 0 0 0-2.4 1.4l-2.36-.94-2 3.46 2 1.55A7 7 0 0 0 5 12c0 .48.05.94.14 1.4l-2 1.55 2 3.46 2.35-.95a7 7 0 0 0 2.41 1.44l.35 2.5h3.5l.35-2.5a7 7 0 0 0 2.4-1.44l2.36.95 2-3.46-2-1.55c.09-.46.14-.92.14-1.4z"/>',
  play: '<path d="M6 4l14 8-14 8z"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/>',
  trash: '<path d="M3 6h18"/><path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/>',
  copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  alert: '<path d="M12 3L1.8 20.2h20.4z"/><path d="M12 10v4M12 17.5v.5"/>',
  info: '<circle cx="12" cy="12" r="9.5"/><path d="M12 11v5M12 7.5v.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
  download: '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 21h16"/>',
  star: '<path d="M12 2.5l2.9 6 6.6.9-4.8 4.6 1.2 6.5-5.9-3.1-5.9 3.1 1.2-6.5L2.5 9.4l6.6-.9z"/>',
  box: '<path d="M21 8l-9-5-9 5v8l9 5 9-5z"/><path d="M3 8l9 5 9-5"/><path d="M12 13v8"/>',
  zap: '<path d="M13 2L4 14h6l-1 8 9-12h-6z"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  broom: '<path d="M19 3l-7.5 7.5"/><path d="M11.5 10.5L4 18a2.1 2.1 0 0 0 3 3l7.5-7.5"/><path d="M14 21h7"/>',
  rocket: '<path d="M5 15c-1.5 1.5-2 5-2 5s3.5-.5 5-2"/><path d="M12 15l-3-3c.8-2.5 2-5 4-7 3-3 8-3 8-3s0 5-3 8c-2 2-4.5 3.2-7 4z"/><circle cx="15" cy="9" r="1.6"/>',
};
const icon = (n, s = 18) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || P.box}</svg>`;

/* ---------- stato globale ---------- */
const TS_ALL = "__all__";
const S = {
  page: "dashboard", state: null, mods: null, diag: null, catalog: null,
  tsQuery: "", tsCat: TS_ALL, tsSort: "downloads", tsShown: 24,
  pdx: null, pdxSelected: null, logTimer: null, renderToken: 0,
};
const PAGES = [
  ["dashboard", "Dashboard", "dashboard"],
  ["thunderstore", "Thunderstore", "store"],
  ["mods", "Le mie mod", "puzzle"],
  ["profiles", "Profili", "layers"],
  ["paradox", "Paradox Mods", "cloud"],
  ["diagnostics", "Diagnostica", "diag"],
  ["settings", "Impostazioni", "gear"],
];

function toast(msg, kind = "ok", ms = 4200) {
  const el = document.createElement("div");
  el.className = `toast toast-${kind}`;
  el.innerHTML = `<span style="flex:none;margin-top:1px">${icon(kind === "ok" ? "check" : kind === "err" ? "x" : "alert", 16)}</span><div>${msg}</div>`;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = ".3s"; setTimeout(() => el.remove(), 320); }, ms);
}

function modal({ title, body, confirmLabel = null, danger = false, input = null }) {
  return new Promise(resolve => {
    const root = $("#modal-root");
    root.innerHTML = `<div class="modal-overlay"><div class="modal">
      <h3>${esc(title)}</h3>${body ? `<p>${body}</p>` : ""}
      ${input !== null ? `<input class="input" id="modal-input" style="width:100%" value="${esc(input)}" placeholder="${esc(t("Nome..."))}">` : ""}
      <div class="modal-actions">
        <button class="btn" id="modal-cancel">${esc(t("Annulla"))}</button>
        <button class="btn ${danger ? "btn-danger" : "btn-primary"}" id="modal-ok">${esc(confirmLabel || t("Conferma"))}</button>
      </div></div></div>`;
    const close = val => { root.innerHTML = ""; resolve(val); };
    $("#modal-cancel").onclick = () => close(null);
    $(".modal-overlay").onclick = e => { if (e.target.classList.contains("modal-overlay")) close(null); };
    $("#modal-ok").onclick = () => close(input !== null ? ($("#modal-input").value.trim() || null) : true);
    if (input !== null) { const i = $("#modal-input"); i.focus(); i.select(); i.onkeydown = e => { if (e.key === "Enter") $("#modal-ok").click(); }; }
  });
}

async function withBusy(btn, fn) {
  const old = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spin"></span>`;
  try { return await fn(); }
  catch (e) { toast(esc(e.message), "err", 6500); }
  finally { btn.disabled = false; btn.innerHTML = old; }
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = document.createElement("textarea");
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand("copy"); ta.remove();
  }
  toast(t("Copiato negli appunti"), "ok", 2200);
}

/* ---------- boot / refresh ---------- */
async function refreshCore() {
  const [st, mods, diag] = await Promise.all([api("/api/state"), api("/api/mods"), api("/api/diagnostics")]);
  S.state = st; S.mods = mods; S.diag = diag;
  renderTopbar(); renderNav();
}

function renderTopbar() {
  const st = S.state;
  $("#page-title").textContent = t(PAGES.find(p => p[0] === S.page)?.[1] || "Skyline");
  const sel = $("#profile-select");
  sel.innerHTML = st.profiles.map(p =>
    `<option value="${esc(p.slug)}" ${p.active ? "selected" : ""}>${esc(p.name)} (${p.enabled_count})</option>`).join("");
  $("#launch-btn").innerHTML = `${icon("play", 15)} ${esc(t("Avvia gioco"))}`;
  const ver = $("#app-version");
  if (ver && st.version) ver.textContent = "Skyline v" + st.version;
  $("#mode-badge").innerHTML = st.mode === "demo"
    ? `<span class="mode-pill mode-demo">${icon("zap", 12)} DEMO</span>`
    : `<span class="mode-pill mode-live">${icon("check", 12)} LIVE</span>`;
}

function renderNav() {
  const upd = S.mods?.updates || 0;
  const issues = (S.diag?.summary.error || 0) + (S.diag?.summary.warn || 0);
  $("#nav").innerHTML = PAGES.map(([id, label, ic]) => {
    let badge = "";
    if (id === "mods" && upd) badge = `<span class="nav-badge">${upd}</span>`;
    if (id === "diagnostics" && issues) badge = `<span class="nav-badge" style="background:#7f1d1d;color:#fecaca">${issues}</span>`;
    return `<div class="nav-item ${S.page === id ? "active" : ""}" data-nav="${id}">${icon(ic, 18)}<span>${esc(t(label))}</span>${badge}</div>`;
  }).join("");
}

function navigate(page) {
  S.page = page;
  location.hash = "#/" + page;
  render();
}

async function render() {
  if (S.logTimer) { clearInterval(S.logTimer); S.logTimer = null; }
  const token = ++S.renderToken;
  const page = $("#page");
  renderNav(); renderTopbar();
  page.innerHTML = `<div class="loading-page"><span class="spin spin-lg"></span>${esc(t("Caricamento…"))}</div>`;
  try {
    const fn = { dashboard: pageDashboard, thunderstore: pageThunderstore, mods: pageMods, profiles: pageProfiles, paradox: pageParadox, diagnostics: pageDiag, settings: pageSettings }[S.page];
    await fn(page, token);
  } catch (e) {
    if (token === S.renderToken) page.innerHTML = `<div class="empty">${icon("alert", 40)}<h3>${esc(t("Errore"))}</h3><p>${esc(e.message)}</p></div>`;
  }
}
const stale = token => token !== S.renderToken;

/* ---------- pagina: Dashboard ---------- */
async function pageDashboard(page, token) {
  const st = S.state, d = st.detect, b = st.bepinex;
  const sum = S.diag.summary;
  const chips = [
    d.game_exists ? `<span class="chip chip-ok">${icon("check", 13)} ${esc(t("Gioco rilevato"))}</span>` : `<span class="chip chip-err">${icon("x", 13)} ${esc(t("Gioco non trovato"))}</span>`,
    d.prefix_exists ? `<span class="chip chip-ok">${icon("check", 13)} ${esc(t("Prefisso Proton"))}</span>` : `<span class="chip chip-warn">${icon("alert", 13)} ${esc(t("Prefisso da inizializzare"))}</span>`,
    d.proton_name ? `<span class="chip chip-accent">${icon("zap", 13)} ${esc(d.proton_name)}</span>` : "",
    b.installed ? `<span class="chip chip-ok">${icon("check", 13)} BepInEx ${esc(b.version || "")}</span>` : `<span class="chip chip-err">${icon("x", 13)} ${esc(t("BepInEx assente"))}</span>`,
    st.sync.in_sync ? `<span class="chip chip-ok">${icon("check", 13)} ${esc(t("Profilo sincronizzato"))}</span>` : `<span class="chip chip-warn">${icon("alert", 13)} ${esc(t("Profilo da applicare"))}</span>`,
  ].join("");
  page.innerHTML = `
  <div class="card hero section">
    <div>
      <div class="hero-title">Cities: Skylines II</div>
      <div class="muted small mono">${esc(d.game_path || t("Percorso del gioco non rilevato"))}</div>
      <div class="hero-chips">${chips}</div>
    </div>
    <div style="display:flex;gap:10px;flex-wrap:wrap">
      <button class="btn" data-action="goto" data-page="diagnostics">${icon("diag", 15)} ${esc(t("Diagnostica"))}</button>
      <button class="btn btn-primary" data-action="launch-big">${icon("play", 15)} ${esc(t("Avvia gioco"))}</button>
    </div>
  </div>
  <div class="grid grid-stats section">
    <div class="card stat stat-accent"><span class="stat-label">${esc(t("Mod attive (profilo)"))}</span><span class="stat-value">${st.enabled_count}<span class="muted" style="font-size:15px"> / ${st.mod_count}</span></span><span class="stat-sub">Thunderstore · ${esc(st.profiles.find(p => p.active)?.name || st.active_profile)}</span></div>
    <div class="card stat"><span class="stat-label">${esc(t("Playset Paradox"))}</span><span class="stat-value">${st.paradox.present ? st.paradox_playsets : "—"}</span><span class="stat-sub">${st.paradox.present ? esc(t("{size} di mod", { size: st.paradox.total_size_h })) : esc(t("cache non inizializzata"))}</span></div>
    <div class="card stat"><span class="stat-label">${esc(t("Aggiornamenti mod"))}</span><span class="stat-value" style="color:${S.mods.updates ? "var(--warn)" : "var(--ok)"}">${S.mods.updates}</span><span class="stat-sub">${S.mods.updates ? esc(t("disponibili su Thunderstore")) : esc(t("tutto aggiornato"))}</span></div>
    <div class="card stat"><span class="stat-label">${esc(t("Diagnostica"))}</span><span class="stat-value" style="color:${sum.error ? "var(--err)" : sum.warn ? "var(--warn)" : "var(--ok)"}">${sum.error ? sum.error + " ✗" : sum.warn ? sum.warn + " !" : "OK"}</span><span class="stat-sub">${esc(t("{count} controlli superati", { count: sum.ok }))}</span></div>
  </div>
  <div class="grid grid-2">
    <div class="card">
      <h3>${icon("zap", 17)} ${esc(t("Azioni rapide"))}</h3>
      <div style="display:flex;gap:9px;flex-wrap:wrap">
        <button class="btn" data-action="goto" data-page="thunderstore">${icon("store", 15)} ${esc(t("Sfoglia Thunderstore"))}</button>
        <button class="btn" data-action="apply-now">${icon("refresh", 15)} ${esc(t("Applica profilo al gioco"))}</button>
        <button class="btn" data-action="goto" data-page="profiles">${icon("layers", 15)} ${esc(t("Gestisci profili"))}</button>
        <button class="btn" data-action="goto" data-page="paradox">${icon("cloud", 15)} ${esc(t("Playset Paradox"))}</button>
      </div>
      ${st.mode === "demo" ? `<p class="small muted" style="margin-top:14px">${icon("info", 13)} ${t("Modalità demo: Steam, gioco e prefisso sono simulati in <code>demo-root/</code>, ma BepInEx e le mod installate sono reali. Sul tuo Fedora avvia <code>python3 skyline.py</code> senza <code>--demo</code>.")}</p>` : ""}
    </div>
    <div class="card">
      <h3>${icon("folder", 17)} ${esc(t("Registro attività"))}</h3>
      <div class="log-list" id="log-list"><div class="loading-page" style="padding:20px"><span class="spin"></span></div></div>
    </div>
  </div>`;
  const loadLog = async () => {
    try {
      const { log } = await api("/api/log");
      const el = $("#log-list");
      if (!el) return;
      el.innerHTML = log.length ? log.slice(0, 40).map(l => {
        const k = ["install", "uninstall", "warn", "profile", "apply", "paradox"].includes(l.kind) ? l.kind : "other";
        return `<div class="log-item"><span class="log-ts">${esc(l.ts.slice(11))}</span><span class="log-kind lk-${k}">${esc(l.kind)}</span><span>${esc(l.msg)}</span></div>`;
      }).join("") : `<p class="muted small">${esc(t("Nessuna attività registrata."))}</p>`;
    } catch { /* ignore */ }
  };
  await loadLog();
  if (!stale(token)) S.logTimer = setInterval(loadLog, 5000);
}

/* ---------- pagina: Thunderstore ---------- */
function tsFiltered() {
  let pkgs = (S.catalog?.packages || []).filter(p => !p.is_nsfw);
  const q = S.tsQuery.trim().toLowerCase();
  if (q) pkgs = pkgs.filter(p => (p.name + " " + p.owner + " " + p.description).toLowerCase().includes(q));
  if (S.tsCat !== TS_ALL) pkgs = pkgs.filter(p => p.categories.includes(S.tsCat));
  const sorters = {
    downloads: (a, b) => b.downloads - a.downloads,
    rating: (a, b) => b.rating - a.rating,
    date: (a, b) => (b.latest.date || "").localeCompare(a.latest.date || ""),
    name: (a, b) => a.name.localeCompare(b.name),
  };
  return pkgs.sort(sorters[S.tsSort]);
}

function tsGridHTML() {
  const pkgs = tsFiltered();
  const installed = new Map((S.mods?.mods || []).map(m => [m.full_name, m.version]));
  const shown = pkgs.slice(0, S.tsShown);
  const cards = shown.map(p => {
    const inst = installed.get(p.full_name);
    const same = inst === p.latest.version;
    const btn = inst === undefined
      ? `<button class="btn btn-primary btn-sm" data-action="ts-install" data-fn="${esc(p.full_name)}">${icon("download", 13)} ${esc(t("Installa"))}</button>`
      : same
        ? `<button class="btn btn-ok btn-sm" disabled>${icon("check", 13)} ${esc(t("Installata"))}</button>`
        : `<button class="btn btn-sm" data-action="ts-install" data-fn="${esc(p.full_name)}">${icon("refresh", 13)} ${esc(t("Aggiorna"))}</button>`;
    return `<div class="card mod-card">
      ${inst !== undefined ? `<span class="installed-tag badge ${same ? "badge-ok" : "badge-warn"}">${same ? esc(t("installata")) : "v" + esc(inst)}</span>` : ""}
      <div class="mod-head">${iconImg(p.icon, p.name)}
        <div style="min-width:0"><div class="mod-name">${esc(p.name.replace(/_/g, " "))}</div>
        <div class="mod-owner">${esc(t("di {owner} · v{version}", { owner: p.owner, version: p.latest.version }))}</div></div>
      </div>
      <div class="mod-desc">${esc(p.description)}</div>
      <div class="mod-foot">
        <div class="mod-meta">
          <span title="${esc(t("Download totali"))}">${icon("download", 12)} ${nf.format(p.downloads)}</span>
          <span title="${esc(t("Gradimento"))}">${icon("star", 12)} ${nf.format(p.rating)}</span>
          <span>${fmtSize(p.latest.size)}</span>
        </div>
        <div class="mod-actions">${btn}</div>
      </div>
    </div>`;
  }).join("");
  const more = pkgs.length > S.tsShown
    ? `<div style="grid-column:1/-1;text-align:center;padding:8px"><button class="btn" data-action="ts-more">${icon("plus", 14)} ${esc(t("Mostra altre ({count} rimanenti)", { count: pkgs.length - S.tsShown }))}</button></div>`
    : "";
  return { html: cards + more || `<div class="empty" style="grid-column:1/-1">${icon("search", 38)}<h3>${esc(t("Nessun risultato"))}</h3><p>${esc(t("Prova a cambiare ricerca o categoria."))}</p></div>`, count: pkgs.length };
}

function tsUpdateGrid() {
  const g = $("#ts-grid"); if (!g) return;
  const { html, count } = tsGridHTML();
  g.innerHTML = html;
  const c = $("#ts-count"); if (c) c.textContent = t("{count} pacchetti", { count });
}

async function pageThunderstore(page, token) {
  if (!S.catalog) S.catalog = await api("/api/catalog");
  if (stale(token)) return;
  const cats = [TS_ALL, ...new Set(S.catalog.packages.flatMap(p => p.categories))].sort((a, b) => a === TS_ALL ? -1 : b === TS_ALL ? 1 : a.localeCompare(b));
  const meta = S.catalog.meta;
  page.innerHTML = `
  <div class="toolbar">
    <div class="search-wrap">${icon("search", 16)}<input class="input" id="ts-search" placeholder="${esc(t("Cerca mod per nome, autore o descrizione…"))}" value="${esc(S.tsQuery)}" data-input="ts-search"></div>
    <select class="input" data-change="ts-cat">${cats.map(c => `<option value="${esc(c)}" ${c === S.tsCat ? "selected" : ""}>${esc(c === TS_ALL ? t("Tutti") : c)}</option>`).join("")}</select>
    <select class="input" data-change="ts-sort">
      <option value="downloads" ${S.tsSort === "downloads" ? "selected" : ""}>${esc(t("Più scaricate"))}</option>
      <option value="rating" ${S.tsSort === "rating" ? "selected" : ""}>${esc(t("Più apprezzate"))}</option>
      <option value="date" ${S.tsSort === "date" ? "selected" : ""}>${esc(t("Aggiornate di recente"))}</option>
      <option value="name" ${S.tsSort === "name" ? "selected" : ""}>${esc(t("Nome A→Z"))}</option>
    </select>
    <button class="btn btn-ghost" data-action="ts-refresh" title="${esc(t("Ricarica il catalogo da Thunderstore"))}">${icon("refresh", 15)}</button>
  </div>
  <p class="small muted" style="margin-bottom:14px"><span id="ts-count"></span> · ${t("sorgente: <b>{source}</b> · le mod vengono installate nel profilo attivo e applicate a BepInEx/plugins", { source: esc(meta.source) })}</p>
  <div class="mod-grid" id="ts-grid"></div>`;
  tsUpdateGrid();
}

/* ---------- pagina: Le mie mod ---------- */
async function pageMods(page, token) {
  const data = await api("/api/mods");
  S.mods = data;
  if (stale(token)) return;
  const st = S.state;
  const rows = data.mods.map(m => `
    <div class="mod-row">
      <label class="switch" title="${esc(m.enabled ? t("Disattiva") : t("Attiva"))}"><input type="checkbox" ${m.enabled ? "checked" : ""} data-change="mod-toggle" data-fn="${esc(m.full_name)}"><span class="track"></span></label>
      ${iconImg(m.icon, m.name)}
      <div class="mod-row-main">
        <div class="mod-row-title">${esc(m.name.replace(/_/g, " "))}
          <span class="badge badge-accent">v${esc(m.version)}</span>
          ${m.update_available ? `<span class="badge badge-warn">→ v${esc(m.latest_version)}</span>` : ""}
        </div>
        <div class="mod-row-sub">${esc(t("di {owner} · {size} · installata {date}", { owner: m.owner, size: fmtSize(m.size), date: m.installed_at || "" }))}${m.deps?.length ? " " + esc(t("· {count} dipendenze", { count: m.deps.length })) : ""}</div>
      </div>
      <div class="mod-row-actions">
        ${m.update_available ? `<button class="btn btn-sm" data-action="mod-update" data-fn="${esc(m.full_name)}">${icon("refresh", 13)} ${esc(t("Aggiorna"))}</button>` : ""}
        <button class="btn btn-danger btn-sm" data-action="mod-uninstall" data-fn="${esc(m.full_name)}" title="${esc(t("Disinstalla"))}">${icon("trash", 13)}</button>
      </div>
    </div>`).join("");
  page.innerHTML = `
  <div class="toolbar">
    <span class="chip ${st.sync.in_sync ? "chip-ok" : "chip-warn"}">${icon(st.sync.in_sync ? "check" : "alert", 13)} ${esc(st.sync.in_sync ? t("Sincronizzato col gioco") : t("Da applicare al gioco"))}</span>
    <span class="chip">${icon("layers", 13)} ${esc(t("Profilo: {name}", { name: st.profiles.find(p => p.active)?.name || st.active_profile }))}</span>
    <div style="margin-left:auto;display:flex;gap:9px">
      ${data.updates ? `<button class="btn" data-action="mod-update-all">${icon("refresh", 14)} ${esc(t("Aggiorna tutte ({count})", { count: data.updates }))}</button>` : ""}
      <button class="btn btn-primary" data-action="apply-now">${icon("zap", 14)} ${esc(t("Applica al gioco"))}</button>
    </div>
  </div>
  ${data.mods.length ? `<div class="card list-card">${rows}</div>` : `
  <div class="card empty">${icon("puzzle", 42)}<h3>${esc(t("Nessuna mod in questo profilo"))}</h3>
    <p>${esc(t("Sfoglia il catalogo Thunderstore e installa la tua prima mod."))}</p>
    <button class="btn btn-primary" style="margin-top:14px" data-action="goto" data-page="thunderstore">${icon("store", 15)} ${esc(t("Vai a Thunderstore"))}</button></div>`}
  <p class="small muted" style="margin-top:14px">${icon("info", 13)} ${t("Le mod disattivate restano nel profilo ma non vengono copiate in <code>BepInEx/plugins</code>. Skyline gestisce solo le proprie cartelle: le mod aggiunte a mano non vengono toccate.")}</p>`;
  renderNav();
}

/* ---------- pagina: Profili ---------- */
async function pageProfiles(page, token) {
  const { profiles } = await api("/api/profiles");
  if (stale(token)) return;
  const cards = profiles.map(p => `
    <div class="card profile-card ${p.active ? "active-profile" : ""}">
      <div class="profile-name">${icon("layers", 17)} ${esc(p.name)} ${p.active ? `<span class="badge badge-accent">${esc(t("attivo"))}</span>` : ""}</div>
      <div class="muted small">${esc(t("{enabled} mod attive su {total} · creato {date}", { enabled: p.enabled_count, total: p.mod_count, date: (p.created || "").slice(0, 10) }))}</div>
      <div class="profile-actions">
        ${p.active ? `<button class="btn btn-sm" data-action="apply-now">${icon("zap", 13)} ${esc(t("Applica"))}</button>`
      : `<button class="btn btn-primary btn-sm" data-action="prof-activate" data-slug="${esc(p.slug)}">${icon("check", 13)} ${esc(t("Attiva"))}</button>`}
        <button class="btn btn-sm" data-action="prof-duplicate" data-slug="${esc(p.slug)}" data-name="${esc(p.name)}">${icon("copy", 13)} ${esc(t("Duplica"))}</button>
        <button class="btn btn-danger btn-sm" data-action="prof-delete" data-slug="${esc(p.slug)}" data-name="${esc(p.name)}" ${p.active ? `disabled title="${esc(t("Non puoi eliminare il profilo attivo"))}"` : ""}>${icon("trash", 13)}</button>
      </div>
    </div>`).join("");
  page.innerHTML = `
  <div class="grid grid-3 section">${cards}
    <div class="card profile-card" style="border-style:dashed">
      <div class="profile-name">${icon("plus", 17)} ${esc(t("Nuovo profilo"))}</div>
      <input class="input" id="new-profile-name" placeholder="${esc(t("Es. Vanilla+, Realistic, Test…"))}" maxlength="40">
      <div class="profile-actions"><button class="btn btn-primary btn-sm" data-action="prof-create">${icon("plus", 13)} ${esc(t("Crea profilo"))}</button></div>
    </div>
  </div>
  <div class="card note-card">${icon("info", 14)} <b>${esc(t("Come funzionano i profili"))}</b>
    <p style="margin-top:6px">${t("Ogni profilo conserva il proprio set di mod Thunderstore. Quando attivi o applichi un profilo, Skyline sincronizza <code>BepInEx/plugins</code> del gioco: rimuove solo le cartelle che ha creato lui (tracciate in <code>.skyline-managed.json</code>) e copia quelle del profilo attivo. I playset Paradox si gestiscono nella pagina dedicata.")}</p>
  </div>`;
}

/* ---------- pagina: Paradox ---------- */
async function pageParadox(page, token) {
  const pdx = await api("/api/paradox");
  S.pdx = pdx;
  if (stale(token)) return;
  if (!pdx.present) {
    page.innerHTML = `<div class="card empty">${icon("cloud", 44)}<h3>${esc(t("Paradox Mods non inizializzato"))}</h3>
      <p>${esc(pdx.reason || "")}</p>
      <p class="small" style="margin-top:10px">${t("Percorso cercato: <code>&lt;prefisso&gt;/drive_c/users/steamuser/AppData/LocalLow/Colossal Order/Cities Skylines II/.cache/Mods</code>")}</p></div>`;
    return;
  }
  if (!S.pdxSelected || !pdx.playsets.some(p => p.id === S.pdxSelected))
    S.pdxSelected = pdx.active_id || pdx.playsets[0]?.id;
  const sel = pdx.playsets.find(p => p.id === S.pdxSelected);
  const psList = pdx.playsets.map(ps => `
    <div class="playset ${ps.id === S.pdxSelected ? "selected" : ""}" data-action="pdx-select" data-id="${esc(ps.id)}">
      <div class="playset-name">${ps.active ? `<span class="badge badge-ok">${esc(t("attivo"))}</span>` : ""} ${esc(ps.name)}</div>
      <div class="playset-sub">${esc(t("{enabled} mod attive / {total}", { enabled: ps.mods.filter(m => m.enabled).length, total: ps.mods.length }))}</div>
      ${ps.active ? "" : `<button class="btn btn-sm" style="margin-top:8px" data-action="pdx-activate" data-id="${esc(ps.id)}" data-name="${esc(ps.name)}">${icon("check", 12)} ${esc(t("Attiva questo playset"))}</button>`}
    </div>`).join("");
  const modRows = sel ? (sel.mods.length ? sel.mods.map(m => `
    <div class="pdx-mod">
      <label class="switch"><input type="checkbox" ${m.enabled ? "checked" : ""} data-change="pdx-toggle" data-ps="${esc(sel.id)}" data-mid="${esc(m.id)}"><span class="track"></span></label>
      ${iconImg("", m.name, "mod-icon")}
      <div class="mod-row-main">
        <div class="mod-row-title">${esc(m.name)} ${m.version ? `<span class="badge badge-accent">v${esc(m.version)}</span>` : ""}</div>
        <div class="mod-row-sub">ID ${esc(m.id)} ${m.size ? "· " + fmtSize(m.size) : ""}</div>
      </div>
    </div>`).join("") : `<div class="empty" style="padding:30px">${icon("cloud", 34)}<p>${esc(t("Playset vuoto: nessuna mod."))}</p></div>`) : "";
  page.innerHTML = `
  <div class="toolbar">
    <span class="chip chip-accent">${icon("cloud", 13)} ${esc(t("{size} di mod scaricate", { size: pdx.total_size_h }))}</span>
    <span class="chip">${esc(t("{count} playset", { count: pdx.playsets.length }))}</span>
    <div style="margin-left:auto"><button class="btn" data-action="pdx-cleanup">${icon("broom", 14)} ${esc(t("Pulisci versioni vecchie"))}</button></div>
  </div>
  <div class="pdx-layout">
    <div><div class="section-title" style="margin-top:0">${esc(t("Playset"))}</div>${psList}</div>
    <div class="card list-card" style="padding:0">
      <div style="padding:14px 16px;border-bottom:1px solid var(--border);font-weight:700">${icon("puzzle", 15)} ${esc(t("Mod nel playset «{name}»", { name: sel?.name || "" }))}</div>
      ${modRows}
    </div>
  </div>
  <div class="card note-card" style="margin-top:16px">${icon("info", 14)} <b>${esc(t("Nota sulla sincronizzazione"))}</b>
    <p style="margin-top:6px">${t("I playset Paradox sono salvati nel prefisso Proton (<code>playset_config.json</code>) ma vengono sincronizzati col server Paradox all'avvio del gioco: le modifiche fatte qui possono essere sovrascritte dalla sync in-game. Skyline crea sempre un backup <code>.bak</code> prima di scrivere.")} ${pdx.schema_known ? "" : `<b>${esc(t("Schema del file non riconosciuto: modifica manuale consigliata."))}</b>`}</p>
  </div>
  <details class="raw"><summary>${esc(t("Mostra JSON grezzi (playset_config.json / mod_directory.json)"))}</summary>
    <pre>${esc(JSON.stringify(pdx.raw || {}, null, 2))}</pre></details>`;
}

/* ---------- pagina: Diagnostica ---------- */
async function pageDiag(page, token) {
  const diag = await api("/api/diagnostics");
  S.diag = diag;
  if (stale(token)) return;
  renderNav();
  const sum = diag.summary;
  const statusIcon = { ok: "check", warn: "alert", error: "x", info: "info" };
  const srcIcon = { configured: "check", ok: "check", missing: "x", invalid: "x", disabled: "x", unreadable: "alert", unknown: "alert", no_block: "info" };
  const srcCls = s => s === "configured" || s === "ok" ? "ok" : (s === "missing" || s === "invalid" || s === "disabled" || s === "unreadable") ? "err" : s === "no_block" ? "info" : "warn";
  const srcList = c => (c.sources && c.sources.length ? `<div class="src-list">${c.sources.map(s => `
    <div class="src-row">
      <span class="check-icon ci-${srcCls(s.status)} src-badge">${icon(srcIcon[s.status] || "info", 12)}</span>
      <div class="src-main">
        <div class="src-head"><b>${esc(s.account_name)}</b>
          ${s.global ? `<span class="badge">${esc(t("config.vdf globale"))}</span>` : `<span class="badge">${esc(t("account"))}</span>`}
          ${s.most_recent ? `<span class="badge badge-ok">${esc(t("più recente"))}</span>` : ""}
          ${s.selected ? `<span class="badge badge-accent">${esc(t("usato da Skyline"))}</span>` : ""}
          ${s.inherited ? `<span class="badge badge-accent">${esc(t("ereditato"))}</span>` : ""}</div>
        <code class="src-path">${esc(s.path)}</code>
        <div class="src-opts">${s.options ? esc(s.options) : `<i>${esc(t("nessuna opzione di avvio"))}</i>`}</div>
        ${s.error ? `<div class="src-err">${esc(s.error)}</div>` : ""}
      </div>
    </div>`).join("")}</div>` : "");
  const checks = diag.checks.map(c => `
    <div class="check">
      <div class="check-icon ci-${c.status}">${icon(statusIcon[c.status], 15)}</div>
      <div class="check-main">
        <div class="check-title">${esc(c.title)}</div>
        <div class="check-detail">${esc(c.detail)}</div>
        ${c.copy ? `<div class="copybox"><code>${esc(c.copy)}</code><button class="btn btn-ghost btn-sm" data-action="copy" data-copy="${esc(c.copy)}" title="${esc(t("Copia"))}">${icon("copy", 13)}</button></div>` : ""}
        ${srcList(c)}
      </div>
      <div class="check-actions">
        ${c.fix ? `<button class="btn btn-primary btn-sm" data-action="fix" data-fix="${esc(c.fix.id)}">${icon("zap", 13)} ${esc(c.fix.label)}</button>` : ""}
      </div>
    </div>`).join("");
  const notes = diag.notes.map(n => `
    <div class="card note-card"><h4>${icon("info", 14)} ${esc(n.title)}</h4><p>${esc(n.body)}</p></div>`).join("");
  page.innerHTML = `
  <div class="toolbar">
    <span class="chip chip-ok">${icon("check", 13)} ${sum.ok} OK</span>
    <span class="chip chip-warn">${icon("alert", 13)} ${esc(t("{count} avvisi", { count: sum.warn }))}</span>
    <span class="chip chip-err">${icon("x", 13)} ${esc(t("{count} errori", { count: sum.error }))}</span>
    <span class="chip chip-info">${icon("info", 13)} ${esc(t("{count} info", { count: sum.info }))}</span>
    <div style="margin-left:auto"><button class="btn" data-action="diag-refresh">${icon("refresh", 14)} ${esc(t("Riesegui controlli"))}</button></div>
  </div>
  <div class="card list-card section">${checks}</div>
  <div class="section-title">${icon("rocket", 15)} ${esc(t("Note di compatibilità Linux / Proton"))}</div>
  <div class="grid grid-3">${notes}</div>`;
}

/* ---------- pagina: Impostazioni ---------- */
async function pageSettings(page, token) {
  const s = await api("/api/settings");
  if (stale(token)) return;
  const d = s.detect, c = s.config;
  page.innerHTML = `
  <div class="grid grid-2">
    <div class="card">
      <h3>${icon("folder", 17)} ${esc(t("Percorsi (override manuali)"))}</h3>
      <p class="small muted" style="margin-bottom:14px">${esc(t("Lascia vuoto per il rilevamento automatico. Utile per librerie Steam su altri dischi o prefissi Lutris/Heroic."))}</p>
      <div class="form-row"><label>${esc(t("Radice Steam"))}</label>
        <input class="input" id="set-steam" value="${esc(c.steam_root || "")}" placeholder="${esc(d.steam_root || "~/.local/share/Steam")}">
        <span class="hint">${esc(t("Rilevata: {path}", { path: d.steam_root || t("nessuna") }))} ${d.flatpak ? "(Flatpak)" : ""}</span></div>
      <div class="form-row"><label>${esc(t("Cartella del gioco"))}</label>
        <input class="input" id="set-game" value="${esc(c.game_path || "")}" placeholder="${esc(d.game_path || "…/steamapps/common/Cities Skylines II")}">
        <span class="hint">${esc(t("Rilevata: {path}", { path: d.game_path || t("nessuna") }))}</span></div>
      <div class="form-row"><label>${esc(t("Prefisso Proton (pfx)"))}</label>
        <input class="input" id="set-prefix" value="${esc(c.prefix_path || "")}" placeholder="${esc(d.prefix_path || "…/steamapps/compatdata/949230/pfx")}">
        <span class="hint">${esc(t("Rilevato: {path}", { path: d.prefix_path || t("nessuno") }))}</span></div>
      <div class="form-row"><label>${esc(t("Account Steam (launch options)"))}</label>
        <select class="input" id="set-account">
          <option value="">${esc(t("Automatico (account più recente)"))}</option>
          ${(d.steam_accounts || []).map(a => `<option value="${esc(a.id)}" ${String(c.steam_account_id || "") === a.id ? "selected" : ""}>${esc(a.name)}${a.most_recent ? " · " + esc(t("più recente")) : ""}</option>`).join("")}
        </select>
        <span class="hint">${esc(t("Valore letto ora:"))} <code>${esc(d.launch_options || t("nessuna opzione"))}</code>${d.launch_inherited ? " " + esc(t("(ereditata da config.vdf)")) : ""}</span></div>
      <label class="checkbox-row"><input type="checkbox" id="set-autoapply" ${c.auto_apply ? "checked" : ""}> ${esc(t("Applica automaticamente il profilo al gioco a ogni modifica"))}</label>
      <button class="btn btn-primary" data-action="settings-save">${icon("check", 14)} ${esc(t("Salva impostazioni"))}</button>
    </div>
    <div>
      <div class="card section">
        <h3>${icon("gear", 17)} ${esc(t("Lingua dell'interfaccia"))}</h3>
        <div class="form-row"><label for="set-lang">${esc(t("Lingua"))}</label>
          <select class="input" id="set-lang">${LANG_OPTIONS.map(([code, name]) => `<option value="${code}" ${code === LANG ? "selected" : ""}>${esc(name)}</option>`).join("")}</select>
          <span class="hint">${esc(t("Si applica a tutta l'interfaccia dopo il salvataggio."))}</span></div>
      </div>
      <div class="card section">
        <h3>${icon("store", 17)} ${esc(t("Catalogo Thunderstore"))}</h3>
        <p class="small muted">${t("Community: <code>cities-skylines-ii</code> · cache locale con TTL 10 min, snapshot offline incluso.")}</p>
        <button class="btn" style="margin-top:12px" data-action="ts-refresh">${icon("refresh", 14)} ${esc(t("Aggiorna catalogo ora"))}</button>
      </div>
      ${s.demo ? `<div class="card section">
        <h3>${icon("zap", 17)} ${esc(t("Modalità demo"))}</h3>
        <p class="small muted">${t("Steam, gioco e prefisso sono simulati in <code>demo-root/</code>; BepInEx e mod sono reali. Sul tuo Fedora: <code>python3 skyline.py</code> (senza --demo).")}</p>
        <button class="btn btn-danger" style="margin-top:12px" data-action="demo-reseed">${icon("refresh", 14)} ${esc(t("Ricrea ambiente demo"))}</button>
      </div>` : ""}
      <div class="card">
        <h3>${icon("info", 17)} ${esc(t("Informazioni"))}</h3>
        <p class="small muted">${esc(t("Skyline v{version} · mod manager per Cities: Skylines II su Linux, ispirato a Skyve.", { version: S.state?.version || "0.2.0" }))}<br>
        ${esc(t("Backend: solo libreria standard Python (nessuna dipendenza)."))}<br>
        ${esc(t("Link utili:"))} <a href="https://thunderstore.io/c/cities-skylines-ii/" target="_blank" rel="noopener">Thunderstore CS2</a> ·
        <a href="https://docs.bepinex.dev/master/articles/advanced/steam_interop.html" target="_blank" rel="noopener">BepInEx su Proton</a> ·
        <a href="https://www.protondb.com/app/949230" target="_blank" rel="noopener">ProtonDB CS2</a></p>
      </div>
    </div>
  </div>`;
}

/* ---------- azioni (delegation) ---------- */
const actions = {
  goto: el => navigate(el.dataset.page),
  copy: el => copyText(el.dataset.copy),
  launch: async el => withBusy(el, async () => {
    const r = await api("/api/launch", {});
    toast(r.simulated ? esc(r.msg) : esc(t("Gioco avviato tramite Steam")), "ok");
  }),
  "launch-big": async el => withBusy(el, async () => {
    const r = await api("/api/launch", {});
    toast(r.simulated ? esc(r.msg) : esc(t("Gioco avviato tramite Steam")), "ok");
  }),
  "apply-now": async el => withBusy(el, async () => {
    const r = await api("/api/profiles/apply", {});
    toast(t("Profilo applicato: <b>{count}</b> mod in BepInEx/plugins", { count: r.applied.length }), "ok");
    await refreshCore(); render();
  }),
  "ts-install": async el => withBusy(el, async () => {
    const r = await api("/api/mods/install", { full_name: el.dataset.fn });
    let msg = t("Installata <b>{name}</b>", { name: esc(el.dataset.fn) });
    if (r.installed.length > 1) msg += " " + esc(t("+ {count} dipendenze", { count: r.installed.length - 1 }));
    if (r.bepinex) msg += ` · BepInEx ${esc(r.bepinex)}`;
    toast(msg, "ok");
    r.warnings?.forEach(w => toast(esc(w), "warn", 6000));
    await refreshCore();
    const sc = $("#page").scrollTop; tsUpdateGrid(); $("#page").scrollTop = sc;
  }),
  "ts-more": () => { S.tsShown += 24; tsUpdateGrid(); },
  "ts-refresh": async el => withBusy(el, async () => {
    const r = await api("/api/catalog/refresh", {});
    S.catalog = await api("/api/catalog");
    toast(esc(t("Catalogo aggiornato: {count} pacchetti ({source})", { count: r.meta.count, source: r.meta.source })), "ok");
    if (S.page === "thunderstore") render();
  }),
  "mod-update": async el => withBusy(el, async () => {
    await api("/api/mods/update", { full_name: el.dataset.fn });
    toast(t("<b>{name}</b> aggiornata", { name: esc(el.dataset.fn) }), "ok");
    await refreshCore(); render();
  }),
  "mod-update-all": async el => withBusy(el, async () => {
    const r = await api("/api/mods/update-all", {});
    toast(esc(t("Aggiornate {count} mod", { count: r.updated.length })), r.errors.length ? "warn" : "ok");
    r.errors.forEach(e => toast(esc(e), "err", 6000));
    await refreshCore(); render();
  }),
  "mod-uninstall": async el => {
    const ok = await modal({ title: t("Disinstallare la mod?"), body: t("<b>{name}</b> verrà rimossa dal profilo attivo e dal gioco.", { name: esc(el.dataset.fn) }), confirmLabel: t("Disinstalla"), danger: true });
    if (!ok) return;
    await withBusy(el, async () => {
      const r = await api("/api/mods/uninstall", { full_name: el.dataset.fn });
      toast(t("Rimossa <b>{name}</b>", { name: esc(el.dataset.fn) }), "ok");
      if (r.dependents_warning?.length) toast(esc(t("Attenzione: altre mod dipendono da questa: {list}", { list: r.dependents_warning.join(", ") })), "warn", 7000);
      await refreshCore(); render();
    });
  },
  "prof-create": async el => {
    const name = $("#new-profile-name")?.value.trim();
    if (!name) return toast(esc(t("Inserisci un nome per il profilo")), "warn");
    await withBusy(el, async () => {
      await api("/api/profiles/create", { name });
      toast(t("Profilo «{name}» creato", { name: esc(name) }), "ok");
      await refreshCore(); render();
    });
  },
  "prof-activate": async el => withBusy(el, async () => {
    await api("/api/profiles/activate", { slug: el.dataset.slug });
    toast(esc(t("Profilo attivato e applicato al gioco")), "ok");
    await refreshCore(); render();
  }),
  "prof-duplicate": async el => {
    const name = await modal({ title: t("Duplica profilo"), body: esc(t("Copia di «{name}» con tutte le sue mod.", { name: el.dataset.name })), confirmLabel: t("Duplica"), input: el.dataset.name + " " + t("(copia)") });
    if (!name) return;
    await withBusy(el, async () => {
      await api("/api/profiles/duplicate", { slug: el.dataset.slug, name });
      toast(t("Profilo «{name}» creato", { name: esc(name) }), "ok");
      await refreshCore(); render();
    });
  },
  "prof-delete": async el => {
    const ok = await modal({ title: t("Eliminare il profilo?"), body: esc(t("«{name}» e tutte le sue mod verranno eliminati. L'operazione non è reversibile.", { name: el.dataset.name })), confirmLabel: t("Elimina"), danger: true });
    if (!ok) return;
    await withBusy(el, async () => {
      await api("/api/profiles/delete", { slug: el.dataset.slug });
      toast(esc(t("Profilo eliminato")), "ok");
      await refreshCore(); render();
    });
  },
  "pdx-select": el => { S.pdxSelected = el.dataset.id; render(); },
  "pdx-activate": async (el, e) => {
    e.stopPropagation();
    const ok = await modal({ title: t("Attivare il playset?"), body: esc(t("Il playset «{name}» diventerà attivo nel file locale del gioco. Viene creato un backup .bak. La sync Paradox in-game potrebbe sovrascriverlo.", { name: el.dataset.name })), confirmLabel: t("Attiva") });
    if (!ok) return;
    await withBusy(el, async () => {
      await api("/api/paradox/activate", { id: el.dataset.id });
      toast(t("Playset «{name}» attivato", { name: esc(el.dataset.name) }), "ok");
      await refreshCore(); render();
    });
  },
  "pdx-cleanup": async el => {
    const ok = await modal({ title: t("Pulire la cache Paradox?"), body: esc(t("Vengono rimosse solo le versioni vecchie non più referenziate dai playset.")), confirmLabel: t("Pulisci") });
    if (!ok) return;
    await withBusy(el, async () => {
      const r = await api("/api/paradox/cleanup", {});
      toast(esc(r.removed.length ? t("Rimosse {count} versioni vecchie · {size} liberati", { count: r.removed.length, size: r.freed_h }) : t("Nessuna versione vecchia da rimuovere")), "ok");
      await refreshCore(); render();
    });
  },
  fix: async el => withBusy(el, async () => {
    const r = await api("/api/fix", { id: el.dataset.fix });
    toast(esc(r.msg), "ok", 6000);
    await refreshCore(); render();
  }),
  "diag-refresh": async el => withBusy(el, async () => { await refreshCore(); render(); toast(esc(t("Controlli rieseguiti")), "ok", 2000); }),
  "settings-save": async el => withBusy(el, async () => {
    const newLang = $("#set-lang")?.value || LANG;
    await api("/api/settings", {
      steam_root: $("#set-steam").value, game_path: $("#set-game").value,
      prefix_path: $("#set-prefix").value, auto_apply: $("#set-autoapply").checked,
      steam_account_id: $("#set-account")?.value || "",
      language: newLang,
    });
    if (newLang !== LANG) await loadLocale(newLang);
    toast(esc(t("Impostazioni salvate")), "ok");
    await refreshCore(); render();
  }),
  "demo-reseed": async el => {
    const ok = await modal({ title: t("Ricreare l'ambiente demo?"), body: esc(t("L'albero Steam finto, i profili e la cache Paradox vengono ricreati da zero (le mod vengono riscaricate).")), confirmLabel: t("Ricrea"), danger: true });
    if (!ok) return;
    await withBusy(el, async () => {
      await api("/api/demo/reseed", {});
      toast(esc(t("Ambiente demo ricreato")), "ok");
      await refreshCore(); render();
    });
  },
};

const changes = {
  "ts-cat": el => { S.tsCat = el.value; S.tsShown = 24; tsUpdateGrid(); },
  "ts-sort": el => { S.tsSort = el.value; S.tsShown = 24; tsUpdateGrid(); },
  "mod-toggle": async el => {
    try {
      await api("/api/mods/toggle", { full_name: el.dataset.fn, enabled: el.checked });
      toast(esc(el.checked ? t("{name} attivata", { name: el.dataset.fn }) : t("{name} disattivata", { name: el.dataset.fn })), "ok", 2200);
      await refreshCore();
    } catch (e) { el.checked = !el.checked; toast(esc(e.message), "err"); }
  },
  "pdx-toggle": async el => {
    try {
      await api("/api/paradox/toggle", { playset_id: el.dataset.ps, mod_id: el.dataset.mid });
      toast(esc(t("Mod Paradox aggiornata (backup .bak creato)")), "ok", 2500);
      await refreshCore();
    } catch (e) { el.checked = !el.checked; toast(esc(e.message), "err"); }
  },
};

let searchDeb = null;
const inputs = {
  "ts-search": el => {
    clearTimeout(searchDeb);
    searchDeb = setTimeout(() => { S.tsQuery = el.value; S.tsShown = 24; tsUpdateGrid(); }, 180);
  },
};

/* ---------- event wiring ---------- */
$("#page").addEventListener("click", e => {
  const el = e.target.closest("[data-action]");
  if (el && actions[el.dataset.action]) actions[el.dataset.action](el, e);
});
$("#page").addEventListener("change", e => {
  const el = e.target.closest("[data-change]");
  if (el && changes[el.dataset.change]) changes[el.dataset.change](el);
});
$("#page").addEventListener("input", e => {
  const el = e.target.closest("[data-input]");
  if (el && inputs[el.dataset.input]) inputs[el.dataset.input](el);
});
$("#nav").addEventListener("click", e => {
  const el = e.target.closest("[data-nav]");
  if (el) navigate(el.dataset.nav);
});
$("#profile-select").addEventListener("change", async e => {
  try {
    await api("/api/profiles/activate", { slug: e.target.value });
    toast(esc(t("Profilo attivato e applicato al gioco")), "ok");
    await refreshCore(); render();
  } catch (err) { toast(esc(err.message), "err"); renderTopbar(); }
});
$("#launch-btn").addEventListener("click", e => actions.launch(e.currentTarget));
window.addEventListener("hashchange", () => {
  const p = location.hash.replace("#/", "") || "dashboard";
  if (PAGES.some(x => x[0] === p) && p !== S.page) { S.page = p; render(); }
});

/* ---------- avvio ---------- */
(async function boot() {
  const p = location.hash.replace("#/", "");
  if (PAGES.some(x => x[0] === p)) S.page = p;
  try {
    const st = await api("/api/state");
    await loadLocale(st.language || "it");
    S.state = st;
    const [mods, diag] = await Promise.all([api("/api/mods"), api("/api/diagnostics")]);
    S.mods = mods; S.diag = diag;
    renderTopbar(); renderNav(); render();
  } catch (e) {
    $("#page").innerHTML = `<div class="empty">${icon("alert", 40)}<h3>${esc(t("Backend non raggiungibile"))}</h3><p>${esc(e.message)}</p></div>`;
  }
})();
