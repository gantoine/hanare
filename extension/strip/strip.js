import { showIcon } from "../lib/icons.js";
import { reportSystemScheme } from "../lib/scheme.js";
import { backgroundStyle, paintWorkspace } from "../lib/theme.js";
import { css } from "../zen/gradient.js";
import { setUpCreateMenu } from "./create.js";
import { makeSortable } from "./sortable.js";
import { watchMedia } from "./media.js";

const WINDOW_CHECK_INTERVAL = 250;
const FIRST_SCROLL_DISTANCE = 10;
const NEXT_SCROLL_DISTANCE = 90;
const SCROLL_COOLDOWN = 200;
const SCROLL_GESTURE_GAP = 120;
const LINE_HEIGHT = 16;
const strip = document.getElementById("workspaces");
const createMenu = document.getElementById("create-menu");
const { id: windowId } = await browser.windows.getCurrent();
let painted = null;
let paintedGeometry = "";
let latestRender = 0;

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
  if (!painted) {
    return;
  }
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

function withoutMotion(button) {
  const copy = button.cloneNode(true);
  if (!copy.classList.length) {
    copy.removeAttribute("class");
  }
  if (!copy.style.length) {
    copy.removeAttribute("style");
  }
  return copy;
}

async function render() {
  const thisRender = ++latestRender;
  const { workspaces, activeId, isDark } = await browser.runtime.sendMessage({
    type: "state",
    windowId,
  });
  const { theme } = workspaces.find(({ id }) => id === activeId);
  const nextPainted = await paintWorkspace(theme, isDark);
  if (thisRender !== latestRender) {
    return;
  }
  painted = nextPainted;
  paintBackground();
  document.body.style.color = painted.textColor;
  createMenu.style.colorScheme = isDark ? "dark" : "light";
  document.body.style.setProperty(
    "--accent",
    theme.colors.length ? `color-mix(in srgb, ${css(theme.colors[0].c)} 60%, white)` : "white",
  );
  if (strip.classList.contains("dragging")) {
    return;
  }
  const buttons = workspaces.map((workspace) => createButton(workspace, activeId));
  const isUnchanged =
    buttons.length === strip.children.length &&
    buttons.every((button, index) => button.isEqualNode(withoutMotion(strip.children[index])));
  if (!isUnchanged) {
    strip.replaceChildren(...buttons);
  }
  strip.querySelector('[aria-current="true"]')?.scrollIntoView({ inline: "nearest" });
}

browser.runtime.onMessage.addListener((message) => {
  if (message.type === "workspace-painted" && message.windowId === windowId) {
    render();
  }
});

setUpCreateMenu(document.getElementById("create"), createMenu, windowId);
makeSortable(strip, (order) => browser.runtime.sendMessage({ type: "reorder", order }));
let scrolled = 0;
let distance = FIRST_SCROLL_DISTANCE;
let lastScroll = 0;
let lastSwitch = 0;
strip.addEventListener(
  "wheel",
  (event) => {
    event.preventDefault();
    const { deltaX, deltaY, deltaMode, timeStamp } = event;
    if (timeStamp - lastScroll > SCROLL_GESTURE_GAP) {
      scrolled = 0;
      distance = FIRST_SCROLL_DISTANCE;
    }
    lastScroll = timeStamp;
    if (timeStamp - lastSwitch < SCROLL_COOLDOWN) {
      return;
    }
    const delta = Math.abs(deltaX) > Math.abs(deltaY) ? deltaX : deltaY;
    scrolled += deltaMode === WheelEvent.DOM_DELTA_PIXEL ? delta : delta * LINE_HEIGHT;
    if (Math.abs(scrolled) >= distance) {
      browser.runtime.sendMessage({ type: "cycle", windowId, step: Math.sign(scrolled) });
      scrolled = 0;
      distance = NEXT_SCROLL_DISTANCE;
      lastSwitch = timeStamp;
    }
  },
  { passive: false },
);
document.addEventListener("dragstart", (event) => event.preventDefault());
await render();
reportSystemScheme();
setInterval(checkGeometry, WINDOW_CHECK_INTERVAL);
await watchMedia(windowId);
