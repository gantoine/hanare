import os
import time
import unittest

from marionette import Firefox

BUTTON = "zen-workspaces_firefox-zen_local-BAP"


class SpaceMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)

    def button(self):
        return self.firefox.chrome(
            """
            const box = document.getElementById(args[0]).getBoundingClientRect();
            const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
            const hit = document.elementFromPoint(x, y)?.closest("toolbarbutton")?.id === args[0];
            const list = document.getElementById("tabbrowser-arrowscrollbox").getBoundingClientRect();
            return { x, y, hit, offset: y - list.y, right: list.right - x };
            """, BUTTON)

    def assert_on_header(self):
        button = self.button()
        self.assertTrue(button["hit"])
        self.assertAlmostEqual(button["offset"], 16, delta=2)
        self.assertLess(button["right"], 40)
        return button

    def test_1_button_opens_the_menu_from_the_space_name(self):
        button = self.assert_on_header()
        self.firefox.click("chrome", button["x"], button["y"])
        time.sleep(1)
        width, top = self.firefox.chrome(
            """
            const panel = document.getElementById("customizationui-widget-panel");
            const box = panel.getBoundingClientRect();
            const isOpen = panel.state === "open";
            panel.hidePopup();
            return isOpen ? [box.width, box.top] : [0, 0];
            """)
        self.assertGreater(width, 230)
        self.assertGreater(top, button["y"])

    def test_2_button_follows_the_header(self):
        self.firefox.chrome(
            """
            for (let i = 0; i < 30; i++) gBrowser.addTrustedTab("about:blank");
            gBrowser.pinTab(gBrowser.addTrustedTab("about:blank"));
            """)
        time.sleep(1.5)
        self.assert_on_header()

    def test_3_button_returns_to_the_toolbar_when_collapsed(self):
        toggle = "document.getElementById('sidebar-button').click()"
        self.firefox.chrome(toggle)
        time.sleep(1.2)
        collapsed = self.button()
        self.assertTrue(collapsed["hit"])
        self.assertLess(collapsed["y"], 40)
        self.firefox.chrome(toggle)
        time.sleep(1.2)
        self.assert_on_header()

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/space_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
