import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const PORT = 9223;
const OUT = path.resolve("docs/screenshots");
const BASE = "http://127.0.0.1:8000";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const child = spawn(
  EDGE,
  [
    "--headless=new",
    `--remote-debugging-port=${PORT}`,
    `--user-data-dir=${fs.mkdtempSync(path.join(os.tmpdir(), "tas-shot-"))}`,
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-gpu",
    "--hide-scrollbars",
    "--force-device-scale-factor=1",
    "--window-size=1440,1000",
    "about:blank",
  ],
  { stdio: "ignore" },
);

let version;
for (let i = 0; i < 40; i += 1) {
  try {
    version = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
    break;
  } catch {
    await sleep(250);
  }
}
if (!version) throw new Error("Edge DevTools did not start");

const target = await (
  await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" })
).json();

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener("open", resolve, { once: true });
  ws.addEventListener("error", reject, { once: true });
});

let nextId = 1;
const pending = new Map();
ws.addEventListener("message", (event) => {
  const msg = JSON.parse(event.data);
  const entry = pending.get(msg.id);
  if (entry) {
    pending.delete(msg.id);
    if (msg.error) entry.reject(new Error(msg.error.message));
    else entry.resolve(msg.result);
  }
});

function send(method, params = {}) {
  const id = nextId++;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
}

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", {
  width: 1440,
  height: 1000,
  deviceScaleFactor: 1,
  mobile: false,
});

async function evaluate(expression) {
  const result = await send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.exception?.description ?? "evaluate failed");
  }
  return result.result?.value;
}

async function shot(name, height) {
  const { data } = await send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: true,
    clip: { x: 0, y: 0, width: 1440, height, scale: 1 },
  });
  fs.writeFileSync(path.join(OUT, name), Buffer.from(data, "base64"));
  console.log(name, "written");
}

await send("Page.navigate", { url: `${BASE}/#/workspace` });
await sleep(3200);
await evaluate("document.fonts.ready.then(() => true)");
await evaluate(`(async () => {
  const ta = document.querySelector('#task-input');
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
  setter.call(ta, 'Launch the new onboarding flow for enterprise customers');
  ta.dispatchEvent(new Event('input', { bubbles: true }));
  await new Promise((r) => setTimeout(r, 200));
  document.querySelector('.generate').click();
  await new Promise((r) => setTimeout(r, 3000));
  return document.querySelectorAll('.suggestion').length;
})()`);
await shot("workspace.png", 1180);

await evaluate("location.hash = '#/insights'");
await sleep(2600);
await evaluate("document.fonts.ready.then(() => true)");
await shot("insights.png", 1180);

await evaluate("location.hash = '#/history'");
await sleep(2200);
await evaluate(`(async () => {
  document.querySelector('.history-toggle').click();
  await new Promise((r) => setTimeout(r, 1200));
  return true;
})()`);
await evaluate("document.fonts.ready.then(() => true)");
await shot("history.png", 1050);

await evaluate("location.hash = '#/about'");
await sleep(2200);
await evaluate("document.fonts.ready.then(() => true)");
await shot("about.png", 1180);

ws.close();
child.kill();
process.exit(0);
