import os
import time
import unittest

from marionette import Firefox

BUTTON = "hanare_gantoine_com-BAP"


class SpaceMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)

    def find(self, place):
        return self.firefox.chrome(
            """
            const button = document.getElementById(args[0]);
            const list = document.getElementById("tabbrowser-arrowscrollbox").getBoundingClientRect();
            const box = button.getBoundingClientRect();
            const [x, y] = args[1] === "sidebar"
              ? [list.right - 23, list.y + 16]
              : [box.x + box.width / 2, box.y + box.height / 2];
            return [x, y, button.contains(document.elementFromPoint(x, y)), box.width];
            """, BUTTON, place)

    def assert_opens_from(self, place):
        x, y, hit, width = self.find(place)
        self.assertTrue(hit, place)
        self.assertGreater(width, 20)
        self.firefox.click("chrome", x, y)
        time.sleep(1)
        panel_width, top, left = self.firefox.chrome(
            """
            const panel = document.getElementById("customizationui-widget-panel");
            const box = panel.getBoundingClientRect();
            const isOpen = panel.state === "open";
            panel.hidePopup();
            return isOpen ? [box.width, box.top, box.left] : [0, 0, 0];
            """)
        self.assertGreater(panel_width, 230, place)
        self.assertGreater(top, 20)
        self.assertLess(abs(left + panel_width / 2 - x), 260, place)
        time.sleep(0.5)

    def test_1_button_shows_only_next_to_the_space_name(self):
        button, sidebar = self.find("toolbar"), self.find("sidebar")
        self.assertLess(abs(button[0] - sidebar[0]), 20)
        self.assertLess(abs(button[1] - sidebar[1]), 20)
        self.assert_opens_from("sidebar")

    def test_2_dots_follow_the_header(self):
        self.firefox.chrome(
            """
            for (let i = 0; i < 30; i++) gBrowser.addTrustedTab("about:blank");
            gBrowser.pinTab(gBrowser.addTrustedTab("about:blank"));
            """)
        time.sleep(1.5)
        self.assert_opens_from("sidebar")

    def test_3_toolbar_button_stays_when_collapsed(self):
        toggle = "document.getElementById('sidebar-button').click()"
        self.firefox.chrome(toggle)
        time.sleep(1.2)
        self.assertLess(self.find("toolbar")[1], 40)
        self.assert_opens_from("toolbar")
        self.assertFalse(self.find("sidebar")[2])
        self.firefox.chrome(toggle)
        time.sleep(1.2)
        self.assert_opens_from("sidebar")

    def test_4_space_name_stays_off_the_toolbar_without_the_styling(self):
        first_row, toolbar = self.firefox.chrome("""
            const url = getComputedStyle(document.documentElement).getPropertyValue("--lwt-header-image");
            const image = document.createElementNS("http://www.w3.org/1999/xhtml", "img");
            image.src = url.trim().slice("url(".length, -1).replace(/\\\\(.)/g, "$1");
            await image.decode();
            const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
            canvas.width = image.naturalWidth;
            canvas.height = image.naturalHeight;
            const context = canvas.getContext("2d");
            context.drawImage(image, 0, 0);
            const { data } = context.getImageData(0, 0, canvas.width, canvas.height);
            const firstPixel = data.findIndex((value, index) => index % 4 == 3 && value);
            const row = firstPixel < 0 ? -1 : Math.floor(firstPixel / 4 / canvas.width);
            return [row, gNavToolbox.getBoundingClientRect().height];
        """)
        self.assertGreater(first_row, toolbar * 3)

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/space_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
