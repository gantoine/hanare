import os
import struct
import time
import unittest
import zlib

from marionette import Firefox

PANEL = "zenfox_gantoine_com-sidebar-action"
BUTTON_PITCH = 32


def decode_png(data):
    width, height, _, color_type = struct.unpack(">IIBB", data[16:26])
    channels = 4 if color_type == 6 else 3
    position, packed = 8, b""
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        if kind == b"IDAT":
            packed += data[position + 8:position + 8 + length]
        position += length + 12
    raw, stride, rows = zlib.decompress(packed), width * channels, []
    previous = bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        method, row = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = row[i - channels] if i >= channels else 0
            b = previous[i]
            c = previous[i - channels] if i >= channels else 0
            if method == 1:
                row[i] = (row[i] + a) & 255
            elif method == 2:
                row[i] = (row[i] + b) & 255
            elif method == 3:
                row[i] = (row[i] + (a + b) // 2) & 255
            elif method == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(row)
        previous = row
    return lambda x, y: tuple(rows[y][x * channels:x * channels + 3])


class StripTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.firefox = Firefox()
        cls.addClassCleanup(cls.firefox.cleanup)
        cls.firefox.start()
        time.sleep(1.5)
        cls.add_workspace("Fish")
        cls.add_workspace("Work")

    @classmethod
    def add_workspace(cls, name):
        cls.firefox.open_popup()
        cls.firefox.page('document.getElementById("new-workspace").click()')
        time.sleep(1)
        cls.firefox.page(
            """
            const input = document.getElementById("name");
            input.value = arguments[0];
            input.dispatchEvent(new Event("input"));
            """,
            name,
        )
        time.sleep(0.8)
        cls.firefox.chrome("gBrowser.tabs.filter(t => t.pinned).forEach(t => gBrowser.removeTab(t))")

    def box(self):
        return self.firefox.chrome(
            """
            const box = document.getElementById("sidebar-box").getBoundingClientRect();
            return [box.x, box.y, box.width, box.height];
            """
        )

    def click(self, position, count=3):
        x, y, width, height = self.box()
        target = x + width / 2 + (position - (count - 1) / 2) * BUTTON_PITCH
        self.firefox.click("chrome", target, y + height - 21)
        time.sleep(1)

    def workspace(self):
        return self.firefox.chrome(
            """
            return [...document.querySelectorAll("#nav-bar toolbarbutton")]
              .map(button => button.getAttribute("label") ?? "")
              .find(label => label.startsWith("Space: "))
              ?.replace("Space: ", "");
            """
        )

    def test_1_strip_opens_beside_the_history_button(self):
        self.assertEqual(self.firefox.chrome("return SidebarController.currentID"), PANEL)
        x, y, width, height = self.box()
        self.assertEqual(height, 37)
        self.assertGreater(width, 180)
        hit = "return document.elementFromPoint(args[0], args[1]).closest('#sidebar-box') !== null"
        for offset, expected in ((24, False), (width / 2, True), (width - 24, True)):
            self.assertEqual(self.firefox.chrome(hit, x + offset, y + height / 2), expected)

    def test_2_clicking_icons_switches_workspace(self):
        for position, name in ((0, "Main"), (1, "Fish"), (2, "Work"), (0, "Main")):
            self.click(position)
            self.assertEqual(self.workspace(), name)

    def test_3_background_matches_the_window_after_resizing(self):
        for size in ((1280, 800), (1000, 700)):
            self.firefox.chrome("window.resizeTo(args[0], args[1])", *size)
            time.sleep(1)
            path = self.firefox.profile / "strip.png"
            self.firefox.screenshot(path)
            pixel = decode_png(path.read_bytes())
            x, y, _, height = (round(value) for value in self.box())
            for row in (y + 4, y + height // 2):
                outside, inside = pixel(x + 44, row), pixel(x + 48, row)
                difference = max(abs(a - b) for a, b in zip(outside, inside))
                self.assertLessEqual(difference, 3, f"{size}: {outside} next to {inside}")

    def test_4_dragging_an_icon_reorders_spaces(self):
        self.click(0)
        x, y, width, height = self.box()
        middle, row = round(x + width / 2), round(y + height - 21)
        self.firefox.pointer(
            "chrome",
            {"type": "pointerMove", "x": middle - BUTTON_PITCH, "y": row},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerMove", "x": middle + BUTTON_PITCH + 8, "y": row, "duration": 300},
            {"type": "pointerUp", "button": 0},
        )
        time.sleep(1)
        self.assertEqual(self.workspace(), "Main")
        for position, name in ((0, "Fish"), (1, "Work"), (2, "Main")):
            self.click(position)
            self.assertEqual(self.workspace(), name)

    def test_5_scrolling_over_the_icons_switches_spaces(self):
        self.click(0)
        x, y, width, height = self.box()
        before = self.workspace()
        self.firefox.command("Marionette:SetContext", {"value": "chrome"})
        for delta in (60, -60):
            self.firefox.command(
                "WebDriver:PerformActions",
                {"actions": [{"type": "wheel", "id": "wheel", "actions": [
                    {"type": "scroll", "x": round(x + width / 2), "y": round(y + height - 21),
                     "deltaX": 0, "deltaY": delta}]}]})
            time.sleep(1)
            if delta > 0:
                self.assertNotEqual(self.workspace(), before)
        self.assertEqual(self.workspace(), before)

    def drag_tab(self, position, count=3):
        """Headless Firefox starts a tab drag but doesn't continue it, so send the remaining events."""
        tab = self.firefox.chrome(
            "const box = gBrowser.selectedTab.getBoundingClientRect();"
            "return [Math.round(box.x + box.width / 2), Math.round(box.y + box.height / 2)];")
        x, y, width, height = self.box()
        self.firefox.pointer(
            "chrome",
            {"type": "pointerMove", "x": tab[0], "y": tab[1]},
            {"type": "pointerDown", "button": 0},
            {"type": "pointerMove", "x": tab[0] + 3, "y": tab[1] + 12, "duration": 150},
            {"type": "pointerMove", "x": tab[0] + 3, "y": tab[1] + 16, "duration": 50},
        )
        target = round(x + width / 2 + (position - (count - 1) / 2) * BUTTON_PITCH)
        can_drop = self.firefox.chrome(
            """
            const [startX, startY, iconX, iconY] = args;
            const session = Cc["@mozilla.org/widget/dragservice;1"].getService(Ci.nsIDragService)
              .getCurrentSession(window);
            const wait = time => new Promise(resolve => setTimeout(resolve, time));
            let x, y;
            const send = async (type, newX = x, newY = y) => {
              [x, y] = [newX, newY];
              let target = document.elementFromPoint(x, y);
              let view = window;
              let box = { x: 0, y: 0 };
              if (target.id === "sidebar") {
                box = target.getBoundingClientRect();
                view = target.contentWindow;
                target = view.document.getElementById("webext-panels-browser");
              }
              view.windowUtils.dispatchDOMEventViaPresShellForTesting(target, new view.DragEvent(type, {
                bubbles: true, cancelable: true, view, clientX: x - box.x, clientY: y - box.y,
                screenX: window.mozInnerScreenX + x, screenY: window.mozInnerScreenY + y,
                dataTransfer: session.dataTransfer,
              }));
              await wait(120);
            };
            const list = document.getElementById("tabbrowser-arrowscrollbox").getBoundingClientRect();
            for (let step = startY + 20; step < list.bottom - 20; step += 40) {
              await send("dragover", startX, step);
            }
            await send("dragover", iconX, iconY);
            await send("dragover");
            const canDrop = session.canDrop && session.dragAction !== Ci.nsIDragService.DRAGDROP_ACTION_NONE;
            if (canDrop) await send("drop");
            const scale = window.devicePixelRatio;
            session.setDragEndPointForTests(
              (window.mozInnerScreenX + x) * scale, (window.mozInnerScreenY + y) * scale);
            session.endDragSession(true);
            return canDrop;
            """, *tab, target, round(y + height - 21))
        self.assertIsInstance(can_drop, bool, can_drop)
        self.firefox.pointer("chrome", {"type": "pointerUp", "button": 0})
        time.sleep(1)
        return can_drop

    def visible_tabs(self):
        return self.firefox.chrome("return gBrowser.visibleTabs.map(tab => tab.label)")

    def open_tabs(self, *names):
        self.firefox.chrome(
            """
            const triggeringPrincipal = Services.scriptSecurityManager.getSystemPrincipal();
            for (const name of args[0]) {
              gBrowser.selectedTab = gBrowser.addTab(`data:text/html,<title>${name}</title>`, { triggeringPrincipal });
            }
            """, names)
        time.sleep(1)

    def test_6_dragging_tabs_onto_an_icon_moves_them(self):
        self.click(0)
        start = self.workspace()
        self.open_tabs("Stays", "One", "Two")
        windows = "return [...Services.wm.getEnumerator('navigator:browser')].length"
        self.assertEqual(self.firefox.chrome(windows), 1)
        self.assertFalse(self.drag_tab(0))
        self.assertEqual(self.firefox.chrome(windows), 1)
        self.assertEqual(self.workspace(), start)
        self.assertTrue(self.drag_tab(1))
        self.assertNotEqual(self.workspace(), start)
        self.assertIn("Two", self.visible_tabs())
        self.assertNotIn("One", self.visible_tabs())
        self.click(0)
        self.assertNotIn("Two", self.visible_tabs())
        self.select_tabs("One", "Stays")
        self.assertTrue(self.drag_tab(2))
        self.assertLessEqual({"One", "Stays"}, set(self.visible_tabs()))
        self.assertEqual(self.firefox.chrome(windows), 1)

    def select_tabs(self, *names):
        self.firefox.chrome(
            """
            const [first, ...others] = args[0].map(name => gBrowser.visibleTabs.find(tab => tab.label === name));
            gBrowser.selectedTab = first;
            others.forEach(tab => gBrowser.addToMultiSelectedTabs(tab));
            """, names)
        time.sleep(0.5)

    def assert_tabs_are_in_place(self):
        tops = self.firefox.chrome(
            "return gBrowser.visibleTabs.filter(tab => !tab.pinned).map(tab => tab.getBoundingClientRect().y)")
        gaps = {round(below - above) for above, below in zip(tops[1:], tops[2:])}
        self.assertEqual(gaps, {40}, tops)

    def test_7_dragging_a_tab_away_leaves_the_others_in_place(self):
        self.click(0)
        self.open_tabs("A1", "A2", "A3", "A4")
        self.select_tabs("A2")
        self.assertTrue(self.drag_tab(1))
        self.click(0)
        self.assertNotIn("A2", self.visible_tabs())
        self.assert_tabs_are_in_place()

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/strip_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
