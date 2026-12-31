import { symbolUrl } from "./icons.js";
import { loadImage } from "./image.js";

const HEADER_WIDTH = 480;
const HEADER_HEIGHT = 64;
const HEADER_ICON = 30;
const HEADER_GAP = 14;
const HEADER_PADDING = 32;
const TOOLBAR_ICON = 32;

function createContext(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas.getContext("2d");
}

async function drawGlyph(icon, size, color) {
  const context = createContext(size, size);
  context.drawImage(await loadImage(symbolUrl(icon)), 0, 0, size, size);
  context.globalCompositeOperation = "source-in";
  context.fillStyle = color;
  context.fillRect(0, 0, size, size);
  return context;
}

function truncate(context, text, width) {
  if (context.measureText(text).width <= width) {
    return text;
  }
  const letters = [...text];
  while (letters.length && context.measureText(`${letters.join("")}…`).width > width) {
    letters.pop();
  }
  return `${letters.join("")}…`;
}

export async function drawIcon(icon, color) {
  const context = await drawGlyph(icon, TOOLBAR_ICON, color);
  return context.getImageData(0, 0, TOOLBAR_ICON, TOOLBAR_ICON);
}

export async function drawHeader({ name, icon }, color) {
  const context = createContext(HEADER_WIDTH, HEADER_HEIGHT);
  const glyph = await drawGlyph(icon, HEADER_ICON, color);
  context.globalAlpha = 0.8;
  context.drawImage(glyph.canvas, 0, (HEADER_HEIGHT - HEADER_ICON) / 2);
  context.font = "600 26px -apple-system, system-ui, sans-serif";
  context.textBaseline = "middle";
  context.fillStyle = color;
  const textStart = HEADER_ICON + HEADER_GAP;
  context.fillText(
    truncate(context, name, HEADER_WIDTH - textStart - HEADER_PADDING),
    textStart,
    HEADER_HEIGHT / 2,
  );
  return context.canvas.toDataURL("image/png");
}
