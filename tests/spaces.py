import json
import time
import unittest

from marionette import ADDON_ID, Firefox


class SpacesTestCase(unittest.TestCase):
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

    def state(self):
        state = self.send({"type": "state"})
        names = {w["id"]: w["name"] for w in state["workspaces"]}
        return names[state["activeId"]], {name: id for id, name in names.items()}

    def switch(self, name):
        self.send({"type": "switch", "workspaceId": self.state()[1][name]})

    def add(self, name, icon="symbol:flask"):
        self.send({"type": "add", "details": {"name": name, "icon": icon}})
