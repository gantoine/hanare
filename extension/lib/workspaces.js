import { drawHeader, drawIcon } from "./draw.js";
import { findRoute } from "./routing.js";
import { isDarkScheme } from "./scheme.js";
import { getSettings, getStyleMarkers, opensNewTabsOnTop } from "./settings.js";
import { buildTheme, paintWorkspace } from "./theme.js";
import {
  createWorkspace,
  defaultTheme,
  getLastTab,
  getSavedActiveWorkspace,
  getTabWorkspace,
  lastUsed,
  loadWorkspaces,
  preview,
  rememberLastTab,
  saveWorkspaces,
  setActiveWorkspace,
  setTabWorkspace,
  visited,
} from "./store.js";

const ACTIVATION_ATTEMPTS = 3;
const NEW_TAB_PAGES = ["about:newtab", "about:home"];
const BLANK_PAGES = [...NEW_TAB_PAGES, "about:blank"];
const NO_GROUP = -1;
const DRAG_CLEANUP_TIME = 200;
const openedBlank = new Set();

function find(workspaces, workspaceId) {
  return workspaces.find(({ id }) => id === workspaceId);
}

export async function getActiveWorkspace(windowId) {
  const workspaces = await loadWorkspaces();
  return find(workspaces, await getSavedActiveWorkspace(windowId)) ?? workspaces[0];
}

async function tabsWithWorkspace(windowId) {
  const tabs = await browser.tabs.query({ windowId });
  return Promise.all(
    tabs
      .filter((tab) => !tab.pinned)
      .map(async (tab) => ({ ...tab, workspaceId: await getTabWorkspace(tab.id) })),
  );
}

async function windowTitle(windowId, { name }) {
  const [activeTab] = await browser.tabs.query({ windowId, active: true });
  const isPreview = activeTab && (await preview.get(activeTab.id));
  return `Space: ${name}${await getStyleMarkers()}${isPreview ? " · preview" : ""}`;
}

async function paintWindow(windowId, workspace) {
  const painted = await paintWorkspace(workspace.theme, await isDarkScheme());
  const [header, imageData] = await Promise.all([
    drawHeader(workspace, painted.textColor),
    drawIcon(workspace.icon, painted.textColor),
  ]);
  await Promise.all([
    browser.theme.update(windowId, buildTheme(painted, header)),
    browser.action.setIcon({ windowId, imageData }),
    browser.action.setTitle({ windowId, title: await windowTitle(windowId, workspace) }),
  ]);
  await browser.runtime.sendMessage({ type: "workspace-painted", windowId }).catch(() => {});
}

async function refreshTitle(windowId) {
  const workspace = await getActiveWorkspace(windowId);
  await browser.action.setTitle({ windowId, title: await windowTitle(windowId, workspace) });
}

export async function repaintWindows(workspaceId) {
  const windows = await browser.windows.getAll({ windowTypes: ["normal"] });
  for (const { id } of windows) {
    const workspace = await getActiveWorkspace(id);
    if (!workspaceId || workspace.id === workspaceId) {
      await paintWindow(id, workspace);
    }
  }
}

async function updateVisibility(windowId, workspaceId) {
  const tabs = await tabsWithWorkspace(windowId);
  const toShow = tabs.filter((tab) => tab.workspaceId === workspaceId && tab.hidden);
  const toHide = tabs.filter((tab) => tab.workspaceId !== workspaceId && !tab.hidden);
  if (toShow.length) {
    await browser.tabs.show(toShow.map(({ id }) => id));
  }
  if (toHide.length) {
    await browser.tabs.hide(toHide.map(({ id }) => id));
  }
}

async function assignOrphans(windowId, workspaces, fallbackId) {
  const tabs = await tabsWithWorkspace(windowId);
  const orphans = tabs.filter((tab) => !find(workspaces, tab.workspaceId));
  await Promise.all(orphans.map((tab) => setTabWorkspace(tab.id, fallbackId)));
}

export async function reconcileWindow(windowId) {
  const workspaces = await loadWorkspaces();
  const [activeTab] = await browser.tabs.query({ windowId, active: true });
  const activeTabWorkspace =
    activeTab && !activeTab.pinned
      ? find(workspaces, await getTabWorkspace(activeTab.id))
      : undefined;
  const workspace = activeTabWorkspace ?? (await getActiveWorkspace(windowId));
  await setActiveWorkspace(windowId, workspace.id);
  await assignOrphans(windowId, workspaces, workspace.id);
  await updateVisibility(windowId, workspace.id);
  await paintWindow(windowId, workspace);
}

export async function reconcileAllWindows() {
  const windows = await browser.windows.getAll({ windowTypes: ["normal"] });
  for (const { id } of windows) {
    await reconcileWindow(id);
  }
}

async function activateTab(windowId, tabId) {
  for (let attempt = 0; attempt < ACTIVATION_ATTEMPTS; attempt++) {
    await browser.tabs.update(tabId, { active: true });
    const [active] = await browser.tabs.query({ windowId, active: true });
    if (active?.id === tabId) {
      return;
    }
  }
}

async function findMostRecentTab(tabs) {
  const used = await Promise.all(
    tabs.map(async (tab) => ({ tab, usedAt: (await lastUsed.get(tab.id)) ?? 0 })),
  );
  return used.toSorted((a, b) => b.usedAt - a.usedAt)[0]?.tab;
}

export async function switchWorkspace(windowId, workspaceId) {
  const workspace = find(await loadWorkspaces(), workspaceId);
  if (!workspace) {
    return;
  }
  await setActiveWorkspace(windowId, workspaceId);
  const tabs = (await tabsWithWorkspace(windowId)).filter((tab) => tab.workspaceId === workspaceId);
  const lastTabId = await getLastTab(windowId, workspaceId);
  const target = tabs.find(({ id }) => id === lastTabId) ?? (await findMostRecentTab(tabs));
  if (target) {
    await activateTab(windowId, target.id);
  } else {
    await createTab(windowId, workspaceId);
  }
  await updateVisibility(windowId, workspaceId);
  await paintWindow(windowId, workspace);
}

export async function cycleWorkspace(windowId, step) {
  const workspaces = await loadWorkspaces();
  const { id } = await getActiveWorkspace(windowId);
  const index = workspaces.findIndex((workspace) => workspace.id === id);
  const next = workspaces[(index + step + workspaces.length) % workspaces.length];
  if (next.id !== id) {
    await switchWorkspace(windowId, next.id);
  }
}

export async function switchToPosition(windowId, position) {
  const workspace = (await loadWorkspaces())[position - 1];
  if (workspace) {
    await switchWorkspace(windowId, workspace.id);
  }
}

export async function addWorkspace(windowId, details) {
  const workspaces = await loadWorkspaces();
  const workspace = createWorkspace({ theme: defaultTheme(workspaces.length), ...details });
  await saveWorkspaces([...workspaces, workspace]);
  await switchWorkspace(windowId, workspace.id);
  return workspace;
}

export async function editWorkspace(workspaceId, details) {
  const workspaces = (await loadWorkspaces()).map((workspace) =>
    workspace.id === workspaceId ? { ...workspace, ...details } : workspace,
  );
  await saveWorkspaces(workspaces);
  await repaintWindows(workspaceId);
}

export async function reorderWorkspaces(order) {
  const workspaces = await loadWorkspaces();
  const position = ({ id }) => (order.includes(id) ? order.indexOf(id) : order.length);
  await saveWorkspaces(workspaces.toSorted((a, b) => position(a) - position(b)));
  await repaintWindows();
}

export async function removeWorkspace(workspaceId) {
  const workspaces = await loadWorkspaces();
  const index = workspaces.findIndex(({ id }) => id === workspaceId);
  if (index === -1 || workspaces.length === 1) {
    return;
  }
  const heir = workspaces[index - 1] ?? workspaces[index + 1];
  const windows = await browser.windows.getAll({ windowTypes: ["normal"] });
  for (const { id: windowId } of windows) {
    const tabs = await tabsWithWorkspace(windowId);
    await Promise.all(
      tabs
        .filter((tab) => tab.workspaceId === workspaceId)
        .map((tab) => setTabWorkspace(tab.id, heir.id)),
    );
    if ((await getSavedActiveWorkspace(windowId)) === workspaceId) {
      await setActiveWorkspace(windowId, heir.id);
    }
  }
  await saveWorkspaces(workspaces.filter(({ id }) => id !== workspaceId));
  await reconcileAllWindows();
}

async function discardTabs(tabs) {
  const loaded = tabs.filter(({ active, discarded }) => !active && !discarded);
  await browser.tabs.discard(loaded.map(({ id }) => id));
}

async function placeNewTab({ id, windowId }, workspaceId) {
  if (!(await opensNewTabsOnTop())) {
    return;
  }
  const firstLoose = (await tabsWithWorkspace(windowId)).find(
    (tab) =>
      tab.workspaceId === workspaceId && tab.id !== id && (tab.groupId ?? NO_GROUP) === NO_GROUP,
  );
  if (firstLoose) {
    await browser.tabs.move(id, { windowId, index: firstLoose.index });
  }
}

export async function createTab(windowId, workspaceId) {
  const created = await browser.tabs.create({ windowId });
  await setTabWorkspace(created.id, workspaceId);
  await placeNewTab(created, workspaceId);
  return created.id;
}

export async function createFolder(windowId) {
  const tabId = await createTab(windowId, (await getActiveWorkspace(windowId)).id);
  await browser.tabs.group({ tabIds: [tabId], createProperties: { windowId } });
}

async function openBlankTab(windowId, workspaceId, tabs) {
  const blank = tabs.find(({ url }) => BLANK_PAGES.includes(url));
  if (blank) {
    await activateTab(windowId, blank.id);
    return blank.id;
  }
  return createTab(windowId, workspaceId);
}

export async function unloadWorkspace(windowId, workspaceId) {
  const inWorkspace = (tab) => tab.workspaceId === workspaceId;
  const tabs = (await tabsWithWorkspace(windowId)).filter(inWorkspace);
  const blankId = tabs.some(({ active }) => active)
    ? await openBlankTab(windowId, workspaceId, tabs)
    : null;
  const current = (await tabsWithWorkspace(windowId)).filter(inWorkspace);
  await discardTabs(current.filter(({ id }) => id !== blankId));
}

export async function unloadOtherWorkspaces(windowId, workspaceId) {
  const tabs = await tabsWithWorkspace(windowId);
  await discardTabs(tabs.filter((tab) => tab.workspaceId !== workspaceId));
}

export async function clearTabs(windowId, workspaceId) {
  const isClearable = (tab) =>
    tab.workspaceId === workspaceId && (tab.groupId ?? NO_GROUP) === NO_GROUP;
  const tabs = (await tabsWithWorkspace(windowId)).filter(isClearable);
  const keptId = tabs.some(({ active }) => active)
    ? await openBlankTab(windowId, workspaceId, tabs)
    : null;
  await browser.tabs.remove(tabs.map(({ id }) => id).filter((id) => id !== keptId));
}

export async function markOpenTabs() {
  const tabs = await browser.tabs.query({});
  await Promise.all(
    tabs.filter(({ url }) => !BLANK_PAGES.includes(url)).map(({ id }) => visited.set(id, true)),
  );
}

async function openedFromPinnedTab({ active, openerTabId, url }) {
  if (!active || openerTabId === undefined || NEW_TAB_PAGES.includes(url)) {
    return false;
  }
  if (!(await getSettings()).previewPinnedLinks) {
    return false;
  }
  const opener = await browser.tabs.get(openerTabId).catch(() => undefined);
  return Boolean(opener?.pinned);
}

async function opensOwnSite({ openerTabId }, url) {
  if (openerTabId === undefined) {
    return false;
  }
  const opener = await browser.tabs.get(openerTabId).catch(() => undefined);
  const { hostname } = new URL(url);
  return Boolean(opener && hostname) && new URL(opener.url).hostname === hostname;
}

async function startPreview({ id, windowId }) {
  await preview.set(id, true);
  await browser.pageAction.show(id);
  await refreshTitle(windowId);
}

export async function expandPreview({ id, windowId }) {
  await preview.set(id, false);
  await browser.pageAction.hide(id);
  await refreshTitle(windowId);
}

export async function handleTabNavigated(tabId, url) {
  if (openedBlank.delete(tabId) && NEW_TAB_PAGES.includes(url)) {
    await placeNewTab(await browser.tabs.get(tabId), await getTabWorkspace(tabId));
  }
  const isFirstPage = !BLANK_PAGES.includes(url) && !(await visited.get(tabId));
  const tab = await browser.tabs.get(tabId).catch(() => undefined);
  if (tab && (await preview.get(tabId))) {
    if (isFirstPage && (await opensOwnSite(tab, url))) {
      await expandPreview(tab);
    } else {
      await browser.pageAction.show(tabId);
    }
  }
  if (!isFirstPage) {
    return;
  }
  await visited.set(tabId, true);
  if (!tab || tab.pinned || (tab.groupId ?? NO_GROUP) !== NO_GROUP || (await preview.get(tabId))) {
    return;
  }
  const workspaceId = await findRoute(url);
  if (workspaceId && workspaceId !== (await getTabWorkspace(tabId))) {
    await moveTabs([tab], workspaceId);
  }
}

async function linkTabsByLastUse(windowId) {
  const tabs = await browser.tabs.query({ windowId });
  const details = await Promise.all(
    tabs.map(async (tab) => ({
      ...tab,
      workspaceId: await getTabWorkspace(tab.id),
      usedAt: await lastUsed.get(tab.id),
    })),
  );
  const current = details.find(({ active }) => active);
  if (!current) {
    return;
  }
  if (!(await getSettings()).closeToRecentTab) {
    await browser.tabs.moveInSuccession([current.id]);
    return;
  }
  const workspaceId =
    (!current.pinned && current.workspaceId) || (await getActiveWorkspace(windowId)).id;
  const previous = details
    .filter((tab) => !tab.active && tab.usedAt && (tab.pinned || tab.workspaceId === workspaceId))
    .toSorted((a, b) => b.usedAt - a.usedAt);
  await browser.tabs.moveInSuccession([current, ...previous].map(({ id }) => id));
}

export async function applySettings() {
  const windows = await browser.windows.getAll({ windowTypes: ["normal"] });
  for (const { id } of windows) {
    await refreshTitle(id);
    await linkTabsByLastUse(id);
  }
}

export async function recordTabSwitch({ previousTabId, windowId }) {
  if (previousTabId !== undefined) {
    await lastUsed.set(previousTabId, Date.now());
  }
  await linkTabsByLastUse(windowId);
}

export async function moveTabs(tabs, workspaceId) {
  const movable = tabs.filter((tab) => !tab.pinned);
  if (!movable.length) {
    return;
  }
  await Promise.all(movable.map((tab) => setTabWorkspace(tab.id, workspaceId)));
  const { windowId } = movable[0];
  const active = movable.find((tab) => tab.active);
  if (active) {
    await rememberLastTab(windowId, workspaceId, active.id);
    await switchWorkspace(windowId, workspaceId);
  } else {
    await updateVisibility(windowId, (await getActiveWorkspace(windowId)).id);
  }
  await linkTabsByLastUse(windowId);
}

// Dragging a tab selects it, so the dragged tabs are the highlighted ones.
export async function dropTabs(windowId, workspaceId, url) {
  const activeTabs = await browser.tabs.query({ active: true });
  const sources = activeTabs.filter((tab) => tab.url === url);
  const isFromOtherWindow = sources.length && !sources.some((tab) => tab.windowId === windowId);
  if (isFromOtherWindow) {
    return;
  }
  const tabs = await browser.tabs.query({ windowId, highlighted: true });
  // Firefox puts the tabs back in place just after the drop, but skips any that are hidden by then.
  await new Promise((resolve) => setTimeout(resolve, DRAG_CLEANUP_TIME));
  await moveTabs(tabs, workspaceId);
}

export async function handleTabCreated({ id: tabId }) {
  const tab = await browser.tabs.get(tabId).catch(() => undefined);
  if (!tab || tab.pinned) {
    return;
  }
  const active = await getActiveWorkspace(tab.windowId);
  const workspaceId = await getTabWorkspace(tabId);
  if (!find(await loadWorkspaces(), workspaceId)) {
    await setTabWorkspace(tabId, active.id);
    if (NEW_TAB_PAGES.includes(tab.url)) {
      await placeNewTab(tab, active.id);
    } else if (tab.url === "about:blank") {
      openedBlank.add(tabId);
    }
  } else if (workspaceId !== active.id && !tab.active) {
    await browser.tabs.hide(tabId);
  }
  if (await openedFromPinnedTab(tab)) {
    await startPreview(tab);
  }
}

export async function handleTabActivated({ tabId, windowId }) {
  const tab = await browser.tabs.get(tabId).catch(() => undefined);
  if (!tab?.active || tab.windowId !== windowId) {
    return;
  }
  await refreshTitle(windowId);
  if (tab.pinned) {
    return;
  }
  const active = await getActiveWorkspace(windowId);
  const workspace = find(await loadWorkspaces(), await getTabWorkspace(tabId));
  if (!workspace) {
    await setTabWorkspace(tabId, active.id);
  }
  const workspaceId = workspace?.id ?? active.id;
  await rememberLastTab(windowId, workspaceId, tabId);
  if (workspaceId !== active.id) {
    await switchWorkspace(windowId, workspaceId);
  }
}

export async function handleTabPinned(tab) {
  if (await preview.get(tab.id)) {
    await expandPreview(tab);
  }
}

export async function handleTabUnpinned(tabId, { windowId }) {
  await setTabWorkspace(tabId, (await getActiveWorkspace(windowId)).id);
}

export async function handleTabAttached(tabId, { newWindowId }) {
  const saved = await getSavedActiveWorkspace(newWindowId);
  if (saved) {
    await setTabWorkspace(tabId, saved);
  }
  await reconcileWindow(newWindowId);
}

export async function handleWindowCreated({ id, type }) {
  if (type === "normal") {
    await reconcileWindow(id);
  }
}
