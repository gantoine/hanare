import functools
import http.server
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

from marionette import Firefox
from spaces import SpacesTestCase

NEARLY_SILENT = 30
RATE = 8000
SECONDS = 90
ICON, MUTE, DISMISS = 30, -62, -30
PLAYER = """
<!doctype html><title>{title}</title>
<video src="tone.wav" autoplay loop></video>
"""


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


class MediaTest(SpacesTestCase):
    @classmethod
    def setUpClass(cls):
        folder = Path(tempfile.mkdtemp(prefix="firefox-zen-media-"))
        cls.addClassCleanup(shutil.rmtree, folder, ignore_errors=True)
        site = folder / "site"
        site.mkdir()
        for name in ("first", "second"):
            (site / f"{name}.html").write_text(PLAYER.format(title=name))
        with wave.open(str(site / "tone.wav"), "wb") as tone:
            tone.setparams((1, 2, RATE, 0, "NONE", ""))
            tone.writeframes(b"".join(
                struct.pack("<h", round(NEARLY_SILENT * math.sin(i * 0.35)))
                for i in range(RATE * SECONDS)))
        cls.server = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(site)))
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

        cls.firefox = Firefox(
            preferences={"media.autoplay.default": 0, "media.autoplay.block-webaudio": False,
                         "media.block-autoplay-until-in-foreground": False,
                         "network.proxy.type": 0})
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1)
        cls.open_control_tab()
        cls.open("first")
        cls.wait_for(lambda: len(cls.cards()) == 1)

    @classmethod
    def open(cls, name):
        cls.firefox.chrome(
            """
            gBrowser.addTab(args[0], {
              triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal(),
            });
            """, f"http://localhost:{cls.server.server_port}/{name}.html")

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

    def tab(self, name, expression):
        return self.firefox.chrome(
            f"""
            const tab = gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith(args[0] + ".html"));
            return {expression};
            """, name)

    def click_card(self, x):
        box = self.firefox.chrome(
            """
            const box = document.getElementById("sidebar-box").getBoundingClientRect();
            return [box.left, box.right, box.top];
            """)
        self.firefox.click("chrome", box[1] + x if x < 0 else box[0] + x, box[2] + 24)
        time.sleep(0.5)

    def test_1_mute_and_unmute(self):
        self.click_card(MUTE)
        self.assertTrue(self.tab("first", "tab.muted"))
        time.sleep(1.5)
        self.assertEqual(len(self.cards()), 1)
        self.click_card(MUTE)
        self.assertFalse(self.tab("first", "tab.muted"))

    def test_2_tab_list_makes_room(self):
        bottoms = self.firefox.chrome(
            """
            return [document.getElementById("vertical-tabs").getBoundingClientRect().bottom,
                    document.getElementById("sidebar-box").getBoundingClientRect().top];
            """)
        self.assertLessEqual(bottoms[0], bottoms[1] + 1)

    def test_2b_space_for_cards_goes_away_with_the_strip(self):
        margin = "return getComputedStyle(document.getElementById('vertical-tabs')).marginBlockEnd"
        self.assertEqual(self.firefox.chrome(margin), "56px")
        panel = self.firefox.chrome(
            "const panel = SidebarController.currentID; SidebarController.hide(); return panel")
        time.sleep(0.5)
        self.assertEqual(self.firefox.chrome(margin), "0px")
        self.firefox.chrome("await SidebarController.show(args[0])", panel)
        self.wait_for(lambda: len(self.cards()) == 1)
        time.sleep(1)

    def test_3_each_tab_gets_a_card(self):
        self.open("second")
        self.wait_for(lambda: len(self.cards()) == 2)
        time.sleep(0.5)

    def test_4_active_tab_has_no_card(self):
        self.click_card(ICON)
        self.assertTrue(self.tab("first", "tab.selected"))
        self.wait_for(lambda: len(self.cards()) == 1)

    def test_5_tabs_in_other_spaces_have_cards(self):
        self.add("Work")
        self.wait_for(lambda: len(self.cards()) == 2)
        self.assertTrue(self.tab("first", "tab.hidden"))
        self.assertTrue(self.tab("second", "tab.hidden"))

    def test_6_dismissing_hides_the_card_and_keeps_the_sound(self):
        self.click_card(DISMISS)
        self.wait_for(lambda: len(self.cards()) == 1)
        time.sleep(2)
        self.assertEqual(len(self.cards()), 1)
        self.assertTrue(self.tab("first", "tab.soundPlaying"))

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/media_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
