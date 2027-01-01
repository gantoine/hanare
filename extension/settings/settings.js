const send = (type, payload = {}) => browser.runtime.sendMessage({ type, ...payload });
const inputs = [...document.querySelectorAll("input")];

async function render() {
  const { settings, isDark } = await send("settings");
  document.documentElement.style.colorScheme = isDark ? "dark" : "light";
  for (const input of inputs) {
    const value = settings[input.name];
    input.checked = input.type === "radio" ? input.value === value : value;
  }
  document.querySelector("[name=newTabOnTop]").disabled = !settings.showNewTabButton;
}

for (const input of inputs) {
  input.addEventListener("change", async () => {
    const value = input.type === "radio" ? input.value : input.checked;
    await send("save-settings", { changes: { [input.name]: value } });
    await render();
  });
}

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    render();
  }
});

await render();
