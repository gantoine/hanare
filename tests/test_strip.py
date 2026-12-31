import os
import struct
import time
import unittest
import zlib

from marionette import Firefox

PANEL = "zen-workspaces_firefox-zen_local-sidebar-action"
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
              .find(label => label.startsWith("Workspace: "))
              ?.replace("Workspace: ", "");
            """
        )

    def test_1_strip_opens_between_the_bottom_buttons(self):
        self.assertEqual(self.firefox.chrome("return SidebarController.currentID"), PANEL)
        x, y, width, height = self.box()
        self.assertEqual(height, 37)
        self.assertGreater(width, 180)
        hit = "return document.elementFromPoint(args[0], args[1]).closest('#sidebar-box') !== null"
        for offset, expected in ((24, False), (width / 2, True), (width - 24, False)):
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

    def tearDown(self):
        if directory := os.environ.get("SCREENSHOTS"):
            self.firefox.screenshot(f"{directory}/strip_{self._testMethodName}.png")


if __name__ == "__main__":
    unittest.main()
