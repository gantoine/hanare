const NEXT_BUTTONS = ".ytp-next-button, ytmusic-player-bar .next-button";
const PREVIOUS_BUTTONS = ".ytp-prev-button, ytmusic-player-bar .previous-button";
const CHANNEL = "ytd-watch-metadata ytd-channel-name a, #owner #channel-name a";
const RESTART_THRESHOLD = 3;

const findMedia = () =>
  [...document.querySelectorAll("video")].find((video) => video.played.length > 0);

function readState() {
  const media = findMedia();
  if (!media) {
    return null;
  }
  const metadata = navigator.mediaSession?.metadata;
  return {
    title: metadata?.title || document.title.replace(/ - YouTube( Music)?$/, ""),
    artist: metadata?.artist || document.querySelector(CHANNEL)?.textContent.trim() || "",
    currentTime: media.currentTime,
    duration: Number.isFinite(media.duration) ? media.duration : 0,
    paused: media.paused,
  };
}

function isUsable(button) {
  return button && button.getClientRects().length > 0 && button.ariaDisabled !== "true";
}

const commands = {
  toggle: (media) => (media.paused ? media.play() : media.pause()),
  pause: (media) => media.pause(),
  seek: (media, time) => {
    media.currentTime = time;
  },
  next: () => document.querySelector(NEXT_BUTTONS)?.click(),
  previous: (media) => {
    const button = document.querySelector(PREVIOUS_BUTTONS);
    if (media.currentTime < RESTART_THRESHOLD && isUsable(button)) {
      button.click();
    } else {
      media.currentTime = 0;
    }
  },
};

browser.runtime.onMessage.addListener(async ({ type, command, value }) => {
  if (type === "media-command") {
    const media = findMedia();
    if (media) {
      await commands[command](media, value);
    }
  }
  return readState();
});
