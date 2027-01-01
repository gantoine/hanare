import os
import time
import unittest

from marionette import ADDON_ID, Firefox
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

    def test_new_tab_keeps_the_firefox_page_and_toolbar(self):
        measure = """
            const bar = document.getElementById("urlbar").getBoundingClientRect();
            const page = getComputedStyle(gBrowser.selectedBrowser).opacity;
            return [gBrowser.currentURI.spec, bar.y < 40, page];
        """
        self.firefox.chrome("BrowserCommands.openTab()")
        time.sleep(1)
        self.assertEqual(self.firefox.chrome(measure), ["about:newtab", True, "1"])
        self.firefox.chrome("gURLBar.focus(); gURLBar.search('a')")
        time.sleep(1)
        self.assertTrue(self.firefox.chrome(measure)[1])
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/newtab.png")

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

    def stored_spaces(self):
        self.firefox.page(
            "window.saved = null; browser.storage.local.get().then(all => window.saved = all)")
        time.sleep(0.3)
        return self.firefox.page("return window.saved.workspaces")

    def test_pinning_a_preview_ends_it(self):
        self.open("/pinned", pinned=True)
        self.click_link("/pinned", "other-site")
        self.assertIn(" · preview", self.title())
        self.firefox.chrome("gBrowser.pinTab(gBrowser.selectedTab)")
        time.sleep(1)
        self.assertNotIn("preview", self.title())

    def test_links_to_the_same_site_have_no_preview(self):
        self.open("/pinned", pinned=True)
        self.firefox.enter_tab("/pinned")
        self.firefox.page(
            "const link = document.getElementById('same-site'); link.target = '_blank'; link.click()")
        time.sleep(1.2)
        self.assertEqual(self.selected(), self.url("/same"))
        self.assertNotIn("preview", self.title())

    def test_preview_fills_the_screen_in_fullscreen(self):
        self.open("/pinned", pinned=True)
        self.click_link("/pinned", "other-site")
        margin = "return getComputedStyle(gBrowser.selectedBrowser.closest('.browserContainer')).marginLeft"
        self.assertEqual(self.firefox.chrome(margin), "64px")
        self.firefox.chrome("document.documentElement.setAttribute('inDOMFullscreen', 'true')")
        self.assertEqual(self.firefox.chrome(margin), "0px")

    def test_pinned_page_survives_reopening_and_moving(self):
        self.open("/start")
        self.firefox.chrome("gBrowser.pinTab(gBrowser.selectedTab)")
        time.sleep(0.6)
        self.click_link("/start", "same-site")
        reopened = self.firefox.chrome(
            """
            gBrowser.removeTab(gBrowser.selectedTab);
            await new Promise(resolve => setTimeout(resolve, 800));
            SessionStore.undoCloseTab(window, 0);
            await new Promise(resolve => setTimeout(resolve, 2000));
            const tab = gBrowser.tabs.find(t => t.pinned);
            return JSON.parse(SessionStore.getCustomTabValue(tab, `extension:${args[0]}:savedUrl`));
            """, ADDON_ID)
        self.assertEqual(reopened, self.url("/start"))
        moved = self.firefox.chrome(
            """
            const other = OpenBrowserWindow();
            await new Promise(resolve => setTimeout(resolve, 2500));
            other.gBrowser.adoptTab(gBrowser.tabs.find(t => t.pinned), { tabIndex: 0 });
            await new Promise(resolve => setTimeout(resolve, 2000));
            const tab = other.gBrowser.tabs.find(t => t.pinned);
            const saved = other.SessionStore.getCustomTabValue(tab, `extension:${args[0]}:savedUrl`);
            other.close();
            return JSON.parse(saved);
            """, ADDON_ID)
        self.assertEqual(moved, self.url("/start"))

    def test_menu_shows_an_ampersand_in_a_space_name(self):
        self.popup("#change-theme")
        self.firefox.page(
            """
            const input = document.getElementById("name");
            input.value = "R&D";
            input.dispatchEvent(new Event("input"));
            """)
        time.sleep(0.8)
        self.close_popup()
        self.open("/page")
        labels = self.firefox.chrome(
            """
            const menu = document.getElementById("tabContextMenu");
            const shown = new Promise(resolve => menu.addEventListener("popupshown", resolve, { once: true }));
            menu.openPopup(gBrowser.selectedTab, { position: "after_start" });
            await shown;
            await new Promise(resolve => setTimeout(resolve, 800));
            const labels = [...menu.querySelectorAll("menuitem")].map(item => item.label);
            menu.hidePopup();
            return labels;
            """)
        self.assertIn("R&D", labels)

    def test_routing_keeps_the_path_on_localhost(self):
        self.popup("#change-sites")
        self.firefox.page(
            """
            document.getElementById("site").value = "localhost/app";
            document.getElementById("add-site").requestSubmit();
            """)
        time.sleep(0.8)
        self.assertEqual(self.stored_spaces()[0]["sites"], ["localhost/app"])

    def test_deleting_a_space_right_after_creating_it(self):
        self.firefox.chrome("gBrowser.pinTab(gBrowser.addTrustedTab('about:blank'))")
        self.popup("#new-workspace", "#remove")
        self.firefox.open_popup()
        self.assertEqual([space["name"] for space in self.stored_spaces()], ["Main"])

    def test_closing_the_menu_keeps_the_last_theme_change(self):
        self.popup("#change-theme")
        self.firefox.page(
            """
            const slider = document.getElementById("opacity");
            for (const value of [0.4, 0.5, 0.7]) {
              slider.value = value;
              slider.dispatchEvent(new Event("input"));
            }
            location.reload();
            """)
        time.sleep(2)
        self.firefox.enter_tab("popup.html")
        self.assertEqual(self.stored_spaces()[0]["theme"]["opacity"], 0.7)

    def test_restart_returns_to_the_last_used_tab_of_each_space(self):
        for path in ("/first", "/second", "/third"):
            self.open(path)
        self.firefox.chrome(
            "gBrowser.selectedTab = gBrowser.tabs.find(t => t.linkedBrowser.currentURI.spec.endsWith('/second'))")
        time.sleep(0.8)
        self.popup("#new-workspace")
        self.close_popup()
        for path in ("/other-first", "/other-second"):
            self.open(path)
        self.firefox.stop()
        self.firefox.start()
        time.sleep(3)
        self.assertIn("New Space", self.title())
        self.firefox.chrome(
            """
            [...document.querySelectorAll("keyset[id^=ext-keyset] key")]
              .find(key => key.getAttribute("keycode") == "VK_1").doCommand();
            """)
        time.sleep(1.5)
        self.assertIn("Main", self.title())
        self.assertEqual(self.selected(), self.url("/second"))

    def test_enabling_the_extension_again_restores_the_space(self):
        self.open("/main")
        self.popup("#new-workspace")
        self.close_popup()
        self.open("/other")
        before = self.title()
        self.firefox.chrome(
            """
            const { AddonManager } = ChromeUtils.importESModule("resource://gre/modules/AddonManager.sys.mjs");
            const addon = await AddonManager.getAddonByID(args[0]);
            await addon.disable();
            await new Promise(resolve => setTimeout(resolve, 1000));
            await addon.enable();
            await new Promise(resolve => setTimeout(resolve, 2500));
            """, ADDON_ID)
        self.assertNotIn("/main", self.tabs())
        self.assertEqual(self.title(), before)


if __name__ == "__main__":
    unittest.main()
