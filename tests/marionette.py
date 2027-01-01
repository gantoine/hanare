import base64
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIREFOX = os.environ.get("FIREFOX_BIN", "/Applications/Firefox.app/Contents/MacOS/firefox")
ADDON_ID = "zen-workspaces@firefox-zen.local"


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Firefox:
    def __init__(self, profile=None, headless=True, extension=ROOT / "extension", preferences=None):
        self.extension = extension
        self.headless = headless
        self.profile = Path(profile or tempfile.mkdtemp(prefix="firefox-zen-test-"))
        shutil.copytree(ROOT / "profile", self.profile, dirs_exist_ok=True)
        self.port = free_port()
        with (self.profile / "user.js").open("a") as prefs:
            for name, value in {
                "marionette.port": self.port,
                "browser.shell.checkDefaultBrowser": False,
                "browser.aboutwelcome.enabled": False,
                "browser.startup.page": 3,
                "browser.sessionstore.resume_from_crash": True,
                "datareporting.policy.dataSubmissionEnabled": False,
                "extensions.sidebar-button.shown": True,
                **({"sidebar.position_start": os.environ.get("SIDEBAR") != "right"} if headless else {}),
                **(preferences or {}),
            }.items():
                prefs.write(f"user_pref({json.dumps(name)}, {json.dumps(value)});\n")

    def start(self):
        self.log = (self.profile / "firefox.log").open("a")
        self.process = subprocess.Popen(
            [FIREFOX, *(["--headless"] if self.headless else []), "--no-remote", "--marionette", "--width", "1280",
             "--height", "800", "--profile", str(self.profile)],
            stdout=self.log, stderr=self.log,
            env={**os.environ, **({"MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1"} if self.headless else {})},
            start_new_session=not self.headless,
        )
        deadline = time.time() + 60
        while True:
            try:
                self.socket = socket.create_connection(("127.0.0.1", self.port), timeout=60)
                break
            except OSError:
                if time.time() > deadline:
                    raise
                time.sleep(0.3)
        self.sequence = 0
        self._receive()
        self.command("WebDriver:NewSession", {})
        self.command("WebDriver:SetTimeouts", {"script": 8000})
        self.command("Addon:Install", {"path": str(self.extension), "temporary": True})

    def _receive(self):
        header = b""
        while not header.endswith(b":"):
            header += self.socket.recv(1)
        remaining = int(header[:-1])
        body = b""
        while len(body) < remaining:
            body += self.socket.recv(remaining - len(body))
        return json.loads(body)

    def command(self, name, params):
        self.sequence += 1
        message = json.dumps([0, self.sequence, name, params]).encode()
        self.socket.sendall(str(len(message)).encode() + b":" + message)
        _, _, error, result = self._receive()
        if error:
            raise RuntimeError(f"{name}: {error['error']}: {error['message']}")
        return result

    def chrome(self, script, *args):
        self.command("Marionette:SetContext", {"value": "chrome"})
        return self.command(
            "WebDriver:ExecuteAsyncScript",
            {"script": f"const done = arguments[arguments.length - 1]; const args = arguments;"
                       f"(async () => {{ {script} }})().then(done, e => done('ERROR ' + e));",
             "args": list(args)},
        )["value"]

    def open_popup(self):
        self.chrome(
            """
            const { extension } = WebExtensionPolicy.getByID(args[0]);
            gBrowser.selectedTab = gBrowser.addTab(extension.baseURI.resolve("popup/popup.html"), {
              triggeringPrincipal: extension.principal, pinned: true,
            });
            """,
            ADDON_ID,
        )
        time.sleep(1)
        self.enter_tab("popup.html")

    def choose_setting(self, name, value):
        self.chrome(
            """
            const { extension } = WebExtensionPolicy.getByID(args[0]);
            window.tabBeforeSettings = gBrowser.selectedTab;
            gBrowser.selectedTab = gBrowser.addTab(extension.baseURI.resolve("settings/settings.html"), {
              triggeringPrincipal: extension.principal, pinned: true,
            });
            """,
            ADDON_ID,
        )
        time.sleep(1)
        self.enter_tab("settings.html")
        before = self.page(
            """
            const [name, value] = arguments;
            const inputs = [...document.querySelectorAll(`input[name="${name}"]`)];
            const isSwitch = inputs[0].type === "checkbox";
            const before = isSwitch ? inputs[0].checked : inputs.find(input => input.checked).value;
            if (before !== value) (isSwitch ? inputs[0] : inputs.find(input => input.value === value)).click();
            return before;
            """, name, value)
        time.sleep(0.8)
        self.chrome(
            """
            gBrowser.selectedTab = window.tabBeforeSettings;
            gBrowser.tabs.filter(t => t.linkedBrowser.currentURI.spec.endsWith("settings.html"))
              .forEach(t => gBrowser.removeTab(t));
            await new Promise(resolve => setTimeout(resolve, 600));
            """)
        return before

    def enter_tab(self, ending):
        self.command("Marionette:SetContext", {"value": "content"})
        for handle in self.command("WebDriver:GetWindowHandles", {}):
            self.command("WebDriver:SwitchToWindow", {"handle": handle, "focus": False})
            if self.command("WebDriver:GetCurrentURL", {})["value"].endswith(ending):
                return
        raise RuntimeError(f"No tab ends with {ending}")

    def page(self, script, *args):
        self.command("Marionette:SetContext", {"value": "content"})
        return self.command("WebDriver:ExecuteScript", {"script": script, "args": list(args)})["value"]

    def pointer(self, context, *actions):
        self.command("Marionette:SetContext", {"value": context})
        self.command(
            "WebDriver:PerformActions",
            {"actions": [{"type": "pointer", "id": "mouse",
                          "parameters": {"pointerType": "mouse"}, "actions": list(actions)}]},
        )

    def click(self, context, x, y):
        self.pointer(context, {"type": "pointerMove", "x": round(x), "y": round(y)},
                     {"type": "pointerDown", "button": 0}, {"type": "pointerUp", "button": 0})

    def screenshot(self, path):
        self.command("Marionette:SetContext", {"value": "chrome"})
        data = self.command("WebDriver:TakeScreenshot", {"full": True})["value"]
        Path(path).write_bytes(base64.b64decode(data))

    def stop(self):
        try:
            self.command("Marionette:Quit", {"flags": ["eForceQuit"]})
        except (OSError, ValueError, RuntimeError):
            pass
        self.process.wait(timeout=30)
        self.socket.close()
        self.log.close()

    def cleanup(self):
        if self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=30)
        self.log.close()
        shutil.rmtree(self.profile, ignore_errors=True)
