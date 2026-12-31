import { showIcon } from "../lib/icons.js";
import { reportSystemScheme } from "../lib/scheme.js";
import { backgroundStyle, paintWorkspace } from "../lib/theme.js";
import { css } from "../zen/gradient.js";
import { makeSortable } from "./sortable.js";
import { watchMedia } from "./media.js";

const WINDOW_CHECK_INTERVAL = 250;
const SCROLL_THRESHOLD = 30;
const SCROLL_COOLDOWN = 400;
const strip = document.getElementById("workspaces");
const { id: windowId } = await browser.windows.getCurrent();
let painted = null;
let paintedGeometry = "";

function paintBackground() {
  const left = window.mozInnerScreenX - window.screenX;
  const top = window.mozInnerScreenY - window.screenY;
  const { outerWidth, outerHeight } = window;
  paintedGeometry = [outerWidth, outerHeight, left, top].join();
  Object.assign(
    document.body.style,
    backgroundStyle(painted, `${outerWidth}px ${outerHeight}px`),
    { backgroundPosition: `${-left}px ${-top}px` },
  );
}

function checkGeometry() {
  const left = window.mozInnerScreenX - window.screenX;
  const top = window.mozInnerScreenY - window.screenY;
  if ([window.outerWidth, window.outerHeight, left, top].join() !== paintedGeometry) {
    paintBackground();
  }
}

function createButton({ id, name, icon }, activeId) {
  const button = document.createElement("button");
  const glyph = document.createElement("span");
  glyph.className = "glyph";
  showIcon(glyph, icon);
  button.type = "button";
  button.dataset.id = id;
  button.title = name;
  button.append(glyph);
  button.setAttribute("aria-label", name);
  button.setAttribute("aria-current", String(id === activeId));
  button.addEventListener("click", () =>
    browser.runtime.sendMessage({ type: "switch", windowId, workspaceId: id }),
  );
  return button;
}

async function render() {
  const { workspaces, activeId, isDark } = await browser.runtime.sendMessage({
    type: "state",
    windowId,
  });
  const { theme } = workspaces.find(({ id }) => id === activeId);
  painted = await paintWorkspace(theme, isDark);
  paintBackground();
  document.body.style.color = painted.textColor;
  document.body.style.setProperty(
    "--accent",
    theme.colors.length ? `color-mix(in srgb, ${css(theme.colors[0].c)} 60%, white)` : "white",
  );
  if (strip.classList.contains("dragging")) {
    return;
  }
  strip.replaceChildren(...workspaces.map((workspace) => createButton(workspace, activeId)));
  strip.querySelector('[aria-current="true"]')?.scrollIntoView({ inline: "nearest" });
}

browser.runtime.onMessage.addListener((message) => {
  if (message.type === "workspace-painted" && message.windowId === windowId) {
    render();
  }
});

makeSortable(strip, (order) => browser.runtime.sendMessage({ type: "reorder", order }));
let scrolled = 0;
let pausedUntil = 0;
strip.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    if (event.timeStamp < pausedUntil) {
      return;
    }
    scrolled += Math.abs(event.deltaX) > Math.abs(event.deltaY) ? event.deltaX : event.deltaY;
    if (Math.abs(scrolled) >= SCROLL_THRESHOLD) {
      browser.runtime.sendMessage({ type: "cycle", windowId, step: Math.sign(scrolled) });
      scrolled = 0;
      pausedUntil = event.timeStamp + SCROLL_COOLDOWN;
    }
  },
  { passive: false },
);
document.addEventListener("dragstart", (event) => event.preventDefault());
await render();
reportSystemScheme();
setInterval(checkGeometry, WINDOW_CHECK_INTERVAL);
await watchMedia(windowId);
