// node tests/preview.cjs webkit path/to/preview-build
const { site, browser, assert } = require("./site.cjs");

(async () => {
  const host = await site(process.argv[3]), b = await browser(process.argv[2] || "chromium");
  try {
    const c = await b.newContext({ viewport: { width: 1024, height: 768 }, hasTouch: true });
    await c.addInitScript(() => {
      window.Worker = class extends Worker {
        constructor(url, options) {
          super(url, options);
          if (String(url).endsWith("/worker.js")) this.addEventListener("message", ({ data }) => {
            if (!data.answer) return;
            const result = JSON.parse(data.answer);
            if (result.data?.seq != null) window.read = result.data.seq;
            if (result.score) window.score = result.score;
          });
        }
        postMessage(message, ...more) {
          if (message.name === "request" && message.args[3] === "/api/realign") {
            window.recoveries = (window.recoveries || 0) + 1;
            window.recovery = { seq: score.seq, at: clock.currentTime };
            clock.signal = false;
          }
          return super.postMessage(message, ...more);
        }
      };
      window.AudioContext = class extends AudioContext {
        constructor(...args) { super(...args); window.clock = this; }
        get state() { return super.state === "suspended" && this.frozen ? "running" : super.state; }
      };
      window.AudioWorkletNode = class extends AudioWorkletNode {
        constructor(context, name, options) {
          super(context, name, options);
          if (name === "guard") this.port.addEventListener("message", e => {
            if (e.data.signal) context.signal = e.data.time;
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
    await p.evaluate(async () => {
      // Keep the page's scheduling timestamp stuck, including after recovery.
      // Both audio clocks, the worker and event polling still run.
      const folder = JSON.parse(document.getElementById("baked").textContent).paths.app;
      const { Engine } = await import(new URL(folder + "/engine.js", document.baseURI));
      const time = Engine.prototype.time;
      Engine.prototype.time = function () { return this.heldAt ??= time.call(this); };
    });
    await p.waitForFunction(() => window.recovery && clock.signal > recovery.at + 5 &&
      score.seq > recovery.seq + 30 && window.read > recovery.seq + 30);
    assert.equal(await p.evaluate(() => window.recoveries), 1);
    const recovered = await p.evaluate(() => modeCollapse.status());
    assert(recovered.playing && !recovered.fault && recovered.picture === s.picture);
    await p.click("#reportAlert");
    const stalled = await p.innerText("#playbackReport pre");
    assert.match(stalled, /Score stopped advancing|No new score events/);
    assert.match(stalled, /Score\s+Next\s+Event/);
    await p.click("#closeReport");
    console.log("ok    Stalled score, live audio clock and replies. Music and picture events resume without a tap");
    await p.reload();
    await p.waitForFunction(() => window.modeCollapse);
    await p.evaluate(() => modeCollapse.ready);
    await p.setViewportSize({ width: 320, height: 640 });
    await p.click(".brand");
    await p.click("#openReport");
    assert.equal(await p.innerText("#playbackReport pre"), stalled);
    assert(await p.locator("#playbackReport").evaluate(el => el.scrollWidth <= el.clientWidth));
    assert.deepEqual(errors, []);
    assert.deepEqual(host.missing, []);
    console.log("ok    A preview captures a stalled clock and keeps the report across Play and reload");
  } finally { await b.close(); host.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
