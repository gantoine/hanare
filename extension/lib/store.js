import { PRESET_PAGES } from "../zen/presets.js";
import { arrange, dotFor } from "../zen/palette.js";
import { isSymbol, symbolIcon } from "./icons.js";

const WORKSPACES = "workspaces";
const TAB_WORKSPACE = "workspace";
const LAST_USED = "last-used";
const VISITED = "visited";
const PREVIEW = "preview";
const SAVED_URL = "savedUrl";
const ACTIVE_WORKSPACE = "activeWorkspace";
const REPLACEMENT_ICONS = ["star", "briefcase", "code", "flask", "music", "planet"];

function themeFromPreset({ position: [x, y], lightness, colors, type }) {
  const { algorithm, positions } = arrange({ x, y }, colors.length, "analogous");
  return {
    colors: colors.map((c, index) => ({ c, lightness, type, position: positions[index] })),
    algorithm,
    opacity: 0.6,
    texture: 0,
    textureType: "grain",
  };
}

function themeFromHexColors(hexColors) {
  const colors = hexColors.map((hex) =>
    dotFor([1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16))),
  );
  return { ...defaultTheme(0), colors, algorithm: "complementary" };
}

export function defaultTheme(index) {
  const presets = PRESET_PAGES[5];
  return themeFromPreset(presets[index % presets.length]);
}

export function createWorkspace({ name, icon, theme }) {
  return { id: crypto.randomUUID(), name, icon, theme };
}

const isCurrent = ({ icon, theme }) => Boolean(theme) && isSymbol(icon);

function upgrade({ colors, ...workspace }, index) {
  return {
    ...workspace,
    theme: workspace.theme ?? themeFromHexColors(colors),
    icon: isSymbol(workspace.icon)
      ? workspace.icon
      : symbolIcon(REPLACEMENT_ICONS[index % REPLACEMENT_ICONS.length]),
  };
}

export async function loadWorkspaces() {
  const { [WORKSPACES]: saved } = await browser.storage.local.get(WORKSPACES);
  if (saved?.length) {
    if (saved.every(isCurrent)) {
      return saved;
    }
    const upgraded = saved.map(upgrade);
    await saveWorkspaces(upgraded);
    return upgraded;
  }
  const initial = [createWorkspace({ name: "Main", icon: symbolIcon("star"), theme: defaultTheme(0) })];
  await saveWorkspaces(initial);
  return initial;
}

export function saveWorkspaces(workspaces) {
  return browser.storage.local.set({ [WORKSPACES]: workspaces });
}

export function getTabWorkspace(tabId) {
  return browser.sessions.getTabValue(tabId, TAB_WORKSPACE).catch(() => undefined);
}

export function setTabWorkspace(tabId, workspaceId) {
  return browser.sessions.setTabValue(tabId, TAB_WORKSPACE, workspaceId).catch(() => {});
}

function tabValue(key) {
  return {
    get: (tabId) => browser.sessions.getTabValue(tabId, key).catch(() => undefined),
    set: (tabId, value) => browser.sessions.setTabValue(tabId, key, value).catch(() => {}),
  };
}

export const visited = tabValue(VISITED);
export const preview = tabValue(PREVIEW);
export const savedUrl = tabValue(SAVED_URL);
export const lastUsed = tabValue(LAST_USED);

export function getSavedActiveWorkspace(windowId) {
  return browser.sessions.getWindowValue(windowId, ACTIVE_WORKSPACE).catch(() => undefined);
}

export function setActiveWorkspace(windowId, workspaceId) {
  return browser.sessions.setWindowValue(windowId, ACTIVE_WORKSPACE, workspaceId);
}

const lastTabsKey = (windowId) => `last-tabs-${windowId}`;

async function getLastTabs(windowId) {
  const key = lastTabsKey(windowId);
  const { [key]: lastTabs = {} } = await browser.storage.session.get(key);
  return lastTabs;
}

export async function getLastTab(windowId, workspaceId) {
  return (await getLastTabs(windowId))[workspaceId];
}

export async function rememberLastTab(windowId, workspaceId, tabId) {
  const lastTabs = await getLastTabs(windowId);
  await browser.storage.session.set({
    [lastTabsKey(windowId)]: { ...lastTabs, [workspaceId]: tabId },
  });
}
