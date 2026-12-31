import { enqueue, queued } from "./lib/queue.js";
import { getScheme, isDarkScheme, recordSystemScheme, setScheme } from "./lib/scheme.js";
import { loadWorkspaces } from "./lib/store.js";
import {
  addWorkspace,
  cycleWorkspace,
  editWorkspace,
  getActiveWorkspace,
  handleTabActivated,
  handleTabAttached,
  handleTabCreated,
  handleTabUnpinned,
  handleWindowCreated,
  moveTabs,
  reconcileAllWindows,
  removeWorkspace,
  reorderWorkspaces,
  repaintWindows,
  setMediaCount,
  switchToPosition,
  switchWorkspace,
  unloadOtherWorkspaces,
  unloadWorkspace,
} from "./lib/workspaces.js";

const MOVE_MENU = "move-to-workspace";
const MOVE_PREFIX = `${MOVE_MENU}:`;

async function rebuildMenu() {
  await browser.menus.removeAll();
  browser.menus.create({ id: MOVE_MENU, title: "Move to Space", contexts: ["tab"] });
  for (const { id, name } of await loadWorkspaces()) {
    browser.menus.create({
      id: MOVE_PREFIX + id,
      parentId: MOVE_MENU,
      title: name,
      contexts: ["tab"],
    });
  }
}

async function start() {
  await rebuildMenu();
  await reconcileAllWindows();
}

async function runCommand(command, tab) {
  const windowId = tab?.windowId ?? (await browser.windows.getLastFocused()).id;
  if (command === "next-workspace") {
    await cycleWorkspace(windowId, 1);
  } else if (command === "previous-workspace") {
    await cycleWorkspace(windowId, -1);
  } else {
    await switchToPosition(windowId, Number(command.split("-")[1]));
  }
}

async function moveClickedTabs({ menuItemId }, tab) {
  if (!String(menuItemId).startsWith(MOVE_PREFIX)) {
    return;
  }
  const highlighted = await browser.tabs.query({ windowId: tab.windowId, highlighted: true });
  const tabs = highlighted.some(({ id }) => id === tab.id) ? highlighted : [tab];
  await moveTabs(tabs, menuItemId.slice(MOVE_PREFIX.length));
}

let menuSignature = "";

async function refreshMenu() {
  const signature = JSON.stringify((await loadWorkspaces()).map(({ id, name }) => [id, name]));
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
  "system-scheme": async ({ isDark }) => {
    if (await recordSystemScheme(isDark)) {
      await repaintWindows();
    }
  },
  media: ({ windowId, count }) => setMediaCount(windowId, count),
  reorder: ({ order }) => reorderWorkspaces(order),
  unload: ({ windowId, workspaceId }) => unloadWorkspace(windowId, workspaceId),
  "unload-others": ({ windowId, workspaceId }) => unloadOtherWorkspaces(windowId, workspaceId),
  remove: ({ workspaceId }) => removeWorkspace(workspaceId),
};

browser.runtime.onInstalled.addListener(queued(start));
browser.runtime.onStartup.addListener(queued(start));
browser.commands.onCommand.addListener((command, tab) => {
  browser.sidebarAction.open().catch(() => {});
  queued(runCommand)(command, tab);
});
browser.menus.onClicked.addListener(queued(moveClickedTabs));
browser.windows.onCreated.addListener(queued(handleWindowCreated));
browser.tabs.onCreated.addListener(queued(handleTabCreated));
browser.tabs.onActivated.addListener(queued(handleTabActivated));
browser.tabs.onAttached.addListener(queued(handleTabAttached));
browser.tabs.onUpdated.addListener(
  queued(async (tabId, { pinned }, tab) => {
    if (pinned === false) {
      await handleTabUnpinned(tabId, tab);
    }
  }),
  { properties: ["pinned"] },
);
browser.storage.local.onChanged.addListener(queued(refreshMenu));
browser.runtime.onMessage.addListener(({ type, ...payload }) =>
  type in requests ? enqueue(() => requests[type](payload)) : undefined,
);
