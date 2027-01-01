import {
  createSpaceInPopup,
  growForCreateMenu,
  shrinkAfterCreateMenu,
} from "../lib/create-menu.js";

const LEAVE_DELAY = 800;

export function setUpCreateMenu(button, menu, windowId) {
  const items = [...menu.querySelectorAll("button")];
  let leaveTimer = null;

  const actions = {
    space: () => createSpaceInPopup(windowId),
    folder: () => browser.runtime.sendMessage({ type: "create-folder", windowId }),
    tab: () => browser.runtime.sendMessage({ type: "new-tab", windowId }),
  };

  function open() {
    menu.hidden = false;
    button.setAttribute("aria-expanded", "true");
    growForCreateMenu(windowId);
    menu.focus();
  }

  function close() {
    clearTimeout(leaveTimer);
    if (!menu.hidden) {
      menu.hidden = true;
      button.setAttribute("aria-expanded", "false");
      shrinkAfterCreateMenu(windowId);
    }
  }

  function moveFocus(step) {
    const index = items.indexOf(document.activeElement);
    const next = index === -1 && step < 0 ? items.length - 1 : index + step;
    items[(next + items.length) % items.length].focus();
  }

  button.addEventListener("click", () => (menu.hidden ? open() : close()));
  menu.addEventListener("click", ({ target }) => {
    const item = target.closest("button");
    if (item) {
      close();
      actions[item.dataset.create]();
    }
  });
  menu.addEventListener("pointerenter", () => clearTimeout(leaveTimer));
  menu.addEventListener("pointerleave", () => {
    leaveTimer = setTimeout(close, LEAVE_DELAY);
  });
  document.addEventListener("pointerdown", ({ target }) => {
    if (!menu.contains(target) && !button.contains(target)) {
      close();
    }
  });
  document.addEventListener("keydown", (event) => {
    if (menu.hidden) {
      return;
    }
    if (event.key === "Escape") {
      close();
      button.focus({ focusVisible: false });
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      moveFocus(event.key === "ArrowDown" ? 1 : -1);
    }
  });
  window.addEventListener("blur", close);
  browser.tabs.onActivated.addListener((info) => {
    if (info.windowId === windowId) {
      close();
    }
  });
  shrinkAfterCreateMenu(windowId);
}
