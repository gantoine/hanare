const DRAG_THRESHOLD = 5;
const SWAP_ANIMATION = { duration: 180, easing: "cubic-bezier(0.2, 0, 0, 1)" };

export function makeSortable(list, onReorder) {
  let pressed = null;
  let startX = 0;
  let grabOffset = 0;

  const isDragging = () => list.classList.contains("dragging");
  const order = () => [...list.children].map(({ dataset }) => dataset.id);
  const visibleLeft = (item) => item.getBoundingClientRect().left;
  const restingLeft = (item) =>
    item.offsetLeft - list.offsetLeft - list.scrollLeft + visibleLeft(list);

  function slide(item, distance) {
    if (Math.abs(distance) >= 1) {
      item.animate({ transform: [`translateX(${distance}px)`, "none"] }, SWAP_ANIMATION);
    }
  }

  function rearrange(change) {
    const before = [...list.children].map((item) => [item, visibleLeft(item)]);
    change();
    for (const [item, left] of before) {
      if (item !== pressed) {
        item.getAnimations().forEach((animation) => animation.cancel());
        slide(item, left - restingLeft(item));
      }
    }
  }

  function follow(pointerX) {
    pressed.style.translate = `${pointerX - grabOffset - restingLeft(pressed)}px`;
  }

  function moveTo(pointerX) {
    const next = [...list.children].find(
      (item) => item !== pressed && pointerX < restingLeft(item) + item.offsetWidth / 2,
    );
    if (next !== (pressed.nextElementSibling ?? undefined)) {
      rearrange(() => list.insertBefore(pressed, next ?? null));
    }
    follow(pointerX);
  }

  function stop() {
    if (isDragging()) {
      const distance = visibleLeft(pressed) - restingLeft(pressed);
      pressed.style.translate = "";
      slide(pressed, distance);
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
      grabOffset = pressed ? startX - visibleLeft(pressed) : 0;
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
    rearrange(() => {
      if (event.key === "ArrowLeft") {
        item.previousElementSibling?.before(item);
      } else {
        item.nextElementSibling?.after(item);
      }
    });
    item.focus();
    onReorder(order());
  });
}
