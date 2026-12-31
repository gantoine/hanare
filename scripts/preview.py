#!/usr/bin/env python3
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

firefox = Firefox(profile=ROOT / ".dev-profile", headless=False)
with (firefox.profile / "chrome" / "userChrome.css").open("a") as styles:
    styles.write(HIDE_AUTOMATION_MARKER)
firefox.start()
print("Firefox is running with a separate profile in .dev-profile. Quit it as usual when you're done.")
