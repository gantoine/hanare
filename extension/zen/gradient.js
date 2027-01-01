const MIN_LAYER_ALPHA = 0.2;
const MAX_LAYER_ALPHA = 0.88;
const TEXT_OPACITY = 0.9;
const TEXT_TINT = 0.14;
const MAX_UNDERLAY_MIX = 0.18;
const GRADIENT_STOPS = 12;
const BASE_GRADIENT_END = 0.75;
const BASE_GRADIENT_ANGLE = 122;
const OVERLAY_ANGLE = 180;
const OVERLAY_MAX_ALPHA = 0.9;
const DARK_UNDERLAY = [19, 19, 19];
const LIGHT_UNDERLAY = [255, 255, 255];
const EMPTY_LIGHT = [233, 233, 233];

export const MIN_OPACITY = 0.3;
export const MAX_OPACITY = 0.8;
export const DEFAULT_TEXTURE_LEVEL = 10 / 16;
export const TEXTURE_STEPS = 16;
export const TEXTURES = {
  none: { tile: 100, alpha: 0 },
  grain: { tile: 155, alpha: 0.7 },
  sand: { tile: 100, alpha: 0.3 },
  denim: { tile: 100, alpha: 0.85 },
  tweed: { tile: 100, alpha: 0.85 },
};

export const css = (rgb, alpha = 1) =>
  `rgba(${rgb.map((channel) => Math.round(channel)).join(", ")}, ${alpha})`;

const mix = (first, second, share) =>
  first.map((channel, index) => channel * share + second[index] * (1 - share));

function toLinear(channel) {
  const unit = channel / 255;
  return unit <= 0.04045 ? unit / 12.92 : ((unit + 0.055) / 1.055) ** 2.4;
}

function toGamma(value) {
  const gamma = value <= 0.0031308 ? value * 12.92 : 1.055 * value ** (1 / 2.4) - 0.055;
  return Math.min(255, Math.max(0, gamma * 255));
}

function toOklab(rgb) {
  const [r, g, b] = rgb.map(toLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

function fromOklab([lightness, a, b]) {
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ].map(toGamma);
}

function luminance(rgb) {
  const [r, g, b] = rgb.map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(first, second) {
  const [low, high] = [luminance(first), luminance(second)].sort((a, b) => a - b);
  return (high + 0.05) / (low + 0.05);
}

export function intensity(opacity) {
  return Math.min(1, Math.max(0, (opacity - MIN_OPACITY) / (MAX_OPACITY - MIN_OPACITY)));
}

export function paint({ colors, opacity }, isDark) {
  const strength = intensity(opacity) ** 2;
  const underlay = isDark ? DARK_UNDERLAY : LIGHT_UNDERLAY;
  const layerAlpha = MIN_LAYER_ALPHA + (MAX_LAYER_ALPHA - MIN_LAYER_ALPHA) * strength;
  const paintColor = (rgb) =>
    mix(mix(underlay, rgb, MAX_UNDERLAY_MIX * strength), underlay, layerAlpha);

  if (!colors.length) {
    const frame = isDark ? DARK_UNDERLAY : EMPTY_LIGHT;
    const text = isDark ? [255, 255, 255] : [0, 0, 0];
    return { frame, text, usesLightText: isDark, textOpacity: TEXT_OPACITY, gradients: [], end: frame };
  }

  const [primary, secondary, tertiary] = colors.map(({ c }) => c);
  const background = mix(primary, underlay, layerAlpha);
  const lightText = mix(primary, [255, 255, 255], TEXT_TINT);
  const darkText = mix(primary, [0, 0, 0], TEXT_TINT);
  const readability = (text) => contrast(background, mix(text, background, TEXT_OPACITY));
  const usesLightText = readability(lightText) > readability(darkText);

  const gradients = [];
  if (tertiary) {
    const stops = Array.from({ length: GRADIENT_STOPS }, (_, index) => {
      const position = index / (GRADIENT_STOPS - 1);
      const alpha = (position * OVERLAY_MAX_ALPHA).toFixed(3);
      return `${css(paintColor(tertiary), alpha)} ${(position * 100).toFixed(1)}%`;
    });
    gradients.push(`${OVERLAY_ANGLE}deg, ${stops.join(", ")}`);
  }
  if (secondary) {
    const [start, end] = [toOklab(primary), toOklab(secondary)];
    const stops = Array.from({ length: GRADIENT_STOPS }, (_, index) => {
      const position = index / (GRADIENT_STOPS - 1);
      const blended = fromOklab(mix(end, start, Math.min(1, position / BASE_GRADIENT_END)));
      return `${css(paintColor(blended))} ${(position * 100).toFixed(1)}%`;
    });
    gradients.push(`${BASE_GRADIENT_ANGLE}deg, ${stops.join(", ")}`);
  }
  return {
    frame: paintColor(primary),
    text: usesLightText ? lightText : darkText,
    usesLightText,
    textOpacity: TEXT_OPACITY,
    gradients,
    end: paintColor(secondary ?? primary),
    overlay: tertiary && css(paintColor(tertiary), OVERLAY_MAX_ALPHA),
  };
}
