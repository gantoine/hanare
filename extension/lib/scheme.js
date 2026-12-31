const SCHEME = "scheme";
const SYSTEM_IS_DARK = "systemIsDark";
const systemQuery = matchMedia("(prefers-color-scheme: dark)");

export async function getScheme() {
  const { [SCHEME]: scheme = "auto" } = await browser.storage.local.get(SCHEME);
  return scheme;
}

export function setScheme(scheme) {
  return browser.storage.local.set({ [SCHEME]: scheme });
}

async function systemIsDark() {
  const { [SYSTEM_IS_DARK]: isDark } = await browser.storage.session.get(SYSTEM_IS_DARK);
  return isDark ?? systemQuery.matches;
}

export async function isDarkScheme() {
  const scheme = await getScheme();
  return scheme === "auto" ? systemIsDark() : scheme === "dark";
}

export async function recordSystemScheme(isDark) {
  const hasChanged = isDark !== (await systemIsDark());
  await browser.storage.session.set({ [SYSTEM_IS_DARK]: isDark });
  return hasChanged;
}

export function reportSystemScheme() {
  const report = () =>
    browser.runtime.sendMessage({ type: "system-scheme", isDark: systemQuery.matches });
  systemQuery.addEventListener("change", report);
  return report();
}
