import os
import time
import unittest

from marionette import Firefox

ACTION = "zen-workspaces_firefox-zen_local-BAP"
ROWS = {"space": 142, "folder": 110, "tab": 68}


class CreateMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)

    def corner(self):
        return self.firefox.chrome(
            """
            const box = document.getElementById("sidebar-box").getBoundingClientRect();
            return [box.right, box.bottom, box.height];
            """)

    def click(self, from_right, from_bottom):
        right, bottom, _ = self.corner()
        self.firefox.click("chrome", right - from_right, bottom - from_bottom)
        time.sleep(0.6)

    def keys(self, *keys):
        self.firefox.chrome(
            """
            const tip = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
            tip.beginInputTransactionForTests(window);
            for (const [key, keyCode] of args[0]) {
              const event = new KeyboardEvent("", { key, code: key, keyCode });
              tip.keydown(event);
              tip.keyup(event);
            }
            """, keys)
        time.sleep(0.6)

    def screenshot(self, name):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/{name}.png")

    def press_plus(self):
        self.click(25, 21)

    def is_open(self):
        return self.corner()[2] > 100

    def open(self):
        self.press_plus()
        self.assertTrue(self.is_open())

    def choose(self, item):
        self.open()
        self.click(80, ROWS[item])
        time.sleep(1.2)
        self.assertFalse(self.is_open())

    def state(self):
        return self.firefox.chrome(
            """
            const button = document.getElementById(args[0]);
            const box = button.getBoundingClientRect();
            const panel = document.getElementById("customizationui-widget-panel");
            return {
              tabs: gBrowser.tabs.filter(t => !t.hidden).length,
              folders: gBrowser.tabGroups.length,
              inFolder: Boolean(gBrowser.selectedTab.group),
              title: button.getAttribute("label"),
              button: [box.x, box.y],
              popup: panel?.state === "open",
              focused: document.activeElement.id,
            };
            """, ACTION)

    def test_1_menu_toggles_and_leaves_the_space_button_alone(self):
        before = self.state()
        self.open()
        self.screenshot("create_menu")
        self.assertEqual(self.state()["button"], before["button"])
        self.assertFalse(self.state()["popup"])
        self.press_plus()
        self.assertFalse(self.is_open())
        self.press_plus()
        self.assertTrue(self.is_open())
        self.click(110, 21)
        self.assertFalse(self.is_open())

    def test_2_menu_closes_when_attention_moves_elsewhere(self):
        elsewhere = {
            "page": "const b = gBrowser.selectedBrowser.getBoundingClientRect(); return [b.x + 300, b.y + 300]",
            "address bar": "const b = gURLBar.inputField.getBoundingClientRect(); return [b.x + 200, b.y + 8]",
            "tab": "const b = gBrowser.selectedTab.getBoundingClientRect(); return [b.x + 60, b.y + 15]",
            "empty sidebar": "const b = gBrowser.selectedTab.getBoundingClientRect(); return [b.x + 60, b.y + 250]",
        }
        for place, script in elsewhere.items():
            with self.subTest(place):
                self.open()
                right, bottom, _ = self.corner()
                self.firefox.pointer(
                    "chrome", {"type": "pointerMove", "x": round(right - 80), "y": round(bottom - 110)})
                self.firefox.click("chrome", *self.firefox.chrome(script))
                time.sleep(1.2)
                self.assertFalse(self.is_open())

    def test_3_keyboard(self):
        folders = self.state()["folders"]
        self.open()
        self.keys(("Escape", 27))
        self.assertFalse(self.is_open())
        self.open()
        self.keys(("ArrowDown", 40), ("ArrowDown", 40), ("Enter", 13))
        time.sleep(1)
        self.assertFalse(self.is_open())
        self.assertEqual(self.state()["folders"], folders + 1)

    def test_3_new_tab(self):
        before = self.state()
        self.choose("tab")
        after = self.state()
        self.assertEqual(after["tabs"], before["tabs"] + 1)
        self.assertEqual(after["folders"], before["folders"])
        self.assertEqual(after["focused"], "urlbar-input")

    def test_4_folder(self):
        before = self.state()
        self.choose("folder")
        after = self.state()
        self.assertEqual(after["folders"], before["folders"] + 1)
        self.assertTrue(after["inFolder"])
        describe = """
            const { group } = gBrowser.selectedTab;
            if (args[0]) group.label = args[0];
            if (args[1]) group.color = args[1];
            const label = group.querySelector(".tab-group-label");
            return [getComputedStyle(label, "::before").content, getComputedStyle(label).fill];
        """
        name, first = self.firefox.chrome(describe, "", "red")
        self.assertEqual(name, '"New Folder"')
        name, second = self.firefox.chrome(describe, "Reading", "cyan")
        self.assertEqual(name, "none")
        self.assertNotEqual(first, second)
        self.screenshot("create_folder")

    def test_5_space_opens_its_settings(self):
        self.choose("space")
        state = self.state()
        self.assertIn("New Space", state["title"])
        self.assertTrue(state["popup"])
        editing = self.firefox.chrome(
            """
            const browser = document.querySelector("#customizationui-widget-panel browser");
            return [browser.getBoundingClientRect().width, browser.getBoundingClientRect().height];
            """)
        self.assertGreater(editing[1], 400)


if __name__ == "__main__":
    unittest.main()
