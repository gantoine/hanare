import base64
import os
import time
import unittest
from pathlib import Path

from marionette import Firefox


class MoveMenuTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)
        cls.firefox.open_popup()
        cls.firefox.page("document.getElementById('new-workspace').click()")
        time.sleep(1)
        cls.firefox.chrome("gBrowser.tabs.filter(t => t.pinned).forEach(t => gBrowser.removeTab(t))")
        time.sleep(1)

    def menu(self, choice=None):
        items = self.firefox.chrome(
            """
            const menu = document.getElementById("tabContextMenu");
            const opened = popup => new Promise(r => popup.addEventListener("popupshown", r, { once: true }));
            const isShown = opened(menu);
            menu.openPopup(gBrowser.selectedTab, { position: "after_start" });
            await isShown;
            await new Promise(resolve => setTimeout(resolve, 800));
            const move = [...menu.children].find(i => i.label === "Move to Space" && !i.hidden);
            const isOpen = opened(move.menupopup);
            move.openMenu(true);
            await isOpen;
            const items = [...move.menupopup.children];
            const result = [];
            for (const item of items) {
              const image = new Image();
              image.src = decodeURI(item.getAttribute("image"));
              await image.decode();
              result.push({ label: item.label, disabled: item.disabled, size: image.naturalWidth, image: image.src });
            }
            if (args[0]) move.menupopup.activateItem(items.find(i => i.label === args[0]));
            else menu.hidePopup();
            return result;
            """, choice)
        time.sleep(1.2)
        return items

    def disabled(self, items):
        return {item["label"]: item["disabled"] for item in items}

    def test_1_spaces_have_their_own_icons(self):
        items = self.menu()
        self.assertEqual([item["label"] for item in items], ["Main", "New Space"])
        self.assertEqual([item["size"] for item in items], [32, 32])
        self.assertNotEqual(items[0]["image"], items[1]["image"])
        if directory := os.environ.get("SCREENSHOTS"):
            for item in items:
                data = base64.b64decode(item["image"].split(",")[1])
                Path(directory, f"menu_{item['label']}.png").write_bytes(data)

    def test_2_current_space_is_disabled_and_follows_the_tab(self):
        self.assertEqual(self.disabled(self.menu("Main")), {"Main": False, "New Space": True})
        self.assertEqual(self.disabled(self.menu()), {"Main": True, "New Space": False})

    def test_3_changing_an_icon_updates_the_menu(self):
        before = self.menu()
        self.firefox.open_popup()
        self.firefox.page("document.getElementById('change-theme').click()")
        time.sleep(0.5)
        self.firefox.page("document.querySelector('#symbols [title=\"fish\"]').click()")
        time.sleep(1)
        self.firefox.chrome("gBrowser.tabs.filter(t => t.pinned).forEach(t => gBrowser.removeTab(t))")
        time.sleep(1)
        after = self.menu()
        changed = [a["label"] for a, b in zip(after, before) if a["image"] != b["image"]]
        self.assertEqual(changed, ["Main"])


if __name__ == "__main__":
    unittest.main()
