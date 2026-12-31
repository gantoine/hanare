const CONFIRMATION_TIME = 1200;

const formats = {
  "copy-url": ({ url }) => url,
  "copy-markdown": ({ title, url }) =>
    `[${title.replace(/[[\]\\]/g, "\\$&")}](${url.replaceAll("(", "%28").replaceAll(")", "%29")})`,
};

export const isCopyCommand = (command) => command in formats;

export async function copyTab(command, tab) {
  await navigator.clipboard.writeText(formats[command](tab));
  const { windowId } = tab;
  await browser.action.setBadgeText({ windowId, text: "✓" });
  setTimeout(() => browser.action.setBadgeText({ windowId, text: null }), CONFIRMATION_TIME);
}
