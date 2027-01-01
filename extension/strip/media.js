const MAX_CARDS = 3;
const POLL_INTERVAL = 1000;

const container = document.getElementById("cards");
const template = document.getElementById("card");
const cards = new Map();
const dismissed = new Set();
let isPolling = false;
let reportedCount = null;

function setUi(button, name, label) {
  button.dataset.ui = name;
  button.style.setProperty("--ui-icon", `url("${browser.runtime.getURL(`zen/ui/${name}.svg`)}")`);
  button.setAttribute("aria-label", label);
}

function createCard(tabId, refresh) {
  const card = template.content.firstElementChild.cloneNode(true);
  const find = (name) => card.querySelector(`.${name}`);
  for (const button of card.querySelectorAll("[data-ui]")) {
    setUi(button, button.dataset.ui, button.getAttribute("aria-label"));
  }
  for (const name of ["title", "focus"]) {
    find(name).addEventListener("click", () => browser.tabs.update(tabId, { active: true }));
  }
  find("mute").addEventListener("click", async () => {
    const { mutedInfo } = await browser.tabs.get(tabId);
    await browser.tabs.update(tabId, { muted: !mutedInfo.muted });
    await refresh();
  });
  find("close").addEventListener("click", async () => {
    dismissed.add(tabId);
    await refresh();
  });
  return card;
}

function updateCard(card, tab) {
  const find = (name) => card.querySelector(`.${name}`);
  find("title").textContent = tab.title;
  find("title").title = tab.title;
  find("site").textContent = new URL(tab.url).hostname;
  find("focus").firstElementChild.src =
    tab.favIconUrl ?? browser.runtime.getURL("icons/icon.svg");
  const { muted } = tab.mutedInfo;
  setUi(find("mute"), muted ? "media-mute" : "media-unmute", muted ? "Unmute" : "Mute");
}

async function findMedia(windowId) {
  const [audible, muted] = await Promise.all([
    browser.tabs.query({ windowId, audible: true }),
    browser.tabs.query({ windowId, muted: true }),
  ]);
  const audibleIds = new Set(audible.map(({ id }) => id));
  for (const id of dismissed) {
    if (!audibleIds.has(id)) {
      dismissed.delete(id);
    }
  }
  return [...audible, ...muted.filter(({ id }) => cards.has(id) && !audibleIds.has(id))]
    .filter(({ id, active }) => !active && !dismissed.has(id))
    .slice(0, MAX_CARDS)
    .sort((a, b) => a.index - b.index);
}

export function watchMedia(windowId) {
  async function refresh() {
    const found = await findMedia(windowId);
    const foundIds = new Set(found.map(({ id }) => id));
    for (const [tabId, card] of cards) {
      if (!foundIds.has(tabId)) {
        card.remove();
        cards.delete(tabId);
      }
    }
    found.forEach((tab, index) => {
      const { id } = tab;
      if (!cards.has(id)) {
        cards.set(id, createCard(id, refresh));
      }
      const card = cards.get(id);
      updateCard(card, tab);
      if (container.children[index] !== card) {
        container.insertBefore(card, container.children[index] ?? null);
      }
    });
    if (found.length !== reportedCount) {
      reportedCount = found.length;
      await browser.runtime.sendMessage({ type: "media", windowId, count: found.length });
    }
  }

  async function poll() {
    if (isPolling) {
      return;
    }
    isPolling = true;
    try {
      await refresh();
    } finally {
      isPolling = false;
    }
  }

  setInterval(poll, POLL_INTERVAL);
  browser.tabs.onActivated.addListener(poll);
  return poll();
}
