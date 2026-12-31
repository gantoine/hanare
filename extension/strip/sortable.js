const DRAG_THRESHOLD = 5;

export function makeSortable(list, onReorder) {
  let pressed = null;
  let startX = 0;

  const isDragging = () => list.classList.contains("dragging");
  const order = () => [...list.children].map(({ dataset }) => dataset.id);

  function moveTo(pointerX) {
    const next = [...list.children].find((item) => {
      const { left, width } = item.getBoundingClientRect();
      return item !== pressed && pointerX < left + width / 2;
    });
    if (next !== pressed.nextElementSibling) {
      list.insertBefore(pressed, next ?? null);
    }
  }

  function stop() {
    if (isDragging()) {
      list.classList.remove("dragging");
      pressed.classList.remove("dragged");
      onReorder(order());
    }
    pressed = null;
  }

  list.addEventListener("pointerdown", (event) => {
    if (event.button === 0) {
      pressed = event.target.closest("button");
      startX = event.clientX;
    }
  });
  list.addEventListener("pointermove", ({ clientX, pointerId }) => {
    if (!pressed) {
      return;
    }
    if (!isDragging()) {
      if (Math.abs(clientX - startX) < DRAG_THRESHOLD) {
        return;
      }
      list.setPointerCapture(pointerId);
      list.classList.add("dragging");
      pressed.classList.add("dragged");
    }
    moveTo(clientX);
  });
  window.addEventListener("pointerup", stop);
  window.addEventListener("pointercancel", stop);
  list.addEventListener("keydown", (event) => {
    const item = event.target.closest("button");
    if (!event.altKey || !item || !["ArrowLeft", "ArrowRight"].includes(event.key)) {
      return;
    }
    event.preventDefault();
    if (event.key === "ArrowLeft") {
      item.previousElementSibling?.before(item);
    } else {
      item.nextElementSibling?.after(item);
    }
    event.target.focus();
    onReorder(order());
  });
}
