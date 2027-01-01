import os
import time
import unittest

from marionette import Firefox

BUTTON = "tabs-newtab-button"
LONG_LIST_BUTTON = "vertical-tabs-newtab-button"


class TabListTest(unittest.TestCase):
    def setUp(self):
        self.firefox = Firefox()
        self.addCleanup(self.firefox.cleanup)
        self.firefox.start()
        time.sleep(1.5)

    def add(self, *names):
        self.firefox.chrome(
            """
            for (const name of args[0]) gBrowser.addTrustedTab(`data:text/html,<title>${name}</title>`);
            await new Promise(resolve => setTimeout(resolve, 1000));
            """, names)

    def order(self):
        return self.firefox.chrome(
            """
            return gBrowser.tabs.filter(t => !t.hidden && !t.pinned)
              .sort((a, b) => a.getBoundingClientRect().y - b.getBoundingClientRect().y).map(t => t.label);
            """)

    def press_new_tab(self, button=BUTTON):
        x, y, hit = self.firefox.chrome(
            """
            const box = document.getElementById(args[0]).getBoundingClientRect();
            const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
            return [x, y, document.elementFromPoint(x, y)?.closest("toolbarbutton")?.id];
            """, button)
        self.assertEqual(hit, button)
        row, tab = self.firefox.chrome(
            """
            const edges = element => {
              const box = element.getBoundingClientRect();
              return [box.left, box.right, box.height];
            };
            return [document.getElementById(args[0]), gBrowser.visibleTabs[0].querySelector(".tab-background")].map(edges);
            """, button)
        for actual, expected in zip(row, tab):
            self.assertAlmostEqual(actual, expected, delta=1.5)
        self.firefox.click("chrome", x, y)
        time.sleep(1.2)

    def test_new_tabs_open_at_the_end_above_the_row(self):
        self.add("alpha", "beta")
        self.press_new_tab()
        self.assertEqual(self.order(), ["New Tab", "alpha", "beta", "New Tab"])
        gap = self.firefox.chrome(
            """
            return document.getElementById(args[0]).getBoundingClientRect().top
              - gBrowser.tabs.at(-1).getBoundingClientRect().bottom;
            """, BUTTON)
        self.assertTrue(0 <= gap <= 12, gap)
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/short_list.png")

    def click_tab(self, label):
        x, y = self.firefox.chrome(
            """
            const tab = gBrowser.tabs.find(t => t.label === args[0]);
            tab.scrollIntoView({ block: "nearest", behavior: "instant" });
            const box = tab.getBoundingClientRect();
            return [box.x + box.width / 2, box.y + box.height / 2];
            """, label)
        self.firefox.click("chrome", x, y)
        time.sleep(0.6)
        return self.firefox.chrome("return [gBrowser.selectedTab.label, gBrowser.tabs.length]")

    def test_clicking_a_tab_selects_it(self):
        self.add("alpha", "beta")
        self.firefox.chrome("gBrowser.pinTab(gBrowser.addTrustedTab('data:text/html,<title>pinned</title>'))")
        time.sleep(0.8)
        for label in ("alpha", "beta", "New Tab", "pinned", "alpha"):
            self.assertEqual(self.click_tab(label), [label, 4])
        self.firefox.chrome("gBrowser.addTabGroup([gBrowser.tabs.find(t => t.label === 'beta')], { label: 'folder' })")
        time.sleep(0.6)
        for label in ("beta", "alpha"):
            self.assertEqual(self.click_tab(label), [label, 4])
        x, y = self.firefox.chrome(
            """
            const box = gBrowser.tabGroups[0].querySelector(".tab-group-label").getBoundingClientRect();
            return [box.x + box.width / 2, box.y + box.height / 2];
            """)
        self.firefox.click("chrome", x, y)
        time.sleep(0.6)
        self.assertEqual(self.firefox.chrome("return [gBrowser.tabGroups[0].collapsed, gBrowser.tabs.length]"), [True, 4])

    def test_clicking_tabs_in_a_long_list(self):
        self.add(*(f"tab {number}" for number in range(30)))
        for label in ("tab 29", "tab 15", "tab 0"):
            self.assertEqual(self.click_tab(label), [label, 31])

    def test_row_stays_without_the_strip(self):
        self.add("alpha")
        for change in ("SidebarController.show('viewHistorySidebar')", "SidebarController.hide()"):
            self.firefox.chrome(change)
            time.sleep(1)
            count = self.firefox.chrome("return gBrowser.tabs.length")
            self.press_new_tab()
            self.assertEqual(self.firefox.chrome("return gBrowser.tabs.length"), count + 1)

    def test_closing_the_last_tab_leaves_a_new_one(self):
        self.add("alpha")
        self.firefox.chrome("gBrowser.removeTab(gBrowser.tabs[0]); gBrowser.removeTab(gBrowser.tabs[0])")
        time.sleep(1)
        self.assertEqual(self.order(), ["New Tab"])
        self.press_new_tab()
        self.assertEqual(self.order(), ["New Tab", "New Tab"])

    def test_links_still_open_beside_their_page(self):
        self.add("alpha", "beta")
        self.firefox.chrome(
            """
            gBrowser.selectedTab = gBrowser.tabs[1];
            gBrowser.addTrustedTab("data:text/html,<title>link</title>",
              { ownerTab: gBrowser.selectedTab, relatedToCurrent: true });
            """)
        time.sleep(1)
        self.assertEqual(self.order(), ["New Tab", "alpha", "link", "beta"])

    def test_new_tab_row_works_in_a_long_list(self):
        self.add(*(f"tab {number}" for number in range(30)))
        self.firefox.chrome("gBrowser.selectedTab = gBrowser.tabs[0]")
        time.sleep(0.8)
        self.press_new_tab(LONG_LIST_BUTTON)
        self.assertEqual(self.firefox.chrome("return gBrowser.tabs.length"), 32)
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/long_list.png")

    def test_clear_shortcut(self):
        self.add("alpha", "beta")
        self.firefox.chrome(
            """
            const tip = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
            tip.beginInputTransactionForTests(window);
            const keys = ["Meta", "Shift"].map(key => new KeyboardEvent("", { key, code: key + "Left" }));
            keys.forEach(key => tip.keydown(key));
            const letter = new KeyboardEvent("", { key: "K", code: "KeyK", keyCode: 75 });
            tip.keydown(letter);
            tip.keyup(letter);
            keys.reverse().forEach(key => tip.keyup(key));
            """)
        time.sleep(1.5)
        self.assertEqual(self.order(), ["New Tab"])


if __name__ == "__main__":
    unittest.main()
