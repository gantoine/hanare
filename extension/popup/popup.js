import { SYMBOLS, showIcon, symbolIcon } from "../lib/icons.js";
import { createPicker } from "./picker.js";

const NAME_SAVE_DELAY = 300;
const VIEWS = ["icon", "theme"];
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
  while (pendingTheme) {
    const next = pendingTheme;
    pendingTheme = null;
    await save({ theme: next });
  }
  isSavingTheme = false;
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

function chooseIcon(icon) {
  setIcon(icon);
  save({ icon });
}

function openEditor(workspace, { workspaces, scheme }) {
  edited = { ...workspace };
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

async function runAndClose(type) {
  await send(type, { workspaceId: currentState.activeId });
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

element("new-workspace").addEventListener("click", async () => {
  const workspace = await send("add", {
    details: { name: "New Space", icon: symbolIcon("planet") },
  });
  openEditor(workspace, await send("state"));
  element("name").select();
});
element("change-name").addEventListener("click", () => {
  editCurrent();
  element("name").select();
});
element("change-icon").addEventListener("click", () => {
  editCurrent();
  showView("icon");
});
element("change-theme").addEventListener("click", editCurrent);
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
  await flushName();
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
  await runAndClose("remove");
});
window.addEventListener("pagehide", flushName);

await showMenu();
