import { savedUrl } from "./store.js";

export async function savePinnedPage({ id, url }) {
  await savedUrl.set(id, url);
}

export async function resetPinnedTab({ id }) {
  const url = await savedUrl.get(id);
  if (url) {
    await browser.tabs.update(id, { url });
  }
}

export async function rememberPinnedPages() {
  const tabs = await browser.tabs.query({ pinned: true });
  await Promise.all(
    tabs.map(async (tab) => {
      if (!(await savedUrl.get(tab.id))) {
        await savePinnedPage(tab);
      }
    }),
  );
}
