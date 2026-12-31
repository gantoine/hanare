import { drawHeader, drawIcon } from "./draw.js";
import { isDarkScheme } from "./scheme.js";
import { buildTheme, paintWorkspace } from "./theme.js";
import {
  createWorkspace,
  defaultTheme,
  getLastTab,
  getSavedActiveWorkspace,
  getTabWorkspace,
  loadWorkspaces,
  rememberLastTab,
  saveWorkspaces,
  setActiveWorkspace,
  setTabWorkspace,
} from "./store.js";

const ACTIVATION_ATTEMPTS = 3;
const BLANK_PAGES = ["about:newtab", "about:home", "about:blank"];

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

const mediaKey = (windowId) => `media-${windowId}`;

async function windowTitle(windowId, { name }) {
  const key = mediaKey(windowId);
  const { [key]: count } = await browser.storage.session.get(key);
  return count ? `Workspace: ${name} · ${count} media` : `Workspace: ${name}`;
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

export async function setMediaCount(windowId, count) {
  await browser.storage.session.set({ [mediaKey(windowId)]: count });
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

export async function switchWorkspace(windowId, workspaceId) {
  const workspace = find(await loadWorkspaces(), workspaceId);
  if (!workspace) {
    return;
  }
  await setActiveWorkspace(windowId, workspaceId);
  const tabs = (await tabsWithWorkspace(windowId)).filter((tab) => tab.workspaceId === workspaceId);
  const lastTabId = await getLastTab(windowId, workspaceId);
  const target = tabs.find(({ id }) => id === lastTabId) ?? tabs[0];
  if (target) {
    await activateTab(windowId, target.id);
  } else {
    const created = await browser.tabs.create({ windowId });
    await setTabWorkspace(created.id, workspaceId);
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

async function openBlankTab(windowId, workspaceId, tabs) {
  const blank = tabs.find(({ url }) => BLANK_PAGES.includes(url));
  if (blank) {
    await activateTab(windowId, blank.id);
    return blank.id;
  }
  const created = await browser.tabs.create({ windowId });
  await setTabWorkspace(created.id, workspaceId);
  return created.id;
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
  } else if (workspaceId !== active.id && !tab.active) {
    await browser.tabs.hide(tabId);
  }
}

export async function handleTabActivated({ tabId, windowId }) {
  const tab = await browser.tabs.get(tabId).catch(() => undefined);
  if (!tab?.active || tab.pinned || tab.windowId !== windowId) {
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
