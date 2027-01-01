// node tests/preview.cjs webkit path/to/preview-build
const { site, browser, assert } = require("./site.cjs");

(async () => {
  const host = await site(process.argv[3]), b = await browser(process.argv[2] || "chromium");
  try {
    const c = await b.newContext({ viewport: { width: 1024, height: 768 }, hasTouch: true });
    await c.addInitScript(() => {
      window.memoryReads = 0;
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
          if (message.name === "memory") window.memoryReads++;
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
            if (context.withholdSignal) e.data.signal = false;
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
    const statsButton = p.getByRole("button", { name: "Performance stats" });
    const panel = p.locator("#performanceOverlay");
    const checkStats = async on => {
      assert.equal(await statsButton.getAttribute("aria-pressed"), String(on));
      assert.equal(await panel.isVisible(), on);
    };
    await checkStats(false);
    await statsButton.tap();
    await checkStats(true);
    assert(await p.isHidden("#playbackReport") && await p.isHidden("#aboutBox"));
    assert(!(await p.evaluate(() => modeCollapse.status().playing)));
    await p.click("#play");
    await p.waitForFunction(() => modeCollapse.status().playing && clock.signal && memoryReads >= 1);
    await statsButton.tap();
    await checkStats(false);
    assert(await p.evaluate(() => modeCollapse.status().playing));
    console.log("ok    Stats toggles the overlay directly before Play and during playback");
    assert(await p.isHidden("#reportAlert"));
    assert(await p.isHidden("#performanceOverlay"));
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
    assert.equal(await p.innerText("#playbackReport pre"), "Last measurement\n" + stalled);
    assert(await p.locator("#playbackReport").evaluate(el => el.scrollWidth <= el.clientWidth));
    assert.equal(await p.evaluate(() => memoryReads), 0);
    console.log("ok    A preview captures a stalled clock and keeps the report across Play and reload");
    await p.click("#togglePerformance");
    await checkStats(true);
    assert(await p.isHidden("#aboutBox"));
    await panel.click();
    await p.click("#togglePerformance");
    await checkStats(false);
    await p.locator("#wheelView").tap();
    await statsButton.tap();
    await checkStats(true);
    await statsButton.tap();
    await checkStats(false);
    await p.goto(url + "&perf=1");
    await panel.waitFor();
    await p.evaluate(() => modeCollapse.ready);
    await checkStats(true);
    const setVolume = async value => assert((await p.evaluate(v => modeCollapse.command("volume", v), value)).ok);
    await setVolume(0);
    await p.click("#play");
    await p.waitForFunction(() => {
      const panel = document.getElementById("performanceOverlay");
      return /[1-9]\d* FPS/.test(panel.innerText) && /[1-9]\d*\.\d MiB/.test(panel.innerText);
    });
    assert.match(await panel.innerText(), /Volume 0%\s+Muted/);
    assert(!(await panel.innerText()).includes("No issues"));
    assert(!(await p.evaluate(() => clock.signal)));
    await panel.click();
    assert.match(await p.innerText("#liveAudio"), /Player volume 0% · Muted.*Wheel/);
    await setVolume(0.6);
    await p.waitForFunction(() => document.getElementById("liveAudio").textContent.includes("60% · Signal present"));
    await p.click("#closeReport");
    await p.evaluate(() => { clock.withholdSignal = true; });
    await p.waitForFunction(() => document.getElementById("performanceOverlay").innerText.includes("No recent signal"));
    assert(await panel.evaluate(el => el.scrollWidth <= el.clientWidth));
    await p.evaluate(() => { clock.withholdSignal = false; });
    await p.waitForFunction(() => document.getElementById("performanceOverlay").innerText.includes("Signal present"));
    assert(await p.evaluate(() => modeCollapse.status().playing && clock.signal));
    console.log("ok    Silent playback distinguishes a muted player from missing synth output and follows recovery");
    const js = await p.evaluate(() => !!performance.memory);
    assert.equal((await panel.innerText()).includes("JS heap"), js);
    await p.waitForFunction(() => memoryReads >= 3);
    // A short-lived failure must stay in the log, without the error's contents.
    await p.evaluate(() => dispatchEvent(new ErrorEvent("error", { lineno: 123, message: "private" })));
    await p.waitForFunction(() => memoryReads >= 5);
    assert.match(await panel.innerText(), /Page error on line 123/);
    assert(await p.isHidden("#reportAlert"));
    await panel.click();
    const stats = await p.innerText("#playbackReport pre");
    assert.match(stats, /Music heap peak [1-9]\d*\.\d MiB/);
    assert.match(stats, /Time\s+FPS Music\s+JS Flags/);
    assert.match(stats, /\d\d:\d\d:\d\d\s+Page error on line 123/);
    assert(!stats.includes("private"));
    await p.reload();
    await panel.waitFor();
    await panel.click();
    assert.match(await p.innerText("#playbackReport pre"), /Last measurement[\s\S]+Page error on line 123/);
    await p.click("#resetPerformance");
    assert(!(await p.innerText("#playbackReport pre")).includes("Last measurement"));
    await p.click("#togglePerformance");
    assert(await panel.isHidden());
    console.log("ok    Optional performance overlay records frame rate, music memory and transient faults");

    // Exercise the real monitor on a blank page with simulated seconds.
    const app = await p.evaluate(() => JSON.parse(document.getElementById("baked").textContent).paths.app);
    const test = host.url + "test?perf=1";
    await p.route(test, r => r.fulfill({ contentType:"text/html",
      body:'<dialog><button id="togglePerformance"></button><button id="resetPerformance"></button></dialog>' }));
    await p.goto(test);
    const overnight = await p.evaluate(async url => {
      const { performanceMonitor } = await import(url);
      let now = 1000, frame;
      Object.defineProperty(performance, "now", { value: () => now });
      const worker = new EventTarget(), synth = { worker, dropouts:0 };
      worker.postMessage = () => worker.dispatchEvent(new MessageEvent("message", { data:{ memory:{ heap:20971520 } } }));
      const monitor = performanceMonitor("1234567", synth, f => frame = f, document.querySelector("dialog"));
      const row = { frame:0, score:{ rejected:0 } };
      monitor.sample(row);
      for (let i = 0; i < 8*3600; i++) {
        if (i === 60) {
          document.dispatchEvent(new Event("visibilitychange"));
          now += 600000;
          monitor.sample(row);
        }
        if (i === 120) { synth.dropouts++; row.score.rejected++; }
        for (let f = 0; f < 10; f++) frame(now += 100);
        monitor.sample(row);
      }
      monitor.sample(null);
      return monitor.report();
    }, host.url + app + "/monitor.js");
    assert.match(overnight, /08:00:00 in view · 10.0 FPS avg/);
    assert.match(overnight, /Longest frame gap 100 ms/);
    assert.match(overnight, /2 issues[\s\S]+Audio dropouts \+1[\s\S]+Clock readings rejected \+1/);
    const times = overnight.split("\n").filter(line => /^\d\d:\d\d:\d\d +10 +20\.0/.test(line));
    assert(times.length >= 30 && times.length <= 61);
    assert.deepEqual(errors, []);
    assert.deepEqual(host.missing, []);
    console.log("ok    Eight hours of measurements stay bounded and a hidden tab adds no time or frame gap");
  } finally { await b.close(); host.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
