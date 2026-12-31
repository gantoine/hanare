const MAX_CARDS = 3;
const POLL_INTERVAL = 1000;
const CONTROLLED_SITES = browser.runtime.getManifest().content_scripts[0].matches;

const container = document.getElementById("cards");
const template = document.getElementById("card");
const cards = new Map();
const dismissed = new Set();
let isPolling = false;
let reportedCount = null;

function formatTime(seconds) {
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = String(total % 60).padStart(2, "0");
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${rest}` : `${minutes}:${rest}`;
}

const ask = (tabId, message) => browser.tabs.sendMessage(tabId, message).catch(() => null);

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
  const command = async (name, value) => {
    await ask(tabId, { type: "media-command", command: name, value });
    await refresh();
  };
  for (const name of ["previous", "toggle", "next"]) {
    find(name).addEventListener("click", () => command(name));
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
    await command("pause");
  });
  find("seek").addEventListener("change", ({ target }) => command("seek", target.valueAsNumber));
  return card;
}

function updateCard(card, { tab, state }) {
  const find = (name) => card.querySelector(`.${name}`);
  card.classList.toggle("basic", !state);
  find("title").textContent = state?.title ?? tab.title;
  find("title").title = state?.title ?? tab.title;
  find("focus").firstElementChild.src =
    tab.favIconUrl ?? browser.runtime.getURL("icons/icon.svg");
  const { muted } = tab.mutedInfo;
  setUi(find("mute"), muted ? "media-mute" : "media-unmute", muted ? "Unmute" : "Mute");
  find("artist").textContent = state?.artist ?? new URL(tab.url).hostname;
  if (!state) {
    return;
  }
  setUi(find("toggle"), state.paused ? "media-play" : "media-pause", state.paused ? "Play" : "Pause");
  find("elapsed").textContent = formatTime(state.currentTime);
  find("duration").textContent = state.duration ? formatTime(state.duration) : "";
  const seek = find("seek");
  seek.disabled = !state.duration;
  if (!seek.matches(":active")) {
    seek.max = Math.max(1, state.duration);
    seek.value = state.currentTime;
  }
}

async function findMedia(windowId) {
  const [controlled, audible, muted] = await Promise.all([
    browser.tabs.query({ windowId, url: CONTROLLED_SITES, discarded: false }),
    browser.tabs.query({ windowId, audible: true }),
    browser.tabs.query({ windowId, muted: true }),
  ]);
  const controlledIds = new Set(controlled.map(({ id }) => id));
  const states = await Promise.all(
    controlled.map(async (tab) => ({ tab, state: await ask(tab.id, { type: "media-state" }) })),
  );
  const others = [...audible, ...muted.filter(({ id }) => cards.has(id))]
    .filter(({ id }) => !controlledIds.has(id))
    .filter(({ id }, index, tabs) => tabs.findIndex((tab) => tab.id === id) === index)
    .map((tab) => ({ tab, state: null }));

  const playing = states.filter(({ state }) => state);
  for (const { tab, state } of playing) {
    if (!state.paused) {
      dismissed.delete(tab.id);
    }
  }
  const audibleIds = new Set(others.map(({ tab }) => tab.id));
  for (const id of dismissed) {
    if (!audibleIds.has(id) && !controlledIds.has(id)) {
      dismissed.delete(id);
    }
  }
  return [...playing, ...others]
    .filter(({ tab }) => !tab.active && !dismissed.has(tab.id))
    .sort((a, b) => Number(a.state?.paused ?? false) - Number(b.state?.paused ?? false))
    .slice(0, MAX_CARDS)
    .sort((a, b) => a.tab.index - b.tab.index);
}

export function watchMedia(windowId) {
  async function refresh() {
    const found = await findMedia(windowId);
    const foundIds = new Set(found.map(({ tab }) => tab.id));
    for (const [tabId, card] of cards) {
      if (!foundIds.has(tabId)) {
        card.remove();
        cards.delete(tabId);
      }
    }
    found.forEach((media, index) => {
      const { id } = media.tab;
      if (!cards.has(id)) {
        cards.set(id, createCard(id, refresh));
      }
      const card = cards.get(id);
      updateCard(card, media);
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
