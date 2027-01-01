import time
import unittest

from marionette import Firefox

WALLPAPER = "browser.newtabpage.activity-stream.newtabWallpapers"


class NewTabTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox(preferences={
            # Marionette replaces the new tab page with a blank one unless this is off.
            "remote.prefs.recommended": False,
            "termsofuse.bypassNotification": True,
            "browser.newtabpage.activity-stream.feeds.section.topstories": False,
        })
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        cls.firefox.chrome("BrowserCommands.openTab()")
        time.sleep(3)

    def read(self, expression):
        return self.firefox.chrome(
            """
            const { messageManager } = gBrowser.selectedBrowser;
            const script = `sendAsyncMessage("test:read", ${args[0]});`;
            return await new Promise((resolve) => {
              const listen = ({ data }) => {
                messageManager.removeMessageListener("test:read", listen);
                resolve(data);
              };
              messageManager.addMessageListener("test:read", listen);
              messageManager.loadFrameScript(`data:,${encodeURIComponent(script)}`, false);
            });
            """, expression)

    def background(self):
        return self.read("content.getComputedStyle(content.document.body).backgroundImage")

    def test_1_theme_picker_is_hidden(self):
        display = "content.getComputedStyle(content.document.querySelector('.appearance-section')).display"
        self.assertEqual(self.read(display), "none")

    def test_2_background_continues_the_gradient(self):
        window = self.firefox.chrome("return getComputedStyle(document.body).backgroundImage")
        page = self.background()
        self.assertIn("122deg", window)
        self.assertIn("122deg", page)
        start = window.split("122deg, ")[1].split(")")[0]
        self.assertIn(start, page)

    def test_3_wallpaper_replaces_the_gradient(self):
        self.firefox.chrome(
            """
            Services.prefs.setBoolPref(`${args[0]}.user.enabled`, true);
            Services.prefs.setStringPref(`${args[0]}.wallpaper`, "solid-color-picker-#2e8b57");
            """, WALLPAPER)
        time.sleep(1)
        self.assertNotIn("122deg", self.background())
        self.assertIn("rgb(46, 139, 87)", self.background())


if __name__ == "__main__":
    unittest.main()
