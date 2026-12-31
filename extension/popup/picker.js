import {
  DEFAULT_TEXTURE_LEVEL,
  MAX_OPACITY,
  MIN_OPACITY,
  TEXTURES,
  TEXTURE_STEPS,
  css,
  intensity,
} from "../zen/gradient.js";
import {
  EXPLICIT_LIGHTNESS,
  MAX_DOTS,
  arrange,
  clampToPad,
  colorAt,
  nextHarmony,
} from "../zen/palette.js";
import { PRESET_PAGES } from "../zen/presets.js";

const TEXTURE_NAMES = Object.keys(TEXTURES);
const DEFAULT_LIGHTNESS = 50;
const WAVE = { left: 51.373, step: 26.305, halves: 12, middle: 27.395, height: 35.898 };
const KNOB_ANGLE_OFFSET = Math.PI / 2;

const element = (id) => document.getElementById(id);

function wavePath(amount) {
  const { left, step, halves, middle, height } = WAVE;
  const segments = Array.from({ length: halves }, (_, index) => {
    const start = left + index * step;
    const y = middle + (index % 2 ? 1 : -1) * height * amount;
    return `C ${start + step / 3} ${y} ${start + (step * 2) / 3} ${y} ${start + step} ${middle}`;
  });
  return `M ${left} ${middle} ${segments.join(" ")}`;
}

function swatchBackground(colors) {
  if (colors.length === 1) {
    return css(colors[0]);
  }
  const [first, second, third] = colors.map((color) => css(color));
  return [
    `radial-gradient(circle at 0% 0%, ${first}, transparent 100%)`,
    `radial-gradient(circle at 100% 0%, ${second}, transparent 100%)`,
    `linear-gradient(to top, ${third} 0%, transparent 60%)`,
  ].join(", ");
}

export function createPicker({ onThemeChange, onSchemeChange }) {
  const pad = element("pad");
  const pages = element("preset-pages");
  const slider = element("opacity");
  const knob = element("texture");
  const handle = element("texture-handle");
  let theme;
  let page = 0;

  function recolor(positions, algorithm, type, lightness, exactPrimary) {
    theme.algorithm = algorithm;
    theme.colors = positions.map((position, index) => {
      const color = colorAt(position, type, lightness);
      return {
        ...color,
        c: index === 0 && exactPrimary ? exactPrimary : color.c,
        type,
        position,
      };
    });
  }

  function movePrimary(point) {
    const primary = theme.colors[0];
    const { positions, algorithm } = arrange(
      clampToPad(point),
      Math.max(1, theme.colors.length),
      theme.algorithm,
    );
    recolor(positions, algorithm, primary?.type, primary?.lightness ?? DEFAULT_LIGHTNESS);
    commit();
  }

  function setDotCount(count, algorithm) {
    if (count === 0) {
      theme.colors = [];
    } else {
      const [primary] = theme.colors;
      const layout = arrange(primary.position, count, algorithm);
      recolor(layout.positions, layout.algorithm, primary.type, primary.lightness, primary.c);
    }
    commit();
  }

  function applyPreset({ position: [x, y], lightness, colors, type }) {
    const { positions, algorithm } = arrange({ x, y }, colors.length, "analogous");
    recolor(
      positions,
      algorithm,
      type,
      lightness ?? DEFAULT_LIGHTNESS,
      type === EXPLICIT_LIGHTNESS ? colors[0] : null,
    );
    commit();
  }

  function setTexture(level, type = theme.textureType) {
    theme.texture = level;
    theme.textureType = level > 0 && type === "none" ? "grain" : type;
    commit();
  }

  function cycleTexture() {
    const index = TEXTURE_NAMES.indexOf(theme.textureType);
    const type = TEXTURE_NAMES[(index + 1) % TEXTURE_NAMES.length];
    setTexture(type === "none" ? 0 : theme.texture || DEFAULT_TEXTURE_LEVEL, type);
  }

  function commit() {
    render();
    onThemeChange(structuredClone(theme));
  }

  function renderDots() {
    const dots = [...pad.querySelectorAll(".dot")];
    dots.slice(theme.colors.length).forEach((dot) => dot.remove());
    theme.colors.forEach(({ c, position }, index) => {
      const dot = dots[index] ?? pad.appendChild(document.createElement("div"));
      dot.className = index === 0 ? "dot primary" : "dot";
      dot.style.background = css(c);
      dot.style.left = `${position.x}px`;
      dot.style.top = `${position.y}px`;
    });
    const count = theme.colors.length;
    element("add-color").disabled = count === 0 || count >= MAX_DOTS;
    element("remove-color").disabled = count === 0;
    element("change-harmony").disabled = count < 2;
    element("pad-hint").hidden = count > 0;
  }

  function renderSlider() {
    const amount = theme.colors.length ? intensity(theme.opacity) : 1;
    slider.value = theme.opacity;
    slider.style.setProperty("--thumb-width", `${10 + amount * 15}px`);
    slider.style.setProperty("--thumb-height", `${40 + amount * 15}px`);
    element("wave-path").setAttribute("d", wavePath(amount));
    for (const stop of document.querySelectorAll("#wave-gradient .edge")) {
      stop.setAttribute("offset", `${amount * 100}%`);
    }
  }

  function renderTexture() {
    const angle = theme.texture * 2 * Math.PI - KNOB_ANGLE_OFFSET;
    handle.style.left = `${50 + Math.cos(angle) * 50}%`;
    handle.style.top = `${50 + Math.sin(angle) * 50}%`;
    handle.style.rotate = `${theme.texture * 360}deg`;
    knob.querySelectorAll(".tick").forEach((tick, index) => {
      tick.classList.toggle("active", index / TEXTURE_STEPS <= theme.texture);
    });
    const { tile, alpha } = TEXTURES[theme.textureType];
    const face = element("texture-face").style;
    const hasTexture = theme.textureType !== "none";
    face.backgroundImage = hasTexture ? `url("../zen/textures/${theme.textureType}.png")` : "none";
    face.backgroundSize = `${tile}px`;
    face.opacity = alpha * Math.max(0.5, theme.texture);
    knob.title = `Texture: ${theme.textureType}`;
    knob.setAttribute("aria-valuenow", Math.round(theme.texture * TEXTURE_STEPS));
    knob.setAttribute("aria-valuetext", `${theme.textureType}, ${Math.round(theme.texture * 100)}%`);
  }

  function render() {
    renderDots();
    renderSlider();
    renderTexture();
  }

  function showPage(index) {
    page = index;
    pages.scrollTo({ left: index * pages.clientWidth, behavior: "smooth" });
    element("previous-page").disabled = page === 0;
    element("next-page").disabled = page === PRESET_PAGES.length - 1;
    [...pages.children].forEach((child, position) => {
      child.inert = position !== page;
    });
  }

  function track(target, onMove) {
    target.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) {
        return;
      }
      event.preventDefault();
      event.stopPropagation();
      target.setPointerCapture(event.pointerId);
      const stop = new AbortController();
      const { signal } = stop;
      target.addEventListener("pointermove", onMove, { signal });
      for (const type of ["pointerup", "pointercancel"]) {
        target.addEventListener(
          type,
          () => {
            stop.abort();
            pad.classList.remove("dragging");
          },
          { signal },
        );
      }
    });
  }

  function pointOnPad({ clientX, clientY }) {
    const { left, top } = pad.getBoundingClientRect();
    return { x: clientX - left, y: clientY - top };
  }

  pad.addEventListener("click", (event) => {
    if (event.target === pad) {
      movePrimary(pointOnPad(event));
    }
  });
  pad.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || !event.target.classList.contains("primary")) {
      return;
    }
    event.preventDefault();
    pad.setPointerCapture(event.pointerId);
    pad.classList.add("dragging");
  });
  pad.addEventListener("pointermove", (event) => {
    if (pad.classList.contains("dragging")) {
      movePrimary(pointOnPad(event));
    }
  });
  for (const type of ["pointerup", "pointercancel"]) {
    pad.addEventListener(type, () => pad.classList.remove("dragging"));
  }
  pad.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    if (event.target.classList.contains("dot")) {
      setDotCount(theme.colors.length - 1);
    }
  });

  element("add-color").addEventListener("click", () => {
    setDotCount(theme.colors.length + 1, theme.algorithm);
  });
  element("remove-color").addEventListener("click", () => setDotCount(theme.colors.length - 1));
  element("change-harmony").addEventListener("click", () => {
    setDotCount(theme.colors.length, nextHarmony(theme.colors.length, theme.algorithm));
  });

  slider.min = MIN_OPACITY;
  slider.max = MAX_OPACITY;
  slider.addEventListener("input", () => {
    theme.opacity = slider.valueAsNumber;
    commit();
  });

  for (let index = 0; index < TEXTURE_STEPS; index++) {
    const tick = document.createElement("span");
    const angle = (index / TEXTURE_STEPS) * 2 * Math.PI - KNOB_ANGLE_OFFSET;
    tick.className = "tick";
    tick.style.left = `${50 + Math.cos(angle) * 50}%`;
    tick.style.top = `${50 + Math.sin(angle) * 50}%`;
    knob.append(tick);
  }
  track(handle, ({ clientX, clientY }) => {
    const { left, top, width, height } = knob.getBoundingClientRect();
    const angle = Math.atan2(clientY - top - height / 2, clientX - left - width / 2);
    const turn = ((angle + KNOB_ANGLE_OFFSET) / (2 * Math.PI) + 1) % 1;
    const level = (Math.round(turn * TEXTURE_STEPS) % TEXTURE_STEPS) / TEXTURE_STEPS;
    if (level !== theme.texture) {
      setTexture(level);
    }
  });
  knob.addEventListener("click", (event) => {
    if (event.target !== handle) {
      cycleTexture();
    }
  });
  knob.addEventListener("keydown", ({ key }) => {
    const step = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[key];
    if (step) {
      const level = theme.texture * TEXTURE_STEPS + step;
      setTexture(Math.min(TEXTURE_STEPS - 1, Math.max(0, level)) / TEXTURE_STEPS);
    } else if (key === "Enter" || key === " ") {
      cycleTexture();
    }
  });

  pages.append(
    ...PRESET_PAGES.map((presets, pageIndex) => {
      const row = document.createElement("div");
      row.className = "preset-page";
      row.append(
        ...presets.map((preset, index) => {
          const swatch = document.createElement("button");
          swatch.type = "button";
          swatch.className = "swatch";
          swatch.setAttribute("aria-label", `Preset ${pageIndex + 1}.${index + 1}`);
          swatch.style.background = swatchBackground(preset.colors);
          swatch.addEventListener("click", () => applyPreset(preset));
          return swatch;
        }),
      );
      return row;
    }),
  );
  element("previous-page").addEventListener("click", () => showPage(page - 1));
  element("next-page").addEventListener("click", () => showPage(page + 1));

  const schemes = [...document.querySelectorAll("#schemes button")];
  function setScheme(scheme) {
    for (const button of schemes) {
      button.setAttribute("aria-pressed", String(button.value === scheme));
    }
  }
  for (const button of schemes) {
    button.addEventListener("click", () => {
      setScheme(button.value);
      onSchemeChange(button.value);
    });
  }

  return {
    open(newTheme, scheme) {
      theme = structuredClone(newTheme);
      setScheme(scheme);
      render();
      showPage(page);
    },
  };
}

