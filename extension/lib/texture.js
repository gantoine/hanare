import { TEXTURES } from "../zen/gradient.js";
import { loadImage } from "./image.js";

const baked = new Map();

async function bake(type, level) {
  const image = await loadImage(browser.runtime.getURL(`zen/textures/${type}.png`));
  const canvas = document.createElement("canvas");
  canvas.width = image.naturalWidth;
  canvas.height = image.naturalHeight;
  const context = canvas.getContext("2d");
  context.globalAlpha = level * TEXTURES[type].alpha;
  context.drawImage(image, 0, 0);
  return canvas.toDataURL("image/png");
}

export async function textureLayer({ texture, textureType }) {
  if (!texture || textureType === "none") {
    return null;
  }
  const key = `${textureType}:${texture}`;
  if (!baked.has(key)) {
    baked.set(key, await bake(textureType, texture));
  }
  const { tile } = TEXTURES[textureType];
  return { image: baked.get(key), size: `${tile}px ${tile}px` };
}
