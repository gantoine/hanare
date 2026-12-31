import os
import time
import unittest

from marionette import Firefox
from pages import serve

ACTION = "zen-workspaces_firefox-zen_local-BAP"
EXPAND = "pageAction-urlbar-zen-workspaces_firefox-zen_local"


class TabsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def setUp(self):
        self.firefox = Firefox(preferences={"network.proxy.type": 0})
        self.addCleanup(self.firefox.cleanup)
        self.firefox.start()
        time.sleep(1.5)

    def url(self, path, host="localhost"):
        return f"http://{host}:{self.server.server_port}{path}"

    def open(self, path, host="localhost", pinned=False):
        self.firefox.chrome(
            """
            const tab = gBrowser.addTrustedTab(args[0]);
            if (args[1]) gBrowser.pinTab(tab);
            gBrowser.selectedTab = tab;
            """, self.url(path, host), pinned)
        time.sleep(1)

    def tabs(self):
        return self.firefox.chrome(
            """
            return gBrowser.tabs.filter(t => !t.pinned && !t.hidden)
              .map(t => t.linkedBrowser.currentURI.pathQueryRef);
            """)

    def selected(self):
        return self.firefox.chrome("return gBrowser.currentURI.spec")

    def title(self):
        return self.firefox.chrome("return document.getElementById(args[0]).getAttribute('label')", ACTION)

    def button(self, selector):
        return self.firefox.chrome(
            """
            const button = document.querySelector(args[0]);
            const box = button.getBoundingClientRect();
            const page = document.getElementById("tabbrowser-tabbox").getBoundingClientRect();
            const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
            const hit = button.contains(document.elementFromPoint(x, y));
            return { x, y, hit, inPage: x > page.x && x < page.right && y > page.y };
            """, selector)

    def click_link(self, page, link):
        self.firefox.enter_tab(page)
        self.firefox.page("document.getElementById(arguments[0]).click()", link)
        time.sleep(1.2)

    def popup(self, *selectors):
        self.firefox.open_popup()
        for selector in selectors:
            self.firefox.page("document.querySelector(arguments[0]).click()", selector)
            time.sleep(0.6)

    def close_popup(self):
        self.firefox.chrome(
            """
            for (const tab of gBrowser.tabs) {
              if (tab.linkedBrowser.currentURI.spec.endsWith("popup.html")) gBrowser.removeTab(tab);
            }
            """)
        time.sleep(0.5)

    def test_previews_from_pinned_tabs(self):
        self.open("/pinned", pinned=True)
        self.click_link("/pinned", "same-site")
        self.assertNotIn("preview", self.title())
        self.click_link("/same", "other-site")
        self.assertIn(" · preview", self.title())
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/preview.png")
        close = self.button(".tabbrowser-tab[selected] .tab-close-button")
        expand = self.button(f"#{EXPAND}")
        for button in (close, expand):
            self.assertTrue(button["hit"] and button["inPage"], button)
        self.firefox.click("chrome", close["x"], close["y"])
        time.sleep(1)
        self.assertEqual(self.selected(), self.url("/same"))
        self.assertNotIn("/other", self.tabs())
        self.click_link("/same", "other-site")
        self.firefox.click("chrome", expand["x"], expand["y"])
        time.sleep(1)
        self.assertNotIn("preview", self.title())
        self.assertEqual(self.selected(), self.url("/other", "127.0.0.1"))

    def test_links_in_ordinary_tabs_have_no_preview(self):
        self.open("/ordinary")
        self.firefox.enter_tab("/ordinary")
        self.firefox.page("window.open('/opened')")
        time.sleep(1)
        self.assertNotIn("preview", self.title())

    def test_clearing_keeps_pinned_grouped_and_other_spaces(self):
        self.open("/elsewhere")
        self.open("/pinned", pinned=True)
        self.popup("#new-workspace")
        self.close_popup()
        for path in ("/first", "/grouped", "/second"):
            self.open(path)
        self.firefox.chrome(
            """
            const tab = gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith("/grouped"));
            gBrowser.addTabGroup([tab], { label: "folder" });
            """)
        self.popup("#clear")
        time.sleep(1)
        remaining = self.firefox.chrome("return gBrowser.tabs.map(t => t.linkedBrowser.currentURI.spec)")
        paths = [url.rsplit("/", 1)[-1] for url in remaining if "localhost" in url]
        self.assertEqual(sorted(paths), ["elsewhere", "grouped", "pinned"])

    def test_routing_moves_new_tabs_only(self):
        self.open("/before", "127.0.0.1")
        self.popup("#new-workspace", "#back", "#change-sites")
        for site in ("not a site", "127.0.0.1/routed"):
            self.firefox.page(
                """
                document.getElementById("site").value = arguments[0];
                document.getElementById("add-site").requestSubmit();
                """, site)
            time.sleep(0.5)
        self.assertEqual(
            self.firefox.page("return [...document.querySelectorAll('.site')].map(s => s.textContent)"),
            ["127.0.0.1/routed"])
        self.close_popup()
        self.firefox.chrome(
            "gBrowser.selectedTab = gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith('/before'))")
        time.sleep(1)
        self.assertIn("Main", self.title())
        self.firefox.chrome(
            "gBrowser.selectedBrowser.fixupAndLoadURIString(args[0], { triggeringPrincipal: "
            "Services.scriptSecurityManager.getSystemPrincipal() })", self.url("/routed", "127.0.0.1"))
        time.sleep(1)
        self.assertIn("Main", self.title())
        self.open("/unrelated", "127.0.0.1")
        self.assertIn("Main", self.title())
        self.open("/routed/deeper", "127.0.0.1")
        self.assertIn("New Space", self.title())
        self.assertEqual(self.selected(), self.url("/routed/deeper", "127.0.0.1"))

    def press_shortcut(self, letter):
        self.firefox.chrome(
            """
            const tip = Cc["@mozilla.org/text-input-processor;1"].createInstance(Ci.nsITextInputProcessor);
            tip.beginInputTransactionForTests(window);
            const keys = ["Control", "Shift"].map(key => new KeyboardEvent("", { key, code: key + "Left" }));
            keys.forEach(key => tip.keydown(key));
            const shortcut = new KeyboardEvent("", {
              key: args[0], code: "Key" + args[0], keyCode: args[0].charCodeAt(0),
            });
            tip.keydown(shortcut);
            tip.keyup(shortcut);
            keys.reverse().forEach(key => tip.keyup(key));
            """, letter)
        time.sleep(1)

    def clipboard(self):
        return self.firefox.chrome(
            """
            const data = Cc["@mozilla.org/widget/transferable;1"].createInstance(Ci.nsITransferable);
            data.init(null);
            data.addDataFlavor("text/plain");
            Services.clipboard.getData(data, Services.clipboard.kGlobalClipboard);
            const value = {};
            data.getTransferData("text/plain", value);
            return value.value.QueryInterface(Ci.nsISupportsString).data;
            """)

    def test_copying_the_address(self):
        self.open("/copy_(me)")
        self.press_shortcut("C")
        self.assertEqual(self.clipboard(), self.url("/copy_(me)"))
        self.press_shortcut("M")
        self.assertEqual(self.clipboard(), f"[/copy_(me)]({self.url('/copy_%28me%29')})")

    def test_new_tab_shows_a_centered_address_bar(self):
        measure = """
            const bar = document.getElementById("urlbar").getBoundingClientRect();
            const page = document.getElementById("tabbrowser-tabbox").getBoundingClientRect();
            return [bar.y, Math.abs(bar.x + bar.width / 2 - page.x - page.width / 2), page.y,
                    document.activeElement.id];
        """
        self.open("/page")
        toolbar = self.firefox.chrome(measure)
        self.firefox.chrome("BrowserCommands.openTab()")
        time.sleep(1)
        y, distance, page_top, focused = self.firefox.chrome(measure)
        self.assertGreater(y, 150)
        self.assertLess(distance, 8)
        self.assertEqual(page_top, toolbar[2])
        self.assertEqual(focused, "urlbar-input")
        self.firefox.chrome("gURLBar.value = args[0]; gURLBar.handleCommand()", self.url("/typed"))
        time.sleep(1.2)
        self.assertLess(self.firefox.chrome(measure)[0], 40)

    def test_address_bar_floats_only_while_in_use(self):
        measure = """
            const bar = document.getElementById("urlbar");
            const box = bar.getBoundingClientRect();
            const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
            return [box.y, bar.contains(hit)];
        """
        self.firefox.chrome("Services.prefs.setBoolPref('zenfox.urlbar.floating', true)")
        self.open("/page")
        self.assertLess(self.firefox.chrome(measure)[0], 40)
        self.firefox.chrome("gURLBar.focus()")
        time.sleep(0.6)
        y, hit = self.firefox.chrome(measure)
        self.assertGreater(y, 150)
        self.assertTrue(hit)
        self.firefox.chrome("gBrowser.selectedBrowser.focus()")
        time.sleep(0.6)
        self.assertLess(self.firefox.chrome(measure)[0], 40)

    def test_resetting_a_pinned_tab(self):
        self.open("/start")
        self.firefox.chrome("gBrowser.pinTab(gBrowser.selectedTab)")
        time.sleep(0.6)
        self.click_link("/start", "same-site")
        self.assertEqual(self.selected(), self.url("/same"))
        items = self.firefox.chrome(
            """
            const menu = document.getElementById("tabContextMenu");
            const shown = new Promise(resolve => menu.addEventListener("popupshown", resolve, { once: true }));
            menu.openPopup(gBrowser.selectedTab, { position: "after_start" });
            await shown;
            await new Promise(resolve => setTimeout(resolve, 800));
            const items = [...menu.querySelectorAll("menuitem, menu")].filter(item => !item.hidden);
            const reset = items.find(item => item.label === "Reset Pinned Tab");
            const labels = items.map(item => item.label);
            const submenu = reset.closest("menu");
            const opened = new Promise(resolve => submenu.addEventListener("popupshown", resolve, { once: true }));
            submenu.openMenu(true);
            await opened;
            submenu.menupopup.activateItem(reset);
            return labels;
            """)
        time.sleep(1.2)
        self.assertIn("Reset Pinned Tab", items)
        self.assertNotIn("Move to Space", items)
        self.assertEqual(self.selected(), self.url("/start"))


if __name__ == "__main__":
    unittest.main()
