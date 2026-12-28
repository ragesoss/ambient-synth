// The page itself, in a browser:  node tests/page.cjs [chromium|webkit]
const fs = require("fs"), path = require("path");
const { serve, site, browser, run, assert } = require("./site.cjs");
const TUNES = { "Cedar Point Reel": "Marcel Ardans", "Cognitive Surrender": "Sage Ross", "Mode Collapse": "Sage Ross", "Perplexity Waltz": "Sage Ross", "Solventless Hop": "Sage Ross",
  "Red Wing": "Kerry Mills", "Down Yonder": "L. Wolfe Gilbert", "Big Sciota": "West Virginia" };

// In every page, before its own scripts: what it connects to the speakers can be listened to
const HOOK = () => {
  const connect = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (to, ...a) { if (to instanceof AudioDestinationNode) window.lastNode = this; return connect.call(this, to, ...a); };
  // { seconds, rms, peak, bad }: what reaches the speakers from now on
  window.listen = async (seconds) => {
    if (!window.keep) {
      await lastNode.context.audioWorklet.addModule("data:text/javascript," + encodeURIComponent(`registerProcessor("keep", class extends AudioWorkletProcessor {
        constructor() { super(); this.port.onmessage = () => { this.port.postMessage([this.sum, this.top, this.n, this.bad]); this.clear(); }; this.clear(); }
        clear() { this.sum = this.top = this.n = this.bad = 0; }
        process([sides]) { for (const side of sides) for (const v of side) { this.n++; if (v - v !== 0) this.bad++; else { this.sum += v * v; this.top = Math.max(this.top, Math.abs(v)); } } return true; } })`));
      window.keep = new AudioWorkletNode(lastNode.context, "keep", { channelCount: 2, channelCountMode: "explicit" });
      lastNode.connect(keep);
    }
    const take = () => new Promise((r) => { keep.port.onmessage = ({ data }) => r(data); keep.port.postMessage(0); });
    await take(); await new Promise((r) => setTimeout(r, 1000 * seconds));
    const [sum, top, n, bad] = await take();
    return { rms: 10 * Math.log10(sum / n + 1e-20), peak: 20 * Math.log10(top + 1e-10), bad };
  };
};

(async () => {
  const which = process.argv[2] || "chromium", ours = await site(), b = await browser(which);
  const context = await b.newContext({ viewport: { width: 1280, height: 800 } }), said = [], elsewhere = [];
  await context.addInitScript(HOOK);
  const watch = (page) => {
    page.on("console", (m) => said.push(`${m.type()} ${m.text()}`));
    page.on("pageerror", (e) => said.push(`error ${e.message}`));
    page.on("request", (r) => { if (!/^(data|blob):/.test(r.url()) && !r.url().startsWith(ours.origin)) elsewhere.push(r.url()); });
    return page;
  };
  const page = watch(await context.newPage());
  const ready = () => page.waitForFunction(() => document.getElementById("status").textContent === "stopped", null, { timeout: 14000 });
  const at = (hash) => page.waitForFunction((h) => location.hash === h, hash, { timeout: 5000 });
  const shows = (text) => page.waitForFunction((t) => document.getElementById("playBtn").textContent === t, text, { timeout: 9000 });
  // For that long: everything that can be pressed whose inside the page replaces. A press on it at that moment is lost in Safari.
  const replaced = (seconds) => page.evaluate(async (seconds) => {
    const found = new Set(), o = new MutationObserver((all) => { for (const m of all) { const e = m.target.closest("button, a, label, select, summary"); if (e) found.add(e.id || e.className || e.textContent); } });
    o.observe(document.body, { subtree: true, childList: true }); await new Promise((r) => setTimeout(r, 1000 * seconds)); o.disconnect();
    return [...found];
  }, seconds);
  const tap = (row, value) => page.click(`#${row} [data-value="${value}"]`);
  const choose = async (tune, genre = "as written") => { await page.click("#moodsBtn"); await tap("tunes", tune); await tap("genres", genre); await page.click("#moodsClose"); };

  const failed = await run({
    "it loads, silent until Play is tapped": async () => {
      await page.goto(ours.url); await ready();
      if (which === "chromium") assert.equal(await page.evaluate(() => lastNode.context.state), "suspended");
      assert.deepEqual(await replaced(2.2), []);
    },
    ...Object.fromEntries(Object.entries(TUNES).map(([tune, maker], i) => [`${tune} plays, and says whose it is`, async () => {
      await choose(tune);
      if (!i) { await page.click("#playBtn", { delay: 1200 }); await shows("Stop"); }  // held while the page renders
      await page.waitForTimeout(1200);
      const [heard, gone] = await Promise.all([page.evaluate(() => listen(2)), replaced(2)]);
      assert.deepEqual(gone, []);
      assert(heard.bad === 0 && heard.rms > -40 && heard.rms < -12 && heard.peak < -0.5, JSON.stringify(heard));
      const credit = await page.textContent("#credit");
      assert(credit.includes(tune) && credit.includes(maker), credit);
      return `${heard.rms.toFixed(1)} dB, peak ${heard.peak.toFixed(1)}`;
    }])),
    "Stop is heard at once, and Play begins again in time": async () => {
      await page.click("#playBtn"); await shows("Play"); await page.waitForTimeout(700);
      const heard = await page.evaluate(() => listen(0.5));
      assert(heard.rms < -55, `after Stop: ${heard.rms} dB`);
      await page.evaluate(async () => {
        const { Engine } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/engine.js`, location.href)), { apply } = Engine.prototype;
        Engine.prototype.apply = async function (batch) { await apply.call(this, batch); if (batch.start) window.ahead = Math.min(...batch.notes.map(([at]) => at)) - this.time(); };
      });
      await page.click("#playBtn"); await page.waitForFunction(() => window.ahead != null, null, { timeout: 5000 });
      const ahead = await page.evaluate(() => window.ahead);
      assert(ahead > 0.02, `the first note came ${-ahead} s late`);
      return `its first note ${Math.round(1000 * ahead)} ms ahead`;
    },
    "of a long chart, the rows around the chord that sounds are in sight, also in a window that is hardly wider than tall": async () => {
      await page.setViewportSize({ width: 1180, height: 900 });
      await choose("Mode Collapse", "bossa nova");
      await page.waitForFunction(() => document.querySelectorAll(".toprow #cornerProg .c").length === 32, null, { timeout: 9000 });
      const [over, more] = await page.evaluate(() => { const strip = document.getElementById("cornerProg"), end = (e) => e.getBoundingClientRect().bottom;
        return [end(strip) - end(strip.closest(".toprow")), strip.scrollHeight - strip.clientHeight]; });
      await page.setViewportSize({ width: 1280, height: 800 });
      assert(over < 1 && more > 0, `${over} px too low, ${more} px to scroll`);  // (it scrolls by itself, if not all of it fits)
    },
    "the two Tuning buttons switch how the music is tuned, as it plays, and the next preset keeps it": async () => {
      const lit = (id) => page.waitForFunction((id) => [...document.querySelectorAll("#families .sel")].map((b) => b.dataset.value).join() === id, id, { timeout: 5000 });
      const sounds = (id) => page.waitForFunction((id) => {  // the chord, as the page says it is sounding
        const notes = [...document.querySelectorAll("#cBL .note")].map((n) => n.innerText).filter((t) => !t.includes("1/1"));
        return notes.length > 1 && notes.every((t) => t.includes("ET") === (id === "equal"));
      }, id, { timeout: 9000 });
      const press = (id) => page.click(`#families [data-value="${id}"]`);
      await page.click('[data-tab="harmony"]');
      await choose("Mode Collapse", "gypsy jazz"); await lit("equal"); await sounds("equal");
      await press("just"); await lit("just"); await sounds("just");
      await choose("Mode Collapse", "tango"); await page.waitForFunction(() => document.getElementById("credit").textContent.includes("tango"), null, { timeout: 5000 });
      await lit("just"); await sounds("just");
      await press("equal"); await lit("equal"); await sounds("equal");
    },
    "settings are kept for the next visit": async () => {
      await page.click('#keys [data-value="Ab"]'); await page.waitForTimeout(300);
      await page.reload(); await ready();
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value), "Ab");
    },
    "a link to a preset opens on it, and the address follows what is chosen": async () => {
      await page.goto("about:blank"); await page.goto(`${ours.url}#mode-collapse`); await ready(); await at("#mode-collapse");
      assert((await page.textContent("#credit")).includes("Mode Collapse"));
      assert.equal(await page.title(), "Mode Collapse");
      assert.equal(await page.locator(".evo-pending").count(), 0);
      await choose("Cognitive Surrender"); await at("#cognitive-surrender");
      await page.evaluate(() => { location.hash = "#night-drive"; });  // another link, with the page open
      await page.waitForFunction(() => document.title === "Night drive · Mode Collapse", null, { timeout: 5000 });
      const { names, tabs } = await page.evaluate(() => ({ names: JSON.parse(document.getElementById("baked").textContent).options.presets.map((p) => p.id),
        tabs: [...document.querySelectorAll("[data-tab]")].map((b) => b.dataset.tab) }));
      const links = names.map((n) => n.toLowerCase().replace(/[^a-z0-9]+/g, "-"));
      assert(new Set([...links, ...tabs]).size === links.length + new Set(tabs).size && links.every((l) => /^[a-z0-9-]+$/.test(l)));
      return `${links.length} presets`;
    },
    "a tune is chosen, and then a genre for it": async () => {
      const lit = () => page.evaluate(() => ["tunes", "genres"].map((row) => [...document.querySelectorAll(`#${row} .sel`)].map((b) => b.dataset.value).join()));
      const offered = () => page.evaluate(() => [...document.querySelectorAll("#genres .chip:not(:disabled)")].length);
      await page.click("#moodsBtn"); await tap("tunes", "Red Wing"); await at("#red-wing"); assert.deepEqual(await lit(), ["Red Wing", "as written"]);
      await tap("genres", "tango"); await at("#red-wing-tango"); assert.deepEqual(await lit(), ["Red Wing", "tango"]);
      await tap("tunes", "Down Yonder"); await at("#down-yonder-tango");  // the next tune stays in it
      await page.evaluate(() => { for (const [row, value] of [["tunes", "Big Sciota"], ["genres", "dub"]]) document.querySelector(`#${row} [data-value="${value}"]`).click(); });  // one straight after the other
      await at("#big-sciota-dub"); assert.deepEqual([await lit(), await offered()], [["Big Sciota", "dub"], 6]);
      await tap("tunes", "Cedar Point Reel"); await at("#cedar-point-reel");  // nobody has said that it may be changed
      assert.deepEqual([await lit(), await offered()], [["Cedar Point Reel", "as written"], 1]);
      assert((await page.textContent("#genreAbout")).includes("only as written"));
      await tap("tunes", "Solventless Hop"); await at("#solventless-hop"); assert.equal(await offered(), 6);
      await tap("moods", "Dawn"); await at("#dawn"); assert.equal(await page.isVisible("#moodsPop"), false);
      await page.click("#moodsBtn"); assert.deepEqual(await lit(), ["", ""]);
      await tap("genres", "acid techno"); await at("#solventless-hop-acid-techno");  // while something else plays, a genre is for the last tune
      await page.click("#moodsClose");
    },
    "once something is changed the address is plain, and opening it again keeps the change": async () => {
      await page.click('#keys [data-value="Eb"]'); await at("");
      await page.reload(); await ready(); await page.waitForTimeout(300);
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value + location.hash), "Eb");
    },
    "every link within the site leads somewhere": async () => {
      const found = [];
      for (const from of ["", "about.html", "licences/"]) {
        await page.goto(ours.url + from); if (!from) await ready();
        for (const link of await page.evaluate(() => [...document.links].map((a) => a.href))) if (link.startsWith(ours.origin)) { found.push(link); assert.equal((await fetch(link)).status, 200, link); }
      }
      return `${found.length} links`;
    },
    "on none of its pages was anything said, missing, or asked of another site": async () => { assert.deepEqual(said, []); assert.deepEqual(ours.missing, []); assert.deepEqual(elsewhere, []); },
    "the README's example plays, from another site": async () => {
      const readme = fs.readFileSync(path.join(__dirname, "..", "README.md"), "utf8"), example = readme.match(/```html\n([^]*?)```/)[1];
      const other = await serve((q, r) => { r.writeHead(200, { "Content-Type": "text/html" }); r.end("<!DOCTYPE html>" + example.replace("https://modecollapse.ragesoss.com/", ours.url)); });
      const its = await context.newPage(), faults = [];
      its.on("pageerror", (e) => faults.push(e.message)); its.on("console", (m) => faults.push(m.text()));
      await its.goto(other.origin); await its.waitForFunction(() => document.getElementById("play").onclick, null, { timeout: 9000 });
      await its.click("#play"); await its.waitForTimeout(150);
      const heard = await its.evaluate(() => listen(1));
      other.close();
      assert.deepEqual(faults, []); assert(heard.rms > -40, `${heard.rms} dB`);
    },
  });
  await b.close(); ours.close();
  console.log(`${which}: ${failed ? `${failed} failed` : "all passed"}`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log("FAIL", e.message.slice(0, 1500)); process.exit(1); });
