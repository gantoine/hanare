const BADGE = "+";
const requestKey = (windowId) => `create-space-${windowId}`;

export function growForCreateMenu(windowId) {
  return browser.action.setBadgeText({ windowId, text: BADGE });
}

export function shrinkAfterCreateMenu(windowId) {
  return browser.action.setBadgeText({ windowId, text: null });
}

export function createSpaceInPopup(windowId) {
  browser.storage.session.set({ [requestKey(windowId)]: true });
  browser.action.openPopup({ windowId }).catch(() => takeCreateRequest(windowId));
}

export async function takeCreateRequest(windowId) {
  const key = requestKey(windowId);
  const { [key]: isRequested } = await browser.storage.session.get(key);
  await browser.storage.session.remove(key);
  return Boolean(isRequested);
}
