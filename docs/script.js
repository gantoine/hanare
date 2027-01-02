// The first theme is from the README screenshot. The rest are theme picker presets, as the extension paints them in dark mode.
const THEMES = [
  { name: "Sunset", colors: ["#793431", "#6a3152", "#40225b"] },
  { name: "Rose", colors: ["#62434e", "#5b4362", "#625243"] },
  { name: "Coral", colors: ["#622e32", "#622e5e", "#62542e"] },
  { name: "Tangerine", colors: ["#663b2b", "#662b4d", "#60662b"] },
  { name: "Honey", colors: ["#64582b", "#642b2e", "#41642b"] },
  { name: "Mint", colors: ["#1f5e41", "#315e1f", "#1f475e"] },
  { name: "Sky", colors: ["#324e59", "#325944", "#373259"] },
  { name: "Slate", colors: ["#30313d", "#303b3d", "#3a303d"] },
];

const SPACES = [
  { name: "Home", icon: "star", theme: 6, current: 0, tabs: [["page", "Groceries"], ["mail", "Letter to the landlord"], ["cloud", "Weather"]] },
  { name: "Travel", icon: "airplane", theme: 0, current: 2, tabs: [["map", "OpenStreetMap"], ["navigate", "Kyoto travel guide"], ["leaf", "Japanese dry garden"]] },
  { name: "Music", icon: "music", theme: 2, current: 1, tabs: [["video", "Live at the record shop"], ["music", "Albums to hear"]] },
  { name: "Reading", icon: "book", theme: 5, current: 0, tabs: [["book", "Library loans"], ["bookmark", "Saved articles"], ["page", "Chapter 4 notes"], ["logo-rss", "Feeds"]] },
];

const backdrop = document.querySelector(".backdrop");
const heading = document.querySelector(".space-name");
const tabList = document.querySelector(".tabs");
const strip = document.querySelector(".strip");
const swatches = document.querySelector(".swatches");
const STORAGE_KEY = "hanare-demo";
let active = SPACES[1];

// Choices are saved by name, so they survive changes to the lists above.
function save() {
  const spaces = Object.fromEntries(SPACES.map(({ name, theme, current, tabs }) =>
    [name, { theme: THEMES[theme].name, tab: tabs[current][1] }]));
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ active: active.name, spaces }));
  } catch {
    // Storage can be blocked or full. The demo still works without it.
  }
}

function restore() {
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
  } catch {
    return;
  }
  for (const space of SPACES) {
    const choice = saved?.spaces?.[space.name];
    const theme = THEMES.findIndex(({ name }) => name === choice?.theme);
    const current = space.tabs.findIndex(([, title]) => title === choice?.tab);
    space.theme = theme < 0 ? space.theme : theme;
    space.current = current < 0 ? space.current : current;
  }
  active = SPACES.find(({ name }) => name === saved?.active) ?? active;
}

const gradient = ([start, middle, end]) => `linear-gradient(122deg, ${start}, ${middle} 45%, ${end})`;

function glyph(name) {
  const icon = document.createElement("i");
  icon.style.setProperty("--i", `url("icons/${name}.svg")`);
  return icon;
}

function button(onClick, ...children) {
  const element = document.createElement("button");
  element.type = "button";
  element.append(...children);
  element.addEventListener("click", onClick);
  return element;
}

function showTheme() {
  const { colors } = THEMES[active.theme];
  const layer = document.createElement("div");
  layer.style.background = gradient(colors);
  // The first theme shows at once, so a saved one doesn't fade in on every visit.
  if (!backdrop.children.length) {
    layer.style.animation = "none";
  }
  backdrop.append(layer);
  while (backdrop.children.length > 3) {
    backdrop.firstChild.remove();
  }
  document.querySelector('meta[name="theme-color"]').content = colors[0];
  [...swatches.children].forEach((swatch, index) => swatch.setAttribute("aria-pressed", index === active.theme));
}

function showTabs() {
  tabList.replaceChildren(...active.tabs.map(([icon, title], index) => {
    const label = document.createElement("span");
    label.textContent = title;
    const item = document.createElement("li");
    const tab = button(() => {
      active.current = index;
      save();
      [...tabList.children].forEach(({ firstChild }, other) =>
        other === index ? firstChild.setAttribute("aria-current", "true") : firstChild.removeAttribute("aria-current"));
    }, glyph(icon), label);
    if (index === active.current) {
      tab.setAttribute("aria-current", "true");
    }
    item.append(tab);
    return item;
  }));
}

function showSpace(space) {
  active = space;
  heading.firstElementChild.replaceWith(glyph(space.icon));
  heading.lastElementChild.textContent = space.name;
  [...strip.children].forEach((item, index) => item.setAttribute("aria-pressed", SPACES[index] === space));
  showTabs();
  showTheme();
}

strip.append(...SPACES.map((space) => {
  const item = button(() => {
    showSpace(space);
    save();
  }, glyph(space.icon));
  item.setAttribute("aria-label", space.name);
  item.title = space.name;
  return item;
}));

swatches.append(...THEMES.map(({ name, colors }, index) => {
  const swatch = button(() => {
    active.theme = index;
    showTheme();
    save();
  });
  swatch.setAttribute("aria-label", name);
  swatch.title = name;
  // Swatches are brighter than the page, so they stand out on it.
  swatch.style.setProperty("--swatch", gradient(colors.map((color) => `oklch(from ${color} calc(l + 0.27) calc(c * 1.7) h)`)));
  return swatch;
}));

restore();
showSpace(active);
