import os
import time
import unittest

from marionette import Firefox


class PickerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox(preferences={"ui.systemUsesDarkTheme": 1})
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)
        cls.firefox.open_popup()
        cls.firefox.page('document.getElementById("change-theme").click()')
        time.sleep(0.5)

    def press(self, selector):
        self.firefox.page("document.querySelector(arguments[0]).click()", selector)
        time.sleep(0.5)

    def workspaces(self):
        self.firefox.page(
            "window.saved = null; browser.storage.local.get().then(all => window.saved = all)")
        time.sleep(0.2)
        return self.firefox.page("return window.saved.workspaces")

    def workspace(self):
        return self.workspaces()[0]

    def workspace_count(self):
        return len(self.workspaces())

    def theme(self):
        return self.workspace()["theme"]

    def window_color(self):
        return self.firefox.chrome(
            "return getComputedStyle(document.documentElement).getPropertyValue('--lwt-accent-color')")

    def apply_preset(self, page, index):
        self.firefox.page(
            "document.querySelectorAll('.preset-page')[arguments[0]].children[arguments[1]].click()",
            page, index)
        time.sleep(0.6)

    def dots(self):
        return self.firefox.page(
            """
            return [...document.querySelectorAll(".dot")].map(dot => {
              const box = dot.getBoundingClientRect();
              return [box.x + box.width / 2, box.y + box.height / 2];
            });
            """)

    def test_preset_recolors_the_window(self):
        self.apply_preset(2, 0)
        before = self.window_color()
        self.apply_preset(2, 5)
        self.assertNotEqual(self.window_color(), before)
        self.assertEqual(len(self.theme()["colors"]), len(self.dots()))

    def test_colors_are_added_removed_and_rearranged(self):
        self.apply_preset(1, 0)
        while self.theme()["colors"]:
            self.press("#remove-color")
        self.assertTrue(self.firefox.page("return document.getElementById('add-color').disabled"))
        pad = self.firefox.page(
            "const b = document.getElementById('pad').getBoundingClientRect(); return [b.x, b.y]")
        self.firefox.click("content", pad[0] + 230, pad[1] + 150)
        time.sleep(0.5)
        self.assertEqual(len(self.theme()["colors"]), 1)
        self.press("#add-color")
        self.press("#add-color")
        first = self.theme()
        self.assertEqual(len(first["colors"]), 3)
        self.assertTrue(self.firefox.page("return document.getElementById('add-color').disabled"))
        self.press("#change-harmony")
        self.assertNotEqual(self.theme()["algorithm"], first["algorithm"])

    def test_dragging_moves_every_dot_and_stays_inside(self):
        self.apply_preset(1, 1)
        time.sleep(0.5)
        before = self.theme()["colors"]
        x, y = self.dots()[0]
        self.firefox.pointer(
            "content",
            {"type": "pointerMove", "x": round(x), "y": round(y)},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerMove", "x": round(x) - 60, "y": round(y) + 40, "duration": 100},
            {"type": "pointerMove", "x": 900, "y": 700, "duration": 100},
            {"type": "pointerUp", "button": 0},
        )
        time.sleep(0.6)
        after = self.theme()["colors"]
        self.assertEqual(len(after), len(before))
        for old, new in zip(before, after):
            self.assertNotEqual(old["position"], new["position"])
            distance = ((new["position"]["x"] - 171) ** 2 + (new["position"]["y"] - 171) ** 2) ** 0.5
            self.assertLessEqual(distance, 171.01)

    def test_texture_dial_and_strength(self):
        self.firefox.page(
            """
            const slider = document.getElementById("opacity");
            slider.value = 0.8;
            slider.dispatchEvent(new Event("input"));
            """)
        dial, handle = self.firefox.page(
            """
            return ["texture", "texture-handle"].map(id => {
              const box = document.getElementById(id).getBoundingClientRect();
              return [box.x + box.width / 2, box.y + box.height / 2];
            });
            """)
        self.firefox.pointer(
            "content",
            {"type": "pointerMove", "x": round(handle[0]), "y": round(handle[1])},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerMove", "x": round(dial[0]), "y": round(dial[1] + 33), "duration": 100},
            {"type": "pointerUp", "button": 0},
        )
        deadline = time.time() + 5
        while self.theme()["texture"] != 0.5 and time.time() < deadline:
            time.sleep(0.2)
        theme = self.theme()
        self.assertEqual((theme["opacity"], theme["texture"]), (0.8, 0.5))
        time.sleep(0.5)
        image = self.firefox.chrome(
            "return getComputedStyle(document.documentElement).getPropertyValue('--lwt-additional-images')")
        self.assertIn("url(", image)
        self.press("#texture")
        self.assertNotEqual(self.theme()["textureType"], theme["textureType"])

    def test_scheme_follows_the_system_only_when_automatic(self):
        self.apply_preset(1, 0)

        def set_system_dark(is_dark):
            self.firefox.chrome(
                "Services.prefs.setIntPref('ui.systemUsesDarkTheme', args[0])", int(is_dark))
            time.sleep(1.5)
            return self.window_color()

        self.press('#schemes [value="auto"]')
        dark = set_system_dark(True)
        light = set_system_dark(False)
        self.assertNotEqual(dark, light)
        self.assertEqual(set_system_dark(True), dark)
        self.press('#schemes [value="light"]')
        self.assertEqual(self.window_color(), light)
        self.assertEqual(set_system_dark(True), light)
        self.press('#schemes [value="auto"]')

    def test_choosing_an_icon(self):
        self.press("#icon")
        self.press('#symbols [title="fish"]')
        self.assertEqual(self.workspace()["icon"], "symbol:fish")
        self.press("#icon")

    def test_z1_menu_opens_each_editor(self):
        hidden = "return document.getElementById(arguments[0]).hidden"
        self.press("#back")
        self.press("#change-icon")
        self.assertFalse(self.firefox.page(hidden, "icon-view"))
        self.press("#back")
        self.press("#change-theme")
        self.assertFalse(self.firefox.page(hidden, "theme-view"))
        self.press("#back")
        self.press("#change-name")
        self.assertEqual(self.firefox.page("return document.activeElement.id"), "name")
        self.press("#back")
        self.assertTrue(self.firefox.page("return document.getElementById('delete-current').disabled"))

    def test_z2_deleting_takes_two_clicks(self):
        self.press("#new-workspace")
        time.sleep(0.5)
        self.press("#back")
        self.press("#delete-current")
        self.assertEqual(self.workspace_count(), 2)
        self.press("#delete-current")
        time.sleep(0.5)
        self.firefox.open_popup()
        self.assertEqual(self.workspace_count(), 1)

    def test_z3_older_workspaces_are_converted(self):
        self.firefox.page(
            """
            browser.storage.local.set({ workspaces: [
              { id: "old", name: "Old", icon: "🏠", colors: ["#1f3b57", "#3d7a83"] },
              { id: "older", name: "Older", icon: "🧪", colors: ["#1f3b57", "#3d7a83"] },
            ] }).then(() => location.reload());
            """)
        time.sleep(2)
        self.firefox.enter_tab("popup.html")
        self.assertEqual(self.workspace()["icon"], "symbol:star")
        self.assertEqual(len(self.theme()["colors"]), 2)

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/picker_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
