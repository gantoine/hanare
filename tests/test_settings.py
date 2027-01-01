import os
import time
import unittest

from marionette import Firefox

MENU = "zen-workspaces_firefox-zen_local-BAP"


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.firefox = Firefox(preferences={"ui.systemUsesDarkTheme": 1})
        self.addCleanup(self.firefox.cleanup)
        self.firefox.start()
        time.sleep(1.5)

    def add(self, *names):
        self.firefox.chrome(
            """
            for (const name of args[0]) gBrowser.addTrustedTab(`data:text/html,<title>${name}</title>`);
            await new Promise(resolve => setTimeout(resolve, 1000));
            """, names)

    def visit(self, *names):
        for name in names:
            self.firefox.chrome("gBrowser.selectedTab = gBrowser.tabs.find(t => t.label === args[0])", name)
            time.sleep(0.4)

    def rows(self):
        return self.firefox.chrome(
            """
            const shown = [...gBrowser.visibleTabs, ...["tabs-newtab-button", "vertical-tabs-newtab-button"]
              .map(id => document.getElementById(id))].filter(e => e.getBoundingClientRect().height > 0);
            return shown.sort((a, b) => a.getBoundingClientRect().y - b.getBoundingClientRect().y)
              .map(e => e.localName === "tab" ? e.label : "+");
            """)

    def test_menu_opens_the_page(self):
        self.firefox.open_popup()
        self.assertFalse(self.firefox.page("return !!document.getElementById('address-bar')"))
        self.firefox.page("document.getElementById('open-settings').click()")
        time.sleep(1.5)
        self.assertEqual(self.firefox.chrome("return gBrowser.selectedTab.label"), "zenfox Settings")
        self.firefox.enter_tab("settings.html")
        values = self.firefox.page(
            """
            return Object.fromEntries([...document.querySelectorAll("input")]
              .filter(input => input.type === "checkbox" || input.checked)
              .map(input => [input.name, input.type === "checkbox" ? input.checked : input.value]));
            """)
        self.assertEqual(values, {"addressBar": "top", "showNewTabButton": True, "newTabOnTop": False,
                                  "alwaysShowMenuButton": True, "closeToRecentTab": True, "previewPinnedLinks": True})
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/settings.png")

    def test_new_tabs_on_top_and_back(self):
        self.add("alpha", "beta")
        self.assertEqual(self.rows(), ["New Tab", "alpha", "beta", "+"])
        self.firefox.choose_setting("newTabOnTop", True)
        for _ in range(2):
            self.firefox.chrome("BrowserCommands.openTab()")
            time.sleep(1)
            self.assertTrue(self.firefox.chrome("return gBrowser.selectedTab === gBrowser.visibleTabs[0]"))
        self.assertEqual(self.rows(), ["+", "New Tab", "New Tab", "New Tab", "alpha", "beta"])
        x, y = self.firefox.chrome(
            """
            const box = gBrowser.tabs.find(t => t.label === "alpha").getBoundingClientRect();
            return [box.x + box.width / 2, box.y + box.height / 2];
            """)
        self.firefox.click("chrome", x, y)
        time.sleep(0.5)
        self.assertEqual(self.firefox.chrome("return gBrowser.selectedTab.label"), "alpha")
        self.firefox.choose_setting("newTabOnTop", False)
        self.firefox.chrome("BrowserCommands.openTab()")
        time.sleep(1)
        self.assertEqual(self.rows()[-2:], ["New Tab", "+"])

    def test_new_tab_button_can_be_hidden(self):
        self.add("alpha")
        self.firefox.choose_setting("newTabOnTop", True)
        self.firefox.choose_setting("showNewTabButton", False)
        self.assertEqual(self.rows(), ["New Tab", "alpha"])
        self.firefox.chrome("BrowserCommands.openTab()")
        time.sleep(1)
        self.assertEqual(self.rows(), ["New Tab", "alpha", "New Tab"])
        self.firefox.chrome("SidebarController.hide()")
        time.sleep(0.8)
        self.assertEqual(self.rows(), ["New Tab", "alpha", "New Tab", "+"])
        self.firefox.chrome("gBrowser.selectedTab = gBrowser.tabs[0]")
        self.firefox.open_popup()
        self.firefox.page("document.getElementById('open-settings').click()")
        time.sleep(1.2)
        self.firefox.enter_tab("settings.html")
        self.assertTrue(self.firefox.page("return document.querySelector('[name=newTabOnTop]').disabled"))

    def test_closing_choice(self):
        self.add("alpha", "beta", "gamma", "delta")
        self.visit("alpha", "gamma")
        self.firefox.choose_setting("closeToRecentTab", False)
        self.firefox.chrome("gBrowser.removeTab(gBrowser.selectedTab)")
        time.sleep(0.6)
        self.assertEqual(self.firefox.chrome("return gBrowser.selectedTab.label"), "delta")
        self.firefox.choose_setting("closeToRecentTab", True)
        self.visit("alpha", "delta")
        self.firefox.chrome("gBrowser.removeTab(gBrowser.selectedTab)")
        time.sleep(0.6)
        self.assertEqual(self.firefox.chrome("return gBrowser.selectedTab.label"), "alpha")

    def test_dots_on_hover(self):
        opacity = "return Number(getComputedStyle(document.getElementById(args[0]), '::after').opacity)"
        self.assertGreater(self.firefox.chrome(opacity, MENU), 0.5)
        self.firefox.choose_setting("alwaysShowMenuButton", False)
        self.firefox.pointer("chrome", {"type": "pointerMove", "x": 800, "y": 400})
        time.sleep(0.4)
        self.assertEqual(self.firefox.chrome(opacity, MENU), 0)
        x = self.firefox.chrome(
            """
            const box = document.getElementById("sidebar-container").getBoundingClientRect();
            return Math.round(box.x + box.width / 2);
            """)
        self.firefox.pointer("chrome", {"type": "pointerMove", "x": x, "y": 400})
        time.sleep(0.4)
        self.assertGreater(self.firefox.chrome(opacity, MENU), 0.5)
        self.assertFalse(self.firefox.choose_setting("alwaysShowMenuButton", True))

    def test_previews_can_be_turned_off(self):
        open_link = """
            const pinned = gBrowser.tabs.find(t => t.label === "mail");
            gBrowser.selectedTab = pinned;
            await new Promise(resolve => setTimeout(resolve, 400));
            const tab = gBrowser.addTrustedTab("data:text/html,<title>link</title>",
              { openerBrowser: pinned.linkedBrowser, ownerTab: pinned, relatedToCurrent: true });
            gBrowser.selectedTab = tab;
            await new Promise(resolve => setTimeout(resolve, 1000));
            const isPreview = document.getElementById(args[0]).label.includes("preview");
            gBrowser.removeTab(tab);
            return isPreview;
            """
        self.add("mail")
        self.firefox.chrome("gBrowser.pinTab(gBrowser.tabs.find(t => t.label === 'mail'))")
        self.assertTrue(self.firefox.chrome(open_link, MENU))
        self.firefox.choose_setting("previewPinnedLinks", False)
        self.assertFalse(self.firefox.chrome(open_link, MENU))


if __name__ == "__main__":
    unittest.main()
