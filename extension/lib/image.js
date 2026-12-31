export async function loadImage(source) {
  const image = new Image();
  image.src = source;
  await image.decode();
  return image;
}
