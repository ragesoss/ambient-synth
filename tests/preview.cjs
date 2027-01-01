// node tests/preview.cjs webkit path/to/preview-build
const { site, browser, assert } = require("./site.cjs");

(async () => {
  const host = await site(process.argv[3]), b = await browser(process.argv[2] || "chromium");
  try {
    const c = await b.newContext({ viewport: { width: 1024, height: 768 }, hasTouch: true });
    await c.addInitScript(() => {
      window.AudioContext = class extends AudioContext {
        constructor(...args) { super(...args); window.clock = this; }
        get state() { return super.state === "suspended" && this.frozen ? "running" : super.state; }
      };
      window.AudioWorkletNode = class extends AudioWorkletNode {
        constructor(context, name, options) {
          super(context, name, options);
          if (name === "guard") this.port.addEventListener("message", e => {
            if (e.data.signal) context.signal = true;
          });
        }
      };
    });
    const p = await c.newPage(), errors = [];
    p.on("pageerror", e => errors.push(e.message));
    p.on("request", r => { if (/^https?:/.test(r.url()) && !r.url().startsWith(host.url)) errors.push(r.url()); });
    p.setDefaultTimeout(15000);
    const url = host.url + "golden-land-o-dreams-techno/harmonium/?evolve=100";
    await p.goto(url);
    await p.waitForFunction(() => window.modeCollapse);
    const s = await p.evaluate(() => modeCollapse.ready);
    assert(s.speed === 1 && s.genre === "techno" && s.picture === "Harmonium" && !s.playing);
    await p.waitForURL(url);
    await p.click("#play");
    await p.waitForFunction(() => modeCollapse.status().playing && clock.signal);
    assert(await p.isHidden("#reportAlert"));
    await p.evaluate(async () => { clock.frozen = true; await clock.suspend(); });
    await p.click("#reportAlert");
    const report = await p.innerText("#playbackReport pre");
    assert.match(report, /Preview [a-f0-9]{7} · Harmonium/);
    assert.match(report, /Audio clock stopped advancing/);
    assert.match(report, /last signal [0-9]/);
    assert(!report.includes("http"));
    await p.click("#closeReport");
    await p.waitForFunction(() => modeCollapse.status().audio === "closed");
    await p.click("#play");
    await p.waitForFunction(() => modeCollapse.status().playing && clock.signal);
    await p.reload();
    await p.waitForFunction(() => window.modeCollapse);
    await p.evaluate(() => modeCollapse.ready);
    await p.setViewportSize({ width: 320, height: 640 });
    await p.click(".brand");
    await p.click("#openReport");
    assert.equal(await p.innerText("#playbackReport pre"), report);
    assert(await p.locator("#playbackReport").evaluate(el => el.scrollWidth <= el.clientWidth));
    assert.deepEqual(errors, []);
    assert.deepEqual(host.missing, []);
    console.log("ok    A preview captures a stalled clock and keeps the report across Play and reload");
  } finally { await b.close(); host.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
