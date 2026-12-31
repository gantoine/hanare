import time
import unittest

from test_workspaces import WorkspacesTest as Helpers


class UnloadTest(unittest.TestCase):
    setUpClass = classmethod(Helpers.setUpClass.__func__)
    open_control_tab = classmethod(Helpers.open_control_tab.__func__)
    send = Helpers.send
    open_tab = Helpers.open_tab
    state = Helpers.state
    switch = Helpers.switch
    add = Helpers.add

    def loaded(self):
        return self.firefox.chrome(
            """
            return gBrowser.tabs.filter(t => !t.pinned && t.linkedPanel)
              .map(t => t.label).filter(label => ["one", "two", "three"].includes(label)).sort();
            """)

    def test_unloading_other_spaces_then_the_current_one(self):
        self.open_tab("one")
        self.add("Work")
        self.open_tab("two")
        self.open_tab("three")
        self.assertEqual(self.loaded(), ["one", "three", "two"])
        name, ids = self.state()
        self.assertEqual(name, "Work")
        self.send({"type": "unload-others", "workspaceId": ids["Work"]})
        self.assertEqual(self.loaded(), ["three", "two"])
        self.send({"type": "unload", "workspaceId": ids["Work"]})
        time.sleep(0.5)
        self.assertEqual(self.loaded(), [])
        self.assertEqual(self.state()[0], "Work")
        for name in ("two", "three"):
            page = self.firefox.chrome(
                """
                gBrowser.selectedTab = gBrowser.tabs.find(t => t.label == args[0]);
                await new Promise(resolve => setTimeout(resolve, 1000));
                return gBrowser.selectedBrowser.currentURI.spec;
                """, name)
            self.assertTrue(page.endswith(name), page)
        self.switch("Main")
        self.assertIn("one", self.loaded())


del Helpers

if __name__ == "__main__":
    unittest.main()
