// TuffLauncher page logic.
// The page asks Python for data through window.pywebview.api, draws it as
// HTML, and handles clicks through data-action attributes.

// ---------- talking to Python ----------

// Every Python method returns {ok, data} or {ok: false, error}.
async function api(name, ...args) {
  const result = await window.pywebview.api[name](...args);
  if (!result.ok) throw new Error(result.error);
  return result.data;
}

// ---------- small helpers ----------

const $ = (selector, root = document) => root.querySelector(selector);

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}

const svg = body => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
  stroke-linecap="round" stroke-linejoin="round">${body}</svg>`;

// Icon shapes based on Lucide (ISC licence).
const ICONS = {
  play: `<svg viewBox="0 0 24 24"><path d="M7 4.5v15l12-7.5z" fill="currentColor"/></svg>`,
  plus: svg(`<path d="M12 5v14M5 12h14"/>`),
  home: svg(`<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>`),
  gear: svg(`<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>`),
  sliders: svg(`<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>`),
  folder: svg(`<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>`),
  trash: svg(`<path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>`),
  search: svg(`<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>`),
  back: svg(`<path d="m12 19-7-7 7-7M19 12H5"/>`),
  user: svg(`<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>`),
  x: svg(`<path d="M18 6 6 18M6 6l12 12"/>`),
  up: svg(`<path d="m18 15-6-6-6 6"/>`),
  down: svg(`<path d="m6 9 6 6 6-6"/>`),
  download: svg(`<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>`),
  check: svg(`<path d="M20 6 9 17l-5-5"/>`),
  pencil: svg(`<path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/>`),
  layers: svg(`<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65M22 12.65l-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>`),
  swap: svg(`<path d="M8 3 4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4"/>`),
  heart: svg(`<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>`),
  link: svg(`<path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>`),
  refresh: svg(`<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>`),
  file: svg(`<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>`),
};

// Fill every element that has data-icon="name" with that icon.
function fillIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach(el => { el.innerHTML = ICONS[el.dataset.icon] || ""; });
}

// An instance's picture, or a tile with its first letter if it has none.
function instanceIcon(instance, extraClass = "inst-icon") {
  if (instance?.icon) return `<img class="${extraClass}" src="${instance.icon}" alt="">`;
  const letter = (instance?.name || "?").trim().charAt(0).toUpperCase();
  return `<div class="letter-icon">${esc(letter)}</div>`;
}

function modIcon(url, title, extraClass = "") {
  if (url) return `<img class="mod-icon ${extraClass}" src="${esc(url)}" alt="" loading="lazy">`;
  return `<div class="mod-icon letter-icon ${extraClass}">${esc((title || "?").charAt(0).toUpperCase())}</div>`;
}

function timeAgo(ms) {
  if (!ms) return "Never played";
  const minutes = Math.round((Date.now() - ms) / 60000);
  if (minutes < 1) return "Played just now";
  if (minutes < 60) return `Played ${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `Played ${hours} h ago`;
  return `Played ${Math.round(hours / 24)} days ago`;
}

function shortDate(seconds) {
  return seconds ? new Date(seconds * 1000).toLocaleDateString() : "";
}

function shortNumber(n) {
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
  if (n >= 1e3) return Math.round(n / 1e3) + "k";
  return String(n);
}

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

// ---------- app state ----------

const state = {
  instances: [],
  settings: null,
  account: null,
  presets: [],
  // home | instance {id, tab} | browse {id, type} | settings {section}
  view: { name: "home" },
};

const findInstance = id => state.instances.find(i => i.id === id);

// Modrinth project types we show, with their labels.
const CONTENT_LABELS = { mod: "Mods", resourcepack: "Resource packs", shader: "Shaders", modpack: "Modpacks" };
const SINGULAR = { mod: "mod", resourcepack: "resource pack", shader: "shader pack", modpack: "modpack" };

// Which tabs to show. Vanilla instances can't run mods, and modpacks only
// appear when browsing (installing one replaces the instance's content).
function contentTabs(instance, browsing) {
  const types = browsing ? ["mod", "shader", "resourcepack", "modpack"] : ["mod", "resourcepack", "shader"];
  return instance.loader === "vanilla" ? types.filter(t => t !== "mod") : types;
}

// ---------- theme ----------

// Pick dark or light text for on top of the accent, whichever reads better.
function contrastText(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255];
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.55 ? "#141414" : "#ffffff";
}

function applyTheme(theme) {
  const root = document.documentElement.style;
  root.setProperty("--bg", theme.background);
  root.setProperty("--text", theme.text);
  root.setProperty("--accent", theme.accent);
  root.setProperty("--on-accent", contrastText(theme.accent));
}

// ---------- navigation ----------

function go(view) {
  state.view = view;
  render();
}

function render() {
  renderTabs();
  renderRail();
  renderMain();
}

// Each page draws asynchronously. If the user clicks somewhere else before
// a page finishes loading, the old page must not draw over the new one.
let renderCount = 0;
async function renderMain() {
  const ticket = ++renderCount;
  const main = $("#main");
  const pages = { home: homePage, instance: instancePage, browse: browsePage, settings: settingsPage, project: projectPage };
  const html = await pages[state.view.name]().catch(error =>
    `<div class="page"><h1 class="page-title">Something went wrong</h1><p class="page-sub">${esc(error.message)}</p></div>`);
  if (ticket !== renderCount) return;
  main.innerHTML = html;
  fillIcons(main);
  afterRender[state.view.name]?.();
}

// Pages that need wiring after their HTML is in place (inputs, searches).
const afterRender = {};

async function refreshInstances() {
  state.instances = await api("list_instances");
  renderTabs();
}

async function refreshPresets() {
  state.presets = await api("list_presets");
}

// ---------- left sidebar ----------

function renderTabs() {
  $("#home-tab").classList.toggle("active", state.view.name === "home");
  const tabs = $("#instance-tabs");
  if (!state.instances.length) {
    tabs.innerHTML = `<div class="tab-empty">No instances yet. Press + on the right to make one.</div>`;
    return;
  }
  const openId = ["instance", "browse"].includes(state.view.name) ? state.view.id
    : state.view.name === "project" ? state.view.instance : null;
  tabs.innerHTML = state.instances.map(inst => `
    <div class="tab instance-tab ${inst.id === openId ? "active" : ""}">
      <button class="tab-play" data-action="play" data-id="${esc(inst.id)}" title="Play ${esc(inst.name)}">
        ${instanceIcon(inst)}
        <span class="play-overlay">${ICONS.play}</span>
      </button>
      <span class="tab-name" data-action="open-instance" data-id="${esc(inst.id)}">${esc(inst.name)}</span>
    </div>`).join("");
}

// ---------- right rail ----------

function renderRail() {
  $("#settings-btn").classList.toggle("active", state.view.name === "settings");
  const box = $("#account");
  const account = state.account;
  if (account) {
    box.innerHTML = `
      <div class="avatar-wrap" title="Signed in as ${esc(account.name)}">
        <img class="avatar" src="https://mc-heads.net/avatar/${esc(account.uuid || account.name)}/72" alt=""
             onerror="this.replaceWith(Object.assign(document.createElement('div'),{className:'avatar letter-icon',textContent:'${esc(account.name.charAt(0))}'}))">
        <span class="avatar-dot"></span>
      </div>`;
  } else {
    box.innerHTML = `<button class="rail-btn" data-action="sign-in" title="Not signed in. Click to sign in with Microsoft.">${ICONS.user}</button>`;
  }
}

// Prism writes accounts.json when the player signs in, so check every few
// seconds and update the picture when it changes.
async function pollAccount() {
  try {
    const account = await api("get_account");
    if (JSON.stringify(account) !== JSON.stringify(state.account)) {
      state.account = account;
      renderRail();
    }
  } catch { /* ignore, try again next time */ }
}

// ---------- home page ----------

async function homePage() {
  const items = await api("get_home");
  const cards = items.map(homeCard).join("");
  return `
    <div class="page">
      <h1 class="page-title">Home</h1>
      <p class="page-sub">Your servers, worlds and instances.</p>
      ${items.length ? `<div class="card-grid">${cards}</div>` : `
        <div class="empty">
          <p>Nothing here yet. Add servers, worlds and instances in Settings.</p>
          <button class="btn" data-action="go-settings" data-section="home">Open Settings</button>
        </div>`}
    </div>`;
}

function homeCard(item) {
  const instance = { name: item.instance_name, icon: item.instance_icon };
  let title, sub, picture, kind;
  if (item.type === "server") {
    kind = "Server"; title = item.name || item.address; sub = item.address;
    picture = instanceIcon(instance);
  } else if (item.type === "world") {
    kind = "World"; title = item.name || item.world; sub = `in ${item.instance_name || "?"}`;
    picture = item.world_icon ? `<img class="inst-icon" src="${item.world_icon}" alt="">` : instanceIcon({ name: title });
  } else {
    kind = "Instance"; title = item.instance_name || item.instance;
    const inst = findInstance(item.instance);
    sub = inst ? `${inst.loader_name} ${inst.mc_version || ""}` : "";
    picture = instanceIcon(instance);
  }
  if (item.missing) sub = "Its instance was deleted";
  return `
    <div class="card">
      <div class="card-icon">${picture}</div>
      <div class="card-body">
        <div class="kind">${kind}</div>
        <div class="card-title">${esc(title)}</div>
        <div class="card-sub">${esc(sub)}</div>
      </div>
      ${item.missing ? "" : `<button class="play-btn" data-action="play-home" data-id="${esc(item.id)}" title="Play">${ICONS.play}</button>`}
    </div>`;
}

// ---------- instance page ----------

async function instancePage() {
  const id = state.view.id;
  const inst = await api("get_instance", id);
  const tabs = contentTabs(inst, false);
  const tab = tabs.includes(state.view.tab) ? state.view.tab : tabs[0];
  state.view.tab = tab;
  const [items] = await Promise.all([api("list_content", id, tab), refreshPresets()]);

  const loader = inst.loader === "vanilla" ? "Vanilla" : `${inst.loader_name} ${inst.loader_version}`;
  const pack = inst.modpack ? ` · ${esc(inst.modpack.name)} ${esc(inst.modpack.version || "")}` : "";
  const enabledCount = items.filter(m => m.enabled).length;
  const word = SINGULAR[tab];

  return `
    <div class="page">
      <div class="inst-header">
        <div class="big-icon">${instanceIcon(inst)}</div>
        <div class="grow">
          <h1>${esc(inst.name)}</h1>
          <div class="meta">Minecraft ${esc(inst.mc_version)} · ${esc(loader)}${pack} · ${inst.installing ? "Installing in the Modrinth App…" : timeAgo(inst.last_played)}</div>
        </div>
        <div class="inst-actions">
          <button class="btn btn-primary" data-action="play" data-id="${esc(id)}">${ICONS.play} Play</button>
          <button class="icon-btn" data-action="instance-settings" data-id="${esc(id)}" title="Instance settings">${ICONS.sliders}</button>
          <button class="icon-btn" data-action="open-folder" data-id="${esc(id)}" title="Open folder">${ICONS.folder}</button>
        </div>
      </div>

      <div class="browse-row">
        <div class="browse-bar" data-action="browse" data-id="${esc(id)}" data-type="${tab}">
          ${ICONS.search}<strong>Browse content</strong>
          <span class="muted">Mods, shaders, resource packs and modpacks from Modrinth</span>
        </div>
        <button class="btn update-btn" id="update-btn" disabled>${ICONS.refresh} Checking…</button>
      </div>

      <div class="list-head">
        <div class="pill-tabs">
          ${tabs.map(t => `<button class="${t === tab ? "on" : ""}" data-action="instance-tab" data-tab="${t}">${CONTENT_LABELS[t]}</button>`).join("")}
        </div>
        <div class="row" style="gap:10px">
          <span class="count">${items.length ? `${enabledCount} of ${items.length} enabled` : ""}</span>
          ${tab === "mod" && state.presets.length ? `<button class="btn btn-small" data-action="add-preset" data-id="${esc(id)}">${ICONS.layers} Add preset</button>` : ""}
        </div>
      </div>
      <div class="list">
        ${items.length ? items.map(m => contentRow(id, tab, m)).join("")
          : `<div class="empty"><p>No ${CONTENT_LABELS[tab].toLowerCase()} yet. Use Browse content to add some.</p></div>`}
      </div>
    </div>`;
}

function contentRow(instanceId, type, item) {
  const sub = item.version_number ? `${item.version_number} · ${item.file}` : item.file;
  const data = `data-id="${esc(instanceId)}" data-type="${type}" data-file="${esc(item.file)}"`;
  return `
    <div class="mod-row ${item.enabled ? "" : "off"}" data-row-file="${esc(item.file)}">
      ${modIcon(item.icon_url, item.title)}
      <div class="mod-text">
        ${item.project_id
          ? `<div class="mod-title link-title" data-action="open-project" data-project="${esc(item.project_id)}" data-instance="${esc(instanceId)}">${esc(item.title)}</div>`
          : `<div class="mod-title">${esc(item.title)}</div>`}
        <div class="mod-sub">${esc(sub)}</div>
      </div>
      <span class="update-slot"></span>
      ${item.project_id
        ? `<button class="icon-btn" data-action="switch-version" data-project="${esc(item.project_id)}" data-instance="${esc(instanceId)}" title="Switch version">${ICONS.swap}</button>`
        : `<span class="icon-btn" title="Not from Modrinth, so there are no other versions to pick"></span>`}
      <button class="switch ${item.enabled ? "on" : ""}" data-action="toggle-content" ${data}
              data-enabled="${item.enabled}" title="${item.enabled ? "Disable" : "Enable"}"></button>
      <button class="icon-btn danger" data-action="delete-content" ${data}
              data-title="${esc(item.title)}" title="Delete">${ICONS.trash}</button>
    </div>`;
}

// --- update checking ---

// Results of "which files have updates", per instance. Kept for a few
// minutes so flicking between tabs doesn't ask Modrinth every time.
const updateChecks = new Map(); // instance id -> {time, list}
const updatingInstances = new Set();
const UPDATE_CHECK_MINUTES = 5;

function forgetUpdates(instanceId) {
  updateChecks.delete(instanceId);
}

afterRender.instance = async () => {
  const id = state.view.id;
  let entry = updateChecks.get(id);
  if (!entry || Date.now() - entry.time > UPDATE_CHECK_MINUTES * 60000) {
    try {
      entry = { time: Date.now(), list: await api("check_updates", id) };
      updateChecks.set(id, entry);
    } catch {
      entry = null;
    }
  }
  if (state.view.name !== "instance" || state.view.id !== id) return;
  drawUpdateButton(id, entry);
};

function drawUpdateButton(id, entry) {
  const button = $("#update-btn");
  if (!button) return;
  if (updatingInstances.has(id)) {
    button.outerHTML = `<button class="btn update-btn" id="update-btn" disabled>${ICONS.refresh} Updating…</button>`;
  } else if (!entry) {
    button.outerHTML = `<button class="btn update-btn" id="update-btn" disabled title="Couldn't reach Modrinth">${ICONS.refresh} Can't check</button>`;
  } else if (!entry.list.length) {
    button.outerHTML = `<button class="btn update-btn" id="update-btn" disabled>${ICONS.check} Up to date</button>`;
  } else {
    const names = entry.list.map(u => `${u.title} ${u.current || ""} → ${u.new}`).join("\n");
    button.outerHTML = `<button class="btn btn-primary update-btn" id="update-btn" data-action="update-all" data-id="${esc(id)}"
      title="${esc(names)}">${ICONS.download} Update all <span class="badge">${entry.list.length}</span></button>`;
  }
  // Mark the rows on this tab that have an update.
  for (const update of entry?.list || []) {
    const slot = document.querySelector(`[data-row-file="${CSS.escape(update.file)}"] .update-slot`);
    if (slot && update.type === state.view.tab) {
      slot.innerHTML = `<span class="update-tag" title="New version: ${esc(update.new)}">${ICONS.download} ${esc(update.new)}</span>`;
    }
  }
}

// ---------- browse page (Modrinth search) ----------

const browse = { query: "", offset: 0, perPage: 20, hits: new Map() };

// Projects being installed right now, so their buttons stay "Installing…".
const installing = new Set();

async function browsePage() {
  const inst = await api("get_instance", state.view.id);
  const tabs = contentTabs(inst, true);
  if (!tabs.includes(state.view.type)) state.view.type = tabs[0];
  const type = state.view.type;
  const note = {
    mod: `${inst.loader_name} ${inst.mc_version}. Dependencies install automatically.`,
    resourcepack: `Minecraft ${inst.mc_version}.`,
    shader: `Minecraft ${inst.mc_version}. Shaders need Iris or OptiFine (Iris is in the Mods tab).`,
    modpack: `Installing a modpack turns ${inst.name} into that pack, including its Minecraft version.`,
  }[type];
  return `
    <div class="page">
      <div class="row" style="margin-bottom:18px">
        <button class="icon-btn" data-action="open-instance" data-id="${esc(inst.id)}" title="Back">${ICONS.back}</button>
        <div>
          <h1 class="page-title" style="margin:0">Browse content</h1>
          <div class="page-sub" style="margin:0">For ${esc(inst.name)}</div>
        </div>
      </div>
      <div class="pill-tabs" style="margin-bottom:14px">
        ${tabs.map(t => `<button class="${t === type ? "on" : ""}" data-action="browse-tab" data-type="${t}">${CONTENT_LABELS[t]}</button>`).join("")}
      </div>
      <div class="search-row">
        <input class="input" id="search" placeholder="Search ${CONTENT_LABELS[type].toLowerCase()} on Modrinth…" value="${esc(browse.query)}" autocomplete="off">
      </div>
      <p class="fine" style="margin:-6px 0 12px">${esc(note)}</p>
      <div id="results"><div class="spinner"></div></div>
    </div>`;
}

afterRender.browse = () => {
  const input = $("#search");
  input.focus();
  input.addEventListener("input", debounce(() => {
    browse.query = input.value.trim();
    browse.offset = 0;
    loadResults();
  }, 300));
  loadResults();
};

async function loadResults() {
  const { id, type } = state.view;
  const box = $("#results");
  if (!box) return;
  box.innerHTML = `<div class="spinner"></div>`;
  try {
    const { hits, total } = await api("search_content", id, type, browse.query, browse.offset);
    if (state.view.name !== "browse" || state.view.id !== id || state.view.type !== type) return;
    browse.hits = new Map(hits.map(h => [h.project_id, h]));
    box.innerHTML = hits.length ? hits.map(h => resultRow(id, type, h)).join("") + pager(total)
      : `<div class="empty"><p>Nothing found for this version.</p></div>`;
  } catch (error) {
    box.innerHTML = `<div class="empty"><p>${esc(error.message)}</p></div>`;
  }
}

function installButton(instanceId, type, hit) {
  const project = `data-project="${esc(hit.project_id)}"`;
  if (hit.installed) return `<button class="btn" disabled ${project}>${ICONS.check} Installed</button>`;
  if (installing.has(hit.project_id)) return `<button class="btn" disabled ${project}>Installing…</button>`;
  return `<button class="btn btn-primary" data-action="install-content" data-id="${esc(instanceId)}"
      data-type="${type}" ${project} data-title="${esc(hit.title)}">${ICONS.download} Install</button>`;
}

// Redraw only the install buttons for these projects, not the whole list,
// so the results don't jump around while things install.
function refreshInstallButtons(projectIds) {
  if (state.view.name !== "browse") return;
  for (const projectId of projectIds) {
    const hit = browse.hits.get(projectId);
    const button = document.querySelector(`.result [data-project="${CSS.escape(projectId)}"]`);
    if (hit && button) button.outerHTML = installButton(state.view.id, state.view.type, hit);
  }
}

function resultRow(instanceId, type, hit) {
  return `
    <div class="result" data-action="open-project" data-project="${esc(hit.project_id)}" data-instance="${esc(instanceId)}">
      ${modIcon(hit.icon_url, hit.title)}
      <div class="mod-text">
        <div class="mod-title">${esc(hit.title)}</div>
        <div class="desc">${esc(hit.description)}</div>
        <div class="by">by ${esc(hit.author)} · ${shortNumber(hit.downloads)} downloads</div>
      </div>
      ${installButton(instanceId, type, hit)}
    </div>`;
}

function pager(total) {
  const page = Math.floor(browse.offset / browse.perPage) + 1;
  const pages = Math.max(1, Math.ceil(total / browse.perPage));
  return `
    <div class="pager">
      <button class="btn" data-action="page" data-step="-1" ${page <= 1 ? "disabled" : ""}>Previous</button>
      <span>Page ${page} of ${pages}</span>
      <button class="btn" data-action="page" data-step="1" ${page >= pages ? "disabled" : ""}>Next</button>
    </div>`;
}

async function installFromBrowse(el) {
  const { id, type, project, title } = el.dataset;
  if (type === "modpack") {
    const inst = findInstance(id);
    const sure = await confirmBox(`Turn ${inst?.name || "this instance"} into ${title}?`,
      "The instance switches to the modpack's Minecraft version and loader. Mods currently in it are moved to a backup folder inside the instance. Worlds, screenshots and settings are kept.",
      "Install modpack");
    if (!sure) return;
  }
  installing.add(project);
  refreshInstallButtons([project]);
  if (state.view.name === "project") renderMain();
  const apiName = type === "modpack" ? "install_modpack" : "install_content";
  const args = type === "modpack" ? [id, project, title] : [id, type, project, title];
  startTask(apiName, args, { kind: type === "modpack" ? "modpack" : "install", projectId: project, instanceId: id });
}

// ---------- Modrinth project page ----------
// Laid out like a project page on modrinth.com: a header, tabs for the
// description, gallery, changelog and versions, and a sidebar of details.

// The page's data, kept while flicking between its tabs.
const project = { key: null, data: null, versions: null, showAll: false, changelogs: {} };

function openProject(projectId, instanceId, tab = "description") {
  // Remember where we came from, so Back returns there.
  const back = state.view.name === "project" ? state.view.back : { ...state.view };
  go({ name: "project", id: projectId, instance: instanceId, tab, back });
}

function forgetProject() {
  project.key = null;
}

async function loadProject() {
  const key = `${state.view.instance}/${state.view.id}`;
  if (project.key !== key) {
    project.data = await api("project_page", state.view.id, state.view.instance);
    project.key = key;
    project.versions = null;
    project.changelogs = {};
  }
  return project.data;
}

async function loadVersions() {
  if (!project.versions) project.versions = await api("project_versions", project.data.project.id, state.view.instance);
  return project.versions;
}

// Modrinth descriptions are Markdown with some HTML. Turn it into HTML and
// strip anything that could run code or restyle the app.
function renderMarkdown(text) {
  const html = marked.parse(text || "", { gfm: true, breaks: false });
  return DOMPurify.sanitize(html, { FORBID_TAGS: ["style", "form", "input", "button", "iframe", "script"],
                                    FORBID_ATTR: ["style", "class", "id"] });
}

const shortDay = iso => iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "";
const capitalise = word => word ? word[0].toUpperCase() + word.slice(1) : "";
const LOADER_LABELS = { neoforge: "NeoForge", modloader: "ModLoader", liteloader: "LiteLoader" };
const loaderLabel = l => LOADER_LABELS[l] || capitalise(l);

// "1.20.1, 1.20.2, ... 1.21.4" -> "1.20.1–1.21.4", like Modrinth does.
function versionRange(list) {
  const releases = list.filter(v => /^\d+(\.\d+)*$/.test(v));
  const shown = releases.length ? releases : list;
  if (shown.length <= 3) return shown.join(", ");
  return `${shown[0]}–${shown[shown.length - 1]}`;
}

function environmentText(p) {
  const client = p.client_side !== "unsupported", server = p.server_side !== "unsupported";
  if (client && server) return p.client_side === "required" && p.server_side === "required" ? "Client and server" : "Client or server";
  return client ? "Client-side" : server ? "Server-side" : "Unknown";
}

async function projectPage() {
  const { project: p, installed, supported } = await loadProject();
  const inst = findInstance(state.view.instance);
  const type = p.project_type;
  const tabs = [["description", "Description"]];
  if (p.gallery?.length) tabs.push(["gallery", `Gallery <span class="tab-count">${p.gallery.length}</span>`]);
  tabs.push(["changelog", "Changelog"], ["versions", "Versions"]);
  const tab = tabs.some(([k]) => k === state.view.tab) ? state.view.tab : "description";
  state.view.tab = tab;

  let action;
  if (!supported) {
    action = `<div class="fine">TuffLauncher can't install ${esc(type)}s yet.</div>`;
  } else if (installed) {
    action = `
      <div class="installed-pill">${ICONS.check} Installed <span>${esc(installed.version_number || "")}</span></div>
      <button class="btn" data-action="project-tab" data-tab="versions">${ICONS.swap} Change version</button>`;
  } else if (installing.has(p.id)) {
    action = `<button class="btn" disabled>Installing…</button>`;
  } else {
    action = `<button class="btn btn-primary pp-install" data-action="install-content" data-id="${esc(state.view.instance)}"
      data-type="${esc(type)}" data-project="${esc(p.id)}" data-title="${esc(p.title)}">${ICONS.download} Install</button>`;
  }

  return `
    <div class="page project-page">
      <button class="btn btn-small pp-back" data-action="project-back">${ICONS.back} Back</button>
      <div class="pp-header">
        <div class="pp-icon">${modIcon(p.icon_url, p.title)}</div>
        <div class="pp-headtext">
          <h1>${esc(p.title)}</h1>
          <p>${esc(p.description)}</p>
          <div class="pp-stats">
            <span>${ICONS.download} ${shortNumber(p.downloads)}</span>
            <span>${ICONS.heart} ${shortNumber(p.followers)}</span>
            ${[...p.categories].slice(0, 5).map(c => `<span class="chip-sm">${esc(capitalise(c))}</span>`).join("")}
          </div>
        </div>
        <div class="pp-actions">
          ${action}
          ${inst ? `<div class="fine">For ${esc(inst.name)}</div>` : ""}
        </div>
      </div>

      <div class="pp-body">
        <div class="pp-main">
          <div class="pill-tabs" style="margin-bottom:16px">
            ${tabs.map(([k, label]) => `<button class="${k === tab ? "on" : ""}" data-action="project-tab" data-tab="${k}">${label}</button>`).join("")}
          </div>
          <div id="pp-tab">${tab === "description" ? `<div class="markdown">${renderMarkdown(p.body)}</div>`
            : tab === "gallery" ? galleryHtml(p) : `<div class="spinner"></div>`}</div>
        </div>
        <aside class="pp-side">${projectSidebar(project.data)}</aside>
      </div>
    </div>`;
}

function galleryHtml(p) {
  const images = [...p.gallery].sort((a, b) => (b.featured - a.featured) || (a.ordering - b.ordering));
  return `<div class="gallery">${images.map((g, n) => `
    <button class="gallery-item" data-action="open-image" data-index="${n}">
      <img src="${esc(g.url)}" alt="" loading="lazy">
      ${g.title ? `<div class="gi-title">${esc(g.title)}</div>` : ""}
      ${g.description ? `<div class="gi-desc">${esc(g.description)}</div>` : ""}
    </button>`).join("")}</div>`;
}

function projectSidebar({ project: p, members, organization }) {
  const releases = p.game_versions.filter(v => /^\d+(\.\d+)*$/.test(v));
  const recent = (releases.length ? releases : p.game_versions).slice(-8).reverse();
  const extra = p.game_versions.length - recent.length;
  const links = [
    ["Report issues", p.issues_url], ["View source", p.source_url], ["Visit wiki", p.wiki_url], ["Join Discord", p.discord_url],
    ...(p.donation_urls || []).map(d => [`Donate on ${d.platform}`, d.url]),
  ].filter(([, url]) => url);
  const license = p.license ? (p.license.name || p.license.id.replace("LicenseRef-", "").replaceAll("-", " ")) : "Unknown";
  return `
    <div class="pp-card">
      <h3>Compatibility</h3>
      <div class="pp-label">Minecraft: Java Edition</div>
      <div class="chips-sm">${recent.map(v => `<span class="chip-sm">${esc(v)}</span>`).join("")}
        ${extra > 0 ? `<span class="chip-sm muted" title="${esc(versionRange(p.game_versions))}">+${extra} more</span>` : ""}</div>
      ${p.loaders.length ? `<div class="pp-label">Platforms</div>
        <div class="chips-sm">${p.loaders.map(l => `<span class="chip-sm accent">${esc(loaderLabel(l))}</span>`).join("")}</div>` : ""}
      ${p.project_type === "mod" || p.project_type === "modpack" ? `<div class="pp-label">Supported environments</div>
        <div class="chips-sm"><span class="chip-sm">${esc(environmentText(p))}</span></div>` : ""}
    </div>
    ${links.length ? `<div class="pp-card"><h3>Links</h3>
      ${links.map(([label, url]) => `<a class="pp-link" href="${esc(url)}">${ICONS.link} ${esc(label)}</a>`).join("")}</div>` : ""}
    <div class="pp-card">
      <h3>Creators</h3>
      ${organization ? `<div class="creator">${modIcon(organization.icon_url, organization.name)}<div><b>${esc(organization.name)}</b><span>Organization</span></div></div>` : ""}
      ${members.map(m => `<div class="creator">${modIcon(m.avatar_url, m.username)}<div><b>${esc(m.username)}</b><span>${esc(m.role || "")}</span></div></div>`).join("")}
    </div>
    <div class="pp-card">
      <h3>Details</h3>
      <div class="detail-row"><span>Licensed</span><b>${p.license?.url ? `<a href="${esc(p.license.url)}">${esc(license)}</a>` : esc(license)}</b></div>
      <div class="detail-row"><span>Published</span><b>${shortDay(p.published)}</b></div>
      <div class="detail-row"><span>Updated</span><b>${shortDay(p.updated)}</b></div>
      <div class="detail-row"><a href="https://modrinth.com/${esc(p.project_type)}/${esc(p.slug)}">${ICONS.link} View on modrinth.com</a></div>
    </div>`;
}

afterRender.project = async () => {
  const tab = state.view.tab;
  if (tab !== "versions" && tab !== "changelog") return;
  const key = project.key;
  const box = $("#pp-tab");
  try {
    const versions = await loadVersions();
    if (project.key !== key || state.view.tab !== tab) return;
    box.innerHTML = tab === "versions" ? versionsHtml(versions) : `<div class="spinner"></div>`;
    fillIcons(box);
    if (tab === "changelog") await drawChangelog(versions, box);
  } catch (error) {
    box.innerHTML = `<div class="empty"><p>${esc(error.message)}</p></div>`;
  }
};

const CHANNEL = { release: "R", beta: "B", alpha: "A" };

function visibleVersions(versions) {
  return project.showAll ? versions : versions.filter(v => v.fits);
}

function versionsHtml(versions) {
  const inst = findInstance(state.view.instance);
  const { installed, project: p } = project.data;
  const shown = visibleVersions(versions);
  const label = p.project_type === "modpack" ? "" : inst ? `${inst.loader === "vanilla" || p.project_type !== "mod" ? "" : inst.loader_name + " "}${inst.mc_version}` : "";
  return `
    ${p.project_type !== "modpack" ? `<label class="check" style="margin-bottom:12px">
      <input type="checkbox" data-action="toggle-all-versions" ${project.showAll ? "" : "checked"}>
      Only show versions for ${esc(label)} (${versions.filter(v => v.fits).length} of ${versions.length})</label>` : ""}
    <div class="ver-list">
      ${shown.length ? shown.map(v => versionRow(v, installed, p)).join("") : `<div class="empty"><p>No versions for ${esc(label)}. Untick the box to see them all.</p></div>`}
    </div>`;
}

function versionRow(v, installed, p) {
  const current = installed && installed.version_id === v.id;
  let button;
  if (current) button = `<button class="btn btn-small" disabled>${ICONS.check} Installed</button>`;
  else button = `<button class="btn btn-small ${installed ? "" : "btn-primary"}" data-action="install-version" data-version="${esc(v.id)}"
      data-number="${esc(v.version_number)}" data-fits="${v.fits}">${installed ? `${ICONS.swap} Switch` : `${ICONS.download} Install`}</button>`;
  return `
    <div class="ver-row ${current ? "current" : ""}" data-action="toggle-changelog" data-version="${esc(v.id)}">
      <span class="chan chan-${esc(v.version_type)}" title="${esc(capitalise(v.version_type))}">${CHANNEL[v.version_type] || "?"}</span>
      <div class="ver-name"><b>${esc(v.name || v.version_number)}</b><span>${esc(v.version_number)}</span></div>
      <div class="ver-meta"><span>${esc(versionRange(v.game_versions))}</span><span>${v.loaders.map(loaderLabel).map(esc).join(", ")}</span></div>
      <div class="ver-meta right"><span>${shortDay(v.date_published)}</span><span>${shortNumber(v.downloads)} downloads</span></div>
      ${button}
    </div>
    <div class="ver-changelog" data-changelog="${esc(v.id)}" hidden></div>`;
}

async function getChangelogs(ids) {
  const missing = ids.filter(id => !(id in project.changelogs));
  if (missing.length) Object.assign(project.changelogs, await api("version_changelogs", missing));
  return ids.map(id => project.changelogs[id] || "");
}

async function drawChangelog(versions, box) {
  const recent = visibleVersions(versions).slice(0, 15);
  const logs = await getChangelogs(recent.map(v => v.id));
  box.innerHTML = recent.length ? recent.map((v, n) => `
    <div class="changelog-entry">
      <div class="cl-head"><span class="chan chan-${esc(v.version_type)}">${CHANNEL[v.version_type] || "?"}</span>
        <b>${esc(v.version_number)}</b><span class="fine">${shortDay(v.date_published)}</span></div>
      <div class="markdown">${logs[n] ? renderMarkdown(logs[n]) : `<p class="fine">No changelog.</p>`}</div>
    </div>`).join("") : `<div class="empty"><p>No versions to show.</p></div>`;
}

async function toggleChangelog(el) {
  const box = document.querySelector(`[data-changelog="${CSS.escape(el.dataset.version)}"]`);
  if (!box) return;
  box.hidden = !box.hidden;
  if (!box.hidden && !box.innerHTML) {
    box.innerHTML = `<div class="spinner"></div>`;
    const [log] = await getChangelogs([el.dataset.version]).catch(() => [""]);
    box.innerHTML = log ? `<div class="markdown">${renderMarkdown(log)}</div>` : `<p class="fine">No changelog for this version.</p>`;
  }
}

async function installVersion(el) {
  const { project: p, installed } = project.data;
  const inst = findInstance(state.view.instance);
  const number = el.dataset.number;
  if (p.project_type === "modpack") {
    const sure = await confirmBox(`Install ${p.title} ${number}?`,
      `${inst?.name || "This instance"} switches to this pack version and its Minecraft version. Your worlds and settings are kept.`, "Install");
    if (!sure) return;
  } else if (el.dataset.fits !== "true") {
    const sure = await confirmBox(`${number} isn't made for this instance`,
      `Modrinth doesn't list this version for ${inst ? `${inst.loader_name} ${inst.mc_version}` : "this instance"}. It may crash the game. Install it anyway?`, "Install anyway");
    if (!sure) return;
  }
  el.outerHTML = `<button class="btn btn-small" disabled>${installed ? "Switching…" : "Installing…"}</button>`;
  startTask("install_version", [state.view.instance, p.id, el.dataset.version, p.title],
            { kind: "pick-version", instanceId: state.view.instance, projectId: p.id });
}

function openImage(index) {
  const images = [...project.data.project.gallery].sort((a, b) => (b.featured - a.featured) || (a.ordering - b.ordering));
  const g = images[index];
  openModal(`
    <img class="lightbox-img" src="${esc(g.raw_url || g.url)}" alt="">
    ${g.title ? `<h2 style="margin:14px 0 4px">${esc(g.title)}</h2>` : ""}
    ${g.description ? `<p class="fine">${esc(g.description)}</p>` : ""}
    <div class="modal-actions"><button class="btn" data-action="close-modal">Close</button></div>`, true);
}

// ---------- settings page ----------

const SETTINGS_SECTIONS = [
  ["theme", "Theme"],
  ["home", "Home screen"],
  ["defaults", "Default instance settings"],
  ["launcher", "Backend launcher"],
  ["account", "Account"],
  ["about", "About"],
];

async function settingsPage() {
  const section = state.view.section || "theme";
  const body = await settingsSections[section]();
  return `
    <div class="settings">
      <nav class="settings-nav">
        <div class="settings-nav-title">Settings</div>
        ${SETTINGS_SECTIONS.map(([key, label]) => `
          <button class="${key === section ? "on" : ""}" data-action="settings-section" data-section="${key}">${label}</button>`).join("")}
      </nav>
      <div class="settings-body">${body}</div>
    </div>`;
}

const settingsSections = {};

// --- Theme ---

const COLOR_LABELS = { background: "Background", text: "Text", accent: "Accent" };

// Ready-made colour sets. Picking one just fills in the three colours,
// so any of them can be tweaked afterwards with the pickers.
const THEMES = [
  { name: "Tuff", background: "#2b2b2b", text: "#ffffff", accent: "#c8c8c8" },
  { name: "Midnight", background: "#0b0b0f", text: "#ffffff", accent: "#a78bfa" },
  { name: "Paper", background: "#ffffff", text: "#111111", accent: "#22c55e" },
  { name: "Ink", background: "#fafafa", text: "#0a0a0a", accent: "#0a0a0a" },
  { name: "Snow", background: "#f4f6f8", text: "#1d2330", accent: "#3b82f6" },
  { name: "Sakura", background: "#fff1f4", text: "#3b1f2b", accent: "#ec4899" },
  { name: "Sand", background: "#f5efe1", text: "#2e2a22", accent: "#c2410c" },
  { name: "Mint", background: "#eefaf3", text: "#10291b", accent: "#10b981" },
  { name: "Slate", background: "#1e293b", text: "#f1f5f9", accent: "#94a3b8" },
  { name: "Ocean", background: "#0f1b2d", text: "#e6f1ff", accent: "#38bdf8" },
  { name: "Forest", background: "#142017", text: "#e8f3e8", accent: "#4ade80" },
  { name: "Prismarine", background: "#0f2626", text: "#def7f2", accent: "#2dd4bf" },
  { name: "Deep Dark", background: "#0a1416", text: "#d9f2f2", accent: "#22d3ee" },
  { name: "Amethyst", background: "#1d1426", text: "#f3e8ff", accent: "#c084fc" },
  { name: "The End", background: "#120f1c", text: "#efe9c4", accent: "#e9e29a" },
  { name: "Nether", background: "#1f0f0f", text: "#ffe9e4", accent: "#ef4444" },
  { name: "Sunset", background: "#1e1420", text: "#ffeede", accent: "#fb923c" },
  { name: "Copper", background: "#1c1714", text: "#f3e7de", accent: "#d97745" },
  { name: "Gold", background: "#161412", text: "#f5ecd7", accent: "#facc15" },
  { name: "Terminal", background: "#000000", text: "#a3ffb0", accent: "#22ff66" },
];

const sameTheme = (a, b) => ["background", "text", "accent"].every(k => a[k].toLowerCase() === b[k].toLowerCase());

// A tiny picture of the app in a theme's colours.
function themeCard(theme, index) {
  const active = sameTheme(theme, state.settings.theme);
  return `
    <button class="theme-card ${active ? "on" : ""}" data-action="pick-theme" data-index="${index}" title="${esc(theme.name)}">
      <div class="theme-preview" style="background:${theme.background};color:${theme.text}">
        <div class="tp-side" style="background:color-mix(in srgb, ${theme.background} 90%, black)">
          <i style="background:${theme.accent}"></i><i style="background:${theme.text}"></i><i style="background:${theme.text}"></i>
        </div>
        <div class="tp-main">
          <b style="background:${theme.text}"></b>
          <span style="background:color-mix(in srgb, ${theme.text} 45%, ${theme.background})"></span>
          <em style="background:${theme.accent}"></em>
        </div>
      </div>
      <div class="theme-name">${active ? ICONS.check : ""}${esc(theme.name)}</div>
    </button>`;
}

settingsSections.theme = async () => {
  const theme = state.settings.theme;
  return `
    <h1 class="page-title">Theme</h1>
    <p class="page-sub">Pick a theme, or make your own with the three colours below.</p>
    <div class="theme-grid">${THEMES.map(themeCard).join("")}</div>

    <div class="section-title">Custom colours</div>
    <div class="panel">
      <div class="colors">
        ${Object.entries(COLOR_LABELS).map(([key, label]) => `
          <label class="color-pick">
            <input type="color" data-color="${key}" value="${esc(theme[key])}">
            <div><div class="label">${label}</div><div class="hex" data-hex="${key}">${esc(theme[key])}</div></div>
          </label>`).join("")}
      </div>
      <div style="margin-top:12px"><button class="btn" data-action="reset-theme">Reset to Tuff</button></div>
    </div>`;
};

// --- Home screen ---

settingsSections.home = async () => {
  const items = await api("get_home");
  return `
    <h1 class="page-title">Home screen</h1>
    <p class="page-sub">Choose the servers, worlds and instances on your home screen.</p>
    <div class="panel">
      <div class="list" style="margin-bottom:14px">
        ${items.length ? items.map(homeRow).join("") : `<div class="fine">Nothing on the home screen yet. Add something below.</div>`}
      </div>
      ${addHomeForm()}
    </div>`;
};

function homeRow(item) {
  const label = { server: "Server", world: "World", instance: "Instance" }[item.type];
  const name = item.name || item.address || item.world || item.instance_name;
  const detail = item.type === "server" ? `${item.address} · ${item.instance_name || "missing instance"}`
    : item.type === "world" ? `${item.world} · ${item.instance_name || "missing instance"}`
    : item.instance_name || "missing instance";
  return `
    <div class="home-row">
      <span class="kind" style="width:64px">${label}</span>
      <div class="grow"><div class="mod-title">${esc(name)}</div><div class="mod-sub">${esc(detail)}</div></div>
      <button class="icon-btn" data-action="move-home" data-id="${esc(item.id)}" data-step="-1" title="Move up">${ICONS.up}</button>
      <button class="icon-btn" data-action="move-home" data-id="${esc(item.id)}" data-step="1" title="Move down">${ICONS.down}</button>
      <button class="icon-btn danger" data-action="remove-home" data-id="${esc(item.id)}" title="Remove">${ICONS.trash}</button>
    </div>`;
}

const homeForm = { type: "server" };

function instanceOptions() {
  return state.instances.map(i => `<option value="${esc(i.id)}">${esc(i.name)}</option>`).join("");
}

function addHomeForm() {
  if (!state.instances.length) return `<div class="fine">Create an instance first, then you can add servers and worlds that use it.</div>`;
  const t = homeForm.type;
  return `
    <div class="segmented" style="margin-bottom:14px">
      ${["server", "world", "instance"].map(type => `<button data-action="home-type" data-type="${type}"
        class="${t === type ? "on" : ""}">${type[0].toUpperCase() + type.slice(1)}</button>`).join("")}
    </div>
    <div class="row">
      <div class="field"><label>Instance</label><select class="input" id="home-instance">${instanceOptions()}</select></div>
      ${t === "world" ? `<div class="field"><label>World</label><select class="input" id="home-world"></select></div>` : ""}
    </div>
    ${t === "server" ? `
      <div class="row">
        <div class="field"><label>Name</label><input class="input" id="home-name" placeholder="My server"></div>
        <div class="field"><label>Address</label><input class="input" id="home-address" placeholder="play.example.com"></div>
      </div>` : ""}
    ${t === "world" ? `<div class="field"><label>Name (optional)</label><input class="input" id="home-name" placeholder="Uses the world's name if empty"></div>` : ""}
    <div class="error-text" id="home-error"></div>
    <button class="btn btn-primary" data-action="add-home">${ICONS.plus} Add to home</button>`;
}

async function loadWorldOptions() {
  const select = $("#home-world");
  const worlds = await api("list_worlds", $("#home-instance").value).catch(() => []);
  select.innerHTML = worlds.length
    ? worlds.map(w => `<option value="${esc(w.folder)}">${esc(w.folder)}</option>`).join("")
    : `<option value="">No worlds yet. Play once and make one.</option>`;
}

async function addHomeItem() {
  const value = id => $(id)?.value.trim() || "";
  const item = { type: homeForm.type, instance: value("#home-instance"), name: value("#home-name") };
  if (item.type === "server") item.address = value("#home-address");
  if (item.type === "world") item.world = value("#home-world");
  try {
    await api("add_home_item", item);
    renderMain();
  } catch (error) {
    $("#home-error").textContent = error.message;
  }
}

// --- Default instance settings (saved options.txt/config and mod presets) ---

settingsSections.defaults = async () => {
  const [status] = await Promise.all([api("get_defaults"), refreshPresets()]);
  const { options, config } = status;
  const savedLine = (part, count) => part.saved
    ? `Saved from <strong>${esc(part.from || "an instance")}</strong>${part.when ? ` on ${shortDate(part.when)}` : ""} · ${count}`
    : "Not saved yet";

  return `
    <h1 class="page-title">Default instance settings</h1>
    <p class="page-sub">Your Minecraft settings, mod configs and mod presets. New instances start with these.</p>

    <div class="section-title" style="margin-top:0">Settings and configs</div>
    <div class="panel">
      <div class="default-row">
        <div class="grow">
          <div class="mod-title">Minecraft settings</div>
          <div class="mod-sub">${savedLine(options, plural(options.count, "setting"))}</div>
        </div>
        ${options.saved ? `
          <button class="btn btn-small" data-action="edit-options">${ICONS.pencil} Edit</button>
          <button class="icon-btn danger" data-action="clear-defaults" data-kind="options" title="Clear">${ICONS.trash}</button>` : ""}
      </div>
      <div class="default-row">
        <div class="grow">
          <div class="mod-title">Config folder</div>
          <div class="mod-sub">${savedLine(config, plural(config.count, "file"))}</div>
        </div>
        ${config.saved ? `<button class="icon-btn danger" data-action="clear-defaults" data-kind="config" title="Clear">${ICONS.trash}</button>` : ""}
      </div>

      ${state.instances.length ? `
        <div class="save-defaults">
          <div class="field" style="flex:1;margin:0"><label>Save from instance</label>
            <select class="input" id="defaults-instance">${instanceOptions()}</select></div>
          <label class="check"><input type="checkbox" id="defaults-options" checked> Minecraft settings</label>
          <label class="check"><input type="checkbox" id="defaults-config" checked> Config folder</label>
          <button class="btn btn-primary" data-action="save-defaults">Save as defaults</button>
        </div>
        <div class="error-text" id="defaults-error"></div>` : ""}

      <div class="row" style="justify-content:space-between;margin-top:6px">
        <label class="check"><input type="checkbox" id="defaults-auto" ${state.settings.apply_defaults_to_new ? "checked" : ""}>
          Use these for new instances</label>
        <button class="btn btn-small" data-action="open-defaults-folder">${ICONS.folder} Open folder</button>
      </div>
    </div>

    <div class="section-title">Mod presets</div>
    <div class="panel">
      <p class="fine" style="margin-top:0">Sets of mods you can start a new instance from. The right version of each mod is picked for the instance, and dependencies install automatically.</p>
      <div class="list" style="margin-bottom:12px">
        ${state.presets.length ? state.presets.map(presetRow).join("") : `<div class="fine">No presets yet.</div>`}
      </div>
      <div class="row">
        <button class="btn btn-primary" data-action="new-preset">${ICONS.plus} New preset</button>
        ${state.instances.length ? `<button class="btn" data-action="preset-from-instance">${ICONS.layers} New from an instance</button>` : ""}
      </div>
    </div>`;
};

function presetRow(preset) {
  const icons = preset.mods.slice(0, 6).map(m => modIcon(m.icon_url, m.title, "tiny")).join("");
  return `
    <div class="home-row">
      <div class="grow">
        <div class="mod-title">${esc(preset.name)}</div>
        <div class="mod-sub">${plural(preset.mods.length, "mod")}</div>
      </div>
      <div class="icon-strip">${icons}</div>
      <button class="icon-btn" data-action="edit-preset" data-id="${esc(preset.id)}" title="Edit">${ICONS.pencil}</button>
      <button class="icon-btn danger" data-action="delete-preset" data-id="${esc(preset.id)}" data-name="${esc(preset.name)}" title="Delete">${ICONS.trash}</button>
    </div>`;
}

async function saveDefaults() {
  try {
    await api("save_defaults", $("#defaults-instance").value, $("#defaults-options").checked, $("#defaults-config").checked);
    toast("Defaults saved");
    renderMain();
  } catch (error) {
    $("#defaults-error").textContent = error.message;
  }
}

// --- Account & Prism ---

const BACKEND_NAMES = { prism: "Prism Launcher", modrinth: "the Modrinth App" };

settingsSections.account = async () => {
  const s = await api("get_state");
  const onModrinth = s.backend === "modrinth";
  const name = onModrinth ? "Modrinth App" : "Prism";
  return `
    <h1 class="page-title">Account</h1>
    <p class="page-sub">Signing in happens in ${BACKEND_NAMES[s.backend]}'s own window, so TuffLauncher never sees your password.</p>
    <div class="panel">
      <p class="fine" style="margin-top:0">
        ${state.account ? `Signed in as <strong>${esc(state.account.name)}</strong>.` : "Not signed in."}
      </p>
      <div class="row">
        <button class="btn" data-action="sign-in">${state.account ? `Manage accounts in ${name}` : "Sign in with Microsoft"}</button>
        ${onModrinth ? "" : `<button class="btn" data-action="reinstall-prism">${s.prism.installed ? "Reinstall Prism" : "Download Prism now"}</button>`}
        <button class="btn" data-action="open-data-folder">${ICONS.folder} Open data folder</button>
      </div>
    </div>`;
};

// --- Backend launcher: Prism or the Modrinth App ---

settingsSections.launcher = async () => {
  const s = await api("get_state");
  state.backend = s.backend;
  const card = (key, title, version, installed, body) => `
    <div class="backend-card ${s.backend === key ? "on" : ""}">
      <div class="row" style="justify-content:space-between">
        <div><div class="mod-title">${title}</div><div class="mod-sub">Version ${esc(version)} · ${installed ? "downloaded" : "not downloaded yet"}</div></div>
        ${s.backend === key ? `<span class="installed-pill">${ICONS.check} In use</span>`
          : `<button class="btn btn-primary" data-action="switch-backend" data-backend="${key}">Switch</button>`}
      </div>
      <p class="fine">${body}</p>
    </div>`;
  return `
    <h1 class="page-title">Backend launcher</h1>
    <p class="page-sub">The launcher TuffLauncher uses behind the scenes to sign in, install Minecraft and start the game.</p>
    ${card("prism", "Prism Launcher", s.prism.version, s.prism.installed,
      "Recommended. Runs quietly in the background and needs nothing from you after signing in.")}
    ${card("modrinth", "Modrinth App", s.modrinth.version, s.modrinth.installed,
      `TuffLauncher runs its own copy, pinned to version ${esc(s.modrinth.version)}, separate from any Modrinth App you have.
       When TuffLauncher creates an instance (or moves one to another Minecraft version), the Modrinth App asks you to
       confirm it once, in its own window. Its window also opens when you play.`)}
    ${s.modrinth.other_running ? `<div class="warn-box">${ICONS.x} Your own Modrinth App is open. Quit it before using the Modrinth backend: only one copy can run at a time.</div>` : ""}
    <p class="fine">Switching copies all your instances (mods, worlds, configs, settings and pictures) to the other launcher. Switching back later updates those copies instead of making new ones.</p>`;
};

async function switchBackend(target) {
  const toModrinth = target === "modrinth";
  const sure = await confirmBox(`Switch to ${BACKEND_NAMES[target]}?`,
    toModrinth
      ? "All your instances are copied to TuffLauncher's Modrinth App. Its window will ask you to confirm each instance once (click Install), so keep an eye on it. Quit your own Modrinth App first if it's open."
      : "All your instances are copied back to Prism Launcher. Nothing is asked of you.",
    "Switch");
  if (!sure) return;
  startTask("switch_backend", [target], { kind: "switch" });
}

// --- About ---

settingsSections.about = async () => `
  <h1 class="page-title">About</h1>
  <p class="page-sub">TuffLauncher</p>
  <div class="panel">
    <p class="fine" style="margin:0">
      TuffLauncher uses <strong>Prism Launcher</strong> (GPL-3.0, prismlauncher.org) to sign in and start the game.
      Prism is downloaded from its official GitHub releases. You can use the <strong>Modrinth App</strong> instead
      (downloaded from Modrinth). Mods, packs and shaders come from Modrinth. Descriptions are shown with
      marked (MIT) and DOMPurify (Apache-2.0).<br><br>
      TuffLauncher is not affiliated with Prism Launcher, Modrinth, Mojang or Microsoft.
    </p>
  </div>`;

afterRender.settings = () => {
  // Colours: show changes live while dragging, save when the picker closes.
  document.querySelectorAll("[data-color]").forEach(input => {
    input.addEventListener("input", () => {
      state.settings.theme[input.dataset.color] = input.value;
      $(`[data-hex="${input.dataset.color}"]`).textContent = input.value;
      applyTheme(state.settings.theme);
    });
    input.addEventListener("change", async () => {
      await api("save_theme", state.settings.theme).catch(showError);
      renderMain(); // update which theme card is highlighted
    });
  });

  const instanceSelect = $("#home-instance");
  if (instanceSelect && homeForm.type === "world") {
    instanceSelect.addEventListener("change", loadWorldOptions);
    loadWorldOptions();
  }

  const auto = $("#defaults-auto");
  if (auto) auto.addEventListener("change", async () => {
    state.settings.apply_defaults_to_new = auto.checked;
    await api("set_setting", "apply_defaults_to_new", auto.checked).catch(showError);
  });
};

// ---------- modals ----------

// Modals stack: opening one on top of another (like a "Delete?" box over
// the settings box) keeps the one underneath. closeModal() closes the top one.
function openModal(html, wide = false) {
  const root = $("#modal-root");
  root.insertAdjacentHTML("beforeend",
    `<div class="modal-backdrop"><div class="modal ${wide ? "modal-wide" : ""}">${html}</div></div>`);
  const backdrop = root.lastElementChild;
  fillIcons(backdrop);
  // Clicking the dark area outside the box closes it.
  backdrop.addEventListener("mousedown", e => { if (e.target === e.currentTarget) closeModal(); });
  return backdrop;
}

function closeModal() {
  $("#modal-root").lastElementChild?.remove();
}

function closeAllModals() {
  $("#modal-root").innerHTML = "";
}

function confirmBox(title, message, confirmLabel = "Delete") {
  return new Promise(resolve => {
    const modal = openModal(`
      <h2>${esc(title)}</h2>
      <p class="fine" style="font-size:14px">${esc(message)}</p>
      <div class="modal-actions">
        <button class="btn" id="no">Cancel</button>
        <button class="btn btn-primary" id="yes">${esc(confirmLabel)}</button>
      </div>`);
    $("#no", modal).onclick = () => { closeModal(); resolve(false); };
    $("#yes", modal).onclick = () => { closeModal(); resolve(true); };
  });
}

// A small "type a name" box. Resolves to the text, or null if cancelled.
function promptBox(title, label, placeholder = "", extraHtml = "") {
  return new Promise(resolve => {
    const modal = openModal(`
      <h2>${esc(title)}</h2>
      <div class="field"><label>${esc(label)}</label><input class="input" id="prompt-input" placeholder="${esc(placeholder)}"></div>
      ${extraHtml}
      <div class="modal-actions">
        <button class="btn" id="no">Cancel</button>
        <button class="btn btn-primary" id="yes">OK</button>
      </div>`);
    const input = $("#prompt-input", modal);
    input.focus();
    const done = value => { const extra = collectExtra(modal); closeModal(); resolve(value === null ? null : { value, ...extra }); };
    $("#no", modal).onclick = () => done(null);
    $("#yes", modal).onclick = () => done(input.value.trim());
    input.onkeydown = e => { if (e.key === "Enter") done(input.value.trim()); };
  });
}

// Read any extra <select>/<input> with a name attribute from a modal.
function collectExtra(modal) {
  const values = {};
  modal.querySelectorAll("[name]").forEach(el => { values[el.name] = el.value; });
  return values;
}

// --- create instance ---

const LOADERS = [["vanilla", "Vanilla"], ["fabric", "Fabric"], ["quilt", "Quilt"], ["forge", "Forge"], ["neoforge", "NeoForge"]];

async function openCreateInstance() {
  const [status] = await Promise.all([api("get_defaults").catch(() => null), refreshPresets()]);
  const hasDefaults = status && (status.options.saved || status.config.saved);
  const form = { loader: "vanilla", iconPath: null, iconData: null, snapshots: false, presets: new Set() };

  const modal = openModal(`
    <h2>New instance</h2>
    <div class="row" style="align-items:flex-start">
      <button class="icon-picker" id="ci-icon" title="Make an icon"><div class="letter-icon">+</div></button>
      <div class="field" style="flex:1"><label>Name</label><input class="input" id="ci-name" placeholder="My instance"></div>
    </div>
    <div class="field">
      <label>Minecraft version</label>
      <div class="row"><select class="input" id="ci-version"><option>Loading…</option></select>
        <label class="check"><input type="checkbox" id="ci-snapshots"> Snapshots</label></div>
    </div>
    <div class="field">
      <label>Mod loader</label>
      <div class="segmented" id="ci-loaders">
        ${LOADERS.map(([key, label]) => `<button data-loader="${key}" class="${key === "vanilla" ? "on" : ""}">${label}</button>`).join("")}
      </div>
    </div>
    <div class="field" id="ci-loader-field" style="display:none">
      <label>Loader version</label><select class="input" id="ci-loader-version"></select>
    </div>
    ${state.presets.length ? `
      <div class="field" id="ci-presets-field" style="display:none">
        <label>Start with presets</label>
        <div class="chips" id="ci-presets">
          ${state.presets.map(p => `<button class="chip" data-preset="${esc(p.id)}">${esc(p.name)} <span>${p.mods.length}</span></button>`).join("")}
        </div>
      </div>` : ""}
    ${hasDefaults ? `
      <label class="check"><input type="checkbox" id="ci-defaults" ${state.settings.apply_defaults_to_new ? "checked" : ""}>
        Use my default Minecraft settings and configs</label>` : ""}
    <div class="error-text" id="ci-error" style="margin-top:8px"></div>
    <div class="modal-actions">
      <button class="btn" id="ci-import" style="margin-right:auto" title="Make an instance from a Modrinth modpack file">${ICONS.file} Import .mrpack</button>
      <button class="btn" id="ci-cancel">Cancel</button>
      <button class="btn btn-primary" id="ci-create">Create</button>
    </div>`);

  const error = $("#ci-error", modal);
  const versionSelect = $("#ci-version", modal);
  const useDefaults = () => $("#ci-defaults", modal)?.checked ?? false;

  async function loadVersions() {
    const list = await api("minecraft_versions", form.snapshots);
    versionSelect.innerHTML = list.map(v => `<option value="${esc(v.version)}">${esc(v.version)}${v.type !== "release" ? ` (${esc(v.type)})` : ""}</option>`).join("");
    await loadLoaderVersions();
  }

  async function loadLoaderVersions() {
    const field = $("#ci-loader-field", modal);
    const select = $("#ci-loader-version", modal);
    const presetsField = $("#ci-presets-field", modal);
    error.textContent = "";
    if (presetsField) presetsField.style.display = form.loader === "vanilla" ? "none" : "";
    if (form.loader === "vanilla") { field.style.display = "none"; return; }
    field.style.display = "";
    select.innerHTML = `<option>Loading…</option>`;
    const list = await api("loader_versions", form.loader, versionSelect.value);
    if (!list.length) {
      select.innerHTML = `<option value="">Not available for this version</option>`;
      return;
    }
    // Pre-select the recommended version, or the newest stable one.
    const pick = list.find(v => v.recommended) || list.find(v => v.type === "release") || list[0];
    select.innerHTML = list.map(v => `<option value="${esc(v.version)}" ${v === pick ? "selected" : ""}>${esc(v.version)}${v.recommended ? " (recommended)" : ""}</option>`).join("");
  }

  const showIcon = src => { $("#ci-icon", modal).innerHTML = `<img class="inst-icon" src="${src}" alt="">`; };
  $("#ci-icon", modal).onclick = () => openIconMaker({
    onSave: dataUrl => { form.iconData = dataUrl; form.iconPath = null; showIcon(dataUrl); },
    onUpload: picked => { form.iconPath = picked.path; form.iconData = null; showIcon(picked.preview); },
  });
  $("#ci-snapshots", modal).onchange = e => { form.snapshots = e.target.checked; loadVersions().catch(e => error.textContent = e.message); };
  versionSelect.onchange = () => loadLoaderVersions().catch(e => error.textContent = e.message);
  $("#ci-loaders", modal).onclick = e => {
    const button = e.target.closest("[data-loader]");
    if (!button) return;
    form.loader = button.dataset.loader;
    modal.querySelectorAll("[data-loader]").forEach(b => b.classList.toggle("on", b === button));
    loadLoaderVersions().catch(e => error.textContent = e.message);
  };
  const chips = $("#ci-presets", modal);
  if (chips) chips.onclick = e => {
    const chip = e.target.closest("[data-preset]");
    if (!chip) return;
    const id = chip.dataset.preset;
    form.presets.has(id) ? form.presets.delete(id) : form.presets.add(id);
    chip.classList.toggle("on", form.presets.has(id));
  };
  $("#ci-import", modal).onclick = async () => {
    const path = await api("pick_mrpack").catch(showError);
    if (!path) return;
    const defaultsOn = useDefaults();
    closeModal();
    startTask("import_mrpack", [path, defaultsOn], { kind: "import" });
  };
  $("#ci-cancel", modal).onclick = closeModal;
  $("#ci-create", modal).onclick = async () => {
    const create = $("#ci-create", modal);
    create.disabled = true;
    try {
      const { instance, task } = await api("create_instance", {
        name: $("#ci-name", modal).value,
        mc_version: versionSelect.value,
        loader: form.loader,
        loader_version: form.loader === "vanilla" ? null : $("#ci-loader-version", modal).value,
        icon_path: form.iconPath,
        icon_data: form.iconData,
        use_defaults: useDefaults(),
        presets: form.loader === "vanilla" ? [] : [...form.presets],
      });
      closeModal();
      if (!instance) {
        // The Modrinth App is creating it; the task finishes once you confirm there.
        trackTask(task, { kind: "create" });
        return;
      }
      if (task) trackTask(task, { kind: "install", instanceId: instance.id });
      await refreshInstances();
      go({ name: "instance", id: instance.id });
    } catch (e) {
      error.textContent = e.message;
      create.disabled = false;
    }
  };

  $("#ci-name", modal).focus();
  loadVersions().catch(e => error.textContent = e.message);
}

// --- instance settings ---

async function openInstanceSettings(id) {
  const [inst, status] = await Promise.all([api("get_instance", id), api("get_defaults").catch(() => null)]);
  const s = inst.settings;
  const modal = openModal(`
    <h2>Instance settings</h2>
    <div class="row" style="align-items:flex-start">
      <button class="icon-picker" id="is-icon" title="Change icon">${instanceIcon(inst)}</button>
      <div class="field" style="flex:1"><label>Name</label><input class="input" id="is-name" value="${esc(inst.name)}"></div>
    </div>
    <label class="check" style="margin-bottom:10px"><input type="checkbox" id="is-mem" ${s.override_memory ? "checked" : ""}> Custom memory</label>
    <div class="row">
      <div class="field" ${s.only_max_memory ? 'style="display:none"' : ""}><label>Minimum (MB)</label><input class="input" type="number" id="is-min" value="${s.min_memory}" step="256" min="256"></div>
      <div class="field"><label>Maximum (MB)</label><input class="input" type="number" id="is-max" value="${s.max_memory}" step="256" min="512"></div>
    </div>
    <div class="field"><label>Java arguments</label><input class="input" id="is-jvm" value="${esc(s.jvm_args)}" placeholder="Leave empty to use Prism's defaults"></div>

    <div class="field">
      <label>Minecraft version</label>
      <div id="is-mc-box" class="fine">Currently ${esc(inst.mc_version)}. Looking for newer versions…</div>
      <div id="is-mc-plan"></div>
    </div>

    <div class="field">
      <label>Your defaults</label>
      <div class="row">
        <button class="btn btn-small" id="is-apply-options" ${status?.options.saved ? "" : "disabled"}>Reset to my Minecraft settings</button>
        <button class="btn btn-small" id="is-apply-config" ${status?.config.saved ? "" : "disabled"}>Reset to my configs</button>
      </div>
      ${status && !status.options.saved && !status.config.saved ? `<div class="fine">Save defaults in Settings → Default instance settings first.</div>` : ""}
    </div>

    <div class="error-text" id="is-error"></div>
    <div class="modal-actions">
      <button class="btn btn-danger" id="is-delete" style="margin-right:auto">${ICONS.trash} Delete instance</button>
      <button class="btn" id="is-cancel">Cancel</button>
      <button class="btn btn-primary" id="is-save">Save</button>
    </div>`);

  async function applyDefaults(options, config) {
    const what = options ? "Minecraft settings" : "configs";
    const sure = await confirmBox(`Use your default ${what}?`,
      `Your saved ${what} are copied into ${inst.name}. The current files are backed up to the instance's tuff-backups folder first.`, "Apply");
    if (!sure) return;
    try {
      await api("apply_defaults", id, options, config);
      toast(`Applied your default ${what} to ${inst.name}`);
    } catch (e) { showError(e); }
  }

  setUpVersionChange(modal, inst);
  $("#is-apply-options", modal).onclick = () => applyDefaults(true, false);
  $("#is-apply-config", modal).onclick = () => applyDefaults(false, true);
  async function iconChanged(updated) {
    if (!updated) return;
    $("#is-icon", modal).innerHTML = instanceIcon(updated);
    await refreshInstances();
    renderMain();
  }
  $("#is-icon", modal).onclick = () => openIconMaker({
    onSave: dataUrl => api("set_instance_icon_data", id, dataUrl).then(iconChanged).catch(showError),
    onUpload: picked => api("set_instance_icon", id, picked.path).then(iconChanged).catch(showError),
  });
  $("#is-cancel", modal).onclick = closeModal;
  $("#is-save", modal).onclick = async () => {
    try {
      await api("update_instance", id, {
        name: $("#is-name", modal).value,
        override_memory: $("#is-mem", modal).checked,
        min_memory: Number($("#is-min", modal).value),
        max_memory: Number($("#is-max", modal).value),
        jvm_args: $("#is-jvm", modal).value,
      });
      closeModal();
      await refreshInstances();
      renderMain();
    } catch (e) {
      $("#is-error", modal).textContent = e.message;
    }
  };
  $("#is-delete", modal).onclick = async () => {
    const sure = await confirmBox(`Delete ${inst.name}?`,
      "This deletes the instance folder, including its worlds, mods and screenshots. It can't be undone.");
    if (!sure) return;
    try {
      await api("delete_instance", id);
      closeAllModals();
      await refreshInstances();
      go({ name: "home" });
    } catch (e) { showError(e); }
  };
}

// --- icon maker: a Minecraft block on a coloured background ---

const ICON_BACKGROUNDS = [
  "none", "#ef4444", "#f97316", "#f59e0b", "#eab308", "#84cc16", "#22c55e", "#10b981", "#14b8a6",
  "#06b6d4", "#0ea5e9", "#3b82f6", "#6366f1", "#8b5cf6", "#d946ef", "#ec4899", "#f43f5e",
  "#78716c", "#64748b", "#1f2937", "#0a0a0a", "#f5f5f4",
];

// Block textures come from Python once, then stay loaded as images.
let blockCache = null;

function loadImage(src) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = src;
  });
}

// Grass tops are grey in the game files; the game colours them, so do we.
function tinted(img, colour) {
  const size = img.width;
  const canvas = Object.assign(document.createElement("canvas"), { width: size, height: size });
  const g = canvas.getContext("2d");
  g.drawImage(img, 0, 0, size, size, 0, 0, size, size);
  g.globalCompositeOperation = "multiply";
  g.fillStyle = colour;
  g.fillRect(0, 0, size, size);
  g.globalCompositeOperation = "destination-in"; // keep the original see-through parts
  g.drawImage(img, 0, 0, size, size, 0, 0, size, size);
  return canvas;
}

async function loadBlocks() {
  if (blockCache) return blockCache;
  const list = await api("get_blocks");
  blockCache = await Promise.all(list.map(async block => {
    const [top, left, right] = await Promise.all([block.top, block.left, block.right].map(loadImage));
    return { ...block, top: block.tint_top ? tinted(top, block.tint_top) : top, left, right };
  }));
  return blockCache;
}

// Draw one face of a block. `m` places the 16x16 texture on the canvas
// (an affine transform: [a, b, c, d, x, y]), and `shade` darkens it a bit
// so the three sides look lit from above.
function drawFace(g, img, m, shade) {
  const frame = img.width; // animated textures are a tall strip: use the first frame
  g.save();
  g.setTransform(...m);
  g.drawImage(img, 0, 0, frame, frame, 0, 0, 16.2, 16.2); // a hair bigger, so the edges meet without gaps
  if (shade) {
    g.globalCompositeOperation = "source-atop";
    g.fillStyle = `rgba(0,0,0,${shade})`;
    g.fillRect(0, 0, 16.2, 16.2);
  }
  g.restore();
}

// A block on a see-through canvas: a 3D cube seen from above, or just its front.
function renderBlock(block, size, style) {
  const canvas = Object.assign(document.createElement("canvas"), { width: size, height: size });
  const g = canvas.getContext("2d");
  g.imageSmoothingEnabled = false;
  if (style === "flat") {
    const inner = size * 0.64, pad = (size - inner) / 2, k = inner / 16;
    drawFace(g, block.left, [k, 0, 0, k, pad, pad], 0);
    return canvas;
  }
  const edge = size * 0.36;                     // length of one cube edge on screen
  const w = edge * Math.cos(Math.PI / 6);       // how far each side reaches sideways
  const k = edge / 16, kw = w / 16;
  const cx = size / 2, top = (size - 2 * edge) / 2;
  drawFace(g, block.top, [kw, -k / 2, kw, k / 2, cx - w, top + edge / 2], 0);
  drawFace(g, block.left, [kw, k / 2, 0, k, cx - w, top + edge / 2], 0.15);
  drawFace(g, block.right, [kw, -k / 2, 0, k, cx, top + edge], 0.32);
  return canvas;
}

// The finished icon: rounded square background with the block on top.
function renderIcon(block, background, style, size = 256) {
  const canvas = Object.assign(document.createElement("canvas"), { width: size, height: size });
  const g = canvas.getContext("2d");
  if (background !== "none") {
    g.fillStyle = background;
    g.beginPath();
    g.roundRect(0, 0, size, size, size * 0.2);
    g.fill();
  }
  if (block) g.drawImage(renderBlock(block, size, style), 0, 0);
  return canvas;
}

// onSave(dataUrl) gets a made icon; onUpload({path, preview}) gets an uploaded image.
async function openIconMaker({ onSave, onUpload }) {
  const pick = { block: null, background: "#3b82f6", style: "3d" };
  const modal = openModal(`
    <h2>Instance icon</h2>
    <div class="icon-maker">
      <div class="im-side">
        <div class="im-preview" id="im-preview"></div>
        <div class="segmented" id="im-style">
          <button data-style="3d" class="on">3D</button><button data-style="flat">Flat</button>
        </div>
      </div>
      <div class="im-options">
        <div class="field"><label>Background</label>
          <div class="swatches" id="im-bgs">
            ${ICON_BACKGROUNDS.map(c => `<button class="swatch ${c === pick.background ? "on" : ""} ${c === "none" ? "none" : ""}"
              data-bg="${c}" style="${c === "none" ? "" : `background:${c}`}" title="${c === "none" ? "No background" : c}"></button>`).join("")}
          </div>
        </div>
        <div class="field" style="margin:0"><label>Block</label>
          <div class="block-grid" id="im-blocks"><div class="fine">Loading block pictures…<div class="spinner"></div></div></div>
        </div>
      </div>
    </div>
    <div class="modal-actions">
      <button class="btn" id="im-upload" style="margin-right:auto">${ICONS.folder} Upload image</button>
      <button class="btn" id="im-cancel">Cancel</button>
      <button class="btn btn-primary" id="im-save" disabled>Use this icon</button>
    </div>`, true);

  const preview = () => {
    const box = $("#im-preview", modal);
    box.innerHTML = "";
    box.appendChild(renderIcon(pick.block, pick.background, pick.style, 256));
  };

  const drawBlockChoices = () => {
    const grid = $("#im-blocks", modal);
    grid.innerHTML = "";
    blockCache.forEach(block => {
      const button = document.createElement("button");
      button.className = "block-choice" + (block === pick.block ? " on" : "");
      button.title = block.name;
      button.appendChild(renderBlock(block, 96, pick.style));
      button.onclick = () => {
        pick.block = block;
        grid.querySelectorAll(".block-choice").forEach(b => b.classList.toggle("on", b === button));
        preview();
      };
      grid.appendChild(button);
    });
  };

  $("#im-bgs", modal).onclick = e => {
    const swatch = e.target.closest("[data-bg]");
    if (!swatch) return;
    pick.background = swatch.dataset.bg;
    modal.querySelectorAll(".swatch").forEach(s => s.classList.toggle("on", s === swatch));
    preview();
  };
  $("#im-style", modal).onclick = e => {
    const button = e.target.closest("[data-style]");
    if (!button || !blockCache) return;
    pick.style = button.dataset.style;
    modal.querySelectorAll("[data-style]").forEach(b => b.classList.toggle("on", b === button));
    drawBlockChoices();
    preview();
  };
  $("#im-upload", modal).onclick = async () => {
    const picked = await api("pick_image").catch(showError);
    if (!picked) return;
    closeModal();
    onUpload(picked);
  };
  $("#im-cancel", modal).onclick = closeModal;
  $("#im-save", modal).onclick = () => {
    const dataUrl = renderIcon(pick.block, pick.background, pick.style, 256).toDataURL("image/png");
    closeModal();
    onSave(dataUrl);
  };

  preview();
  try {
    await loadBlocks();
    pick.block = blockCache[0];
    drawBlockChoices();
    preview();
    $("#im-save", modal).disabled = false;
  } catch (error) {
    $("#im-blocks", modal).innerHTML = `<div class="fine">Couldn't load block pictures: ${esc(error.message)}. You can still upload an image.</div>`;
  }
}

// --- moving an instance to a newer Minecraft version ---

async function setUpVersionChange(modal, inst) {
  const box = $("#is-mc-box", modal);
  let releases;
  try { releases = await api("minecraft_versions", false); } catch { box.textContent = "Couldn't load versions."; return; }

  // The list is newest first, so everything before the current version is newer.
  const index = releases.findIndex(v => v.version === inst.mc_version);
  const newer = index === -1 ? releases : releases.slice(0, index);
  if (!newer.length) {
    box.innerHTML = `${ICONS.check} Minecraft ${esc(inst.mc_version)} is the newest release.`;
    box.classList.add("mc-latest");
    return;
  }
  box.classList.remove("fine");
  box.innerHTML = `
    <div class="row">
      <select class="input" id="is-mc">${newer.map(v => `<option value="${esc(v.version)}">${esc(v.version)}</option>`).join("")}</select>
      <button class="btn" id="is-mc-check">Check mods</button>
    </div>
    <div class="fine" style="margin-top:6px">Currently ${esc(inst.mc_version)}. Pick a version and check what happens to your mods first.</div>`;
  const plan = $("#is-mc-plan", modal);
  $("#is-mc", modal).onchange = () => { plan.innerHTML = ""; };
  $("#is-mc-check", modal).onclick = async () => {
    const mc = $("#is-mc", modal).value;
    plan.innerHTML = `<div class="spinner"></div>`;
    try {
      plan.innerHTML = versionPlanHtml(inst, await api("plan_version_change", inst.id, mc));
      $("#is-mc-go", modal).onclick = () => {
        closeAllModals();
        startTask("change_version", [inst.id, mc], { kind: "version", instanceId: inst.id });
      };
    } catch (e) {
      plan.innerHTML = `<div class="error-text">${esc(e.message)}</div>`;
    }
  };
}

function versionPlanHtml(inst, plan) {
  const names = list => list.map(esc).join(", ");
  const lines = [];
  if (plan.pack) lines.push(`<li class="good">${ICONS.layers}<span><b>${esc(plan.pack.name)} ${esc(plan.pack.current || "")} → ${esc(plan.pack.new)}</b> (the modpack is replaced with its version for ${esc(plan.mc_version)})</span></li>`);
  const yours = plan.pack ? " you added" : "";
  if (plan.update.length) lines.push(`<li class="good">${ICONS.check}<span><b>${plural(plan.update.length, "file")}${yours} will update:</b> ${names(plan.update.map(u => u.title))}</span></li>`);
  if (plan.ready.length) lines.push(`<li class="good">${ICONS.check}<span><b>${plural(plan.ready.length, "file")}${yours} already work:</b> ${names(plan.ready)}</span></li>`);
  if (plan.disable.length) lines.push(`<li class="warn">${ICONS.x}<span><b>${plural(plan.disable.length, "mod")} ${plan.disable.length === 1 ? "has" : "have"} no ${esc(plan.mc_version)} version yet and will be turned off:</b> ${names(plan.disable)}</span></li>`);
  if (plan.unknown.length) lines.push(`<li class="warn">${ICONS.x}<span><b>Not from Modrinth, so they can't be checked and will be turned off:</b> ${names(plan.unknown)}</span></li>`);
  if (plan.keep.length) lines.push(`<li>${ICONS.layers}<span><b>Stay as they are</b> (packs usually still work): ${names(plan.keep)}</span></li>`);
  const loader = plan.pack ? "" : plan.loader_version ? `${esc(plan.loader_name)} ${esc(plan.loader_version)} · ` : "";
  return `
    <div class="version-plan">
      <div class="vp-title">${esc(inst.mc_version)} → ${esc(plan.mc_version)} <span>${loader}Minecraft ${esc(plan.mc_version)}</span></div>
      ${lines.length ? `<ul>${lines.join("")}</ul>` : `<p class="fine">No mods, packs or shaders to update.</p>`}
      ${plan.pack ? `<p class="fine">Mods that are part of the modpack come from the new pack version. Only files you added yourself are listed above.</p>` : ""}
      <p class="fine">Old files are kept in the instance's tuff-backups folder. Worlds opened in ${esc(plan.mc_version)} can't be opened in older versions, so back up worlds you care about.</p>
      <button class="btn btn-primary" id="is-mc-go">${ICONS.download} Move to ${esc(plan.mc_version)}</button>
    </div>`;
}

// --- add presets to an existing instance ---

function openAddPreset(instanceId) {
  const chosen = new Set();
  const modal = openModal(`
    <h2>Add presets</h2>
    <p class="fine" style="margin-top:0">Mods already in the instance are skipped.</p>
    <div class="chips" id="ap-presets">
      ${state.presets.map(p => `<button class="chip" data-preset="${esc(p.id)}">${esc(p.name)} <span>${p.mods.length}</span></button>`).join("")}
    </div>
    <div class="modal-actions">
      <button class="btn" id="ap-cancel">Cancel</button>
      <button class="btn btn-primary" id="ap-add" disabled>Add mods</button>
    </div>`);
  $("#ap-presets", modal).onclick = e => {
    const chip = e.target.closest("[data-preset]");
    if (!chip) return;
    const id = chip.dataset.preset;
    chosen.has(id) ? chosen.delete(id) : chosen.add(id);
    chip.classList.toggle("on", chosen.has(id));
    $("#ap-add", modal).disabled = !chosen.size;
  };
  $("#ap-cancel", modal).onclick = closeModal;
  $("#ap-add", modal).onclick = () => {
    closeModal();
    startTask("apply_presets", [instanceId, [...chosen]], { kind: "install", instanceId });
  };
}

// --- preset editor ---

async function openPresetEditor(presetId) {
  let preset = state.presets.find(p => p.id === presetId);
  let query = "";
  const modal = openModal(`
    <h2>Edit preset</h2>
    <div class="field"><label>Name</label><input class="input" id="pe-name" value="${esc(preset.name)}"></div>
    <div class="field"><label>Mods in this preset</label><div class="list" id="pe-mods"></div></div>
    <div class="field"><label>Add mods</label><input class="input" id="pe-search" placeholder="Search Modrinth…" autocomplete="off"></div>
    <div id="pe-results" class="pe-results"></div>
    <div class="modal-actions"><button class="btn btn-primary" id="pe-done">Done</button></div>`, true);

  const inPreset = id => preset.mods.some(m => m.project_id === id);

  function drawMods() {
    $("#pe-mods", modal).innerHTML = preset.mods.length ? preset.mods.map(m => `
      <div class="mod-row">
        ${modIcon(m.icon_url, m.title)}
        <div class="mod-text"><div class="mod-title">${esc(m.title)}</div></div>
        <button class="icon-btn danger" data-remove="${esc(m.project_id)}" title="Remove">${ICONS.x}</button>
      </div>`).join("") : `<div class="fine">No mods yet. Search below to add some.</div>`;
  }

  let hits = [];
  function drawResults() {
    $("#pe-results", modal).innerHTML = hits.map(h => `
      <div class="mod-row">
        ${modIcon(h.icon_url, h.title)}
        <div class="mod-text"><div class="mod-title">${esc(h.title)}</div><div class="mod-sub">${esc(h.description)}</div></div>
        ${inPreset(h.project_id) ? `<button class="btn btn-small" disabled>${ICONS.check} Added</button>`
          : `<button class="btn btn-small btn-primary" data-add="${esc(h.project_id)}">${ICONS.plus} Add</button>`}
      </div>`).join("");
  }

  async function search() {
    try {
      hits = (await api("search_any_mods", query)).hits;
      drawResults();
    } catch (e) {
      $("#pe-results", modal).innerHTML = `<div class="fine">${esc(e.message)}</div>`;
    }
  }

  modal.addEventListener("click", async e => {
    const add = e.target.closest("[data-add]");
    const remove = e.target.closest("[data-remove]");
    try {
      if (add) preset = await api("add_preset_mod", preset.id, hits.find(h => h.project_id === add.dataset.add));
      else if (remove) preset = await api("remove_preset_mod", preset.id, remove.dataset.remove);
      else return;
      drawMods();
      drawResults();
    } catch (err) { showError(err); }
  });
  $("#pe-search", modal).addEventListener("input", debounce(e => { query = e.target.value.trim(); search(); }, 300));
  $("#pe-done", modal).onclick = async () => {
    const name = $("#pe-name", modal).value.trim();
    if (name && name !== preset.name) await api("rename_preset", preset.id, name).catch(showError);
    closeModal();
    renderMain();
  };

  drawMods();
  search();
}

async function newPreset() {
  const answer = await promptBox("New preset", "Name", "e.g. Performance");
  if (!answer?.value) return;
  try {
    const preset = await api("create_preset", answer.value);
    await refreshPresets();
    openPresetEditor(preset.id);
  } catch (e) { showError(e); }
}

async function presetFromInstance() {
  const answer = await promptBox("New preset from an instance", "Name", "e.g. My usual mods",
    `<div class="field"><label>Copy the Modrinth mods from</label><select class="input" name="instance">${instanceOptions()}</select></div>`);
  if (!answer?.value) return;
  try {
    await api("create_preset_from_instance", answer.instance, answer.value);
    renderMain();
  } catch (e) { showError(e); }
}

// --- default Minecraft settings editor ---

// Friendlier names for the settings people change most. Everything else
// is still listed under "All settings" with its raw name.
const OPTION_LABELS = {
  renderDistance: "Render distance (chunks)",
  simulationDistance: "Simulation distance (chunks)",
  fov: "Field of view (0 = 70°, 1 = 110°)",
  guiScale: "GUI scale (0 = auto)",
  maxFps: "Max framerate (260 = unlimited)",
  enableVsync: "VSync",
  gamma: "Brightness (0 to 1)",
  mouseSensitivity: "Mouse sensitivity (0 to 1)",
  autoJump: "Auto-jump",
  soundCategory_master: "Master volume (0 to 1)",
  soundCategory_music: "Music volume (0 to 1)",
  lang: "Language",
  fullscreen: "Fullscreen",
  graphicsMode: "Graphics (0 fast, 1 fancy, 2 fabulous)",
  "key_key.sprint": "Key: sprint",
  "key_key.sneak": "Key: sneak",
  "key_key.jump": "Key: jump",
  "key_key.inventory": "Key: inventory",
};

async function openOptionsEditor() {
  let pairs;
  try { pairs = await api("get_default_options"); } catch (e) { return showError(e); }
  const values = new Map(pairs);
  const common = Object.keys(OPTION_LABELS).filter(k => values.has(k));
  const rest = [...values.keys()].filter(k => !OPTION_LABELS[k]);

  const row = key => `
    <div class="option-row" data-key="${esc(key)}">
      <label title="${esc(key)}">${esc(OPTION_LABELS[key] || key)}</label>
      <input class="input" data-option="${esc(key)}" value="${esc(values.get(key))}">
    </div>`;

  const modal = openModal(`
    <h2>Default Minecraft settings</h2>
    <p class="fine" style="margin-top:0">These are copied into new instances, and into any instance you reset to your settings.</p>
    <input class="input" id="oe-filter" placeholder="Filter settings…" style="margin-bottom:12px">
    <div class="options-list">
      ${common.length ? `<div class="section-title" style="margin-top:0">Common</div>${common.map(row).join("")}` : ""}
      <div class="section-title">All settings</div>
      ${rest.map(row).join("")}
    </div>
    <div class="error-text" id="oe-error"></div>
    <div class="modal-actions">
      <button class="btn" id="oe-cancel">Cancel</button>
      <button class="btn btn-primary" id="oe-save">Save</button>
    </div>`, true);

  $("#oe-filter", modal).addEventListener("input", e => {
    const text = e.target.value.toLowerCase();
    modal.querySelectorAll(".option-row").forEach(r => {
      const label = r.querySelector("label").textContent.toLowerCase();
      r.style.display = !text || label.includes(text) || r.dataset.key.toLowerCase().includes(text) ? "" : "none";
    });
  });
  $("#oe-cancel", modal).onclick = closeModal;
  $("#oe-save", modal).onclick = async () => {
    // Keep the original order of the file, with the edited values.
    modal.querySelectorAll("[data-option]").forEach(input => values.set(input.dataset.option, input.value));
    try {
      await api("save_default_options", [...values.entries()]);
      closeModal();
      toast("Default Minecraft settings saved");
    } catch (e) {
      $("#oe-error", modal).textContent = e.message;
    }
  };
}

// ---------- background tasks (toasts) ----------

const toasts = new Map(); // task id -> element

function showToast(task) {
  let el = toasts.get(task.id);
  if (!el) {
    el = document.createElement("div");
    el.className = "toast";
    $("#toasts").appendChild(el);
    toasts.set(task.id, el);
  }
  const close = `<button class="icon-btn" style="width:22px;height:22px" data-action="close-toast" data-id="${esc(task.id)}">${ICONS.x}</button>`;
  if (task.state === "running") {
    const known = typeof task.fraction === "number";
    el.className = "toast";
    el.innerHTML = `
      <div class="toast-title">${esc(task.title)}</div>
      <div class="toast-msg">${esc(task.message || "")}</div>
      <div class="bar ${known ? "" : "indeterminate"}"><div style="width:${known ? Math.round(task.fraction * 100) : 30}%"></div></div>`;
  } else if (task.state === "error") {
    el.className = "toast error";
    el.innerHTML = `<div class="toast-title">${esc(task.title)} failed ${close}</div><div class="toast-msg">${esc(task.error)}</div>`;
  } else {
    el.className = "toast";
    el.innerHTML = `<div class="toast-title">${esc(task.title)} ${close}</div><div class="toast-msg">${esc(task.message || "Done")}</div>`;
    setTimeout(() => removeToast(task.id), 5000);
  }
}

function removeToast(id) {
  toasts.get(id)?.remove();
  toasts.delete(id);
}

// A one-off message that isn't tied to a background task.
function toast(message) {
  showToast({ id: "msg-" + Date.now(), title: message, state: "done", message: "" });
}

function showError(error) {
  showToast({ id: "err-" + Date.now(), title: "Something went wrong", state: "error", error: error.message || String(error) });
}

// What to do when a background task finishes, by kind.
const taskKinds = new Map(); // task id -> {kind, ...}

// A quick task can finish before trackTask() has recorded what kind it is.
// Keep those results until it has, then handle them.
const finishedEarly = new Map();

function installSummary(result) {
  const { installed, missing } = result;
  let message = installed.length ? `Installed ${installed.join(", ")}` : "Everything was already installed";
  if (missing.length) message += `. No compatible version of ${missing.join(", ")}`;
  return message;
}

// One readable sentence about what an update or version change did.
function updateSummary({ pack, mc_version, updated, disabled, failed, added }) {
  const parts = [];
  if (pack) parts.push(`Installed ${pack}`);
  if (mc_version) parts.push(`Now on Minecraft ${mc_version}`);
  if (updated.length) parts.push(`Updated ${updated.join(", ")}`);
  if (disabled.length) parts.push(`Turned off ${disabled.join(", ")} (no version for this Minecraft yet)`);
  if (added.length) parts.push(`Added ${added.join(", ")}`);
  if (failed.length) parts.push(`Couldn't update ${failed.join(", ")}`);
  return parts.length ? parts.join(". ") : "Everything was already up to date";
}

function onTask(task) {
  const kind = taskKinds.get(task.id);
  if (!kind && task.state !== "running") finishedEarly.set(task.id, task);
  const finished = task.state !== "running";
  const viewing = id => ["instance", "browse"].includes(state.view.name) && state.view.id === id;

  if (finished && kind?.instanceId) forgetUpdates(kind.instanceId);
  // On the Modrinth App some changes rebuild an instance under a new id: follow it.
  const newId = task.state === "done" && task.result?.instance;
  if (newId && kind?.instanceId && newId !== kind.instanceId) {
    refreshInstances().then(() => {
      if (["instance", "browse"].includes(state.view.name) && state.view.id === kind.instanceId) go({ ...state.view, id: newId });
      if (state.view.name === "project" && state.view.instance === kind.instanceId) go({ ...state.view, instance: newId });
    });
  }
  if (task.state === "done" && kind?.kind === "create") {
    task.message = "Created";
    refreshInstances().then(() => go({ name: "instance", id: task.result.instance }));
  }
  if (finished && kind?.kind === "switch") {
    if (task.state === "done") task.message = `Now using ${BACKEND_NAMES[task.result.backend]}. Copied ${plural(task.result.copied.length, "instance")}`;
    api("get_state").then(s => {
      state.backend = s.backend;
      state.instances = s.instances;
      state.account = s.account;
      render();
    });
  }
  if (finished && kind?.projectId) forgetProject();
  if (finished && kind?.kind === "pick-version") {
    if (task.state === "done") {
      const { title, version, switched, added } = task.result;
      task.message = switched ? `Switched ${title} to ${version}` : `Installed ${title || ""} ${version}`.trim();
      if (added.length) task.message += `. Also added ${added.join(", ")}`;
    }
  }
  if (finished && state.view.name === "project" && kind?.projectId && state.view.instance === kind.instanceId) {
    installing.delete(kind.projectId);
    renderMain();
  }
  if (finished && kind?.kind === "update") updatingInstances.delete(kind.instanceId);
  if (finished && (kind?.kind === "update" || kind?.kind === "version")) {
    if (task.state === "done") task.message = updateSummary(task.result);
    refreshInstances(); // the pack or Minecraft version may have changed
    if (viewing(kind.instanceId) && state.view.name === "instance") renderMain();
  }
  if (finished && (kind?.kind === "install" || kind?.kind === "modpack")) {
    installing.delete(kind.projectId);
    const hit = browse.hits.get(kind.projectId);
    if (task.state === "done") {
      if (kind.kind === "install") task.message = installSummary(task.result);
      const done = kind.kind === "install" ? task.result.installed_ids : [kind.projectId];
      done.forEach(id => { const h = browse.hits.get(id); if (h) h.installed = true; });
      refreshInstallButtons(done);
      if (kind.kind === "modpack") refreshInstances();
      if (viewing(kind.instanceId) && state.view.name === "instance") renderMain();
    } else if (hit) {
      refreshInstallButtons([kind.projectId]);
    }
  }
  if (task.state === "done" && kind?.kind === "import") {
    task.message = `Created ${task.result.instance}`;
    refreshInstances().then(() => go({ name: "instance", id: task.result.instance }));
  }
  if (task.state === "done" && kind?.kind === "launch") {
    task.message = "Prism is starting Minecraft. Sign in there if it asks.";
  }
  if (task.state === "done" && kind?.kind === "sign-in") {
    task.message = "Sign in in the Prism window that opened.";
  }
  if (task.state === "done" && kind?.kind === "prism" && state.view.name === "settings") {
    renderMain();
  }
  showToast(task);
}

// Python calls this through window.evaluate_js.
window.tuff = {
  onEvent(name, data) {
    if (name === "task") onTask(data);
  },
};

function trackTask(taskId, kind) {
  taskKinds.set(taskId, kind);
  if (finishedEarly.has(taskId)) {
    onTask(finishedEarly.get(taskId));
    finishedEarly.delete(taskId);
  }
}

async function startTask(apiName, args, kind) {
  try {
    trackTask(await api(apiName, ...args), kind);
  } catch (error) {
    // It never started: put any "Installing…" button back.
    if (kind.projectId) {
      installing.delete(kind.projectId);
      refreshInstallButtons([kind.projectId]);
    }
    showError(error);
  }
}

// ---------- clicks ----------

const actions = {
  "go-home": () => go({ name: "home" }),
  "go-settings": el => go({ name: "settings", section: el.dataset.section || state.view.section || "theme" }),
  "settings-section": el => go({ name: "settings", section: el.dataset.section }),
  "open-instance": el => go({ name: "instance", id: el.dataset.id, tab: state.view.tab }),
  "instance-tab": el => go({ ...state.view, tab: el.dataset.tab }),
  "browse": el => { browse.query = ""; browse.offset = 0; go({ name: "browse", id: el.dataset.id, type: el.dataset.type }); },
  "browse-tab": el => { browse.query = ""; browse.offset = 0; go({ ...state.view, type: el.dataset.type }); },
  "create-instance": () => openCreateInstance(),
  "instance-settings": el => openInstanceSettings(el.dataset.id),
  "open-folder": el => api("open_instance_folder", el.dataset.id).catch(showError),
  "open-data-folder": () => api("open_data_folder").catch(showError),

  "play": el => startTask("play", [el.dataset.id], { kind: "launch" }),
  "play-home": el => startTask("play_home_item", [el.dataset.id], { kind: "launch" }),
  "sign-in": () => startTask("sign_in", [], { kind: "sign-in" }),
  "reinstall-prism": () => startTask("reinstall_prism", [], { kind: "prism" }),

  "open-project": el => openProject(el.dataset.project, el.dataset.instance || state.view.id),
  "switch-version": el => openProject(el.dataset.project, el.dataset.instance, "versions"),
  "project-back": () => go(state.view.back || { name: "home" }),
  "project-tab": el => go({ ...state.view, tab: el.dataset.tab }),
  "toggle-all-versions": () => { project.showAll = !project.showAll; renderMain(); },
  "toggle-changelog": el => toggleChangelog(el),
  "install-version": el => installVersion(el),
  "open-image": el => openImage(Number(el.dataset.index)),
  "close-modal": () => closeModal(),
  "switch-backend": el => switchBackend(el.dataset.backend),
  "update-all": el => {
    const id = el.dataset.id;
    updatingInstances.add(id);
    drawUpdateButton(id, updateChecks.get(id));
    startTask("update_all", [id], { kind: "update", instanceId: id });
  },
  "toggle-content": async el => {
    const { id, type, file } = el.dataset;
    forgetUpdates(id);
    await api("set_content_enabled", id, type, file, el.dataset.enabled !== "true").catch(showError);
    renderMain();
  },
  "delete-content": async el => {
    const { id, type, file, title } = el.dataset;
    forgetUpdates(id);
    if (!await confirmBox(`Delete ${title}?`, `The file ${file} will be deleted from this instance.`)) return;
    await api("delete_content", id, type, file).catch(showError);
    renderMain();
  },
  "install-content": el => installFromBrowse(el),
  "add-preset": el => openAddPreset(el.dataset.id),
  "page": el => {
    browse.offset = Math.max(0, browse.offset + Number(el.dataset.step) * browse.perPage);
    $("#main").scrollTop = 0;
    loadResults();
  },

  "pick-theme": async el => {
    const { name, ...colours } = THEMES[Number(el.dataset.index)];
    state.settings.theme = colours;
    applyTheme(colours);
    renderMain();
    await api("save_theme", colours).catch(showError);
  },
  "reset-theme": async () => {
    state.settings.theme = await api("reset_theme");
    applyTheme(state.settings.theme);
    renderMain();
  },
  "home-type": el => { homeForm.type = el.dataset.type; renderMain(); },
  "add-home": () => addHomeItem(),
  "remove-home": async el => { await api("remove_home_item", el.dataset.id).catch(showError); renderMain(); },
  "move-home": async el => { await api("move_home_item", el.dataset.id, Number(el.dataset.step)).catch(showError); renderMain(); },

  "save-defaults": () => saveDefaults(),
  "edit-options": () => openOptionsEditor(),
  "open-defaults-folder": () => api("open_defaults_folder").catch(showError),
  "clear-defaults": async el => {
    const what = el.dataset.kind === "options" ? "default Minecraft settings" : "default config folder";
    if (!await confirmBox(`Clear your ${what}?`, "Instances that already have them keep their copies.", "Clear")) return;
    await api("clear_defaults", el.dataset.kind).catch(showError);
    renderMain();
  },
  "new-preset": () => newPreset(),
  "preset-from-instance": () => presetFromInstance(),
  "edit-preset": el => openPresetEditor(el.dataset.id),
  "delete-preset": async el => {
    if (!await confirmBox(`Delete the preset ${el.dataset.name}?`, "Instances made from it keep their mods.")) return;
    await api("delete_preset", el.dataset.id).catch(showError);
    renderMain();
  },

  "close-toast": el => removeToast(el.dataset.id),
};

document.addEventListener("click", event => {
  // Links (in mod descriptions and the sidebar) would replace the whole app
  // if followed here, so open web links in the normal browser instead.
  const link = event.target.closest("a[href]");
  if (link) {
    event.preventDefault();
    const href = link.getAttribute("href");
    if (/^https?:\/\//i.test(href)) api("open_url", href).catch(showError);
    return;
  }
  const el = event.target.closest("[data-action]");
  if (el && !el.disabled && actions[el.dataset.action]) actions[el.dataset.action](el);
});

document.addEventListener("keydown", event => {
  if (event.key === "Escape") closeModal();
});

// ---------- start ----------

async function start() {
  fillIcons();
  const initial = await api("get_state");
  state.instances = initial.instances;
  state.settings = initial.settings;
  state.account = initial.account;
  state.backend = initial.backend;
  applyTheme(state.settings.theme);
  render();
  setInterval(pollAccount, 4000);
}

// pywebview adds window.pywebview.api a moment after the page loads.
if (window.pywebview?.api) start();
else window.addEventListener("pywebviewready", start);
