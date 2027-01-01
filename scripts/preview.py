#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from marionette import Firefox

HIDE_AUTOMATION_MARKER = """
:root[remotecontrol] {
  #remote-control-box {
    display: none !important;
  }

  .urlbar-background {
    background-image: none !important;
  }
}
"""

PROFILE = ROOT / ".dev-profile"


def is_open(profile):
    return subprocess.run(["lsof", "--", str(profile / ".parentlock")], capture_output=True, check=False).returncode == 0


if is_open(PROFILE):
    sys.exit("The preview is already open. Quit it with Cmd+Q, then run this again.")

NEW_TAB_DEFAULTS = {
    "browser.newtabpage.enabled": True,
    "browser.newtabpage.activity-stream.testing.shouldInitializeFeeds": True,
    "browser.startup.homepage": "about:home",
}

firefox = Firefox(profile=PROFILE, headless=False, preferences=NEW_TAB_DEFAULTS)
with (firefox.profile / "chrome" / "userChrome.css").open("a") as styles:
    styles.write(HIDE_AUTOMATION_MARKER)
firefox.start()
print("Firefox is running with a separate profile in .dev-profile. Quit it as usual when you're done.")
