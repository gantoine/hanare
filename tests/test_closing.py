import time
import unittest

from marionette import Firefox


class ClosingTest(unittest.TestCase):
    def setUp(self):
        self.firefox = Firefox()
        self.addCleanup(self.firefox.cleanup)
        self.firefox.start()
        time.sleep(1.5)
        self.firefox.chrome(
            """
            for (const name of ["alpha", "beta", "gamma", "delta", "epsilon"]) {
              gBrowser.addTrustedTab(`data:text/html,<title>${name}</title>`);
            }
            await new Promise(resolve => setTimeout(resolve, 1000));
            """)

    def visit(self, *names):
        for name in names:
            self.firefox.chrome("gBrowser.selectedTab = gBrowser.tabs.find(t => t.label === args[0])", name)
            time.sleep(0.4)

    def close(self, name=None):
        self.firefox.chrome(
            "gBrowser.removeTab(args[0] ? gBrowser.tabs.find(t => t.label === args[0]) : gBrowser.selectedTab)", name)
        time.sleep(0.5)
        return self.selected()

    def selected(self):
        return self.firefox.chrome("return gBrowser.selectedTab.label")

    def test_closing_goes_back_through_used_tabs(self):
        self.visit("alpha", "delta", "beta", "delta", "gamma")
        self.assertEqual([self.close(), self.close(), self.close()], ["delta", "beta", "alpha"])

    def test_closing_quickly_keeps_the_order(self):
        self.visit("epsilon", "alpha", "delta", "beta")
        seen = self.firefox.chrome(
            """
            const seen = [];
            for (let count = 0; count < 3; count++) {
              gBrowser.removeTab(gBrowser.selectedTab);
              seen.push(gBrowser.selectedTab.label);
            }
            return seen;
            """)
        self.assertEqual(seen, ["delta", "alpha", "epsilon"])

    def test_background_tabs_and_closed_tabs_are_skipped(self):
        self.visit("alpha", "delta", "beta")
        self.firefox.chrome("gBrowser.addTrustedTab('data:text/html,<title>background</title>')")
        time.sleep(0.8)
        self.assertEqual(self.close("delta"), "beta")
        self.assertEqual(self.close(), "alpha")

    def test_pinned_tabs_count_as_used(self):
        self.firefox.chrome("gBrowser.pinTab(gBrowser.tabs.find(t => t.label === 'epsilon'))")
        self.visit("alpha", "epsilon", "beta")
        self.assertEqual(self.close(), "epsilon")

    def test_closing_stays_in_the_space(self):
        self.visit("alpha", "delta")
        self.firefox.open_popup()
        self.firefox.page("document.getElementById('new-workspace').click()")
        time.sleep(1.5)
        self.firefox.chrome("gBrowser.tabs.filter(t => t.pinned).forEach(t => gBrowser.removeTab(t))")
        self.firefox.chrome(
            """
            for (const name of ["one", "two", "three"]) {
              gBrowser.addTrustedTab(`data:text/html,<title>${name}</title>`);
            }
            await new Promise(resolve => setTimeout(resolve, 1000));
            """)
        self.visit("one", "three")
        self.visit("beta")
        time.sleep(1)
        self.visit("three")
        time.sleep(1)
        self.assertEqual(self.close(), "one")
        self.visit("beta")
        time.sleep(1)
        self.assertEqual(self.close(), "delta")


if __name__ == "__main__":
    unittest.main()
