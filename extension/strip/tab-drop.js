// While a tab is dragged, this is the only data type Firefox shows to pages. Dragged folders don't have it.
const TAB_TYPE = "text/x-moz-text-internal";

export function acceptTabs(list, onDrop) {
  let target = null;

  function highlight(button) {
    if (button !== target) {
      target?.classList.remove("drop-target");
      button?.classList.add("drop-target");
      target = button;
    }
  }

  function findSpace({ target: hovered }) {
    const button = hovered.closest?.("button");
    const isOtherSpace =
      button && list.contains(button) && button.getAttribute("aria-current") !== "true";
    return isOtherSpace ? button : null;
  }

  function trackDrag(event) {
    if (!event.dataTransfer.types.includes(TAB_TYPE)) {
      return;
    }
    event.preventDefault();
    const button = findSpace(event);
    event.dataTransfer.dropEffect = button ? "move" : "none";
    highlight(button);
  }

  document.addEventListener("dragenter", trackDrag);
  document.addEventListener("dragover", trackDrag);
  document.addEventListener("dragleave", ({ relatedTarget }) => {
    if (!relatedTarget) {
      highlight(null);
    }
  });
  document.addEventListener("drop", (event) => {
    if (!event.dataTransfer.types.includes(TAB_TYPE)) {
      return;
    }
    event.preventDefault();
    const button = findSpace(event);
    highlight(null);
    if (button) {
      onDrop(button.dataset.id, event.dataTransfer.getData(TAB_TYPE));
    }
  });
}
