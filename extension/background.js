import { copyTab, isCopyCommand } from "./lib/clipboard.js";
import { drawMenuIcon } from "./lib/draw.js";
import {
  forgetPinnedPage,
  rememberPinnedPage,
  rememberPinnedPages,
  resetPinnedTab,
  savePinnedPage,
} from "./lib/pinned.js";
import { enqueue, queued } from "./lib/queue.js";
import { getScheme, isDarkScheme, recordSystemScheme, setScheme } from "./lib/scheme.js";
import { getSettings, saveSettings } from "./lib/settings.js";
import { getTabWorkspace, loadWorkspaces } from "./lib/store.js";
import {
  addWorkspace,
  applySettings,
  clearTabs,
  createFolder,
  createTab,
  cycleWorkspace,
  editWorkspace,
  expandPreview,
  getActiveWorkspace,
  handleTabActivated,
  handleTabAttached,
  handleTabCreated,
  handleTabNavigated,
  handleTabPinned,
  handleTabUnpinned,
  handleWindowCreated,
  markOpenTabs,
  moveTabs,
  reconcileAllWindows,
  recordTabSwitch,
  removeWorkspace,
  reorderWorkspaces,
  repaintWindows,
  setMediaCount,
  switchToPosition,
  switchWorkspace,
  unloadOtherWorkspaces,
  unloadWorkspace,
} from "./lib/workspaces.js";

const STARTED = "started";
const MOVE_MENU = "move-to-workspace";
const MOVE_PREFIX = `${MOVE_MENU}:`;
const RESET_MENU = "reset-pinned-tab";
const SAVE_MENU = "save-pinned-page";
const PINNED_MENU = {
  [RESET_MENU]: "Reset Pinned Tab",
  [SAVE_MENU]: "Use Current Page as Pinned Page",
};

async function rebuildMenu() {
  const workspaces = await loadWorkspaces();
  const icons = await Promise.all(workspaces.map(({ icon }) => drawMenuIcon(icon)));
  await browser.menus.removeAll();
  browser.menus.create({ id: MOVE_MENU, title: "Move to Space", contexts: ["tab"] });
  for (const [index, { id, name }] of workspaces.entries()) {
    browser.menus.create({
      id: MOVE_PREFIX + id,
      parentId: MOVE_MENU,
      title: name.replaceAll("&", "&&"),
      icons: { 32: icons[index] },
      contexts: ["tab"],
    });
  }
  for (const [id, title] of Object.entries(PINNED_MENU)) {
    browser.menus.create({ id, title, contexts: ["tab"] });
  }
}

async function getTargetTabs(tab) {
  const highlighted = await browser.tabs.query({ windowId: tab.windowId, highlighted: true });
  return highlighted.some(({ id }) => id === tab.id) ? highlighted : [tab];
}

async function disableCurrentSpace(tab) {
  const tabs = (await getTargetTabs(tab)).filter(({ pinned }) => !pinned);
  const current = await Promise.all(tabs.map(({ id }) => getTabWorkspace(id)));
  const workspaces = await loadWorkspaces();
  await Promise.all(
    workspaces.map(({ id }) =>
      browser.menus.update(MOVE_PREFIX + id, {
        enabled: current.some((workspaceId) => workspaceId !== id),
      }),
    ),
  );
}

async function adaptMenu({ contexts }, tab) {
  if (!contexts.includes("tab") || !tab) {
    return;
  }
  await Promise.all([
    browser.menus.update(MOVE_MENU, { visible: !tab.pinned }),
    disableCurrentSpace(tab),
    ...Object.keys(PINNED_MENU).map((id) => browser.menus.update(id, { visible: tab.pinned })),
  ]);
  await browser.menus.refresh();
}

async function start() {
  await browser.storage.session.set({ [STARTED]: true });
  await rebuildMenu();
  await reconcileAllWindows();
  await markOpenTabs();
  await rememberPinnedPages();
}

async function startAfterEnabling() {
  const { [STARTED]: hasStarted } = await browser.storage.session.get(STARTED);
  if (!hasStarted) {
    await start();
  }
}

async function runCommand(command, tab) {
  if (isCopyCommand(command)) {
    await copyTab(command, tab);
    return;
  }
  const windowId = tab?.windowId ?? (await browser.windows.getLastFocused()).id;
  if (command === "clear-tabs") {
    await clearTabs(windowId, (await getActiveWorkspace(windowId)).id);
  } else if (command === "next-workspace") {
    await cycleWorkspace(windowId, 1);
  } else if (command === "previous-workspace") {
    await cycleWorkspace(windowId, -1);
  } else {
    await switchToPosition(windowId, Number(command.split("-")[1]));
  }
}

async function runMenuItem({ menuItemId }, tab) {
  if (menuItemId === RESET_MENU) {
    await resetPinnedTab(tab);
    return;
  }
  if (menuItemId === SAVE_MENU) {
    await savePinnedPage(tab);
    return;
  }
  if (!String(menuItemId).startsWith(MOVE_PREFIX)) {
    return;
  }
  await moveTabs(await getTargetTabs(tab), menuItemId.slice(MOVE_PREFIX.length));
}

let menuSignature = "";

async function refreshMenu() {
  const signature = JSON.stringify((await loadWorkspaces()).map(({ id, name, icon }) => [id, name, icon]));
  if (signature !== menuSignature) {
    menuSignature = signature;
    await rebuildMenu();
  }
}

const requests = {
  state: async ({ windowId }) => ({
    workspaces: await loadWorkspaces(),
    activeId: (await getActiveWorkspace(windowId)).id,
    scheme: await getScheme(),
    isDark: await isDarkScheme(),
  }),
  switch: ({ windowId, workspaceId }) => switchWorkspace(windowId, workspaceId),
  add: ({ windowId, details }) => addWorkspace(windowId, details),
  edit: ({ workspaceId, details }) => editWorkspace(workspaceId, details),
  scheme: async ({ scheme }) => {
    await setScheme(scheme);
    await repaintWindows();
  },
  settings: async () => ({
    settings: await getSettings(),
    isDark: await isDarkScheme(),
  }),
  "save-settings": async ({ changes }) => {
    await saveSettings(changes);
    await applySettings();
  },
  "system-scheme": async ({ isDark }) => {
    if (await recordSystemScheme(isDark)) {
      await repaintWindows();
    }
  },
  media: ({ windowId, count }) => setMediaCount(windowId, count),
  reorder: ({ order }) => reorderWorkspaces(order),
  cycle: ({ windowId, step }) => cycleWorkspace(windowId, step),
  "create-folder": ({ windowId }) => createFolder(windowId),
  "new-tab": async ({ windowId }) =>
    createTab(windowId, (await getActiveWorkspace(windowId)).id),
  clear: ({ windowId, workspaceId }) => clearTabs(windowId, workspaceId),
  unload: ({ windowId, workspaceId }) => unloadWorkspace(windowId, workspaceId),
  "unload-others": ({ windowId, workspaceId }) => unloadOtherWorkspaces(windowId, workspaceId),
  remove: ({ workspaceId }) => removeWorkspace(workspaceId),
};

browser.runtime.onInstalled.addListener(queued(start));
browser.runtime.onStartup.addListener(queued(start));
browser.commands.onCommand.addListener((command, tab) => {
  if (!isCopyCommand(command)) {
    browser.sidebarAction.open().catch(() => {});
  }
  queued(runCommand)(command, tab);
});
browser.menus.onShown.addListener(adaptMenu);
browser.pageAction.onClicked.addListener(queued(expandPreview));
browser.menus.onClicked.addListener(queued(runMenuItem));
browser.windows.onCreated.addListener(queued(handleWindowCreated));
browser.tabs.onCreated.addListener(queued(handleTabCreated));
browser.tabs.onActivated.addListener(recordTabSwitch);
browser.tabs.onActivated.addListener(queued(handleTabActivated));
browser.tabs.onAttached.addListener(queued(handleTabAttached));
browser.tabs.onUpdated.addListener(
  queued(async (tabId, { pinned }, tab) => {
    if (pinned) {
      await rememberPinnedPage(tab);
      await handleTabPinned(tab);
    } else if (pinned === false) {
      await forgetPinnedPage(tabId);
      await handleTabUnpinned(tabId, tab);
    }
  }),
  { properties: ["pinned"] },
);
browser.tabs.onUpdated.addListener(
  queued(async (tabId, { url }) => {
    if (url) {
      await handleTabNavigated(tabId, url);
    }
  }),
  { properties: ["url"] },
);
browser.storage.local.onChanged.addListener(queued(refreshMenu));
browser.runtime.onMessage.addListener(({ type, ...payload }) =>
  type in requests ? enqueue(() => requests[type](payload)) : undefined,
);
queued(startAfterEnabling)();
