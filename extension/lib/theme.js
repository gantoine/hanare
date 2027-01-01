import { css, paint } from "../zen/gradient.js";
import { textureLayer } from "./texture.js";

const DARK_SURFACE = "#2b2a33";
const LIGHT_SURFACE = "#ffffff";

export async function paintWorkspace(theme, isDark) {
  const painted = paint(theme, isDark);
  return {
    ...painted,
    texture: await textureLayer(theme),
    textColor: css(painted.text, painted.textOpacity),
  };
}

export function backgroundStyle({ gradients, texture, frame }, size = "100% 100%") {
  const layers = gradients.map((gradient) => ({ image: `linear-gradient(${gradient})`, size }));
  if (texture) {
    layers.unshift({ image: `url("${texture.image}")`, size: texture.size });
  }
  return {
    backgroundColor: css(frame),
    backgroundImage: layers.map(({ image }) => image).join(", ") || "none",
    backgroundSize: layers.map((layer) => layer.size).join(", ") || "auto",
  };
}

export function buildTheme(painted, header) {
  const { gradients, texture, frame, end, text, textColor, usesLightText } = painted;
  const overlay = usesLightText ? [255, 255, 255] : [0, 0, 0];
  const surface = usesLightText ? DARK_SURFACE : LIGHT_SURFACE;
  const layers = gradients.map((gradient) => ({
    background: { "linear-gradient": gradient },
    tiling: "no-repeat",
    size: "auto",
  }));
  if (texture) {
    layers.unshift({ background: texture.image, tiling: "repeat", size: texture.size });
  }

  return {
    images: {
      theme_frame: header,
      additional_backgrounds: layers.map(({ background }) => background),
    },
    properties: {
      backgrounds_area: "window",
      additional_backgrounds_alignment: layers.map(() => "left top"),
      additional_backgrounds_tiling: layers.map(({ tiling }) => tiling),
      additional_backgrounds_size: layers.map(({ size }) => size),
      color_scheme: usesLightText ? "dark" : "light",
      content_color_scheme: "system",
    },
    colors: {
      frame: css(frame),
      frame_inactive: css(frame),
      tab_background_text: css(text),
      tab_text: textColor,
      tab_selected: css(overlay, 0.18),
      tab_line: "transparent",
      toolbar: "transparent",
      toolbar_text: textColor,
      toolbar_field: usesLightText ? css([0, 0, 0], 0.22) : css([255, 255, 255], 0.5),
      toolbar_field_text: textColor,
      toolbar_field_border: "transparent",
      toolbar_field_focus: surface,
      toolbar_field_text_focus: css(text),
      toolbar_top_separator: "transparent",
      toolbar_bottom_separator: "transparent",
      popup: surface,
      popup_text: css(text),
      icons: textColor,
      button_background_hover: css(overlay, 0.12),
      button_background_active: css(overlay, 0.2),
      sidebar: surface,
      sidebar_text: css(text),
      sidebar_border: "transparent",
      // The styling's new-tab.css redraws the gradient from these, because the page can't see the window's theme images.
      ntp_background: css(frame),
      ntp_card_background: css(end),
      ntp_text: css(text),
      ...(painted.overlay && { sidebar_highlight: painted.overlay, sidebar_highlight_text: css(text) }),
    },
  };
}
