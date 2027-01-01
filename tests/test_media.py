import functools
import http.server
import json
import math
import os
import shutil
import struct
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path

from marionette import ROOT, Firefox

NEARLY_SILENT = 30
RATE = 8000
SECONDS = 90
PLAYER = """
<!doctype html><title>{title}</title>
<video src="tone.wav" autoplay loop></video>
<button class="ytp-next-button" onclick="document.title = 'Next track'">Next</button>
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class MediaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(tempfile.mkdtemp(prefix="firefox-zen-media-"))
        cls.addClassCleanup(shutil.rmtree, folder, ignore_errors=True)
        site = folder / "site"
        site.mkdir()
        for name in ("controlled", "basic"):
            (site / f"{name}.html").write_text(PLAYER.format(title=name))
        with wave.open(str(site / "tone.wav"), "wb") as tone:
            tone.setparams((1, 2, RATE, 0, "NONE", ""))
            tone.writeframes(b"".join(
                struct.pack("<h", round(NEARLY_SILENT * math.sin(i * 0.35)))
                for i in range(RATE * SECONDS)))
        extension = folder / "extension"
        shutil.copytree(ROOT / "extension", extension)
        manifest = json.loads((extension / "manifest.json").read_text())
        manifest["content_scripts"][0]["matches"].append("http://localhost/*")
        (extension / "manifest.json").write_text(json.dumps(manifest))

        cls.server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(site)))
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

        cls.firefox = Firefox(
            extension=extension,
            preferences={"media.autoplay.default": 0, "media.autoplay.block-webaudio": False,
                         "media.block-autoplay-until-in-foreground": False,
                         "network.proxy.type": 0})
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1)
        cls.open("localhost", "controlled")
        cls.wait_for(lambda: len(cls.cards()) == 1)

    @classmethod
    def open(cls, host, name):
        cls.firefox.chrome(
            """
            gBrowser.addTab(args[0], {
              triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal(),
            });
            """, f"http://{host}:{cls.server.server_port}/{name}.html")

    @classmethod
    def label(cls):
        return cls.firefox.chrome(
            """
            return [...document.querySelectorAll("#nav-bar toolbarbutton")]
              .map(button => button.getAttribute("label") ?? "")
              .find(label => label.startsWith("Space: "));
            """)

    @classmethod
    def cards(cls):
        label = cls.label()
        return range(int(label.split(" · ")[1].split()[0])) if " · " in label else range(0)

    @staticmethod
    def wait_for(condition, timeout=10):
        deadline = time.time() + timeout
        while not condition():
            if time.time() > deadline:
                raise AssertionError("Timed out")
            time.sleep(0.2)

    def media(self, script):
        self.firefox.enter_tab("controlled.html")
        return self.firefox.page(f"const media = document.querySelector('video'); {script}")

    def click_card(self, x, bottom):
        box = self.firefox.chrome(
            """
            const box = document.getElementById("sidebar-box").getBoundingClientRect();
            return [box.left, box.right, box.top];
            """)
        edge = box[1] + x if x < 0 else box[0] + x
        self.firefox.click("chrome", edge, box[2] + 104 - bottom)
        time.sleep(0.4)

    def middle(self):
        return self.firefox.chrome(
            "return document.getElementById('sidebar-box').getBoundingClientRect().width / 2")

    def test_1_play_pause_seek_and_next(self):
        self.assertFalse(self.media("return media.paused"))
        self.click_card(self.middle(), 19)
        self.assertTrue(self.media("return media.paused"))
        self.click_card(self.middle(), 19)
        self.assertFalse(self.media("return media.paused"))
        self.click_card(self.middle(), 56)
        self.assertGreater(self.media("return media.currentTime"), 25)
        self.click_card(self.middle() + 45, 19)
        self.assertEqual(self.media("return document.title"), "Next track")

    def test_2_tab_list_makes_room(self):
        bottoms = self.firefox.chrome(
            """
            return [document.getElementById("vertical-tabs").getBoundingClientRect().bottom,
                    document.getElementById("sidebar-box").getBoundingClientRect().top];
            """)
        self.assertLessEqual(bottoms[0], bottoms[1] + 1)

    def test_2b_space_for_cards_goes_away_with_the_strip(self):
        margin = "return getComputedStyle(document.getElementById('vertical-tabs')).marginBlockEnd"
        self.assertEqual(self.firefox.chrome(margin), "112px")
        panel = self.firefox.chrome(
            "const panel = SidebarController.currentID; SidebarController.hide(); return panel")
        time.sleep(0.5)
        self.assertEqual(self.firefox.chrome(margin), "0px")
        self.firefox.chrome("await SidebarController.show(args[0])", panel)
        self.wait_for(lambda: len(self.cards()) == 1)
        time.sleep(1)

    def test_3_other_sites_get_a_basic_card(self):
        self.open("127.0.0.1", "basic")
        self.wait_for(lambda: len(self.cards()) == 2)
        time.sleep(0.5)

    def test_4_active_tab_has_no_card(self):
        self.firefox.chrome(
            "gBrowser.selectedTab = gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith('basic.html'))")
        self.wait_for(lambda: len(self.cards()) == 1)

    def test_5_closing_the_card_pauses_and_hides_it(self):
        self.click_card(-27, 104 - 18)
        self.wait_for(lambda: len(self.cards()) == 0)
        self.assertTrue(self.media("return media.paused"))

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/media_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
