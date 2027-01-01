// The built site (_site/), served in a folder, as GitHub Pages serves a copy of it (the public one has a domain to itself), and a browser
// with its sound off.
// Needs Playwright (https://playwright.dev): `npm install playwright` anywhere, and PLAYWRIGHT_NODE_PATH its node_modules;
// or playwright-core, and CHROME_CHANNEL=chrome for the Chrome that is there already.
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert"), { execFileSync } = require("child_process");
if (process.env.PLAYWRIGHT_NODE_PATH) module.paths.push(process.env.PLAYWRIGHT_NODE_PATH);
const playwright = (() => { try { return require("playwright"); } catch (e) { return require("playwright-core"); } })();

const ROOT = path.join(__dirname, ".."), SITE = path.join(ROOT, "_site"), BASE = "/mode-collapse/";
const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".webp": "image/webp", ".flac": "audio/flac", ".webmanifest": "application/manifest+json" };

function serve(handler) {
  return new Promise((done) => {
    const server = http.createServer(handler);
    server.listen(0, "127.0.0.1", () => done({ origin: `http://127.0.0.1:${server.address().port}`, close: () => server.close() }));
  });
}

// { origin, url, close, missing: what was asked for and is not there, cut: a pattern for what does not get through }
async function site(root = SITE) {
  const missing = [], ours = { missing, cut: null };
  const server = await serve((q, r) => {
    if (ours.cut?.test(q.url)) { q.destroy(); return; }
    let name = decodeURIComponent(q.url.split("?")[0]).replace(BASE, "/");
    if (name.endsWith("/")) name += "index.html";
    fs.readFile(path.join(root, path.normalize(name)), (e, data) => {
      if (e) missing.push(q.url);
      r.writeHead(e ? 404 : 200, { "Content-Type": TYPES[path.extname(name)] || "text/plain", "Access-Control-Allow-Origin": "*" });
      r.end(e ? "" : data);
    });
  });
  return Object.assign(ours, server, { url: server.origin + BASE });
}

// Only Chrome can be started with its sound off. In another browser's pages whatever goes to the speakers goes there by way of a gain of nothing
const SILENT = () => {
  const connect = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (to, ...a) {
    if (!(to instanceof AudioDestinationNode)) return connect.call(this, to, ...a);
    if (!to.silent) { to.silent = new GainNode(this.context, { gain: 0 }); connect.call(to.silent, to); }
    connect.call(this, to.silent, ...a); return to;
  };
};

async function browser(which, { kiosk = false } = {}) {
  if (which === "chromium") return playwright.chromium.launch({ args: ["--mute-audio",
    kiosk ? "--autoplay-policy=no-user-gesture-required" : "--autoplay-policy=document-user-activation-required"],
    channel: process.env.CHROME_CHANNEL || undefined, ignoreDefaultArgs: kiosk ? [] : ["--autoplay-policy=no-user-gesture-required"] });
  // Mesa's software driver, which WebKit draws with on a Linux computer, breaks down now and then as the pictures change, and takes the page with it. Without it WebKit draws by itself
  const b = await playwright[which].launch(which === "webkit" ? { env: { ...process.env, WEBKIT_SKIA_ENABLE_CPU_RENDERING: "1" } } : {}), open = b.newContext.bind(b);
  b.newContext = async (...a) => { const context = await open(...a); await context.addInitScript(SILENT); return context; };
  return b;
}

// The same calls, [name, [what is given], {options}] each, answered by Python here, one after another
const here = (calls) => JSON.parse(execFileSync("python3", ["-B", "-c", `import json, sys
from ambient.calls import App
app = App()
print(json.dumps([json.loads(app.answer(json.dumps(c))) for c in json.load(sys.stdin)]))`],
{ cwd: ROOT, input: JSON.stringify(calls), maxBuffer: 1e9 }));

// About so many of a list, evenly spread; all of them if EVERY is set (tests/turns.py). What is the same in Python and here for some presets is so for the others
const few = (all, count) => all.filter((_, i) => process.env.EVERY || i % Math.max(1, Math.floor(all.length / count)) === 0);

// A test for each, [name, what it does], three of them at a time: each is waited for in its turn
function together(tests) {
  const begun = [];
  return Object.fromEntries(tests.map(([name], k) => [name, async () => {
    for (let j = k; j < Math.min(k + 3, tests.length); j++) (begun[j] ||= tests[j][1]()).catch(() => {});  // (it fails when it is waited for)
    await begun[k];
  }]));
}

// The code that a document shows, if a pattern is in it
const examples = (doc, pattern) => [...fs.readFileSync(path.join(ROOT, doc), "utf8").matchAll(/```js\n([^]*?)```/g)].map(([, code]) => code).filter((code) => pattern.test(code));

// That, run in a page with this site in place of the public one: "ran", or what went wrong
const example = (page, code, url) => page.evaluate(async (code) => {
  try { await import(URL.createObjectURL(new Blob([code], { type: "text/javascript" }))); return "ran"; } catch (e) { return `FAULT ${e.stack || e}`; }
}, code.replaceAll("https://modecollapse.ragesoss.com/", url));

// Runs each test: a name and an async function, which has so many seconds. Says what failed and counts it
async function run(tests, seconds = 15) {
  let failed = 0;
  for (const [name, test] of Object.entries(tests)) {
    if (process.env.ONLY && !new RegExp(process.env.ONLY).test(name)) continue;  // to try some of them by themselves: ONLY="microphone|what it hears" node tests/page.cjs
    const began = Date.now(), late = new Promise((_, no) => setTimeout(no, 1000 * seconds, new Error(`not done in ${seconds} s`)).unref());
    try { const said = await Promise.race([test(), late]); console.log(`ok    ${name}${said ? `: ${said}` : ""} (${((Date.now() - began) / 1000).toFixed(1)} s)`); }
    catch (e) { failed += 1; console.log(`FAIL  ${name}: ${e.message.split("\n").slice(0, 24).join("\n      ")}`); }
  }
  return failed;
}

module.exports = { serve, site, browser, here, few, together, examples, example, run, assert };
