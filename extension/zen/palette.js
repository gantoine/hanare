export const PAD_SIZE = 342;
export const MAX_DOTS = 3;
export const EXPLICIT_LIGHTNESS = "explicit-lightness";
export const BLACK_WHITE = "explicit-black-white";

const PAD_PADDING = 30;
const DOT_OFFSET = 29;
const HARMONIES = [
  { type: "complementary", angles: [180] },
  { type: "singleAnalogous", angles: [310] },
  { type: "splitComplementary", angles: [150, 210] },
  { type: "analogous", angles: [50, 310] },
  { type: "triadic", angles: [120, 240] },
  { type: "floating", angles: [] },
];

function hueToChannel(p, q, hue) {
  const t = (hue + 1) % 1;
  if (t < 1 / 6) {
    return p + (q - p) * 6 * t;
  }
  if (t < 1 / 2) {
    return q;
  }
  return t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p;
}

function hslToRgb(hue, saturation, lightness) {
  const q =
    lightness < 0.5
      ? lightness * (1 + saturation)
      : lightness + saturation - lightness * saturation;
  const p = 2 * lightness - q;
  return [hue + 1 / 3, hue, hue - 1 / 3].map((t) => Math.round(hueToChannel(p, q, t) * 255));
}

function hsbToRgb(hue, saturation, brightness) {
  const chroma = brightness * saturation;
  const x = chroma * (1 - Math.abs(((hue / 60) % 2) - 1));
  const sector = Math.floor(hue / 60) % 6;
  const channels = [
    [chroma, x, 0],
    [x, chroma, 0],
    [0, chroma, x],
    [0, x, chroma],
    [x, 0, chroma],
    [chroma, 0, x],
  ][sector];
  return channels.map((channel) => Math.round((channel + brightness - chroma) * 255));
}

export function colorAt({ x, y }, type, currentLightness) {
  const center = PAD_SIZE / 2 + PAD_PADDING;
  const radius = (PAD_SIZE + PAD_PADDING) / 2;
  const dx = x + DOT_OFFSET - center;
  const dy = y + DOT_OFFSET - center;
  const closeness = 1 - Math.min((Math.hypot(dx, dy) - 0.2) / radius, 1);
  const hue = ((Math.atan2(dy, dx) * 180) / Math.PI + 360) % 360;
  if (type === EXPLICIT_LIGHTNESS) {
    return {
      c: hsbToRgb(hue, Math.min(1, closeness), currentLightness / 100),
      lightness: currentLightness,
    };
  }
  const lightness = Math.min(100, Math.max(0, Math.round((1 - closeness) * 100)));
  const saturation = type === BLACK_WHITE ? 0 : Math.min(1, 0.9 + (1 - closeness) * 0.1);
  return { c: hslToRgb(hue / 360, saturation, lightness / 100), lightness };
}

export function clampToPad({ x, y }) {
  const center = PAD_SIZE / 2;
  const distance = Math.hypot(x - center, y - center);
  if (distance <= center) {
    return { x, y };
  }
  const scale = center / distance;
  return { x: center + (x - center) * scale, y: center + (y - center) * scale };
}

export function dotFor(rgb) {
  const [r, g, b] = rgb.map((channel) => channel / 255);
  const brightness = Math.max(r, g, b);
  const chroma = brightness - Math.min(r, g, b);
  let sextant = 0;
  if (chroma > 0) {
    sextant =
      brightness === r
        ? (g - b) / chroma
        : brightness === g
          ? (b - r) / chroma + 2
          : (r - g) / chroma + 4;
  }
  const radians = (sextant * Math.PI) / 3;
  const distance = brightness ? (1 - chroma / brightness) * ((PAD_SIZE + PAD_PADDING) / 2) : 0;
  const center = PAD_SIZE / 2 + PAD_PADDING - DOT_OFFSET;
  return {
    c: rgb,
    type: EXPLICIT_LIGHTNESS,
    lightness: Math.round(brightness * 100),
    position: clampToPad({
      x: center + Math.cos(radians) * distance,
      y: center + Math.sin(radians) * distance,
    }),
  };
}

export function harmonyFor(dotCount, preferred) {
  const applicable = HARMONIES.filter(({ angles }) => angles.length + 1 === dotCount);
  return applicable.find(({ type }) => type === preferred) ?? applicable[0];
}

export function nextHarmony(dotCount, current) {
  const applicable = HARMONIES.filter(({ angles }) => angles.length + 1 === dotCount);
  const index = applicable.findIndex(({ type }) => type === current);
  return applicable[(index + 1) % applicable.length].type;
}

export function arrange(primary, dotCount, algorithm) {
  const harmony = harmonyFor(dotCount, algorithm);
  const center = PAD_SIZE / 2;
  const dx = primary.x - center;
  const dy = primary.y - center;
  const distance = Math.min(Math.hypot(dx, dy), center);
  const base = Math.atan2(dy, dx);
  const others = harmony.angles.map((angle) => {
    const radians = base + (angle * Math.PI) / 180;
    return { x: center + distance * Math.cos(radians), y: center + distance * Math.sin(radians) };
  });
  return { algorithm: harmony.type, positions: [primary, ...others] };
}
