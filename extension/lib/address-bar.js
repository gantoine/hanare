const IN_SIDEBAR = "isAddressBarInSidebar";

export async function isAddressBarInSidebar() {
  const { [IN_SIDEBAR]: inSidebar = false } = await browser.storage.local.get(IN_SIDEBAR);
  return inSidebar;
}

export function setAddressBarInSidebar(inSidebar) {
  return browser.storage.local.set({ [IN_SIDEBAR]: inSidebar });
}
