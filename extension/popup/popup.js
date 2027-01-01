import { takeCreateRequest } from "../lib/create-menu.js";
import { SYMBOLS, showIcon, symbolIcon } from "../lib/icons.js";
import { normalizeSite } from "../lib/routing.js";
import { createPicker } from "./picker.js";

const NAME_SAVE_DELAY = 300;
const VIEWS = ["icon", "theme", "sites"];
const element = (id) => document.getElementById(id);
const { id: windowId } = await browser.windows.getCurrent();
let edited = null;
let nameTimer = null;
let pendingTheme = null;
let isSavingTheme = false;
let currentState = null;

const send = (type, payload = {}) => browser.runtime.sendMessage({ type, windowId, ...payload });
const save = (details) => send("edit", { workspaceId: edited.id, details });

async function saveTheme(theme) {
  pendingTheme = theme;
  if (isSavingTheme) {
    return;
  }
  isSavingTheme = true;
  try {
    while (pendingTheme) {
      await flushTheme();
    }
  } finally {
    isSavingTheme = false;
  }
}

async function flushTheme() {
  const theme = pendingTheme;
  pendingTheme = null;
  if (theme) {
    await save({ theme });
  }
}

const picker = createPicker({
  onThemeChange: saveTheme,
  onSchemeChange: async (scheme) => {
    await send("scheme", { scheme });
    matchAppearance(await send("state"));
  },
});

function matchAppearance({ isDark }) {
  document.documentElement.style.colorScheme = isDark ? "dark" : "light";
}

function create(tag, properties = {}) {
  return Object.assign(document.createElement(tag), properties);
}

function createGlyph(icon) {
  const glyph = create("span", { className: "glyph" });
  showIcon(glyph, icon);
  return glyph;
}

function setIcon(icon) {
  edited.icon = icon;
  showIcon(element("icon").firstElementChild, icon);
  for (const button of element("symbols").children) {
    button.setAttribute("aria-pressed", String(symbolIcon(button.title) === icon));
  }
}

function showView(shown) {
  for (const view of VIEWS) {
    element(`${view}-view`).hidden = view !== shown;
  }
  element("icon").setAttribute("aria-expanded", String(shown === "icon"));
}

function createSiteRow(site) {
  const item = create("li");
  const remove = create("button", { type: "button", className: "square" });
  const icon = create("span", { className: "ui" });
  icon.style.maskImage = 'url("../zen/ui/close.svg")';
  remove.setAttribute("aria-label", `Remove ${site}`);
  remove.append(icon);
  remove.addEventListener("click", () =>
    saveSites(edited.sites.filter((other) => other !== site)),
  );
  item.append(create("span", { className: "site", textContent: site }), remove);
  return item;
}

async function renderSites() {
  const [tab] = await browser.tabs.query({ windowId, active: true });
  const current = tab.url.startsWith("http") ? normalizeSite(new URL(tab.url).origin) : null;
  const addCurrent = element("add-current-site");
  addCurrent.hidden = !current || edited.sites.includes(current);
  addCurrent.textContent = `+ ${current}`;
  addCurrent.setAttribute("aria-label", `Add ${current}`);
  addCurrent.onclick = () => saveSites([...edited.sites, current]);
  element("sites").hidden = edited.sites.length === 0;
  element("sites").replaceChildren(...edited.sites.map(createSiteRow));
}

async function saveSites(sites) {
  edited.sites = [...new Set(sites)];
  await renderSites();
  await save({ sites: edited.sites });
}

function chooseIcon(icon) {
  setIcon(icon);
  save({ icon });
}

function openEditor(workspace, { workspaces, scheme }) {
  edited = { sites: [], ...workspace };
  element("name").value = workspace.name;
  element("remove").hidden = workspaces.length === 1;
  setIcon(workspace.icon);
  element("menu-view").hidden = true;
  element("editor").hidden = false;
  showView("theme");
  picker.open(workspace.theme, scheme);
}

async function flushName() {
  clearTimeout(nameTimer);
  const name = element("name").value.trim();
  if (edited && name && name !== edited.name) {
    edited.name = name;
    await save({ name });
  }
}

function editCurrent() {
  const { workspaces, activeId } = currentState;
  openEditor(workspaces.find(({ id }) => id === activeId), currentState);
}

function resetDelete() {
  const button = element("delete-current");
  button.dataset.armed = "false";
  button.textContent = "Delete Space";
}

async function runAndClose(type, workspaceId = currentState.activeId) {
  await send(type, { workspaceId });
  window.close();
}

async function showMenu() {
  const state = await send("state");
  matchAppearance(state);
  currentState = state;
  const isOnlySpace = state.workspaces.length === 1;
  element("unload-others").disabled = isOnlySpace;
  element("delete-current").disabled = isOnlySpace;
  resetDelete();
  element("editor").hidden = true;
  element("menu-view").hidden = false;
}

for (const icon of document.querySelectorAll(".ui")) {
  icon.style.maskImage = `url("../zen/ui/${icon.dataset.ui}.svg")`;
}

element("symbols").append(
  ...SYMBOLS.map((name) => {
    const button = create("button", { type: "button", title: name });
    button.setAttribute("aria-label", name);
    button.append(createGlyph(symbolIcon(name)));
    button.addEventListener("click", () => chooseIcon(symbolIcon(name)));
    return button;
  }),
);

async function createSpace() {
  const workspace = await send("add", {
    details: { name: "New Space", icon: symbolIcon("planet") },
  });
  openEditor(workspace, await send("state"));
  element("name").select();
}

element("new-workspace").addEventListener("click", createSpace);
element("change-theme").addEventListener("click", editCurrent);
element("change-sites").addEventListener("click", async () => {
  editCurrent();
  await renderSites();
  showView("sites");
  element("site").focus();
});
element("add-site").addEventListener("submit", async (event) => {
  event.preventDefault();
  const site = normalizeSite(element("site").value);
  element("site").setAttribute("aria-invalid", String(!site));
  if (site) {
    element("site").value = "";
    await saveSites([...edited.sites, site]);
  }
});
element("open-settings").addEventListener("click", async () => {
  await browser.runtime.openOptionsPage();
  window.close();
});
element("clear").addEventListener("click", () => runAndClose("clear"));
document.addEventListener("dragstart", (event) => event.preventDefault());
element("unload").addEventListener("click", () => runAndClose("unload"));
element("unload-others").addEventListener("click", () => runAndClose("unload-others"));
element("delete-current").addEventListener("click", async ({ currentTarget }) => {
  if (currentTarget.dataset.armed !== "true") {
    currentTarget.dataset.armed = "true";
    currentTarget.textContent = "Click Again to Delete";
    return;
  }
  await runAndClose("remove");
});
element("delete-current").addEventListener("blur", resetDelete);
element("back").addEventListener("click", async () => {
  await Promise.all([flushName(), flushTheme()]);
  await showMenu();
});
element("icon").addEventListener("click", () =>
  showView(element("icon-view").hidden ? "icon" : "theme"),
);
element("name").addEventListener("input", () => {
  clearTimeout(nameTimer);
  nameTimer = setTimeout(flushName, NAME_SAVE_DELAY);
});
element("remove").addEventListener("click", async () => {
  clearTimeout(nameTimer);
  await runAndClose("remove", edited.id);
});
window.addEventListener("pagehide", () => {
  flushName();
  flushTheme();
});

await showMenu();
if (await takeCreateRequest(windowId)) {
  await createSpace();
}
