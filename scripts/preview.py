#!/usr/bin/env python3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from marionette import Firefox

Firefox(profile=ROOT / ".dev-profile", headless=False).start()
print("Firefox is running with a separate profile in .dev-profile. Quit it as usual when you're done.")
