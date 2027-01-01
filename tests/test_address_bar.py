import os
import time
import unittest

from marionette import Firefox
from pages import serve

BUTTONS = ["sidebar-button", "back-button", "forward-button", "reload-button", "unified-extensions-button",
           "PanelUI-menu-button"]
MENU = "zenfox_gantoine_com-BAP"


class AddressBarTest(unittest.TestCase):
    def setUp(self):
        self.firefox = Firefox(preferences={
            "browser.toolbars.bookmarks.visibility": "never",
            "browser.urlbar.suggest.searches": False,
            "network.dns.localDomains": "insecure.test",
        })
        self.addCleanup(self.firefox.cleanup)
        self.firefox.start()
        time.sleep(1.5)
        self.firefox.chrome(
            """
            for (const name of ["mail", "alpha", "beta"]) {
              gBrowser.addTrustedTab(`data:text/html,<title>${name}</title><body style="background:white">${name}`);
            }
            await new Promise(resolve => setTimeout(resolve, 900));
            gBrowser.pinTab(gBrowser.tabs.find(t => t.label === "mail"));
            gBrowser.selectedTab = gBrowser.tabs.find(t => t.label === "beta");
            """)

    def move_bar(self, place):
        return self.firefox.choose_setting("addressBar", place)

    def boxes(self, *ids):
        return self.firefox.chrome(
            """
            return Object.fromEntries(args[0].map(id => {
              const element = document.getElementById(id);
              const box = element.getBoundingClientRect();
              const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
              return [id, { left: box.left, right: box.right, top: box.top, bottom: box.bottom, x, y,
                hit: element.contains(document.elementFromPoint(x, y)) }];
            }));
            """, ids)

    def assert_in_sidebar(self, has_bookmarks=False):
        boxes = self.boxes("sidebar-container", "urlbar", "tabbrowser-tabbox", "pinned-tabs-container", MENU, *BUTTONS)
        sidebar = boxes["sidebar-container"]
        for name in ("urlbar", MENU, *BUTTONS):
            box = boxes[name]
            self.assertTrue(box["hit"], name)
            self.assertGreaterEqual(box["left"], sidebar["left"] - 1, name)
            self.assertLessEqual(box["right"], sidebar["right"] + 1, name)
        for left, right in zip(BUTTONS, BUTTONS[1:]):
            self.assertLessEqual(boxes[left]["right"], boxes[right]["left"] + 1, right)
            self.assertLessEqual(boxes[left]["bottom"], boxes["urlbar"]["top"] + 1, left)
        self.assertLessEqual(boxes["urlbar"]["bottom"], boxes["pinned-tabs-container"]["top"] + 1)
        self.assertEqual(boxes["tabbrowser-tabbox"]["top"], 0)
        page_top = self.firefox.chrome("return gBrowser.selectedBrowser.getBoundingClientRect().top")
        self.assertEqual(page_top, 36 if has_bookmarks else 8)

    def assert_on_top(self):
        boxes = self.boxes("urlbar", "tabbrowser-tabbox", *BUTTONS)
        self.assertGreater(boxes["urlbar"]["right"] - boxes["urlbar"]["left"], 400)
        self.assertGreaterEqual(boxes["tabbrowser-tabbox"]["top"], 38)
        self.assertTrue(all(boxes[name]["hit"] and boxes[name]["y"] < 40 for name in BUTTONS))

    def picture(self, name):
        if directory := os.environ.get("SCREENSHOTS"):
            side = os.environ.get("SIDEBAR", "left")
            self.firefox.screenshot(f"{directory}/address_{side}_{name}.png")

    def test_option_moves_the_bar_and_back(self):
        self.assert_on_top()
        self.assertEqual(self.move_bar("sidebar"), "top")
        self.picture("sidebar")
        self.assert_in_sidebar()
        x, y = self.firefox.chrome(
            """
            const box = gBrowser.tabs.find(t => t.label === "alpha").getBoundingClientRect();
            return [box.x + box.width / 2, box.y + box.height / 2];
            """)
        self.firefox.click("chrome", x, y)
        time.sleep(0.6)
        self.assertEqual(self.firefox.chrome("return gBrowser.selectedTab.label"), "alpha")
        self.assertEqual(self.move_bar("top"), "sidebar")
        self.picture("top")
        self.assert_on_top()

    def test_results_stay_on_screen(self):
        self.move_bar("sidebar")
        self.firefox.chrome("gURLBar.focus(); gURLBar.search('a')")
        time.sleep(1.2)
        self.picture("results")
        left, right, width, is_open, hit = self.firefox.chrome(
            """
            const box = gURLBar.getBoundingClientRect();
            return [box.left, box.right, innerWidth, gURLBar.view.isOpen,
              gURLBar.contains(document.elementFromPoint(box.right - 60, box.top + 60))];
            """)
        self.assertTrue(is_open and hit)
        self.assertGreaterEqual(left, 0)
        self.assertLessEqual(right, width)
        self.assertGreater(right - left, 500)
        self.firefox.chrome("gURLBar.view.close(); gBrowser.selectedBrowser.focus()")
        time.sleep(0.5)
        self.assert_in_sidebar()

    def test_collapsing_and_switching_spaces(self):
        self.move_bar("sidebar")
        collapse = "document.getElementById('sidebar-button').click()"
        self.firefox.chrome(collapse)
        time.sleep(1.2)
        self.picture("collapsed")
        self.assert_on_top()
        self.firefox.chrome(collapse)
        time.sleep(1.2)
        self.assert_in_sidebar()
        self.firefox.open_popup()
        self.firefox.page("document.getElementById('new-workspace').click()")
        time.sleep(1.2)
        self.assert_in_sidebar()

    def test_insecure_pages_keep_their_warning(self):
        server = serve()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        label = """
            const label = document.getElementById("trust-label");
            const box = label.getBoundingClientRect();
            const bar = document.getElementById("urlbar").getBoundingClientRect();
            return [label.value || label.textContent, box.width, box.left >= bar.left && box.right <= bar.right];
            """
        def visit(host):
            self.firefox.chrome(
                "gBrowser.selectedTab = gBrowser.addTrustedTab(args[0])", f"http://{host}:{server.server_address[1]}/")
            time.sleep(2)
            return self.firefox.chrome(label)

        self.move_bar("sidebar")
        self.assertEqual(visit("127.0.0.1")[1], 0)
        text, width, is_inside = visit("insecure.test")
        self.picture("insecure")
        self.assertEqual(text, "Not Secure")
        self.assertGreater(width, 40)
        self.assertTrue(is_inside)
        self.assert_in_sidebar()

    def test_bookmarks_toolbar_sits_above_the_page(self):
        self.move_bar("sidebar")
        self.firefox.chrome("setToolbarVisibility(document.getElementById('PersonalToolbar'), 'always')")
        time.sleep(1)
        self.picture("bookmarks")
        self.assert_in_sidebar(has_bookmarks=True)
        top, bottom, left, page_top, page_left = self.firefox.chrome(
            """
            const bar = document.getElementById("PersonalToolbar").getBoundingClientRect();
            const page = gBrowser.selectedBrowser.getBoundingClientRect();
            return [bar.top, bar.bottom, bar.left, page.top, page.left];
            """)
        self.assertGreaterEqual(top, 0)
        self.assertLessEqual(bottom, page_top + 1)
        self.assertGreaterEqual(left, page_left - 10)

    def test_narrow_sidebar_keeps_every_button(self):
        self.move_bar("sidebar")
        state = self.firefox.chrome(
            """
            const launcher = document.querySelector("sidebar-main");
            SidebarController._state.launcherWidth = 180;
            await new Promise(resolve => setTimeout(resolve, 1200));
            return [document.getElementById("sidebar-container").getBoundingClientRect().width,
              document.getElementById("nav-bar").hasAttribute("overflowing"),
              document.getElementById(args[0]).closest("#nav-bar") !== null];
            """, MENU)
        self.picture("narrow")
        self.assertEqual(state[1:], [False, True], state)
        self.assert_in_sidebar()


if __name__ == "__main__":
    unittest.main()
