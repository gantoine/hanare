import json
import os
import time
import unittest

from marionette import ADDON_ID, Firefox

VISIBLE = """
return gBrowser.tabs.filter(t => !t.hidden && !t.pinned).map(t => t.linkedBrowser.currentURI.spec);
"""


class WorkspacesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        cls.open_control_tab()

    @classmethod
    def open_control_tab(cls):
        cls.firefox.chrome(
            """
            const { extension } = WebExtensionPolicy.getByID(args[0]);
            const url = extension.baseURI.resolve("popup/popup.html");
            let tab = gBrowser.tabs.find(t => t.pinned && t.linkedBrowser.currentURI.spec == url);
            if (!tab) {
              tab = gBrowser.addTab(url, {
                triggeringPrincipal: extension.principal, pinned: true,
              });
            }
            else if (tab.linkedPanel) tab.linkedBrowser.reload();
            """,
            ADDON_ID,
        )
        time.sleep(1.5)

    def send(self, message):
        self.firefox.command("Marionette:SetContext", {"value": "content"})
        try:
            for handle in self.firefox.command("WebDriver:GetWindowHandles", {}):
                self.firefox.command("WebDriver:SwitchToWindow", {"handle": handle, "focus": False})
                url = self.firefox.command("WebDriver:GetCurrentURL", {})["value"]
                if url.endswith("popup/popup.html"):
                    break
            else:
                self.fail("The extension's control tab is missing")
            result = self.firefox.command(
                "WebDriver:ExecuteAsyncScript",
                {"script": """
                    const [json, done] = arguments;
                    const page = window;
                    page.browser.windows.getCurrent().then(w => {
                      const message = page.JSON.parse(json);
                      message.windowId = w.id;
                      return page.browser.runtime.sendMessage(message);
                    }).then(r => done(page.JSON.stringify(r) ?? "null"), e => done("ERROR " + e));
                 """, "args": [json.dumps(message)]},
            )["value"]
        finally:
            self.firefox.command("Marionette:SetContext", {"value": "chrome"})
        self.assertFalse(result.startswith("ERROR"), result)
        time.sleep(0.5)
        return json.loads(result)

    def open_tab(self, name, select=True):
        self.firefox.chrome(
            """
            const tab = gBrowser.addTrustedTab("data:text/html,<title>" + args[0] + "</title>" + args[0]);
            if (args[1]) gBrowser.selectedTab = tab;
            """,
            name, select,
        )
        time.sleep(0.6)

    def visible(self):
        return [url.rsplit(">", 1)[-1] for url in self.firefox.chrome(VISIBLE)]

    def state(self):
        state = self.send({"type": "state"})
        names = {w["id"]: w["name"] for w in state["workspaces"]}
        return names[state["activeId"]], {name: id for id, name in names.items()}

    def switch(self, name):
        self.send({"type": "switch", "workspaceId": self.state()[1][name]})

    def add(self, name, icon="symbol:flask"):
        self.send({"type": "add", "details": {"name": name, "icon": icon}})

    def test_1_new_workspace_hides_other_tabs(self):
        self.open_tab("alpha")
        self.add("Work")
        self.assertEqual(self.state()[0], "Work")
        self.assertNotIn("alpha", self.visible())
        self.open_tab("beta")
        self.assertIn("beta", self.visible())

    def test_2_switching_restores_tabs_and_selection(self):
        self.switch("Main")
        self.assertIn("alpha", self.visible())
        self.assertNotIn("beta", self.visible())
        selected = self.firefox.chrome("return gBrowser.selectedTab.label")
        self.assertEqual(selected, "alpha")

    def test_3_selecting_a_hidden_tab_follows_its_workspace(self):
        self.firefox.chrome("gBrowser.selectedTab = gBrowser.tabs.find(t => t.label == 'beta')")
        time.sleep(0.8)
        self.assertEqual(self.state()[0], "Work")
        self.assertNotIn("alpha", self.visible())

    def test_4_closing_the_last_tab_keeps_the_workspace_and_window(self):
        self.firefox.chrome(
            "for (const t of gBrowser.tabs.filter(t => !t.hidden && !t.pinned)) gBrowser.removeTab(t)"
        )
        time.sleep(1)
        self.assertEqual(self.firefox.chrome("return window.closed"), False)
        self.assertEqual(self.state()[0], "Work")
        self.assertNotIn("alpha", self.visible())
        self.open_tab("beta")

    def test_5_groups_hide_and_return_intact(self):
        self.open_tab("grouped")
        self.firefox.chrome(
            """
            const tab = gBrowser.tabs.find(t => t.label == 'grouped');
            gBrowser.addTabGroup([tab], { label: "folder" });
            """
        )
        labels = """
            return gBrowser.tabGroups.map(g => [g.label, g.tabs.length,
              g.labelElement.getBoundingClientRect().height > 0]);
        """
        time.sleep(0.5)
        self.switch("Main")
        self.assertEqual(self.firefox.chrome(labels), [["folder", 1, False]])
        self.switch("Work")
        self.assertEqual(self.firefox.chrome(labels), [["folder", 1, True]])

    def test_6_split_view_hides_and_returns_intact(self):
        self.open_tab("left")
        self.open_tab("right")
        self.firefox.chrome(
            """
            const pick = label => gBrowser.tabs.find(t => t.label == label);
            gBrowser.addTabSplitView([pick("left"), pick("right")]);
            """
        )
        time.sleep(0.5)
        paired = """
            const pick = label => gBrowser.tabs.find(t => t.label == label);
            return !!pick("left").splitview && pick("left").splitview == pick("right").splitview;
        """
        self.assertTrue(self.firefox.chrome(paired))
        for _ in range(3):
            self.switch("Main")
            self.assertEqual(self.state()[0], "Main")
            self.assertFalse({"left", "right"} & set(self.visible()))
            self.switch("Work")
            self.assertTrue(self.firefox.chrome(paired))
            self.assertTrue({"left", "right"} <= set(self.visible()))

    def test_7_theme_follows_workspace(self):
        background = "return getComputedStyle(document.body).backgroundImage"
        work = self.firefox.chrome(background)
        self.assertIn("linear-gradient", work)
        self.switch("Main")
        self.assertNotEqual(self.firefox.chrome(background), work)
        self.switch("Work")

    def test_7b_shortcut_switches_workspace(self):
        press = """
            const key = [...document.querySelectorAll("keyset[id^=ext-keyset] key")]
              .find(k => k.getAttribute("keycode") == args[0]);
            key.doCommand();
        """
        for keycode, expected in (("VK_1", "Main"), ("VK_RIGHT", "Work")):
            self.assertIsNone(self.firefox.chrome(press, keycode))
            time.sleep(0.8)
            self.assertEqual(self.state()[0], expected)

    def test_7c_sidebar_shows_workspace_name_and_one_new_tab_row(self):
        header, buttons = self.firefox.chrome(
            """
            const strip = document.getElementById("tabbrowser-arrowscrollbox");
            const buttons = ["tabs-newtab-button", "vertical-tabs-newtab-button"]
              .map(id => document.getElementById(id).getBoundingClientRect())
              .filter(box => box.width > 0);
            return [getComputedStyle(strip, "::before").backgroundImage,
              buttons.map(box => box.top - Math.max(...gBrowser.visibleTabs.map(t => t.getBoundingClientRect().bottom)))];
            """
        )
        self.assertIn("url(", header)
        self.assertEqual(len(buttons), 1)
        self.assertTrue(0 <= buttons[0] <= 12, buttons)

    def test_8_restart_keeps_workspaces(self):
        before = self.visible()
        self.firefox.stop()
        self.firefox.start()
        time.sleep(3)
        self.open_control_tab()
        self.assertEqual(self.state()[0], "Work")
        self.assertEqual(self.visible(), before)

    def test_9_deleting_a_workspace_keeps_its_tabs(self):
        self.send({"type": "remove", "workspaceId": self.state()[1]["Work"]})
        name, workspaces = self.state()
        self.assertEqual((name, list(workspaces)), ("Main", ["Main"]))
        self.assertTrue({"alpha", "beta"} <= set(self.visible()))

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
