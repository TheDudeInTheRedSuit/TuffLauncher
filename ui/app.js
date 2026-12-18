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
  server: svg(`<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/>`),
  globe: svg(`<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>`),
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

function modIcon(url, title) {
  if (url) return `<img class="mod-icon" src="${esc(url)}" alt="" loading="lazy">`;
  return `<div class="mod-icon letter-icon">${esc((title || "?").charAt(0).toUpperCase())}</div>`;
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

function shortNumber(n) {
  if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
  if (n >= 1e3) return Math.round(n / 1e3) + "k";
  return String(n);
}

function debounce(fn, ms) {
  let timer;
  return (...args) => { clearTimeout(timer); timer = setTimeout(() => fn(...args), ms); };
}

// ---------- app state ----------

const state = {
  instances: [],
  settings: null,
  account: null,
  view: { name: "home" },  // home | instance | browse | settings
  installing: new Set(),   // Modrinth project ids being installed right now
};

const findInstance = id => state.instances.find(i => i.id === id);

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
  const pages = { home: homePage, instance: instancePage, browse: browsePage, settings: settingsPage };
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

// ---------- left sidebar ----------

function renderTabs() {
  $("#home-tab").classList.toggle("active", state.view.name === "home");
  const tabs = $("#instance-tabs");
  if (!state.instances.length) {
    tabs.innerHTML = `<div class="tab-empty">No instances yet. Press + on the right to make one.</div>`;
    return;
  }
  const openId = ["instance", "browse"].includes(state.view.name) ? state.view.id : null;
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
          <button class="btn" data-action="go-settings">Open Settings</button>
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
  const [inst, mods] = await Promise.all([api("get_instance", id), api("list_mods", id)]);
  const loader = inst.loader === "vanilla" ? "Vanilla" : `${inst.loader_name} ${inst.loader_version}`;
  const enabledCount = mods.filter(m => m.enabled).length;

  return `
    <div class="page">
      <div class="inst-header">
        <div class="big-icon">${instanceIcon(inst)}</div>
        <div class="grow">
          <h1>${esc(inst.name)}</h1>
          <div class="meta">Minecraft ${esc(inst.mc_version)} · ${esc(loader)} · ${timeAgo(inst.last_played)}</div>
        </div>
        <div class="inst-actions">
          <button class="btn btn-primary" data-action="play" data-id="${esc(id)}">${ICONS.play} Play</button>
          <button class="icon-btn" data-action="instance-settings" data-id="${esc(id)}" title="Instance settings">${ICONS.sliders}</button>
          <button class="icon-btn" data-action="open-folder" data-id="${esc(id)}" title="Open folder">${ICONS.folder}</button>
        </div>
      </div>

      ${inst.loader === "vanilla" ? `
        <div class="empty" style="margin-top:24px"><p>This is a vanilla instance, so it can't run mods.<br>Create an instance with Fabric, Quilt, Forge or NeoForge to add mods.</p></div>` : `
        <div class="browse-bar" data-action="browse" data-id="${esc(id)}">
          ${ICONS.search}<strong>Browse content</strong>
          <span class="muted">Find mods on Modrinth for ${esc(loader)}</span>
        </div>
        <div class="list-head">
          <div class="section-title" style="margin:0">Mods</div>
          <div class="count">${mods.length ? `${enabledCount} of ${mods.length} enabled` : ""}</div>
        </div>
        <div class="list">
          ${mods.length ? mods.map(m => modRow(id, m)).join("") : `<div class="empty"><p>No mods yet. Use Browse content to add some.</p></div>`}
        </div>`}
    </div>`;
}

function modRow(instanceId, mod) {
  const sub = mod.version_number ? `${mod.version_number} · ${mod.file}` : mod.file;
  return `
    <div class="mod-row ${mod.enabled ? "" : "off"}">
      ${modIcon(mod.icon_url, mod.title)}
      <div class="mod-text">
        <div class="mod-title">${esc(mod.title)}</div>
        <div class="mod-sub">${esc(sub)}</div>
      </div>
      <button class="switch ${mod.enabled ? "on" : ""}" data-action="toggle-mod" data-id="${esc(instanceId)}"
              data-file="${esc(mod.file)}" data-enabled="${mod.enabled}" title="${mod.enabled ? "Disable" : "Enable"}"></button>
      <button class="icon-btn danger" data-action="delete-mod" data-id="${esc(instanceId)}"
              data-file="${esc(mod.file)}" data-title="${esc(mod.title)}" title="Delete">${ICONS.trash}</button>
    </div>`;
}

// ---------- browse page (Modrinth search) ----------

const browse = { query: "", offset: 0, perPage: 20 };

async function browsePage() {
  const inst = findInstance(state.view.id) || await api("get_instance", state.view.id);
  return `
    <div class="page">
      <div class="row" style="margin-bottom:18px">
        <button class="icon-btn" data-action="open-instance" data-id="${esc(inst.id)}" title="Back">${ICONS.back}</button>
        <div>
          <h1 class="page-title" style="margin:0">Browse mods</h1>
          <div class="page-sub" style="margin:0">For ${esc(inst.name)} · ${esc(inst.loader_name)} ${esc(inst.mc_version)}. Dependencies install automatically.</div>
        </div>
      </div>
      <div class="search-row">
        <input class="input" id="search" placeholder="Search Modrinth…" value="${esc(browse.query)}" autocomplete="off">
      </div>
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
  const id = state.view.id;
  const box = $("#results");
  if (!box) return;
  box.innerHTML = `<div class="spinner"></div>`;
  try {
    const { hits, total } = await api("search_mods", id, browse.query, browse.offset);
    if (state.view.name !== "browse" || state.view.id !== id) return;
    box.innerHTML = hits.length ? hits.map(h => resultRow(id, h)).join("") + pager(total)
      : `<div class="empty"><p>No mods found for this version and loader.</p></div>`;
  } catch (error) {
    box.innerHTML = `<div class="empty"><p>${esc(error.message)}</p></div>`;
  }
}

function resultRow(instanceId, hit) {
  let button;
  if (hit.installed) button = `<button class="btn" disabled>${ICONS.check} Installed</button>`;
  else if (state.installing.has(hit.project_id)) button = `<button class="btn" disabled>Installing…</button>`;
  else button = `<button class="btn btn-primary" data-action="install-mod" data-id="${esc(instanceId)}"
      data-project="${esc(hit.project_id)}" data-title="${esc(hit.title)}">${ICONS.download} Install</button>`;
  return `
    <div class="result">
      ${modIcon(hit.icon_url, hit.title)}
      <div class="mod-text">
        <div class="mod-title">${esc(hit.title)}</div>
        <div class="desc">${esc(hit.description)}</div>
        <div class="by">by ${esc(hit.author)} · ${shortNumber(hit.downloads)} downloads</div>
      </div>
      ${button}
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

// ---------- settings page ----------

const COLOR_LABELS = { background: "Background", text: "Text", accent: "Accent" };

async function settingsPage() {
  const [items, s] = await Promise.all([api("get_home"), api("get_state")]);
  state.settings = s.settings;
  const theme = state.settings.theme;

  return `
    <div class="page">
      <h1 class="page-title">Settings</h1>
      <p class="page-sub">Make TuffLauncher yours.</p>

      <div class="section-title">Colours</div>
      <div class="panel">
        <div class="colors">
          ${Object.entries(COLOR_LABELS).map(([key, label]) => `
            <label class="color-pick">
              <input type="color" data-color="${key}" value="${esc(theme[key])}">
              <div><div class="label">${label}</div><div class="hex" data-hex="${key}">${esc(theme[key])}</div></div>
            </label>`).join("")}
        </div>
        <div style="margin-top:12px"><button class="btn" data-action="reset-theme">Reset to defaults</button></div>
      </div>

      <div class="section-title">Home screen</div>
      <div class="panel">
        <div class="list" style="margin-bottom:14px">
          ${items.length ? items.map(homeRow).join("") : `<div class="fine">Nothing on the home screen yet. Add something below.</div>`}
        </div>
        ${addHomeForm()}
      </div>

      <div class="section-title">Account and Prism Launcher</div>
      <div class="panel">
        <p class="fine" style="margin-top:0">
          ${state.account ? `Signed in as <strong>${esc(state.account.name)}</strong>.` : "Not signed in."}
          Signing in happens in Prism Launcher's own window, so TuffLauncher never sees your password.
          Prism ${esc(s.prism.version)} is ${s.prism.installed ? "installed" : "not downloaded yet (it downloads the first time you play)"}.
        </p>
        <div class="row">
          <button class="btn" data-action="sign-in">${state.account ? "Manage accounts in Prism" : "Sign in with Microsoft"}</button>
          <button class="btn" data-action="reinstall-prism">${s.prism.installed ? "Reinstall Prism" : "Download Prism now"}</button>
          <button class="btn" data-action="open-data-folder">${ICONS.folder} Open data folder</button>
        </div>
      </div>

      <div class="section-title">About</div>
      <p class="fine">
        TuffLauncher uses <strong>Prism Launcher</strong> (GPL-3.0, prismlauncher.org) to sign in and start the game.
        Prism is downloaded from its official GitHub releases. Mods come from Modrinth.<br>
        TuffLauncher is not affiliated with Prism Launcher, Modrinth, Mojang or Microsoft.
      </p>
    </div>`;
}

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

function addHomeForm() {
  const options = state.instances.map(i => `<option value="${esc(i.id)}">${esc(i.name)}</option>`).join("");
  if (!options) return `<div class="fine">Create an instance first, then you can add servers and worlds that use it.</div>`;
  const t = homeForm.type;
  return `
    <div class="segmented" style="margin-bottom:14px">
      ${["server", "world", "instance"].map(type => `<button data-action="home-type" data-type="${type}"
        class="${t === type ? "on" : ""}">${type[0].toUpperCase() + type.slice(1)}</button>`).join("")}
    </div>
    <div class="row">
      <div class="field"><label>Instance</label><select class="input" id="home-instance">${options}</select></div>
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

afterRender.settings = () => {
  // Colours: show changes live while dragging, save when the picker closes.
  document.querySelectorAll("[data-color]").forEach(input => {
    input.addEventListener("input", () => {
      state.settings.theme[input.dataset.color] = input.value;
      $(`[data-hex="${input.dataset.color}"]`).textContent = input.value;
      applyTheme(state.settings.theme);
    });
    input.addEventListener("change", () => api("save_theme", state.settings.theme).catch(showError));
  });

  const instanceSelect = $("#home-instance");
  if (instanceSelect && homeForm.type === "world") {
    instanceSelect.addEventListener("change", loadWorldOptions);
    loadWorldOptions();
  }
};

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

// ---------- modals ----------

function openModal(html) {
  const root = $("#modal-root");
  root.innerHTML = `<div class="modal-backdrop"><div class="modal">${html}</div></div>`;
  fillIcons(root);
  // Clicking the dark area outside the box closes it.
  root.firstElementChild.addEventListener("mousedown", e => { if (e.target === e.currentTarget) closeModal(); });
  return root.firstElementChild;
}

function closeModal() {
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

// --- create instance ---

const LOADERS = [["vanilla", "Vanilla"], ["fabric", "Fabric"], ["quilt", "Quilt"], ["forge", "Forge"], ["neoforge", "NeoForge"]];

async function openCreateInstance() {
  const form = { loader: "vanilla", iconPath: null, snapshots: false };
  const modal = openModal(`
    <h2>New instance</h2>
    <div class="row" style="align-items:flex-start">
      <button class="icon-picker" id="ci-icon" title="Choose a picture"><div class="letter-icon">+</div></button>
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
    <div class="error-text" id="ci-error"></div>
    <div class="modal-actions">
      <button class="btn" id="ci-cancel">Cancel</button>
      <button class="btn btn-primary" id="ci-create">Create</button>
    </div>`);

  const error = $("#ci-error", modal);
  const versionSelect = $("#ci-version", modal);

  async function loadVersions() {
    const list = await api("minecraft_versions", form.snapshots);
    versionSelect.innerHTML = list.map(v => `<option value="${esc(v.version)}">${esc(v.version)}${v.type !== "release" ? ` (${esc(v.type)})` : ""}</option>`).join("");
    await loadLoaderVersions();
  }

  async function loadLoaderVersions() {
    const field = $("#ci-loader-field", modal);
    const select = $("#ci-loader-version", modal);
    error.textContent = "";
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

  $("#ci-icon", modal).onclick = async () => {
    const picked = await api("pick_image").catch(showError);
    if (!picked) return;
    form.iconPath = picked.path;
    $("#ci-icon", modal).innerHTML = `<img class="inst-icon" src="${picked.preview}" alt="">`;
  };
  $("#ci-snapshots", modal).onchange = e => { form.snapshots = e.target.checked; loadVersions().catch(e => error.textContent = e.message); };
  versionSelect.onchange = () => loadLoaderVersions().catch(e => error.textContent = e.message);
  $("#ci-loaders", modal).onclick = e => {
    const button = e.target.closest("[data-loader]");
    if (!button) return;
    form.loader = button.dataset.loader;
    modal.querySelectorAll("[data-loader]").forEach(b => b.classList.toggle("on", b === button));
    loadLoaderVersions().catch(e => error.textContent = e.message);
  };
  $("#ci-cancel", modal).onclick = closeModal;
  $("#ci-create", modal).onclick = async () => {
    const create = $("#ci-create", modal);
    create.disabled = true;
    try {
      const inst = await api("create_instance", {
        name: $("#ci-name", modal).value,
        mc_version: versionSelect.value,
        loader: form.loader,
        loader_version: form.loader === "vanilla" ? null : $("#ci-loader-version", modal).value,
        icon_path: form.iconPath,
      });
      closeModal();
      await refreshInstances();
      go({ name: "instance", id: inst.id });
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
  const inst = await api("get_instance", id);
  const s = inst.settings;
  const modal = openModal(`
    <h2>Instance settings</h2>
    <div class="row" style="align-items:flex-start">
      <button class="icon-picker" id="is-icon" title="Change picture">${instanceIcon(inst)}</button>
      <div class="field" style="flex:1"><label>Name</label><input class="input" id="is-name" value="${esc(inst.name)}"></div>
    </div>
    <label class="check" style="margin-bottom:10px"><input type="checkbox" id="is-mem" ${s.override_memory ? "checked" : ""}> Custom memory</label>
    <div class="row">
      <div class="field"><label>Minimum (MB)</label><input class="input" type="number" id="is-min" value="${s.min_memory}" step="256" min="256"></div>
      <div class="field"><label>Maximum (MB)</label><input class="input" type="number" id="is-max" value="${s.max_memory}" step="256" min="512"></div>
    </div>
    <div class="field"><label>Java arguments</label><input class="input" id="is-jvm" value="${esc(s.jvm_args)}" placeholder="Leave empty to use Prism's defaults"></div>
    <div class="error-text" id="is-error"></div>
    <div class="modal-actions">
      <button class="btn btn-danger" id="is-delete" style="margin-right:auto">${ICONS.trash} Delete instance</button>
      <button class="btn" id="is-cancel">Cancel</button>
      <button class="btn btn-primary" id="is-save">Save</button>
    </div>`);

  $("#is-icon", modal).onclick = async () => {
    const picked = await api("pick_image").catch(showError);
    if (!picked) return;
    const updated = await api("set_instance_icon", id, picked.path).catch(showError);
    if (updated) $("#is-icon", modal).innerHTML = instanceIcon(updated);
    await refreshInstances();
    renderMain();
  };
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
      await refreshInstances();
      go({ name: "home" });
    } catch (e) { showError(e); }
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
    setTimeout(() => removeToast(task.id), 4000);
  }
}

function removeToast(id) {
  toasts.get(id)?.remove();
  toasts.delete(id);
}

function showError(error) {
  showToast({ id: "err-" + Date.now(), title: "Something went wrong", state: "error", error: error.message || String(error) });
}

// What to do when a background task finishes, by kind.
const taskKinds = new Map(); // task id -> {kind, ...}

// A quick task can finish before startTask() has recorded what kind it is.
// Keep those results until it has, then handle them.
const finishedEarly = new Map();

function onTask(task) {
  const kind = taskKinds.get(task.id);
  if (!kind && task.state !== "running") finishedEarly.set(task.id, task);
  if (task.state === "done" && kind?.kind === "install") {
    state.installing.delete(kind.projectId);
    const { installed, missing } = task.result;
    task.message = installed.length > 1 ? `Also installed ${installed.slice(1).join(", ")}` : "Installed";
    if (missing.length) task.message += `. Couldn't find a compatible ${missing.join(", ")}`;
    if (state.view.id === kind.instanceId) {
      if (state.view.name === "browse") loadResults(); else renderMain();
    }
  }
  if (task.state === "error" && kind?.kind === "install") {
    state.installing.delete(kind.projectId);
    if (state.view.name === "browse") loadResults();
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

async function startTask(apiName, args, kind) {
  try {
    const taskId = await api(apiName, ...args);
    taskKinds.set(taskId, kind);
    if (finishedEarly.has(taskId)) {
      onTask(finishedEarly.get(taskId));
      finishedEarly.delete(taskId);
    }
  } catch (error) {
    showError(error);
  }
}

// ---------- clicks ----------

const actions = {
  "go-home": () => go({ name: "home" }),
  "go-settings": () => go({ name: "settings" }),
  "open-instance": el => go({ name: "instance", id: el.dataset.id }),
  "browse": el => { browse.query = ""; browse.offset = 0; go({ name: "browse", id: el.dataset.id }); },
  "create-instance": () => openCreateInstance(),
  "instance-settings": el => openInstanceSettings(el.dataset.id),
  "open-folder": el => api("open_instance_folder", el.dataset.id).catch(showError),
  "open-data-folder": () => api("open_data_folder").catch(showError),

  "play": el => startTask("play", [el.dataset.id], { kind: "launch" }),
  "play-home": el => startTask("play_home_item", [el.dataset.id], { kind: "launch" }),
  "sign-in": () => startTask("sign_in", [], { kind: "sign-in" }),
  "reinstall-prism": () => startTask("reinstall_prism", [], { kind: "prism" }),

  "toggle-mod": async el => {
    const enable = el.dataset.enabled !== "true";
    await api("set_mod_enabled", el.dataset.id, el.dataset.file, enable).catch(showError);
    renderMain();
  },
  "delete-mod": async el => {
    if (!await confirmBox(`Delete ${el.dataset.title}?`, `The file ${el.dataset.file} will be deleted from this instance.`)) return;
    await api("delete_mod", el.dataset.id, el.dataset.file).catch(showError);
    renderMain();
  },
  "install-mod": el => {
    const { id, project, title } = el.dataset;
    state.installing.add(project);
    el.outerHTML = `<button class="btn" disabled>Installing…</button>`;
    startTask("install_mod", [id, project, title], { kind: "install", projectId: project, instanceId: id });
  },
  "page": el => {
    browse.offset = Math.max(0, browse.offset + Number(el.dataset.step) * browse.perPage);
    $("#main").scrollTop = 0;
    loadResults();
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
  "close-toast": el => removeToast(el.dataset.id),
};

document.addEventListener("click", event => {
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
  applyTheme(state.settings.theme);
  render();
  setInterval(pollAccount, 4000);
}

// pywebview adds window.pywebview.api a moment after the page loads.
if (window.pywebview?.api) start();
else window.addEventListener("pywebviewready", start);
