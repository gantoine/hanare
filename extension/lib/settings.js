const SETTINGS = "settings";

const DEFAULTS = {
  addressBar: "top",
  showNewTabButton: true,
  newTabOnTop: false,
  alwaysShowMenuButton: true,
  closeToRecentTab: true,
  previewPinnedLinks: true,
};

const STYLE_MARKERS = {
  addressBarInSidebar: "\u2061",
  newTabOnTop: "\u2062",
  menuButtonOnHover: "\u2063",
  noNewTabButton: "\u2064",
};

export async function getSettings() {
  const { [SETTINGS]: saved } = await browser.storage.local.get(SETTINGS);
  return { ...DEFAULTS, ...saved };
}

export async function saveSettings(changes) {
  await browser.storage.local.set({ [SETTINGS]: { ...(await getSettings()), ...changes } });
}

export async function opensNewTabsOnTop() {
  const { showNewTabButton, newTabOnTop } = await getSettings();
  return showNewTabButton && newTabOnTop;
}

export async function getStyleMarkers() {
  const settings = await getSettings();
  return [
    settings.addressBar === "sidebar" && STYLE_MARKERS.addressBarInSidebar,
    (await opensNewTabsOnTop()) && STYLE_MARKERS.newTabOnTop,
    !settings.alwaysShowMenuButton && STYLE_MARKERS.menuButtonOnHover,
    !settings.showNewTabButton && STYLE_MARKERS.noNewTabButton,
  ]
    .filter(Boolean)
    .join("");
}
