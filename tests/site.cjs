// The built site (_site/), served as GitHub Pages serves it, and a browser with its sound off.
// Needs Playwright (https://playwright.dev): `npm install playwright` anywhere, and PLAYWRIGHT_NODE_PATH its node_modules;
// or playwright-core, and CHROME_CHANNEL=chrome for the Chrome that is there already.
const http = require("http"), fs = require("fs"), path = require("path"), assert = require("assert");
if (process.env.PLAYWRIGHT_NODE_PATH) module.paths.push(process.env.PLAYWRIGHT_NODE_PATH);
const playwright = (() => { try { return require("playwright"); } catch (e) { return require("playwright-core"); } })();

const SITE = path.join(__dirname, "..", "_site"), BASE = "/ambient-synth/";
const TYPES = { ".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
  ".wasm": "application/wasm", ".svg": "image/svg+xml", ".flac": "audio/flac", ".webmanifest": "application/manifest+json" };

function serve(handler) {
  return new Promise((done) => {
    const server = http.createServer(handler);
    server.listen(0, "127.0.0.1", () => done({ origin: `http://127.0.0.1:${server.address().port}`, close: () => server.close() }));
  });
}

// { origin, url, close, missing: what was asked for and is not there, cut: a pattern for what does not get through }
async function site() {
  const missing = [], ours = { missing, cut: null };
  const server = await serve((q, r) => {
    if (ours.cut?.test(q.url)) { q.destroy(); return; }
    let name = decodeURIComponent(q.url.split("?")[0]).replace(BASE, "/");
    if (name.endsWith("/")) name += "index.html";
    fs.readFile(path.join(SITE, path.normalize(name)), (e, data) => {
      if (e) missing.push(q.url);
      r.writeHead(e ? 404 : 200, { "Content-Type": TYPES[path.extname(name)] || "text/plain", "Access-Control-Allow-Origin": "*" });
      r.end(e ? "" : data);
    });
  });
  return Object.assign(ours, server, { url: server.origin + BASE });
}

async function browser(which) {
  return playwright[which].launch(which === "chromium"
    ? { args: ["--mute-audio", "--autoplay-policy=document-user-activation-required"], channel: process.env.CHROME_CHANNEL || undefined,
        ignoreDefaultArgs: ["--autoplay-policy=no-user-gesture-required"] } : {});
}

// Runs each test: a name and an async function, which has so many seconds. Says what failed and counts it
async function run(tests, seconds = 15) {
  let failed = 0;
  for (const [name, test] of Object.entries(tests)) {
    const began = Date.now(), late = new Promise((_, no) => setTimeout(no, 1000 * seconds, new Error(`not done in ${seconds} s`)).unref());
    try { const said = await Promise.race([test(), late]); console.log(`ok    ${name}${said ? `: ${said}` : ""} (${((Date.now() - began) / 1000).toFixed(1)} s)`); }
    catch (e) { failed += 1; console.log(`FAIL  ${name}: ${e.message.split("\n").slice(0, 6).join("\n      ")}`); }
  }
  return failed;
}

module.exports = { serve, site, browser, run, assert };
