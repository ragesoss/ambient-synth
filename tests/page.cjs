// The page itself, in a browser:  node tests/page.cjs [chromium|webkit]
const fs = require("fs"), path = require("path");
const { serve, site, browser, run, assert } = require("./site.cjs"), made = require("./made.cjs");
const TUNES = { "Cedar Point Reel": "Marcel Ardans", "Chatbot Psychosis": "Sage Ross", "Cognitive Surrender": "Sage Ross", "Mode Collapse": "Sage Ross", "Perplexity Waltz": "Sage Ross", "Solventless Hop": "Sage Ross",
  "Em's Dash": "Sage Ross", "Golden Land o' Dreams": "Sage Ross", "Lando's Wager": "Sage Ross", "Shitposter's Hornpipe": "Sage Ross", "Red Wing": "Kerry Mills", "Down Yonder": "L. Wolfe Gilbert", "Big Sciota": "West Virginia" };

// In every page, before its own scripts: what it connects to the speakers can be listened to
const HOOK = () => {
  const connect = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function (to, ...a) { if (to instanceof AudioDestinationNode) window.lastNode = this; return connect.call(this, to, ...a); };
  // { seconds, rms, peak, bad }: what reaches the speakers from now on
  window.listen = async (seconds) => {
    if (window.keep?.context !== lastNode.context) {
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
  // These regression tests exercise the original desktop and phone layouts.
  // tests/listening.cjs covers the default player with the same controls and engine.
  const classicContext = async options => {
    const context = await b.newContext(options);
    await context.addInitScript(() => { if (location.protocol === "http:") sessionStorage.setItem("ambient.classic", "1"); });
    return context;
  };
  const context = await classicContext({ viewport: { width: 1280, height: 800 } }), said = [], elsewhere = [];
  await context.addInitScript(HOOK);
  await context.addInitScript(() => { const { getContext } = HTMLCanvasElement.prototype; HTMLCanvasElement.prototype.getContext = function (kind, how) { return getContext.call(this, kind, kind === "webgl2" ? { ...how, preserveDrawingBuffer: true } : how); }; });  // so that what a graphics card has drawn can be looked at here
  const watch = (page) => {
    page.on("console", (m) => { if (page.url() !== "about:blank" && !/GPU stall due to ReadPixels/.test(m.text())) said.push(`${m.type()} ${m.text()}`); });  // (Chrome asks for the tab's icon again when the address changes, and a blank page may not have it. The stall is by these tests, that look at what a graphics card has drawn)
    page.on("pageerror", (e) => said.push(`error ${e.message}`));
    page.on("request", (r) => { if (!/^(data|blob):/.test(r.url()) && !r.url().startsWith(ours.origin)) elsewhere.push(r.url()); });
    return page;
  };
  const page = watch(await context.newPage());
  const ready = () => page.waitForFunction(() => document.getElementById("status").textContent === "stopped", null, { timeout: 14000 });
  // The address, after the site's own: of "#red-wing-in-three-dub", as such a link was once, it is red-wing-dub/?metre=3
  const where = (page) => page.evaluate(() => location.href.replace(document.baseURI, ""));
  const METRES = { three: 3, four: 4, five: 5, seven: 7 }, pathOf = (hash) => { const [, name, metre, genre = ""] = hash.match(/^#(.+?)(?:-in-(three|four|five|seven)(-.+)?)?$/); return `${name}${genre}/${metre ? `?metre=${METRES[metre]}` : ""}`; };
  const at = (hash) => page.waitForFunction((to) => location.href === document.baseURI + to, hash[0] === "#" ? pathOf(hash) : hash, { timeout: 5000 });
  const shows = (text) => page.waitForFunction((t) => document.getElementById("playBtn").textContent === t, text, { timeout: 9000 });
  // For that long: everything that can be pressed whose inside the page replaces. A press on it at that moment is lost in Safari.
  const replaced = (seconds) => page.evaluate(async (seconds) => {
    const found = new Set(), o = new MutationObserver((all) => { for (const m of all) { const e = m.target.closest("button, a, label, select, summary"); if (e) found.add(e.id || e.className || e.textContent); } });
    o.observe(document.body, { subtree: true, childList: true }); await new Promise((r) => setTimeout(r, 1000 * seconds)); o.disconnect();
    return [...found];
  }, seconds);
  // What the stage shows: which art, by its chip and by the address, and whether the wheel is in sight
  // (which is as the link was, until everything is loaded)
  const seen = (page) => page.evaluate(() => { const art = document.querySelector("#art canvas"), chip = document.querySelector("#artChips .sel")?.dataset.value ?? null;
    return { art: art && chip, link: location.hash ? new URLSearchParams(location.search).get("study")?.toLowerCase().replace(/ /g, "-") ?? location.hash.slice(1) : [...location.pathname.matchAll(/([^/]+)\//g)].map((x) => x[1]).at(-1), wheel: getComputedStyle(document.getElementById("wheel")).visibility === "visible" }; });
  const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-"), [WHEEL, ART] = [{ art: null, link: "disco", wheel: true }, (name) => ({ art: name, link: slug(name), wheel: false })];
  const pick = async (page, name) => { if (!await page.isVisible("#wall")) await page.click("#wallOpen"); await page.click(`#artChips >> text=${name}`); };  // from the gallery
  // The art, small; and how far two of those are apart, 0 to 255
  const look = (page) => page.evaluate(() => { const c = document.createElement("canvas"); c.width = c.height = 96; const d = c.getContext("2d"); d.drawImage(document.querySelector("#art canvas"), 0, 0, 96, 96); return [...d.getImageData(0, 0, 96, 96).data]; });
  // window.lab(): a picture by itself, over the page, to be given what it is given; and window.pictures, that is art.js
  const lab = () => page.evaluate(async () => {
    window.pictures = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/art.js`, document.baseURI));
    window.lab = () => {
        const box = document.createElement("div"), failed = [], wrong = []; box.style.cssText = "position:fixed;left:0;top:0;width:400px;height:300px"; document.body.append(box);
        const art = new pictures.Art(box, (name) => failed.push(name)), small = document.createElement("canvas").getContext("2d", { willReadFrequently: true }); small.canvas.width = small.canvas.height = 96;
        const look = () => { small.clearRect(0, 0, 96, 96); small.drawImage(box.querySelector("canvas"), 0, 0, 96, 96); return small.getImageData(0, 0, 96, 96).data.join(); };
        const until = async (what, is) => { for (const end = performance.now() + 4000; !is(); await new Promise((r) => setTimeout(r, 30))) if (performance.now() > end) { wrong.push(what); return; } };
        const EVENTS = ["bass", "bassheld", "melody", "stab", "arp", "glint"].map((kind, i) => ({ kind, t: 1, at: 200 * i, dur: 0.5 })).concat({ kind: "chord", t: 1, root: 0, dur: 2 }, { kind: "drum", t: 1, part: "kick", v: 0.9 });
        const names = (given) => [...new Set(given.map((s) => s.name))].sort().join();
        return { box, failed, wrong, art, small, look, until, EVENTS, names };
    };
  });
  const apart = (a, b) => a.reduce((sum, v, i) => sum + Math.abs(v - b[i]), 0) / a.length;
  const tap = (row, value) => page.click(`#${row} [data-value="${value}"]`);
  const choose = async (tune, genre = "") => { await page.click('[data-tab="tune"]'); await tap("pickTune", tune); await tap("pickGenre", genre); };  // one straight after the other

  const failed = await run({
    "it loads, silent until Play is tapped": async () => {
      await page.goto(ours.url); await ready();
      if (which === "chromium") assert.equal(await page.evaluate(() => lastNode.context.state), "suspended");
      assert.deepEqual(await replaced(2.2), []);
    },
    "the written line evolves silently on the phone and the wide page, with a real lock, reset and Undo": async () => {
      const c = await classicContext({ viewport: { width: 390, height: 844 } });
      const p = watch(await c.newPage());
      try {
        await p.goto(ours.url + "#red-wing");
        await p.waitForFunction(() => document.title.startsWith("Red Wing") && document.querySelector("#status").textContent === "stopped");
        await p.click("#musicBtn");
        await p.click('[data-tab="melody"]:visible');
        await p.waitForSelector("#scoreForm:visible");
        const version = (n) => p.waitForFunction((n) => document.querySelector("#scoreVersion").textContent ===
          (n ? `Score · ${n} edit${n > 1 ? "s" : ""}` : "Original score"), n);
        await version(0);
        await p.click("#scoreEdit"); await version(1);
        assert(await p.isVisible("#scoreChanges") && await p.locator("#scoreRoll .changed, #scoreRoll .former").count());
        assert.match(await p.textContent("#credit"), /melody varied/);
        const saved = p.url();
        assert(saved.includes("set="));
        await p.click("#scoreFlow");
        assert(!await p.isChecked("#ev-line-on"));
        await p.click("#ev-line-on");
        await p.waitForFunction(() => document.querySelector("#ev-melody").value === "0.35");
        await p.click('#ev-mixes [data-value="full"]');
        await p.click("#ev-linked");
        await p.click("#ev-arrivals");
        await p.click('[data-lock="melody.line"]');
        await p.waitForSelector("#ev-line-now:disabled");
        assert(await p.isDisabled("#ev-line-reset"));
        await p.click('[data-lock="melody.line"]');
        await p.waitForSelector("#ev-line-now:enabled");
        await p.click("#ev-line-now");
        await p.waitForFunction(() => document.querySelector("#ev-line-view").textContent.includes("Version 2"));
        await p.setViewportSize({ width: 1280, height: 820 });
        await p.waitForSelector("#musicSheet", { state: "hidden" });
        if (await p.isVisible("#controlsBtn")) await p.click("#controlsBtn");
        await p.click('[data-tab="flow"]:visible');
        await p.click("#ev-line-reset");
        await p.waitForFunction(() => document.querySelector("#ev-line-view").textContent.includes("Original"));
        await p.click("#ev-line-undo");
        await p.waitForFunction(() => document.querySelector("#ev-line-view").textContent.includes("Version 2"));
        await p.click("#ev-line-view"); await version(2);
        assert.equal(await p.textContent("#status"), "stopped");
        await p.goto("about:blank"); await p.goto(ours.url + new URL(saved).search + "#red-wing");
        await p.click('[data-tab="melody"]:visible');
        await version(1);
        assert(await p.isVisible("#scoreChanges"));
      } finally { await c.close(); }
    },
    "from there it is one tap to a genre, with a tune, and one to a tune, which stays in that genre; and what is chosen has a link": async () => {
      const lit = () => page.evaluate(() => ["pickTune", "pickGenre"].map((row) => document.querySelector(`#${row} .sel`)?.dataset.value));
      const open = () => page.evaluate(() => [...document.querySelectorAll("#layout .panel:not(.stage)")].filter((p) => p.offsetHeight).map((p) => p.dataset.id).join());
      assert.deepEqual([await lit(), await open()], [[undefined, undefined], "tune"]);  // the tab that the page opens on
      assert.equal(await page.innerText('[data-tab="tune"]'), "Tune & genre");  // no tune is needed to play
      await page.click('#pickGenre [data-value="tango"]'); await at("#mode-collapse-tango");
      assert.deepEqual(await lit(), ["Mode Collapse", "tango"]);
      await page.click('[data-tab="beat"]'); assert.equal(await open(), "beat");
      assert.equal(await page.innerText('[data-tab="tune"] .picknow'), "Mode Collapse · Tango");  // it says so there, whichever tab is open
      await page.click('[data-tab="tune"]');
      await page.click('#keys [data-value="D"]'); await at("mode-collapse-tango/?key=D");
      await page.click('#pickGenre [data-value="dub"]'); await page.waitForFunction(() => document.getElementById("credit").textContent.includes("dub"));
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value), "D");  // the same tune, in the key that it was in
      await page.click('#pickTune [data-value="Mode Collapse"]'); await at("#mode-collapse-dub");  // and once more, as it was
      await page.click('#pickTune [data-value="Perplexity Waltz"]'); await at("#perplexity-waltz-dub");
      assert.deepEqual(await lit(), ["Perplexity Waltz", "dub"]);
      assert((await page.textContent("#credit")).startsWith("Perplexity Waltz, dub"));
      await page.evaluate(() => { location.hash = "#cedar-point-reel-tango"; });
      await page.waitForFunction(() => document.getElementById("credit").textContent.startsWith("Cedar Point Reel, tango"));
      assert.deepEqual(await lit(), ["Cedar Point Reel", "tango"]);
      await at("#cedar-point-reel-tango");
      await page.click('#pickGenre [data-value=""]'); await at("#cedar-point-reel");
    },
    "a tune plays": async () => {
      await choose("Cedar Point Reel"); await page.click("#playBtn", { delay: 1200 }); await shows("Stop");  // held while the page renders
      await page.waitForTimeout(1200);
      const [heard, gone] = await Promise.all([page.evaluate(() => listen(2)), replaced(2)]);
      assert.deepEqual(gone, []);
      assert(heard.bad === 0 && heard.rms > -40 && heard.rms < -12 && heard.peak < -0.5, JSON.stringify(heard));
      return `${heard.rms.toFixed(1)} dB, peak ${heard.peak.toFixed(1)}`;
    },
    "and the next, whichever it is, and it says whose it is": async () => {
      for (const [tune, maker] of Object.entries(TUNES)) {
        await choose(tune);
        await page.waitForFunction(([tune, maker]) => [tune, maker].every((x) => document.getElementById("credit").textContent.includes(x)), [tune, maker], { timeout: 5000 });
        await shows("Stop");
      }
    },
    "Stop is heard at once, and Play begins again in time": async () => {
      await page.click("#playBtn"); await shows("Play"); await page.waitForTimeout(700);
      const heard = await page.evaluate(() => listen(0.5));
      assert(heard.rms < -55, `after Stop: ${heard.rms} dB`);
      await page.evaluate(async () => {
        const { Engine } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/engine.js`, document.baseURI)), { apply } = Engine.prototype;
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
      const press = async (id) => { await page.click('[data-tab="harmony"]'); await page.click(`#families [data-value="${id}"]`); };
      await choose("Mode Collapse", "gypsy jazz"); await lit("equal"); await sounds("equal");
      await press("just"); await lit("just"); await sounds("just");
      await choose("Mode Collapse", "tango"); await page.waitForFunction(() => document.getElementById("credit").textContent.includes("tango"), null, { timeout: 5000 });
      await lit("just"); await sounds("just");
      await press("equal"); await lit("equal"); await sounds("equal");
    },
    "a score of your own is a tune like the others: it plays, in a genre too, is there at the next visit, and can be removed": async () => {
      const own = () => page.evaluate(() => [...document.querySelectorAll("#pickTune .own")].map((b) => b.textContent + (b.classList.contains("sel") ? " *" : "")).join());
      const has = (what) => page.waitForFunction((what) => [...document.querySelectorAll("#pickTune .own")].map((b) => b.textContent + (b.classList.contains("sel") ? " *" : "")).join() === what, what, { timeout: 9000 });
      const { score, file } = made;
      await choose("Mode Collapse", "dub");
      await page.click('[data-tab="flow"]');
      await page.setInputFiles("#bringFile", file("a.musicxml", score)); await has("Brought & Played *");
      assert(await page.isVisible("#pickOwn"));  // the tab opens where it says what was read
      await page.waitForFunction(() => document.getElementById("credit").textContent.startsWith("Brought & Played, dub"));  // in the genre that was chosen
      await at("");  // a link to it would lead nobody else anywhere
      await page.click("#shareBtn"); assert.match(await page.textContent("#toast"), /^Your own score is only on this computer/);
      assert((await page.textContent("#pickOwn")).includes("4 bars in 4/4"));
      if (await page.textContent("#playBtn") === "Play") { await page.click("#playBtn"); await shows("Stop"); }
      await page.click('#pickGenre [data-value=""]'); await page.waitForTimeout(1500);
      const heard = await page.evaluate(() => listen(2));
      assert(heard.bad === 0 && heard.rms > -40 && heard.peak < -0.5, JSON.stringify(heard));
      const melody = async (part) => { await page.selectOption("#pickOwn select", part); await page.waitForFunction((part) => document.querySelector(`#pickOwn option[value="${part}"]`)?.defaultSelected, part, { timeout: 9000 }); };  // (its value is the new one before the page has done anything)
      await melody("1");
      assert.equal(await own(), "Brought & Played *");
      await page.setInputFiles("#bringFile", file("b.xml", "<html/>"));
      await page.waitForFunction(() => document.getElementById("toast").textContent.includes("MusicXML"), null, { timeout: 5000 });
      // What is said while the page is at something else is not taken away when that is done; by what is done after it, it is
      const key = (k, then = "") => page.evaluate(([k, then]) => { document.querySelector(`#keys [data-value="${k}"]`).click(); if (then) document.getElementById(then).click(); }, [k, then]).then(() => page.waitForFunction((k) => document.querySelector("#keys .sel").dataset.value === k, k, { timeout: 9000 }));
      await key("D", "shareBtn"); assert.match(await page.textContent("#toast"), /^Your own score is only/);
      await key("E"); assert.equal(await page.textContent("#toast"), "");
      await page.reload(); await ready(); await has("Brought & Played *");
      await page.click("#pickOwn button"); await has("");
      assert(await page.isHidden("#pickOwn"));
      return `${heard.rms.toFixed(1)} dB`;
    },
    "in a recording the notes, the chords, the key and the beat are found, where they are plain": async () => {
      const its = await page.evaluate(async ([music, spectrum, chords]) => {
        const { Listener } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/recording.js`, document.baseURI)), RATE = 48000;
        [music, spectrum] = [music, spectrum].map((f) => eval(`(${f})`)); const sound = music(chords), hears = new Listener(RATE), all = [];
        for (let t = 0.02; t < 2 * chords.length; t += 1 / 60) all.push(...hears.hear(t, spectrum(sound, Math.round(t * RATE), 1024), spectrum(sound, Math.round(t * RATE), 4096)));
        return { all, key: hears.key, beat: hears.beat };
      }, [made.music.toString(), made.spectrum.toString(), made.CHORDS]);
      const of = (kind) => its.all.filter((e) => e.kind === kind), known = (from) => [...Array(24)].map((_, b) => from(made.CHORDS[Math.floor(b / 4)], b % 4)), key = (e) => of("chord").findLast((c) => c.t <= e.t)?.key ?? 0;
      const found = (kind, notes) => notes.filter((n, b) => of(kind).some((e) => Math.abs(e.t - b / 2 - 0.02) < 0.06 && Math.abs(e.at - 1200 + 100 * e.key_ - 100 * n) < 40)).length;
      for (const e of its.all) e.key_ = key(e);  // (what is told of a pitch is from the home note that there is then)
      const bass = found("bass", known((chord) => chord[0] - 24)), melody = found("melody", known((chord, b) => chord[b % 3] + 12)), names = made.CHORDS.map((c, i) => of("chord").filter((e) => e.t > 2 * i + 0.1 && e.t < 2 * i + 2).at(-1)?.name);
      assert(bass > 20 && melody > 20, `${bass} notes of the bass and ${melody} of the melody, of 24 each`);
      assert.deepEqual(names, ["7", "0", "2", "4m", "0", "7"]); assert.equal(its.key, 7); assert(Math.abs(its.beat - 0.5) < 0.01, its.beat);
      const beats = of("step").filter((e) => e.k % 4 === 0 && e.t > 6).map((e) => Math.abs(e.t * 2 - Math.round(e.t * 2)) / 2); assert(Math.max(...beats) < 0.05, beats.join()); assert(of("drum").length > 8);
      return `${bass} and ${melody} of 24`;
    },

    "a microphone's sound is as loud as it happens to be, with a room's noise in it: before anyone plays nothing is found, and then most of the same": async () => {
      const its = await page.evaluate(async ([music, spectrum, chords]) => {
        const { Listener } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/recording.js`, document.baseURI)), RATE = 48000, QUIET = 1.5;  // s, before the music
        [music, spectrum] = [music, spectrum].map((f) => eval(`(${f})`)); const its = music(chords), out = {}; let seed = 7; const noise = () => (seed = (seed * 16807) % 2147483647) / 1073741823 - 1;
        for (const [name, gain] of [["near", 0.25], ["far", 0.02]]) {
          const sound = new Float32Array(QUIET * RATE + its.length).map((_, i) => gain * (its[i - QUIET * RATE] ?? 0) + 0.0002 * noise()), hears = new Listener(RATE, true), all = []; let level = 0;
          for (let t = 0.02; t < sound.length / RATE; t += 1 / 60) { all.push(...hears.hear(t, spectrum(sound, Math.round(t * RATE), 1024), spectrum(sound, Math.round(t * RATE), 4096))); level = Math.max(level, hears.level); }
          out[name] = { before: all.filter((e) => e.kind !== "step" && e.t < QUIET).length, level, key: hears.key, beat: hears.beat, all: all.filter((e) => e.t > QUIET).map((e) => ({ ...e, t: e.t - QUIET })) };
        }
        return out;
      }, [made.music.toString(), made.spectrum.toString(), made.CHORDS]);
      const said = [];
      for (const [name, { before, level, key, beat, all }] of Object.entries(its)) {
        const near = (kind) => [...Array(24)].filter((_, b) => all.some((e) => e.kind === kind && Math.abs(e.t - b / 2 - 0.02) < 0.06)).length, chords = made.CHORDS.map((c, i) => all.filter((e) => e.kind === "chord" && e.t > 2 * i + 0.1 && e.t < 2 * i + 2).at(-1)?.name);
        said.push(`${name}: ${near("bass")} and ${near("melody")} of 24, ${chords}, key ${key}, beat ${beat.toFixed(2)}, level ${level.toFixed(2)}`);
        assert(before === 0 && level > 0.1 && level <= 1, said.at(-1)); assert(near("bass") > 18 && near("melody") > 18, said.at(-1)); assert(Math.abs(beat - 0.5) < 0.02, said.at(-1)); assert(["7", "0", "2", "4m", "0", "7"].filter((x, i) => x === chords[i]).length > 4, said.at(-1)); assert.equal(key, 7);
      }
      return said.join("; ");
    },
    "a recording of your own is played as it is, and moves the pictures; it can be held and sought in, and a tune takes its place": async () => {
      const file = { name: "Down by the Test.wav", mimeType: "audio/wav", buffer: made.wav(made.music(made.CHORDS)) }, dim = (what) => page.evaluate((what) => [...document.querySelectorAll(what)].every((b) => b.disabled), what);
      await page.click("#playBoxBtn"); assert(await page.isVisible("#playDrop") && await page.isHidden("#bringBox"));
      await page.setInputFiles("#playFile", { name: "no.mp3", mimeType: "audio/mpeg", buffer: Buffer.from("not a sound") }); await page.waitForFunction(() => /cannot play that file/.test(document.getElementById("toast").textContent) && !document.getElementById("app").classList.contains("recorded"));
      await page.evaluate(([name, type, data]) => { const to = new DataTransfer(); to.items.add(new File([Uint8Array.from(atob(data), (c) => c.charCodeAt(0))], name, { type })); document.body.dispatchEvent(new DragEvent("drop", { dataTransfer: to, bubbles: true, cancelable: true })); }, [file.name, file.mimeType, file.buffer.toString("base64")]);  // let go of anywhere
      await page.waitForFunction(() => document.getElementById("whereTime").textContent === "0:00 / 0:12"); assert.equal(await page.title(), "Down by the Test · Mode Collapse"); assert(await page.isVisible("#art canvas"));  // a picture is there by itself, as the wheel has nothing to show
      assert(await dim('.tabrow button, #viewChips [data-value=""], #wall [data-value=""]') && await page.isHidden("#pickGenre") && await page.isHidden("#keys")); await page.click("#shareBtn"); assert.match(await page.textContent("#toast"), /^Your own recording is only on this computer/);
      await pick(page, "Flow"); await page.evaluate(() => { window.lit = {}; const { animate } = Element.prototype; Element.prototype.animate = function (...a) { const its = this.dataset?.value; if (its) lit[its] = (lit[its] ?? 0) + 1; return animate.apply(this, a); }; });
      await page.click("#mixBtn"); await page.click("#playBtn"); await shows("Pause"); await page.waitForFunction(() => ["bass", "chord", "melody", "drum"].every((name) => lit[name] > (name === "chord" ? 0 : 2)), null, { timeout: 9000 });  // it is heard, and moves the picture
      const heard = await page.evaluate(() => listen(1)); assert(heard.bad === 0 && heard.rms > -45, JSON.stringify(heard));
      await page.evaluate(() => { const its = document.getElementById("where"); its.value = 10; its.dispatchEvent(new Event("input")); }); await page.waitForFunction(() => /^0:1[01] /.test(document.getElementById("whereTime").textContent));
      await page.click("#playBtn"); await shows("Play"); assert.equal(await page.textContent("#status"), "paused"); await page.waitForTimeout(500); const held = await look(page); await page.waitForTimeout(700); assert.deepEqual(await look(page), held);  // the picture stands still, and has not gone to rest
      await page.click("#playBtn"); await page.waitForFunction(() => document.getElementById("status").textContent === "stopped" && document.getElementById("playBtn").textContent === "Play", null, { timeout: 9000 });  // to its end
      if (await page.isVisible("#controlsBtn")) await page.click("#controlsBtn"); await page.click('[data-tab="tune"]:visible'); await page.click('#pickTune [data-value="Big Sciota"]'); await page.waitForFunction(() => document.title === "Big Sciota · Mode Collapse"); assert(await page.isHidden("#whereBox") && !await dim(".tabrow button"));
      await page.click("#playBtn"); await shows("Stop"); return `${heard.rms.toFixed(1)} dB`;
    },

    "the microphone moves the pictures too: only once it may, unheard, and Stop turns it off": async () => {  // (its place is taken by music that is made here)
      const text = (id, what) => page.waitForFunction(([id, what]) => new RegExp(what).test(document.getElementById(id).textContent), [id, what]), box = async () => { if (await page.isHidden("#playBox")) await page.click("#playBoxBtn"); };
      await page.evaluate(async (data) => {
        const context = new AudioContext(), music = await context.decodeAudioData(Uint8Array.from(atob(data), (c) => c.charCodeAt(0)).buffer), room = context.createBuffer(1, context.sampleRate, context.sampleRate); room.getChannelData(0).forEach((_, i, x) => { x[i] = 0.0002 * (2 * Math.random() - 1); });
        window.microphone = { asked: [], tracks: [], refuse: "NotAllowedError" };
        navigator.mediaDevices.getUserMedia = async (what) => {
          microphone.asked.push(what); if (microphone.refuse) throw new DOMException("no", microphone.refuse); await context.resume();
          const to = context.createMediaStreamDestination(), gain = new GainNode(context, { gain: 0.3 }); gain.connect(to);
          for (const [buffer, after, by] of [[music, 1.2, gain], [room, 0, to]]) { const from = new AudioBufferSourceNode(context, { buffer, loop: true }); from.connect(by); from.start(context.currentTime + after); }
          microphone.tracks.push(...to.stream.getTracks()); return to.stream;
        };
      }, made.wav(made.music(made.CHORDS)).toString("base64"));
      if (await page.textContent("#playBtn") === "Play") await page.click("#playBtn"); await text("status", "^playing$");
      await page.evaluate(() => { const { connect } = AudioNode.prototype; window.outs = []; AudioNode.prototype.connect = function (to, ...a) { if (to instanceof AudioDestinationNode) outs.push(this); return connect.call(this, to, ...a); }; });  // all that goes to the speakers from now on
      await box(); await page.click("#playMic"); await text("toast", "may not use the microphone"); assert.equal(await page.textContent("#status"), "playing"); assert(!await page.evaluate(() => document.getElementById("app").classList.contains("recorded")));  // refused: our music goes on
      await page.evaluate(() => { microphone.refuse = ""; document.getElementById("toast").textContent = ""; const { resume } = AudioContext.prototype; window.stuck = () => { AudioContext.prototype.resume = function () { return this.sampleRate === 48000 && this.baseLatency < 1 && microphone.tracks.length ? Promise.reject(new DOMException("no", "InvalidStateError")) : resume.call(this); }; return () => { AudioContext.prototype.resume = resume; }; }; window.unstick = stuck(); });
      await page.click("#playMic"); await text("toast", "."); await page.evaluate(() => unstick()); assert.deepEqual(await page.evaluate(() => microphone.tracks.map((t) => t.readyState)), ["ended"]);  // it was let, and then there is no sound to be had: it is not left on
      await page.evaluate(() => { window.lit = {}; const { animate } = Element.prototype; Element.prototype.animate = function (...a) { const its = this.dataset?.value; if (its) lit[its] = (lit[its] ?? 0) + 1; return animate.apply(this, a); }; });
      await page.click("#playMic"); await shows("Stop"); await text("status", "^listening$"); assert.equal(await page.title(), "Microphone · Mode Collapse"); assert(await page.isVisible("#levelBox") && await page.isHidden("#whereBox") && await page.isHidden("#volume") && await page.isVisible("#art canvas"));
      assert.deepEqual(await page.evaluate(() => microphone.asked.at(-1)), { audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
      await page.click("#shareBtn"); await text("toast", "^What the microphone hears is only here");
    },
    "what it hears is not played, and Stop turns it off; so does pulling it out, and a tune": async () => {
      const text = (id, what) => page.waitForFunction(([id, what]) => new RegExp(what).test(document.getElementById(id).textContent), [id, what]);
      await pick(page, "Flow"); if (await page.isHidden("#mix")) await page.click("#mixBtn"); await page.evaluate(() => { lit = {}; }); await page.waitForFunction(() => ["bass", "chord", "melody", "drum"].every((name) => lit[name] > 0) && +document.getElementById("level").style.getPropertyValue("--level") > 0.1, null, { timeout: 12000 });
      await pick(page, "Spectrogram"); await page.waitForTimeout(1500); const seen = await look(page); await page.waitForTimeout(500); assert.notDeepEqual(await look(page), seen);  // and what is drawn from the sound itself
      assert.deepEqual(await page.evaluate(() => outs.map((node) => node.gain?.value)), [0]);  // that one is for the spectrogram, and is silent
      await page.click("#playBtn"); await shows("Listen"); assert.equal(await page.textContent("#status"), "microphone off"); assert.deepEqual(await page.evaluate(() => microphone.tracks.map((t) => t.readyState)), ["ended", "ended"]);
      await page.click("#playBtn"); await shows("Stop"); await page.evaluate(() => microphone.tracks.at(-1).dispatchEvent(new Event("ended"))); await shows("Listen"); await text("toast", "was disconnected");  // it was pulled out
      await page.click("#playBtn"); await shows("Stop"); if (await page.isVisible("#controlsBtn")) await page.click("#controlsBtn"); await page.click('[data-tab="tune"]:visible'); await page.click('#pickTune [data-value="Big Sciota"]'); await page.waitForFunction(() => document.title === "Big Sciota · Mode Collapse"); assert(await page.isHidden("#levelBox") && await page.isVisible("#volume")); assert(await page.evaluate(() => microphone.tracks.length === 4 && microphone.tracks.every((t) => t.readyState === "ended")));
      await page.click("#playBtn"); await shows("Stop");
    },
    "the button for it says what it takes, and there a file can be chosen, or let go of": async () => {
      const box = () => page.isVisible("#bringBox"), tune = () => page.locator("#pickTune .own").count();
      await page.click('[data-tab="tune"]'); assert.equal(await box(), false);
      let asked = 0; const count = () => { asked++; }; page.on("filechooser", count);
      await page.click("#bringBtn"); assert(await box()); assert.equal(asked, 0);  // first it says what it is about
      const says = await page.innerText("#bringBox"); for (const word of ["MusicXML", ".mxl", "MuseScore", "6/8", "not sent anywhere"]) assert(says.includes(word), word);
      const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.click("#bringChoose")]); assert(!chooser.isMultiple()); page.off("filechooser", count);
      await page.click("#bringBtn"); assert.equal(await box(), false);
      await page.click('[data-tab="sound"]');
      const files = (text) => page.evaluateHandle((text) => { const d = new DataTransfer(); d.items.add(new File([text], "dropped.musicxml")); return d; }, text);
      const measure = `<measure><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>${["C", "E", "G", "E"].map((n) => `<note><pitch><step>${n}</step><octave>5</octave></pitch><duration>1</duration></note>`).join("")}</measure>`;
      const dataTransfer = await files(`<score-partwise><work><work-title>Dropped</work-title></work><part-list><score-part id="a"><part-name>Flute</part-name></score-part></part-list><part id="a">${measure}</part></score-partwise>`);
      await page.dispatchEvent("body", "dragover", { dataTransfer });  // held over the page, with another tab open
      assert(await box() && await page.evaluate(() => document.getElementById("bringDrop").classList.contains("over")));
      await page.dispatchEvent("#bringDrop", "drop", { dataTransfer });
      await page.waitForFunction(() => document.querySelector("#pickTune .own.sel")?.textContent === "Dropped", null, { timeout: 9000 });
      assert.deepEqual([await box(), await tune()], [false, 1]);
      await page.click("#pickOwn button"); await page.waitForFunction(() => !document.querySelector("#pickTune .own"), null, { timeout: 5000 });
    },
    "settings are kept for the next visit": async () => {
      await page.click('#keys [data-value="Ab"]'); await page.waitForTimeout(300);
      await page.reload(); await ready();
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value), "Ab");
      await page.click('#keys [data-value="E"]'); await page.waitForFunction(() => document.querySelector("#keys .sel").dataset.value === "E");
      await page.reload(); await ready();  // at once
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value), "E");
      await page.click('#keys [data-value="Ab"]'); await page.waitForTimeout(300);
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
    "a link that is opened while the page waits for an answer is followed all the same": async () => {
      for (const [hash, name] of [["#cedar-point-reel-tango", "Cedar Point Reel, tango"], ["#night-drive", "Night drive"]]) {
        await page.evaluate((hash) => {  // the next time it asks how things stand, the answer is there before the link is heard of
          const post = Worker.prototype.postMessage;
          Worker.prototype.postMessage = function (m, ...a) {
            post.call(this, m, ...a);
            if (!JSON.stringify(m).includes("/api/status")) return;
            Worker.prototype.postMessage = post;
            const began = performance.now(); while (performance.now() - began < 300);
            location.hash = hash;
          };
        }, hash);
        await page.waitForFunction((n) => document.title === `${n} · Mode Collapse`, name, { timeout: 5000 }); await at(hash);
      }
    },
    "in the Presets window too a tune is chosen, and then a genre for it": async () => {
      const lit = () => page.evaluate(() => ["tunes", "genres"].map((row) => [...document.querySelectorAll(`#${row} .sel`)].map((b) => b.dataset.value).join()));
      const offered = () => page.evaluate(() => [...document.querySelectorAll("#genres .chip:not(:disabled)")].length);
      await page.click("#moodsBtn"); await tap("tunes", "Red Wing"); await at("#red-wing"); assert.deepEqual(await lit(), ["Red Wing", "as written"]);
      await tap("genres", "tango"); await at("#red-wing-tango"); assert.deepEqual(await lit(), ["Red Wing", "tango"]);
      await tap("tunes", "Down Yonder"); await at("#down-yonder-tango");  // the next tune stays in it
      await page.evaluate(() => { for (const [row, value] of [["tunes", "Big Sciota"], ["genres", "dub"]]) document.querySelector(`#${row} [data-value="${value}"]`).click(); });  // one straight after the other
      await at("#big-sciota-dub"); assert.deepEqual([await lit(), await offered()], [["Big Sciota", "dub"], 19]);
      await tap("tunes", "Cedar Point Reel"); await at("#cedar-point-reel-dub");  // in every genre too, in the spirit of the folk process
      assert.deepEqual([await lit(), await offered()], [["Cedar Point Reel", "dub"], 19]);
      await tap("tunes", "Solventless Hop"); await at("#solventless-hop-dub");
      await tap("moods", "Dawn"); await at("#dawn"); assert.equal(await page.isVisible("#moodsPop"), false);
      await page.click("#moodsBtn"); assert.deepEqual(await lit(), ["", ""]);
      await tap("genres", "acid techno"); await at("#solventless-hop-acid-techno");  // while something else plays, a genre is for the last tune
      await page.click("#moodsClose");
    },
    "a tune can be had in another time signature, as it was written and in a genre whose band has it": async () => {
      const lit = () => page.evaluate(() => ["pickTune", "pickMetre", "pickGenre"].map((row) => document.querySelector(`#${row} .sel`)?.dataset.value ?? null));
      const off = () => page.evaluate(() => [...document.querySelectorAll("#pickMetre :disabled")].map((b) => b.textContent));
      await page.click('[data-tab="tune"]');
      await tap("pickGenre", ""); await tap("pickTune", "Red Wing"); await at("#red-wing"); await page.click('#keys [data-value="Eb"]'); await at("red-wing/?key=Eb");
      await tap("pickMetre", "3"); await page.waitForFunction(() => document.querySelector("#pickMetre .sel").dataset.value === "3"); assert.deepEqual([await lit(), await off()], [["Red Wing", "3", ""], []]);  // it stays in the key that it is in
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value), "Eb");
      await tap("pickTune", "Big Sciota"); await at("#big-sciota-in-three");  // the next tune is in it too
      await tap("pickGenre", "techno punk"); await at("#big-sciota-in-three-techno-punk"); assert.deepEqual([await lit(), await off()], [["Big Sciota", "3", "techno punk"], ["5/4", "7/4"]]);
      await tap("pickMetre", "4"); await at("#big-sciota-techno-punk"); await tap("pickMetre", "3"); await at("#big-sciota-in-three-techno-punk");
      await tap("pickGenre", "tango"); await at("#big-sciota-tango"); assert.deepEqual([await lit(), await off()], [["Big Sciota", "4", "tango"], ["3/4", "5/4", "7/4"]]);
      await tap("pickGenre", "math rock"); await at("#big-sciota-math-rock"); assert.deepEqual([await lit(), await off()], [["Big Sciota", "7", "math rock"], []]);  // which counts it in seven by itself
      const says = () => page.innerText("#pickMetreAbout"); assert.match(await says(), /^Each bar is 7\/8, .* It was written in 4\/4\.$/);
      await tap("pickTune", "Red Wing"); await at("#red-wing-math-rock"); assert.match(await says(), /^Seven beats to the bar: four and three\. It was/); await tap("pickTune", "Big Sciota"); await at("#big-sciota-math-rock");
      await tap("pickMetre", "4"); await at("#big-sciota-in-four-math-rock"); assert.deepEqual(await lit(), ["Big Sciota", "4", "math rock"]);
      await tap("pickMetre", "7"); await at("#big-sciota-math-rock"); await tap("pickTune", "Mode Collapse"); await at("#mode-collapse-math-rock"); assert.deepEqual(await lit(), ["Mode Collapse", "5", "math rock"]);
      await tap("pickGenre", "ambient"); await at("#mode-collapse-ambient"); assert.deepEqual([await lit(), await off()], [["Mode Collapse", "3", "ambient"], []]);  // which leaves it in its own
      await page.evaluate(() => { location.hash = "#mode-collapse-in-five"; }); await page.waitForFunction(() => document.title === "Mode Collapse in five"); assert.deepEqual(await lit(), ["Mode Collapse", "5", ""]);
      await page.evaluate(() => { location.hash = "#dawn"; }); await page.waitForFunction(() => document.title.startsWith("Dawn"));  // with no tune the music that is made up is in it
      await tap("pickMetre", "7"); await page.waitForFunction(() => document.querySelector("#pickMetre .sel").dataset.value === "7"); assert.deepEqual(await lit(), [null, "7", null]);
    },
    "once something is changed the address says so, and opening it again keeps the change": async () => {
      await page.click('#keys [data-value="Eb"]'); await at("dawn/?metre=7&key=Eb");
      await page.reload(); await ready(); await page.waitForTimeout(300);
      assert.equal(await page.evaluate(() => document.querySelector("#keys .sel").dataset.value + document.querySelector("#pickMetre .sel").dataset.value), "Eb7"); await at("dawn/?metre=7&key=Eb");
    },
    "a shared link opens on just what was set and seen": async () => {
      // Of the picture: the parts that do not move it, its own controls, and the tonic's pattern in this key. And a setting that has no word of its own
      await page.goto("about:blank"); await page.goto(`${ours.url}red-wing-dub/entropy/?key=Gb&tempo=96&without=drum+pluck&drift=60&response=140&tonic=Halo`); await ready(); await page.waitForSelector("#art canvas");
      const FIRST = "red-wing-dub/entropy/?key=Gb&tempo=96&without=drum+pluck&tonic=Halo&drift=60&response=140"; await at(FIRST); assert.equal(await page.title(), "Red Wing, dub · Mode Collapse");
      const stands = (page) => page.evaluate(() => [document.querySelector("#keys .sel").dataset.value, document.querySelector("#timeText").textContent.match(/\d+ BPM/)?.[0], document.querySelector("#artChips .sel").dataset.value,
        [...document.querySelectorAll("#mix .chip:not(.sel)")].map((x) => x.textContent).join(), ...[...document.querySelectorAll("#mix select, #mix input")].map((x) => x.value), document.getElementById("shape-space")?.value].join(" | "));
      const first = await stands(page); assert.match(first, /^F# \| 96 BPM \| Entropy \| Arp,Drums \|  \| Halo \| 60 \| 140 \| 100 \| /);  // Drift, Response and Melody bend
      await page.evaluate(() => { const r = document.getElementById("shape-space"); r.value = 0.95; r.dispatchEvent(new Event("input", { bubbles: true })); r.dispatchEvent(new Event("change", { bubbles: true })); });
      await page.waitForFunction(() => location.search.includes("&set="), null, { timeout: 5000 });
      // Share copies the address; and somebody else, who has other settings, has these with it
      await page.evaluate(() => { navigator.clipboard.writeText = async (x) => { window.copied = x; }; }); await page.click("#shareBtn"); await page.waitForFunction(() => window.copied); const link = await page.evaluate(() => copied); assert.equal(link, ours.url + await where(page));
      const theirs = watch(await (await classicContext({ viewport: { width: 1280, height: 800 } })).newPage()); await theirs.goto(link); await theirs.waitForFunction((to) => location.href === to && document.getElementById("status").textContent === "stopped" && document.querySelector("#art canvas") && document.querySelector("#tonicMix select").value, link, { timeout: 9000 });
      assert.equal(await stands(theirs), (await stands(page))); assert.notEqual(await stands(theirs), first); await theirs.context().close();
    },
    "a link has a preview, for each tune with each picture, and what cannot be read is left out": async () => {
      await page.goto("about:blank"); await page.goto(ours.url);
      const views = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "web", "share", "views.json"), "utf8")), { studies, credits } = await page.evaluate(async () => { const { studies: shown, NEEDS_CARD, studyInfo } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/art.js`, document.baseURI)), studies = [...new Set([...shown, ...NEEDS_CARD])]; return { studies, credits: studies.map((n) => studyInfo(n).credit.artist) }; });
      assert.deepEqual(Object.keys(views).sort(), ["Wheel", ...studies].sort());  // (with those that are not shown without a graphics card)
      studies.forEach((n, i) => assert(["after ", "with photographs by ", "by "].some((so) => (so + credits[i]).startsWith(views[n].by)), `${n} is ${credits[i]}'s`));
      const of = async (to) => { const text = await (await fetch(ours.url + to)).text(); return (name) => text.match(new RegExp(`<meta (?:property|name)="${name}" content="([^"]*)">`))?.[1]; };
      const its = await of("perplexity-waltz-bossa-nova/in-passing/"); assert.equal(its("og:title"), "Perplexity Waltz, bossa nova · In Passing"); assert.match(its("og:description"), /^The notes draw In Passing, after Protonk\. Composed by Sage Ross/);
      assert.equal(its("og:url"), "https://modecollapse.ragesoss.com/perplexity-waltz-bossa-nova/in-passing/"); assert.equal((await of(""))("og:title"), "Mode Collapse"); assert.equal((await of("dawn/"))("og:image"), "https://modecollapse.ragesoss.com/share/wheel.jpg");
      for (const n of ["Wheel", ...studies]) { const { width, height, type } = await page.evaluate(async (url) => { const r = await (await fetch(url)).blob(), i = await createImageBitmap(r); return { width: i.width, height: i.height, type: r.type }; }, `${ours.url}share/${slug(n)}.jpg`); assert.deepEqual([width, height, type], [1200, 630, "image/jpeg"], n); }
      await page.goto("about:blank"); await page.goto(`${ours.url}in-passing/`); await page.waitForSelector("#art canvas"); assert.equal((await seen(page)).art, "In Passing");  // a picture, with what was set before
      await page.goto("about:blank"); await page.goto(`${ours.url}disco/?evolve=40&set=nonsense&key=H`); await ready(); await at("disco/?evolve=40"); assert.match(await page.textContent("#toast"), /^Some of what this link sets/); await page.click("#shareBtn");
      await page.evaluate(() => { const r = document.getElementById("ev-rate"); r.value = 0; r.dispatchEvent(new Event("input", { bubbles: true })); r.dispatchEvent(new Event("change", { bubbles: true })); }); await at("#disco");
    },
    "a link to a picture that is no longer here opens the one that has its place": async () => {
      const old = await (await fetch(`${ours.url}perplexity-waltz/licium/`)).text(); for (const x of ["share/licium-waves.jpg", "perplexity-waltz/licium-waves/"]) assert(old.includes(`content="https://modecollapse.ragesoss.com/${x}"`), x);
      for (const to of ["perplexity-waltz/licium/", "?study=Licium#perplexity-waltz"]) {
        await page.goto("about:blank"); await page.goto(ours.url + to); await page.waitForSelector("#art canvas"); await page.waitForFunction(() => location.pathname.endsWith("perplexity-waltz/licium-waves/")); assert.equal((await seen(page)).art, "Licium Waves", to);
        assert(!(await page.evaluate(() => [...document.querySelectorAll("#artChips button")].map((b) => b.dataset.value))).includes("Licium"));
      }
    },
    "while it plays, art can take the wheel's place and give it back, and the music goes on; Stop puts the plate back": async () => {
      await page.goto(ours.url + "#disco"); await ready(); await at("#disco"); await page.waitForSelector("#viewChips >> text=Art");
      assert.deepEqual(await seen(page), WHEEL);  // the wheel is what there is to see at first
      const place = () => page.evaluate(() => { const [art, stage, scale] = ["#viewChips [data-value=art]", "#stagebody", "#cTR"].map((x) => document.querySelector(x).getBoundingClientRect()); return { right: stage.right - art.right, top: art.top - stage.top, clear: scale.top >= art.bottom }; });
      const at0 = await place(); assert.deepEqual(at0, { right: 0, top: 0, clear: true });  // by the controls, over the scale; and it stays there
      await page.click("#viewChips >> text=Art"); assert.deepEqual(await seen(page), ART("SF12")); assert.deepEqual(await place(), at0);
      await page.waitForSelector("#art canvas[data-ready]"); const plate = await look(page);
      await page.evaluate(async () => {  // whether the music is begun again
        const { Engine } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/engine.js`, document.baseURI)), { apply } = Engine.prototype;
        window.begun = 0; Engine.prototype.apply = function (batch) { if (batch.start) begun++; return apply.call(this, batch); };
      });
      await page.click("#playBtn"); await shows("Stop"); await page.waitForTimeout(1500);
      assert(apart(plate, await look(page)) > 0.5, "SF12 is as it was before the music");
      const heard = page.evaluate(() => listen(3));
      for (const name of ["Flow", "Substrate", "SF12"]) {
        await pick(page, name); assert.deepEqual(await seen(page), ART(name));
        await page.waitForTimeout(400); const before = await look(page); let moved = false;  // in a rest of the melody, up to a second here, Substrate does stand still
        for (const end = Date.now() + 4000; !moved && Date.now() < end;) { await page.waitForTimeout(200); moved = apart(before, await look(page)) > 0.05; }
        assert(moved, `${name} stands still`);
      }
      const { rms, bad } = await heard; assert(rms > -40 && bad === 0, `${rms} dB`); assert.equal(await page.evaluate(() => begun), 1);
      await page.click("#playBtn"); await shows("Play"); let tracks = 1; for (const end = Date.now() + 2500; tracks >= 0.02 && Date.now() < end;) { await page.waitForTimeout(100); tracks = apart(plate, await look(page)); } assert(tracks < 0.02, "Stop leaves tracks on the plate");
      await page.click("#playBtn"); await shows("Stop"); await page.click("#viewChips >> text=Wheel"); assert.deepEqual(await seen(page), WHEEL);
      await at("#disco");
      await page.click("#playBtn"); await shows("Play");
    },
    "each picture says whose it is, and has its own settings": async () => {
      await page.goto(ours.url + "?study=Substrate#disco"); await ready(); await page.waitForSelector("#art canvas");
      const all = await page.evaluate(async () => { window.pictures = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/art.js`, document.baseURI)); return pictures.studies; });
      assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#artChips button")].map((b) => b.dataset.value)), all);
      for (const name of all) {
        await pick(page, name); assert.deepEqual(await seen(page), ART(name));
        if (name === "Light & Ink" || name === "Unravel") {
          assert.equal(await page.innerText("#artCredit"), name + " by Sage Ross · Stray Signals · BSD 2-Clause");
          assert.match(await page.locator("#placard").textContent(), /Original work by Sage Ross/);
          continue;
        }
        assert.match(await page.innerText("#artCredit"), name === "Spectrogram" ? /^Spectrogram\s+After Chrome Music Lab’s Spectrogram, by Jeramy Morrill, Boris Smus and Use All Five; made anew here, and drawn from the sound itself\.$/ : new RegExp(`^${name}\\s+${name === "Autumn leaves composite" ? "Photographs by Sage Ross · CC BY-SA 2\\.0" : "After [^;]+"}; (made anew and )?set in motion by Stray Signals, BSD 2-Clause( and MIT)?\\.$`));
      }
      await pick(page, "Harmonium");
      await page.click("#mixBtn"); await page.click("#mix >> text=Bass"); await pick(page, "SF12");  // what is chosen holds for the next picture, which has the parts that it takes
      assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#mix button")].map((b) => b.textContent + b.getAttribute("aria-pressed"))), ["Bassfalse", "Melodytrue", "Arptrue"]);
      await pick(page, "Substrate"); assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#mix button")].map((b) => b.textContent)), ["Melody"]);
      await pick(page, "Licium Waves"); assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#mix button")].map((b) => b.textContent)), ["Bass", "Chords", "Melody", "Arp"]);
      await pick(page, "Fractals"); assert.equal(await page.evaluate(() => document.querySelector("#mix select").selectedOptions[0].textContent), "Home, away and back");
      await pick(page, "Flow"); const choice = () => page.evaluate(() => [document.querySelector("#mix select").value, document.querySelector("#mix input").value]);
      assert.deepEqual(await choice(), ["", "100"]); await page.selectOption("#mix select", "Echoes"); await page.fill("#mix input", "40"); await pick(page, "Entropy"); assert.deepEqual(await choice(), ["", "100"]);  // each has its own settings,
      const forTonic = () => page.evaluate(() => { const s = [...document.querySelectorAll("#mix label")].find((l) => l.textContent.startsWith("Tonic")); return s && s.offsetParent ? s.querySelector("select").value : null; });
      assert.equal(await forTonic(), ""); await page.selectOption("#mix select >> nth=0", { label: "In random order" }); assert.equal(await forTonic(), null); await page.selectOption("#mix select >> nth=0", { label: "One for each chord" }); await page.selectOption("#mix select >> nth=1", "Stains");
      await pick(page, "Flow"); assert.deepEqual([...await choice(), await forTonic()], ["Echoes", "40", null]);  // and keeps them
      await pick(page, "Entropy"); assert.equal(await forTonic(), "Stains");
      await pick(page, "Spectrogram"); const whose = () => page.evaluate(() => [document.querySelector("#mix select").value, document.querySelector("#mix .whose").hidden, new URLSearchParams(location.search).get("color")]);  // the voices have their colours, unless it goes by loudness; and that is in the link
      assert.deepEqual(await whose(), ["voice", false, null]); await page.selectOption("#mix select", "loudness"); await page.waitForFunction(() => location.search.includes("color=loudness")); assert.deepEqual(await whose(), ["loudness", true, "loudness"]); await page.selectOption("#mix select", "voice");
      assert.deepEqual(await page.evaluate(() => pictures.signals([{ kind: "step", t: 1, k: 0 }, { kind: "chord", t: 1, root: 7, dur: 2 }, { kind: "bass", t: 1, at: 0, v: 0.4, dur: 1 }, { kind: "melody", t: 1.1, at: 386, dur: 1 },
        { kind: "melody", t: 1.3, at: 386, ghost: 1 }, { kind: "drum", t: 1.2, part: "hat", v: 0.3 }]).map((s) => [s.name, s.t, s.beats ?? s.amount, s.pitch ?? null, s.source ?? null])),
      [["clock", 1, 0.25, null, null], ["chord", 1, 0.8, 700, "chord"], ["bass", 1, 0.4, 0, "bass"], ["melody", 1.1, 0.8, 386, "melody"], ["drum", 1.2, 0.3, null, "hat"]]);
      // A chord that is struck again is on its root too, also if it was there before; and for Licium Waves it is each of its notes, in their octaves, softer when it is struck again
      const V = { kind: "chord", t: 1, root: 7, dur: 2, notes: [{ at: 700, octave: -1 }, { at: 1100, octave: 0 }] }, struck = [{ kind: "stab", t: 2, v: 0.5 }, { kind: "bass", t: 2, at: 0, octave: -2 }, { kind: "drum", t: 2 }];
      assert.deepEqual(await page.evaluate(([V, struck]) => [pictures.signals([V, ...struck]), pictures.signals(struck, V), pictures.signals(struck, V, true)].map((all) => all.map((s) => `${s.name} ${s.pitch}${s.name === "chord" ? ` ${s.amount}` : ""}`).join()), [V, struck]),
        ["chord 700 0.8,chord 700 0.5,bass -2400,drum undefined", "chord 700 0.5,bass -2400,drum undefined", "chord -500 0.2,chord 1100 0.2,bass -2400,drum undefined"]);
      // Harmonium has a drum before each note on the backbeat, and no other: with a strong snare, or nearly, also if it is a frame later; or, if nobody has played the drums for a while, with a chord that is struck between the notes of the bass. Its chords are from C
      const [tune, band, muted] = await page.evaluate(() => { const at = (t, ...all) => all.map(([kind, more]) => ({ kind, t, ...more })), M = ["melody", { at: 0 }], B = ["bass", { at: 0 }], S = ["stab", {}], drum = (part, v) => ["drum", { part, v }];
        const through = (frames, without) => { const its = new pictures.Backbeat(); let chord = null; return frames.map((events) => { const given = pictures.signals(events, chord).filter((s) => s.name !== without); chord = events.find((e) => e.kind === "chord") ?? chord; return its.turn(events, given, 2).map((s) => s.name[0] + (s.name === "chord" && s.pitch != null ? s.pitch / 100 : "")).join(""); }).join(" "); };
        const drums = [at(0, B, drum("kick", 1), M), at(0.5, drum("snare", 0.9), B, M), at(1, drum("snare", 0.2), M), at(1.5, drum("rim", 0.9)), at(1.53, M), at(1.75, S, M), at(2, drum("hat", 1), M), at(7, S, M)];
        return [through([at(0, ["chord", { root: 7 }], B, S, M), at(0.02, S), at(0.25, M), at(0.5, S, M), at(0.75, M)]), through(drums), through(drums, "drum")]; });
      assert.deepEqual([tune, band, muted], ["c9c9bm c9 m c9dm m", "bm dbdm m  dm cm m cdm", "bm bm m  m cm m cdm"]);
    },
    "the notes move each picture, and it is not begun again when the clock is put right: every other one": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async (half) => {
        const { box, failed, wrong, art, small, look, until, EVENTS, names } = lab();
        for (const name of pictures.studies.filter((n, i) => i % 2 === half && pictures.studyInfo(n).inputs.length)) {
          art.show(name); art.frame(0, []); await until(`${name} is not drawn`, () => look() && small.getImageData(48, 48, 1, 1).data[3]);  // (look() wipes the one before off)
          await new Promise((r) => setTimeout(r, 100)); const rest = look();
          art.frame(1, EVENTS); art.frame(1.4, []); art.frame(1.6, []); await until(`${name} is not moved`, () => look() !== rest);
          if (!["Substrate", "Harmonium"].includes(name)) continue;
          art.frame(3, []); await new Promise((r) => setTimeout(r, 300)); const drawn = look();
          art.frame(2.98, []); art.frame(null, []); await new Promise((r) => setTimeout(r, 300)); if (look() !== drawn) wrong.push(`${name}: the drawing is gone, by the clock or by Stop`);
          art.frame(0, []); await until("a new drawing is not begun with the music", () => look() === rest);
        }
        box.remove(); return [...wrong, ...failed];
      }, 0);
      assert.deepEqual(wrong, []);
    },
    "the notes move each picture, and it is not begun again when the clock is put right: the others": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async (half) => {
        const { box, failed, wrong, art, small, look, until, EVENTS, names } = lab();
        for (const name of pictures.studies.filter((n, i) => i % 2 === half && pictures.studyInfo(n).inputs.length)) {
          art.show(name); art.frame(0, []); await until(`${name} is not drawn`, () => look() && small.getImageData(48, 48, 1, 1).data[3]);  // (look() wipes the one before off)
          await new Promise((r) => setTimeout(r, 100)); const rest = look();
          art.frame(1, EVENTS); art.frame(1.4, []); art.frame(1.6, []); await until(`${name} is not moved`, () => look() !== rest);
          if (!["Substrate", "Harmonium"].includes(name)) continue;
          art.frame(3, []); await new Promise((r) => setTimeout(r, 300)); const drawn = look();
          art.frame(2.98, []); art.frame(null, []); await new Promise((r) => setTimeout(r, 300)); if (look() !== drawn) wrong.push(`${name}: the drawing is gone, by the clock or by Stop`);
          art.frame(0, []); await until("a new drawing is not begun with the music", () => look() === rest);
        }
        box.remove(); return [...wrong, ...failed];
      }, 1);
      assert.deepEqual(wrong, []);
    },
    "what is in a sound is found at its pitch, as loud as it is, and as soon as it begins": async () => {
      await page.goto("about:blank"); await page.goto(ours.url); const wrong = await page.evaluate(async () => {
        const { Spectrum, clear, COLUMNS, FINE, FLOOR, HOP, LOW } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/spectrum.js`, document.baseURI)), RATE = 48000, wrong = [], places = new Float32Array(COLUMNS);
        const hear = (sound, rows = 60, seen = () => {}) => { const its = new Spectrum(RATE); for (let i = 0; i < rows; i++) seen(its.add(Float32Array.from({ length: HOP }, (_, n) => sound((i * HOP + n) / RATE)), i * HOP / RATE), its.levels); return its.levels; }, tone = (midi, amount, from = 0) => (t) => (t < from ? 0 : amount * Math.sin(2 * Math.PI * 440 * 2 ** ((midi - 69) / 12) * t));
        for (const [midi, amount] of [[28, 0.5], [40, 0.1], [57.1, 0.02], [69, 1], [83.2, 0.1], [96.12, 0.01], [105, 0.3], [121.1, 0.1]]) {
          const db = 20 * Math.log10(amount), at = Math.round((midi - LOW) * FINE); let first = null; const levels = hear(tone(midi, amount, 0.5), 60, (t, its) => { if (its[at] > db - 26) first ??= t; }), top = levels.indexOf(Math.max(...levels));
          if (Math.abs(top - at) > 1 || Math.abs(levels[top] - db) > 3 || Math.abs(first - 0.5) > 0.03 || clear(levels, places)[top] < 0.99 || levels.some((x, c) => Math.abs(c - at) > 3 * FINE + (midi < 45 ? 8 : 0) && x > db - 50)) wrong.push(`${midi} at ${db} dB is ${LOW + top / FINE} at ${levels[top]}, from ${first}`);
        }
        const [a, b] = [tone(45, 0.2), tone(47, 0.2)], two = hear((t) => a(t) + b(t), 90), [low, between, high] = [45, 46, 47].map((midi) => two[(midi - LOW) * FINE]); if (between > Math.min(low, high) - 6) wrong.push(`two notes are one: ${[low, between, high]}`);
        const noise = clear(hear(() => Math.random() - 0.5), places).slice(0, 12 * FINE).reduce((sum, x) => sum + x, 0) / (12 * FINE); if (hear(() => 0).some((x) => x !== FLOOR)) wrong.push("there is something in silence"); if (!(noise < 1)) wrong.push(`noise is as clear as a tone: ${noise}`);
        return wrong;
      });
      assert.deepEqual(wrong, []);
    },
    "it is found whose a sound is at each pitch; an echo and a reverb's tail stay with who sounded there last": async () => {
      await page.goto("about:blank"); await page.goto(ours.url); const wrong = await page.evaluate(async () => {
        const { Spectrum, PARTS, COLUMNS, FINE, HOP, LOW } = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/spectrum.js`, document.baseURI)), RATE = 48000, wrong = [];
        const tone = (midi, amount, from = 0, to = 9) => (t) => (t >= from && t < to ? amount * Math.sin(2 * Math.PI * 440 * 2 ** ((midi - 69) / 12) * t) : 0), its = new Spectrum(RATE), at = (midi) => PARTS.map((_, p) => its.shares[p * COLUMNS + Math.round((midi - LOW) * FINE)]);
        // the bass and the chords on neighbouring notes; the melody and the rhythm part on one, the first 6 dB louder; a drum all over, softly; and a note of the melody that is only an echo from 1 s on, until the chords have that note, from 2 s
        const by = { bass: [tone(40, 0.2)], pad: [tone(45, 0.05), tone(88, 0.1, 2)], melody: [tone(69, 0.2), tone(88, 0.1, 0, 1)], pulse: [tone(69, 0.1)], drums: [() => 0.002 * (Math.random() - 0.5)] }, echo = tone(88, 0.03, 1, 2);
        const is = (when, midi, part, share) => { const got = at(midi); if (Math.abs(got[PARTS.indexOf(part)] - share) > 0.1 || Math.abs(got.reduce((x, y) => x + y) - 1) > 0.01) wrong.push(`${when}: at ${midi} the ${part} has not ${share} of ${got.map((x) => x.toFixed(2))}`); };
        if (at(69).some((x) => x)) wrong.push("it is somebody's before anybody has played");
        for (let i = 0; i < 140; i++) {
          const parts = new Float32Array(PARTS.length / 2 * HOP), sound = Float32Array.from({ length: HOP }, (_, n) => echo((i * HOP + n) / RATE)); PARTS.forEach((part, p) => { for (let n = 0; n < HOP; n++) for (const f of by[part] ?? []) { const x = f((i * HOP + n) / RATE); if (n % 2 === p % 2) parts[(p >> 1) * HOP + n] += x; sound[n] += x; } });  // two to a channel, sample by sample
          const t = its.add(sound, i * HOP / RATE, parts); if (i === 40) { is("with all", 40, "bass", 1); is("with all", 45, "pad", 1); is("with all", 69, "melody", 0.8); is("with all", 69, "pulse", 0.2); is("with all", 88, "melody", 1); is("with all", 110, "drums", 1); }
          if (Math.abs(t - 1.8) < 0.011) is("in the echo", 88, "melody", 1); if (Math.abs(t - 2.1) < 0.011) is("after it", 88, "pad", 1);
        }
        return wrong;
      });
      assert.deepEqual(wrong, []);
    },
    "the parts come by themselves beside the music, while a picture asks for them, and no other way; the music is the same with them and without, and stays in stereo": async () => {
      await page.goto("about:blank"); await page.route("**/synth.orc", async (r) => { const its = await r.fetch(); await r.fulfill({ response: its, body: (await its.text()).replace("\nseed 0\n", "\nseed 1\n") }); }); await page.goto(ours.url + "about.html");  // (which has no engine of its own)
      const [without, given, { PARTS, COUNT }] = await page.evaluate(async () => {
        const { app, csound, recordings } = JSON.parse(new DOMParser().parseFromString(await (await fetch("./")).text(), "text/html").getElementById("baked").textContent).paths, url = (x) => new URL(x, document.baseURI).href, { Engine } = await import(url(`${app}/engine.js`)), { PARTS, HOP } = await import(url(`${app}/spectrum.js`)), COUNT = 6;
        const KEEP = `registerProcessor("keep", class extends AudioWorkletProcessor { process([its]) { this.port.postMessage([its.length, (its[0] ?? []).slice(), (its[1] ?? []).slice()]); return true; } })`;
        // One note after another, half a second each: a bell, an arpeggio's, a chord, a bass, the wind and a kick
        const notes = [[31, 0.4, 440, 0.2, 0], [52, 0.3, 660, 0.2, 0], [11, 0.4, 330, 0.2, 0.05, 0.05, 0], [22, 0.4, 82, 0.2, 0.01, 0.05, 0, 0.5], [41, 0.4, 0, 0.5, 0.05, 0.05], [61, 0.3, 0.8, 0.2, 50]].map(([n, long, ...p], i) => [0.2 + i / 2, n, long, ...p]);
        const play = async (asks) => {
          const context = new OfflineAudioContext(2, 48000 * 3.4, 48000), kept = [], parts = []; context.resume = async () => {};
          const engine = new Engine({ csound: url(csound), guard: url(`${app}/guard.js`), orchestra: url(`${app}/synth.orc`), recordings: url(recordings) }); await engine.load(context); await context.audioWorklet.addModule(URL.createObjectURL(new Blob([KEEP], { type: "text/javascript" })));
          const keep = new AudioWorkletNode(context, "keep"); keep.port.onmessage = ({ data }) => kept.push(data); engine.guard.connect(keep).connect(context.destination);
          if (asks) { const { port1, port2 } = new MessageChannel(); port1.onmessage = ({ data }) => parts.push(data); engine.tap(port2); }
          engine.offset = engine.behind = 0; await engine.apply({ set: { volume: 0.8, fade: 1, fade_s: 0.05, pad: 1, bass: 1, melody: 1, texture: 1, pulse: 1, drums: 1, echo: 0, space: 0.2, bright: 0.5 }, notes }); await engine.cs.getScoreTime(); await new Promise((r) => setTimeout(r, 100));
          await context.startRendering(); for (let n = -1; n !== kept.length + parts.length; await new Promise((r) => setTimeout(r, 200))) n = kept.length + parts.length;
          const loud = notes.map(([at]) => { const most = Array(COUNT).fill(0); for (const { at: from, parts: its } of parts) if (from >= at && from < at + 0.2) its.forEach((x, i) => { const p = 2 * Math.floor(i / HOP) + i % 2; most[p] = Math.max(most[p], Math.abs(x)); }); return most; });
          return { channels: [...new Set(kept.map(([n]) => n))], sides: [1, 2].map((s) => kept.flatMap((x) => [...x[s]])), rows: parts.length, loud };
        };
        const [a, b] = [await play(false), await play(true)], same = a.sides.every((x, s) => x.length === b.sides[s].length && x.every((y, i) => y === b.sides[s][i])), its = ({ channels, sides: [l, r], rows, loud }) => ({ channels, rows, loud, most: l.reduce((x, y) => Math.max(x, Math.abs(y)), 0), wide: l.some((x, i) => x !== r[i]) });
        return [{ ...its(a), same }, its(b), { PARTS, COUNT }];
      });
      await page.unroute("**/synth.orc"); assert.equal(PARTS.length, COUNT); assert.deepEqual([without.channels, given.channels, without.rows, without.same, without.wide], [[2], [2], 0, true, true]); assert.ok(without.most > 0.02 && given.rows > 100, JSON.stringify([without, given]));
      given.loud.forEach((most, i) => { assert.ok(most[i] > 0.001, `the ${PARTS[i]} is not on its own: ${most}`); });
      given.loud.forEach((most, i) => most.forEach((x, p) => { if (p > i) assert.equal(x, 0, `the ${PARTS[p]} sounds with the ${PARTS[i]}: ${most}`); }));
    },
    "Spectrogram draws the sound, each pitch in its place, when it is heard and not before; and it stands still when that has rung out": async () => {
      await page.goto("about:blank"); await page.goto(ours.url); await lab();
      const wrong = await page.evaluate(async () => {  // an engine that is only a clock, and what it makes is heard 0.4 s later
        const RATE = 48000, HOP = 1024, LATE = 0.4, wrong = [], failed = [], box = document.createElement("div"); box.style.cssText = "position:fixed;left:0;top:0;width:480px;height:360px"; document.body.append(box);
        let port = null, midi = null, made = 0; const began = performance.now(), context = { sampleRate: RATE, get currentTime() { return (performance.now() - began) / 1000; } }, tone = (t) => (midi ? 0.1 * Math.sin(2 * Math.PI * 440 * 2 ** ((midi - 69) / 12) * t) : 0);
        const makes = setInterval(() => { for (; (made + HOP) / RATE <= context.currentTime; made += HOP) port?.postMessage({ at: made / RATE, sound: Float32Array.from({ length: HOP }, (_, n) => tone((made + n) / RATE)) }); }, 10);
        const art = new pictures.Art(box, (name) => failed.push(name), { context, offset: 0, latency: () => LATE, tap: (p) => { port = p; } }), small = Object.assign(document.createElement("canvas"), { width: 96, height: 72 }).getContext("2d", { willReadFrequently: true });
        art.settings.Spectrogram = { tilt: 0.6, height: 0 }; art.show("Spectrogram");  // flat, and from above: a map, with the pitches across, and what sounds now at the foot
        const look = (playing) => { art.frame(playing ? 1 : null, [], { key: 9 }); small.drawImage(box.querySelector("canvas"), 0, 0, 96, 72); return small.getImageData(0, 0, 96, 72).data; };
        const run = async (seconds, playing = true) => { let its; for (const end = performance.now() + 1000 * seconds; performance.now() < end; await new Promise(requestAnimationFrame)) its = look(playing); return its; };
        const now = (its) => { let most = 0, where = 0; for (let y = 63; y < 70; y++) for (let x = 0; x < 96; x++) { const i = 4 * (96 * y + x), light = its[i] + its[i + 1] + its[i + 2]; if (light > most) { most = light; where = x; } } return [most, where]; };  // how bright it is at the foot, and how far to the right
        const [rest] = now(look(false)); if (rest < 250) wrong.push(`there is nothing to see at rest: ${rest}`);
        const [silence] = now(await run(1.5)); midi = 45; const until = async (is) => { let its; for (const end = performance.now() + 4000; !is(its = now(await run(0.1))) && performance.now() < end;); return its; };
        const [early] = now(await run(LATE - 0.15)), [heard, low] = await until(([light, x]) => light > 350 && x < 36);  // (as it begins it is a click, at every pitch)
        if (!(silence < 250 && early < 250 && heard > 350)) wrong.push(`before the tone it is ${silence}, before that is heard ${early}, and then ${heard}`);
        midi = 93; const [, high] = await until(([light, x]) => light > 350 && x > 50); if (!(low > 15 && low < 35 && high > 50 && high < 70)) wrong.push(`A2 is at ${low} of 96, and A6 at ${high}`);
        midi = null; let was, stands = false; for (const end = performance.now() + 4000; !stands && performance.now() < end; was = look(false).join()) { await run(0.3, false); stands = look(false).join() === was; } if (!stands) wrong.push("it goes on without a sound");
        art.show(null); if (port) wrong.push("it is sent the sound, and is not seen"); clearInterval(makes); box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "a picture is given each note, but for the parts that are kept from it": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async () => {
        const { box, failed, wrong, art, small, look, until, EVENTS, names } = lab();
        for (const [name, parts, strengths] of [["Substrate", "melody", "1,0.6"], ["SF12", "bass,melody,pluck", "0.8,0.8"]]) {  // the first is drawn by the melody alone: by every note, however fast, and those on the beat are the stronger
          art.show(name); art.frame(0, []); const fast = art.frame(10, Array.from({ length: 100 }, (_, i) => ({ kind: "melody", t: i / 10, at: 0 }))).length; if (fast !== 100) wrong.push(`${name} is given ${fast} of 100 notes`);
          const of = (t, k) => art.frame(t, [...EVENTS, { kind: "step", k }].map((e) => ({ ...e, t }))), beat = of(11, 4), off = of(11.2, 5), strong = (given) => given.find((s) => s.name === "melody").amount;
          if (!parts.split(",").every((p) => names(beat).includes(p)) || (name === "Substrate" && names(beat) !== parts) || `${strong(beat)},${strong(off)}` !== strengths) wrong.push(`${name} is given ${names(beat)}, ${strong(beat)} on the beat and ${strong(off)} off it`);
        }
        for (const [name, without] of [["Harmonium", "pluck"], ["Licium Waves", "drum"]]) { art.show(name); art.frame(0, []); const paced = names(art.frame(1, [{ kind: "step", t: 1, k: 0 }, ...EVENTS])); if (!paced.includes("clock") || paced.includes(without)) wrong.push(`${name} is given ${paced}`); } art.show("SF12"); art.frame(11, []);
        art.muted.add("drum"); if (names(art.frame(12, EVENTS.map((e) => ({ ...e, t: 12 })))) !== "bass,chord,melody,pluck") wrong.push("a part that is kept from it is not");
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "a note goes to its place in a picture that has one for it": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(() => {
        const { box, failed, wrong, art } = lab(), is = (what, got, wanted) => { if (`${got}` !== `${wanted}`) wrong.push(`${what}: ${got}`); };
        // In D: the chord on its fourth note, G, is three notes there; the melody has the home note over middle C, that is D. From middle C, as it sounds, and a drum where its kind is
        const G = { kind: "chord", t: 1, root: 5, key: 2, dur: 20, notes: [{ at: 500, octave: 0 }, { at: 900, octave: 0 }, { at: 0, octave: 1 }] }, all = [G, { kind: "melody", t: 1, at: 0, octave: 1 }, { kind: "drum", t: 1, part: "snare", v: 0.5 }];
        const given = (name, events = all) => { art.show(name); art.frame(0, []); return art.frame(1, events); }, said = (list) => list.map((s) => `${s.name[0]}${s.pitch}`).join(" ");
        for (const name of ["Pale Circles", "Rects Over", "Autobiography"]) is(name, said(given(name)), "c-500 c-100 c200 m200 d600");
        for (const name of ["Rugae", "Awaking", "Orb2"]) is(name, said(given(name)), "c-500 m200 d600");
        is("SF12", said(given("SF12")), "c500 m1200 dundefined");  // the others go by what a note is in the key
        // The colour that a long chord has in Rugae stays: it is given again, without a sound of its own
        given("Rugae"); const again = []; for (let t = 1.5; t < 25; t += 0.5) again.push(...art.frame(t, []).map((s) => `${s.t} ${s.pitch} ${s.amount} ${s.duration}`)); is("a long chord in Rugae", again, "7.5 -500 0.001 13.5,14 -500 0.001 7,20.5 -500 0.001 0.5");
        // In Awaking the melody has all of its strength, and the others only without it
        const strong = () => given("Awaking").map((s) => s.amount.toFixed(2)); is("Awaking", strong(), "0.18,0.80,0.10"); art.muted.add("melody"); is("Awaking without the melody", strong(), "0.80,0.50"); art.muted.clear();
        // Pale Circles on an upright phone: six octaves of notes still span all twelve columns, no two on one stack, and an octave is a row up
        box.style.height = "900px"; const wrap = (n) => ((n % 12) + 12) % 12, stack = (cents) => { const n = cents / 100, o = Math.max(-6, Math.min(5, Math.floor(n / 12))); return [wrap(5 + wrap(n)), wrap(5 + 5 * wrap(n) - o)]; };
        const seen = given("Pale Circles", [{ ...G, key: 0, notes: [] }, ...Array.from({ length: 72 }, (_, i) => ({ kind: "melody", t: 1, at: 100 * (i - 24) }))]).filter((s) => s.name === "melody").map((s) => stack(s.pitch));
        is("columns on a phone", [...new Set(seen.map(([x]) => x))].sort((a,b) => a-b), "0,1,2,3,4,5,6,7,8,9,10,11"); is("stacks on a phone", new Set(seen.map(String)).size, 72); is("octaves on a phone", seen.slice(12).filter(([x, y], i) => x !== seen[i][0] || y !== wrap(seen[i][1] - 1)).length, 0);
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "a tune has an island of its own, that is finished as a phrase ends and gone as the tune comes round": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "?study=Soundings#red-wing-dub"); await ready(); const isle = () => page.evaluate(() => { const { seed, position } = document.querySelector("#art canvas").dataset; return `${seed} ${+position}`; });
      await page.waitForFunction(() => document.querySelector("#art canvas").dataset.seed === "Red Wing"); assert.equal(await isle(), "Red Wing 22");  // whole, at rest; and named for the tune, whatever the genre
      await page.click("#controlsBtn"); await choose("Down Yonder"); await page.waitForFunction(() => document.querySelector("#art canvas").dataset.seed === "Down Yonder"); assert.equal(await isle(), "Down Yonder 22");
      await lab();
      const wrong = await page.evaluate(async () => {
        const { box, failed, wrong, art, until, EVENTS } = lab(), is = (what, got, wanted) => { if (`${got}` !== `${wanted}`) wrong.push(`${what}: ${got}`); };
        // How far it is, in its own time, at the end of each bar of 2 s: 22 when it is whole, 23.5 a bar later, and 45.5 when it is gone. It knows what a clock's speed is from the third time on
        const go = (bars, { form, wanted = 1, from = 0 }) => { const v = new pictures.Voyage(), out = []; let gone = 0, clocks = 0; for (let i = 0; i <= bars * 60; i++) { const t = i / 30, bar = i / 60, events = [];
            if (i % 60 === 0) events.push({ kind: "step", t, k: 0 }, { kind: "chord", t, pos: form && (bar - from) % form ? 1 : 0, form: form && [((bar - from) % form + form) % form, form] });
            const { drift, clock } = v.pace(t, events, 0.5, 4, wanted); gone += drift / 30 * (clocks > 1 ? 2.4 : 1); clocks += clock.length; if (i % 60 === 0) out.push(Math.round(gone * 10) / 10); } return out; };
        const marks = (all) => [22, 23.5, 45.5, 67.5].map((x) => all.indexOf(x)).join();
        is("a tune of 16 bars", marks(go(24, { form: 16 })), "8,9,16,24"); is("one of 20", marks(go(30, { form: 20 })), "10,11,20,30"); is("one of 9", marks(go(27, { form: 9 })), "9,10,18,27"); is("without a form", marks(go(33, { form: null })), "8,9,16,24");
        is("one that begins again two bars late", marks(go(26, { form: 16, from: 2 })), "10,11,18,26"); is("at half the pace", marks(go(32, { form: 16, wanted: 0.5 })), "16,17,32,-1"); is("at none", go(9, { form: 16, wanted: 0 }).at(-1), 0);
        // Another tune, while it plays, is another island, from its first points; and on an upright phone the melody has the rivers in the middle
        const canvas = () => box.querySelector("canvas").dataset, steps = (t) => [{ kind: "step", t, k: 0 }]; art.tune = "Red Wing"; art.show("Soundings"); await until("the first island", () => canvas().seed === "Red Wing" && +canvas().position === 22);
        art.frame(0, steps(0)); for (let t = 0.1; t < 6; t += 0.1) art.frame(t, []); await until("it does not rise", () => +canvas().position > 5 && +canvas().position < 9); art.tune = "Big Sciota"; art.frame(6, []); await until("another tune is not another island", () => canvas().seed === "Big Sciota" && +canvas().position < 1);
        const note = [{ kind: "melody", t: 6.1, at: 0 }, { kind: "melody", t: 6.1, at: 700, octave: 1 }], given = () => art.frame(6.1, note).map((s) => Math.round(s.pitch)); is("wide", given(), "0,1900"); box.style.height = "900px"; is("upright", given(), "276,654");
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "Autumn leaves composite moves all of its photographs, faster with the notes, or has another pattern as the tune comes round; and its photographs are not in one version's folder": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async () => {
        const { box, failed, wrong, art, until } = lab(), is = (what, got, wanted) => { if (`${got}` !== `${wanted}`) wrong.push(`${what}: ${got}`); };
        // In which bars, of 2 s, the next pattern has arrived. The change before it takes 8 s: four bars before there is nothing of it, two before it is half there, and just before it is all there
        const go = (bars, form, from = 0) => { const its = new pictures.Rounds(), at = [], seen = []; let was = "Surfacing"; for (let i = 0; i <= bars * 60; i++) { const t = i / 30, bar = i / 60, events = [];
            if (i % 60 === 0) events.push({ kind: "step", t, k: 0 }, { kind: "chord", t, pos: form && (bar - from) % form ? 1 : 0, form: form && [((bar - from) % form + form) % form, form] });
            const now = its.between(t, events, 0.5, 4); seen.push(now.mix); if (now.from !== was) { at.push(Math.round(bar * 10) / 10); is(`${form}: before the change to ${now.from}`, [241, 121, 2].map((n) => Math.round(seen.at(-n) * 10) / 10), "0,0.5,1"); was = now.from; } } return at; };
        is("a tune of 16 bars", go(50, 16), "16,32,48"); is("one of 32", go(33, 32), "16,32"); is("one of 5", go(41, 5), "20,40"); is("without a form", go(33, null), "16,32"); is("one that begins two bars late", go(36, 16, 2), "18,34");
        // A chord is given once, as it comes, and a note of the melody on the beat is a strong one
        const ready = () => box.querySelector("canvas").dataset.ready === "true"; art.show("Autumn leaves composite"); art.frame(0, []); await until("the photographs do not come", ready); const eye = Object.assign(document.createElement("canvas"), { width: 64, height: 48 }).getContext("2d", { willReadFrequently: true }), seen = () => { eye.drawImage(box.querySelector("canvas"), 0, 0, 64, 48); return eye.getImageData(0, 0, 64, 48).data.join(); }, home = seen();
        const given = (k) => art.frame(k / 8, [{ kind: "step", t: k / 8, k }, { kind: "melody", t: k / 8, at: 0, v: 0.5 }, { kind: "stab", t: k / 8 }, { kind: "chord", t: k / 8, root: 7, dur: 2 }]).map((s) => `${s.name} ${s.amount}`); is("on the beat", given(4), "melody 1,chord 0.8"); is("off it", given(5), "melody 0.6,chord 0.8");
        const asked = performance.getEntriesByType("resource").map((r) => new URL(r.name)).filter((url) => url.pathname.endsWith(".webp")); is("photographs", new Set(asked.map(String)).size, 16); if (!asked.every((url) => url.href.startsWith(new URL("autumn-leaves/", document.baseURI)))) wrong.push(`they are at ${asked[0]}`);
        // Without a pattern all of it is alike, and its time goes faster with the notes: just after one, and more so after a bass and a drum. In silence, and in a pattern, it is the time that has passed
        const pace = (names, even = true) => { const its = new pictures.Sway(), at = []; for (let i = 0; i < 300; i++) at.push(its.time(1 / 30, i % 15 ? [] : names.map((name) => ({ name, amount: 0.8 })), even)); const over = (from, to) => Math.round(10 * (at[to] - at[from]) * 30 / (to - from)) / 10; return [over(284, 288), over(294, 299)]; };  // in the tenth of a second after the last note, and just before the next would come
        is("in silence", pace([]), "1,1"); is("in a pattern", pace(["bass", "drum"], false), "1,1");
        const [one, many] = [pace(["pluck"]), pace(["bass", "drum", "melody"])]; if (!(one[0] > one[1] && one[1] >= 1 && many[0] > 1.5 * one[0] && many[0] > 1.5 * many[1] && many[0] <= 7)) wrong.push(`its time goes at ${one} with an arpeggio, and at ${many} with the band`);
        art.frame(4, []); await until("the photographs are not moved", () => seen() !== home);
        const pattern = async (its) => { if (its) art.values.pattern = its; else delete art.values.pattern; art.frame(null, []); art.frame(0, []); art.frame(0.1, []); await until(`it is not in ${its}`, () => art.pattern === (its ? its === pictures.IN_TURN ? "Surfacing" : its : pictures.EVEN)); return art.even; };
        is("alike by itself", await pattern(), true); is("alike with a pattern", await pattern("Focus"), false); is("alike in turn", await pattern(pictures.IN_TURN), false);
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "Glider goes with the beat, and Entropy and Kaleidoblot with the chords": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async () => {
        const { box, failed, wrong, art, small, look, until, EVENTS, names } = lab();
        // Glider's moves are laid on the beat, two beats each here, and arrive 50 ms after it. Every fourth is a meeting, of two moves; a note from outside turns the next, and then there are none until another such note
        const pace = new pictures.Pace("Glider"), at = [], long = { 1.74: 0 }; let was = 0;
        for (let i = 0; i <= 26 * 64; i++) { const now = 0.1 + i / 128, t = pace.time(now, i % 64 ? [] : [{ kind: "step", k: 4 * (i / 64 % 4), t: now }], 0.5, 4); if (i === 64 * 10 + 1 || i === 64 * 20 + 1) pace.its.outside = true; if (t < was) wrong.push("time goes back"); was = t; if (i % 128 === 7) at.push(+(t - 0.0047 * 1.18).toFixed(2)); }
        if (at.join() !== "0.56,1.74,2.92,4.1,5.28,6.45,7.62,8.8,9.98,11.16,12.33,13.5,14.67") wrong.push(`Glider arrives at ${at}`);
        // It is a note of the melody, on a beat and outside the scale, that turns it, and nothing else
        const flown = async (kind, pitch, late) => { art.show("Glider"); art.frame(0, []); for (let i = 1; i < 30 * 12; i++) { const t = i / 30, due = i % 15 ? [] : [{ kind: "step", k: 4 * (i / 15 % 4), t }]; if (i === 45 + late) due.push({ kind, t, at: pitch, dur: 1, v: 1e-6 }); art.frame(t, due, { scale: [0, 200, 400, 500, 700, 900, 1100], beat: 0.5, metre: 4 }); } return look(); };
        const pair = await flown("melody", 400, 0); for (const [other, ...how] of [[true, "melody", 600, 0], [false, "melody", 600, 7], [false, "bass", 600, 0], [false, "melody", 1910, 0]]) if ((await flown(...how) !== pair) !== other) wrong.push(`Glider and ${how}`);
        // Entropy goes through its patterns by chance, and has gone from each to each of the others once before any change is seen again
        const { patterns, rotation } = pictures.studyInfo("Entropy"), way = pictures.everyChange(patterns, rotation[0]), changes = new Set(way.map((n, i) => `${n}, ${way[(i + 1) % way.length]}`));
        if (way[0] !== rotation[0] || way.length !== 90 || changes.size !== 90 || patterns.some((n) => changes.has(`${n}, ${n}`))) wrong.push(`Entropy's way: ${way}`);
        // A new pattern has arrived as the chord changes: the change takes 0.8 of the chord before, or 4.8 s; not within 3.6 s of another; and it begins with a bar, if the harmony stays for 15 s
        const { random } = Math; Math.random = () => 0; const order = pictures.everyChange(patterns, rotation[0]), LOOP = ["I", "IV", "V"], chord = (t, name, dur, prog = LOOP) => ({ kind: "chord", t, prog, pos: prog.indexOf(name), roots: prog.map((n) => [0, 5, 7, 9][["I", "IV", "V", "vi"].indexOf(n)]), root: [0, 5, 7, 9][["I", "IV", "V", "vi"].indexOf(name)], dur });
        const through = (its, given) => given.map(([t, ...due]) => { const { from, to, mix } = its.between(t, due); return `${from === to ? "" : `${order.indexOf(from)}>`}${order.indexOf(to)} ${mix.toFixed(2)}`; }).join();
        const bar = (t, k = 0) => ({ kind: "step", t, k }), way1 = order.slice(0, 5).map((n) => order.indexOf(n)), arrow = (i, x) => `${way1[i - 1]}>${way1[i]} ${x}`;
        const random1 = through(new pictures.Changes("Entropy"), [[0, chord(0, "I", 5)], [1], [3], [5, chord(5, "IV", 1)], [6, chord(6, "V", 4)], [6.8], [8.4], [10, chord(10, "I", 20, ["I"])], [24.9, bar(24.9)], [25.2, bar(25.2, 4)], [25.4, bar(25.4)], [30.2]]);
        const still = (i) => arrow(i, "1.00"), expect1 = [`${order.indexOf(order.at(-1))}>0 1.00`, arrow(1, "0.00"), arrow(1, "0.50"), still(1), still(1), arrow(2, "0.00"), arrow(2, "0.50"), still(2), still(2), still(2), arrow(3, "0.00"), still(3)].join();
        if (random1 !== expect1) wrong.push(`Entropy changes at ${random1}, not ${expect1}`);
        // Where the next chord cannot be told, as the progression is only as long as what has been heard, it begins with the chord
        const made = through(new pictures.Changes("Entropy"), [[0, chord(0, "I", 6, ["I"])], [5.9], [6, chord(6, "IV", 6, ["I", "IV"])], [8.4], [10.8]]); if (made !== [`${order.indexOf(order.at(-1))}>0 1.00`, `${order.indexOf(order.at(-1))}>0 1.00`, arrow(1, "0.00"), arrow(1, "0.50"), still(1)].join()) wrong.push(`Entropy changes at ${made}`);
        // The other way each chord has its own, always the same; an eleventh has that of the chord heard the longest ago
        const each = new pictures.ByChord("Entropy", rotation[0]), hear = (t, name, tonic, key = 0, root = name === "a" ? 0 : 5) => { each.between(t, [{ kind: "chord", t, prog: [name], pos: 0, root, roots: [root], key, dur: 1 }]); const { to, mix } = each.between(t + 0.5, [], { 0: tonic }); return mix === 1 ? (rotation.indexOf(to) + 9) % 10 : "late"; };  // the tonic's is by chance, and here the second, as it is not the one that is seen already: so its place is 0
        const heard = [..."bcabbca", ..."defghijbklb"].map((name, t) => hear(t, name)).join(" ");  // the tonic, a, has the first, whenever it comes, and keeps it
        if (heard !== "1 2 0 1 1 2 0 3 4 5 6 7 8 9 1 2 3 1") wrong.push(`Entropy's patterns for the chords: ${heard}`);
        const chosen = [..."agba"].map((name, t) => hear(30 + t, name, rotation[7])).join(" "); if (chosen !== "6 0 1 6") wrong.push(`Entropy's patterns, with another for the tonic: ${chosen}`);  // the two change places
        // It is the chord's as it sounds. In G there is another for the tonic, and that is not the one that the chosen is for; C is the IV of G, and has what it had; so has D minor, and D has not. In C again the tonic has its own again
        const keys = new pictures.ByChord("Entropy", rotation[0]), inKey = (key, ...all) => all.map(([name, root], i) => { const t = 10 * key + i, e = { kind: "chord", t, prog: [name], pos: 0, root, roots: [root], key, dur: 1 }; keys.between(t, [e]); return (rotation.indexOf(keys.between(t + 0.5, []).to) + 9) % 10; }).join(" ");
        const moved = [inKey(0, ["I", 0], ["ii", 2], ["V7", 7]), inKey(7, ["I", 0], ["IV", 5], ["v", 7], ["V", 7]), inKey(12, ["I", 0])].join(" | "); if (moved !== "0 1 2 | 3 0 1 4 | 0") wrong.push(`Entropy's patterns, in C, G and C: ${moved}`);
        // From what is seen to the tonic's, with the first chord; and then each is there as its chord is, by way of the last half of the one before; also if it is another chord than was told
        const by = new pictures.ByChord("Entropy", "Halo"), R = (i) => rotation[i], said = (x) => `${x.from}>${x.to} ${x.mix.toFixed(2)}`;
        const chords = [[0], [1, chord(1, "I", 4)], [3], [4], [5, chord(5, "IV", 1)], [5.5], [5.75], [6, chord(6, "I", 4)], [8]].map(([t, ...due]) => said(by.between(t, due))).join(), want = [`Halo>Halo 1.00`, `Halo>${R(0)} 0.00`, `${R(0)}>${R(1)} 0.00`, `${R(0)}>${R(1)} 0.50`, `${R(0)}>${R(1)} 1.00`, `${R(1)}>${R(2)} 0.00`, `${R(1)}>${R(2)} 0.50`, `${R(2)}>${R(0)} 0.00`, `${R(0)}>${R(1)} 0.00`].join();
        if (chords !== want) wrong.push(`Entropy, with the chords: ${chords}, not ${want}`);
        // Entropy is also told the notes of each chord that has been heard or is next, first of the one that sounds; and to go to the next one's all the same, so that it is there with its chord. One that is all in the one that sounds is not told
        const TONES = { I: [0, 4, 7], vi: [9, 0, 4], I7: [0, 4, 7, 10] }, ALL = Object.keys(TONES), sung = (t, name, dur = 4) => ({ kind: "chord", t, dur, key: 0, prog: ALL, pos: ALL.indexOf(name), roots: [0, 9, 0], root: TONES[name][0], tones: ALL.map((n) => TONES[n]), notes: TONES[name].map((n) => ({ at: 100 * n + 2, octave: 0 })) });
        const pull = new pictures.ByChord("Entropy", "Halo"), nth = (n) => (n == null ? "-" : n === "Halo" ? n : rotation.indexOf(n));
        const told = [[0], [1, sung(1, "I")], [2], [4], [5, sung(5, "vi")], [9, sung(9, "I7")]].map(([t, ...due]) => { const { chords, from, to, mix } = pull.live(pull.between(t, due)); return [...Object.entries(chords ?? {}).map(([n, notes]) => `${nth(n)}:${notes.join("+")}`), nth(from), nth(to), mix?.toFixed(2) ?? "-"].join(" "); }).join(" | ");
        const toldThat = ["Halo Halo 1.00", "0:0+400+700 1:900+0+400 - Halo 1.00", "0:0+400+700 1:900+0+400 - Halo 0.50", "0:0+400+700 1:900+0+400 - 1 0.50", "1:900+0+400 0:0+400+700 2:0+400+700+1000 - - -", "2:0+400+700+1000 1:900+0+400 - - -"].join(" | ");
        if (told !== toldThat) wrong.push(`Entropy is told ${told}, not ${toldThat}`);
        // Fractals has three, for the chords at home, for those away and for those on the way back, in any key; and there is no change from one to another that is as much at home
        const three = pictures.studyInfo("Fractals").rotation, does = new pictures.ByChord("Fractals", three[0]), place = (t, root, key) => { does.between(t, [{ kind: "chord", t, prog: [`${root}`], pos: 0, root, roots: [root], key, dur: 1 }]); return three.indexOf(does.between(t + 0.5, []).to); };
        const roles = [9, 5, 7, 0, 2, 11, 4, 8, 1, 3, 10, 6].map((root, t) => place(t, root, 0)).join(""), inG = [0, 5, 7].map((root, t) => place(20 + t, root, 7)).join(""); if (`${roles} ${inG}` !== "120120120122 120") wrong.push(`Fractals, for the chords: ${roles} ${inG}`);  // (chance is none here: home has the second of the three)
        art.show("Entropy"); art.values.pattern = pictures.SHUFFLED; art.frame(0, [chord(0, "I", 10, ["I", "IV"])]);
        for (let i = 1; i < 4; i++) { art.frame(10 * i, [chord(10 * i, i % 2 ? "IV" : "I", 10, ["I", "IV"])]); await until(`Entropy's change ${i} is not to ${order[i]}`, () => box.querySelector("canvas").dataset.pattern === order[i]); }
        Math.random = random;
        delete art.values.pattern; art.values.tonics = { 0: "Halo" }; art.show("Entropy"); art.frame(0, [{ ...chord(0, "I", 4), key: 0 }]); art.frame(2, []); await until("the tonic has not the pattern that is chosen for it", () => box.querySelector("canvas").dataset.pattern === "Halo");
        // A note that is not in the chord brings in the pattern of the chord that it makes with the others; not if the melody does not move the picture
        const halves = async (study, share) => {
          art.show("SF12"); art.show(study); art.frame(0, [sung(0, "I")]); art.frame(4, [sung(4, "vi")]); const given = art.frame(8, [sung(8, "I", 9)]).map((x) => `${x.name} ${x.pitch}`).join(); if (given !== "chord 700,chord 400,chord 0") wrong.push(`${study} is given ${given}`);
          art.frame(9, [{ kind: "melody", t: 9, at: 884, dur: 5 }]); art.frame(11, []); await until(`${study} did not blend the prints in shares ${share}`, () => art.blend.length === share.length && art.blend.every(({ weight }, i) => Math.abs(weight - share[i]) < 0.01));
        };
        art.values.tonics = {};
        for (const name of ["Entropy", "Kaleidoblot"]) {
          await halves(name, [0.5, 0.5]);
          art.muted.add("melody");
          await halves(name, [1]);
          art.muted.delete("melody");
        }
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "Flow has a pattern for each chord, or goes from any to any other, and it goes on without a graphics card that is not there, or slow": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "#disco"); await ready(); await lab();
      const wrong = await page.evaluate(async () => {
        const { box, failed, wrong, art, until } = lab(), its = [], flow = () => box.querySelector("canvas").dataset, prog = ["I", "IV"];
        const chord = (i) => ({ kind: "chord", t: 10 * i, prog, pos: i % 2, roots: [0, 5], root: [0, 5][i % 2], dur: 10 });
        // A browser that draws by software may say so by the card's name, or it is seen by how few pictures there are: ten a second here
        const url = `${JSON.parse(document.getElementById("baked").textContent).paths.app}/art.js?again`, again = await import(new URL(url, document.baseURI)), other = new again.Art(box, () => {}), P = WebGL2RenderingContext.prototype, { getParameter } = P;
        const gl = document.createElement("canvas").getContext("webgl2"), card = gl && getParameter.call(gl, gl.getExtension("WEBGL_debug_renderer_info")?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER); other.show("Flow"); if (/swiftshader|llvmpipe/i.test(card) && flow().renderer === "webgl2") wrong.push(`it is drawn by ${card}`); other.show(null);
        P.getParameter = function (x) { const its = getParameter.call(this, x); return typeof its === "string" ? "A card" : its; }; const carded = new (await import(new URL(url.replace("again", "card"), document.baseURI))).Art(box, () => {}); P.getParameter = getParameter; carded.show("Flow");  // (it asks for the name as it is loaded)
        if (flow().renderer === "webgl2") { for (let i = 0; i < 40 && flow().renderer; i++) { carded.frame(i / 10, []); await new Promise((r) => setTimeout(r, 100)); } if (flow().renderer) wrong.push("it stays with a card that is slow"); } else if (gl) wrong.push("the card is not used"); carded.show(null);
        art.show("Flow"); for (let i = 0; i < 4; i++) { art.frame(10 * i, [chord(i)]); art.frame(10 * i + 5, []); await until(`chord ${i} after ${its} has ${flow().pattern}`, () => flow().pattern && (i < 2 ? flow().pattern !== (its[0] ?? "Prominence") : flow().pattern === its[i - 2])); its.push(flow().pattern); }
        art.values.pattern = pictures.SHUFFLED; art.show("Flow"); let last; for (let i = 0; i < 4; i++) { art.frame(10 * i, [chord(i)]); await until(`in random order chord ${i} brings no other than ${last}`, () => flow().pattern && flow().pattern !== last); last = flow().pattern; }
        box.remove(); return [...wrong, ...failed];
      });
      assert.deepEqual(wrong, []);
    },
    "each picture has a placard, that says how it is made and how our music draws it": async () => {
      await page.goto("about:blank"); await page.goto(ours.url + "?study=Substrate#disco"); await ready(); await page.waitForSelector("#art canvas");
      const all = await page.evaluate(async () => { window.pictures = await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/art.js`, document.baseURI)); return pictures.studies; });
      // It is in the place of the controls, and folded they are back; with a part of our own for each; the tunes that it names are there; and of a pattern that is chosen there is more to say
      const side = () => page.evaluate(() => ["#wallBtn", "#wall", "#placardBtn", "#placard", "#controlsBtn", ".tabhead", '[data-id="tune"]'].map((x) => !!document.querySelector(x).offsetParent).map(Number).join(""));
      assert.equal(await side(), "1011100"); await page.click("#controlsBtn"); assert.equal(await side(), "1010011"); await page.click('#stepper [data-step="1"]'); assert.deepEqual([await side(), (await seen(page)).art], ["1010011", "Entropy"]);
      await page.click("#viewChips >> text=Wheel"); assert.equal(await side(), "0000011"); await page.click("#viewChips >> text=Art"); assert.equal(await side(), "1010011"); await page.click("#placardBtn"); assert.equal(await side(), "1011100");
      // So is the gallery, which stays while one after another is chosen; folded, there is what there was before it. In it are all of them, what one artist made side by side, each with a picture of its own and the artist's name
      await page.click("#wallOpen"); assert.equal(await side(), "1110100"); await pick(page, "SF12"); assert.deepEqual([await side(), (await seen(page)).art], ["1110100", "SF12"]); await page.click("#wallBtn"); assert.equal(await side(), "1011100");
      await page.click("#controlsBtn"); await page.click("#wallBtn"); assert.equal(await side(), "1110100"); await page.click("#wallOpen"); assert.equal(await side(), "1010011"); await page.click("#wallBtn"); await page.click("#placardBtn"); assert.equal(await side(), "1011100");
      const wall = await page.evaluate(async () => Promise.all([...document.querySelectorAll("#artChips button")].map(async (b) => { const img = b.querySelector("img"), of = await createImageBitmap(await (await fetch(img.src)).blob()); return [b.querySelector("b").textContent, b.querySelector("span").textContent, `${of.width} ${of.height}`]; })));
      assert.deepEqual(wall.map(([name]) => name), all); assert(wall.every(([, by, size]) => by && size === "240 210"), `${wall}`); const by = wall.map(([, by]) => by); assert.equal(by.filter((x, i) => x !== by[i - 1]).length, new Set(by).size); assert.equal((await page.innerText("#wallBtn")).replace(/\s+/g, " "), `Gallery ${all.length} pictures`);
      const inWall = (page) => page.evaluate(() => { const [w, r] = [document.getElementById("wall"), document.querySelector("#wall .sel")].map((e) => e.getBoundingClientRect()); return r.top >= w.top && r.bottom <= w.bottom; });
      await page.setViewportSize({ width: 1280, height: 560 }); await page.click('#stepper [data-step="-1"]'); assert.equal((await seen(page)).art, all.at(-1)); await page.click("#wallOpen"); assert(await inWall(page)); await page.click('#stepper [data-step="1"]'); assert((await seen(page)).art === all[0] && await inWall(page)); await page.click("#placardBtn");  // the one that is seen is in sight
      await page.setViewportSize({ width: 390, height: 844 }); await page.waitForTimeout(100); assert.equal(await page.evaluate(() => document.getElementById("placardBox").parentElement.id), "artPane"); await page.setViewportSize({ width: 1280, height: 800 }); await page.waitForTimeout(100); assert.equal(await side(), "1011100");
      for (const name of all) {
        await pick(page, name); const [title, ...parts] = await page.evaluate(() => [...document.querySelectorAll("#placardBtn, #placard h4")].map((x) => x.textContent)), text = await page.innerText("#placard");
        if (name === "Harmonium") assert(/Jeff Palmer: none published, but how it is made\. Made anew by Stray Signals: \d+ lines of JavaScript/.test(text), text);
        assert.deepEqual([title, parts.slice(0, 2), parts.at(-1)], [`About ${name}`, ["How it is made", "How the music draws it here"], "Code"]); assert(!/undefined|null|NaN/.test(text) && text.length > 600, `${name}: ${text}`);
      }
      const [named, there] = await page.evaluate(async () => [[...Object.values(pictures.OURS).flat().join("").matchAll(/href="#([^"]+)"/g)].map(([, x]) => x),
        (await import(new URL(`${JSON.parse(document.getElementById("baked").textContent).paths.app}/presets.js`, document.baseURI))).presets.map((p) => p.name.toLowerCase().replace(/\W+/g, "-"))]);
      assert(named.length > 3); assert.deepEqual(named.filter((x) => !there.includes(x)), []);
      await pick(page, "Entropy"); await page.click("#placardBtn"); await page.click("#mixBtn"); await page.selectOption("#mix select >> nth=0", "Halo"); await page.click("#playBtn"); await shows("Stop");
      await page.waitForFunction(() => /^Halo: \S+/.test(document.querySelector("#placard .pattern").textContent), null, { timeout: 9000 }); await page.click("#playBtn"); await shows("Play");
    },
    "the written melody is there at rest, can follow the band or stay put, and stays the same as the player goes free": async () => {
      const context = await classicContext({ viewport: { width: 1280, height: 800 } }), score = watch(await context.newPage());
      score.setDefaultTimeout(9000);
      try {
        await score.addInitScript(() => {
          window.reads = 0;
          const post = Worker.prototype.postMessage;
          Worker.prototype.postMessage = function (message, ...rest) {
            if (message.args?.includes?.("/api/melody")) reads++;
            return post.call(this, message, ...rest);
          };
        });
        await score.goto(ours.url + "red-wing/");
        await score.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        await score.waitForSelector("#takeRoll .score");
        assert.equal(await score.locator("#takeRoll .score").count(), 11);
        await score.click('[data-tab="melody"]'); await score.waitForSelector("#scoreRoll .written");
        assert.equal(await score.innerText("#scoreVersion"), "Original score");
        assert.equal(await score.locator("#scoreRoll .written").count(), 11);
        assert.deepEqual(await score.locator("#scoreRoll .chord").allTextContents(), ["G", "C", "G"]);
        await score.press("#scoreRoll", "Home"); assert.match(await score.textContent("#scoreNote"), /G3 · bar 1, beat 1 · 2 beats/);
        await score.press("#scoreRoll", "ArrowRight"); assert.match(await score.textContent("#scoreNote"), /beat 3 · 1½ beats/);
        await score.press("#scoreForm", "End"); assert.equal(await score.textContent("#phraseName"), "Part B · Phrase 8 of 8");
        await score.evaluate(() => { const pull = document.getElementById("mel-pull"); pull.value = 0; pull.dispatchEvent(new Event("input")); });
        await score.waitForFunction(() => /freely/.test(document.getElementById("scoreMeaning").textContent));
        assert.equal(await score.textContent("#playBtn"), "Play");
        await score.click("#playBtn"); await score.waitForSelector('#scoreRoll .playhead[visibility="visible"]');
        assert.equal(await score.textContent("#phraseName"), "Part A · Phrase 1 of 8");
        await score.click("#prevPhrase"); assert.equal(await score.getAttribute("#scoreFollow", "aria-pressed"), "false");
        assert.equal(await score.getAttribute("#scoreRoll .playhead", "visibility"), "hidden");
        await score.click("#scoreFollow"); await score.waitForSelector('#scoreRoll .playhead[visibility="visible"]');
        await score.waitForSelector("#takeRoll .varied");
        assert.equal(await score.locator("#takeRoll .kept").count(), 0);
        await score.click("#playBtn"); await score.waitForSelector("#scoreFollow", { state: "hidden" });
        assert.equal(await score.evaluate(() => reads), 1);
        await score.click('#melodyStyles [data-value="Phrases"]'); await score.waitForSelector("#writtenMelody", { state: "hidden" });
        assert(await score.isHidden("#wheelMelody"));
        await score.click('#melodyStyles [data-value="Tune"]'); await score.click("#scoreFlow");
        assert(await score.isVisible('[data-id="flow"]'));
      } finally { await context.close(); }
    },
    "the wheel follows the actual lead through a written edit and can review the last phrase after Stop": async () => {
      const context = await classicContext({ viewport: { width: 1280, height: 800 } }), p = watch(await context.newPage());
      p.setDefaultTimeout(9000);
      try {
        await p.goto(ours.url + "red-wing/"); await p.waitForSelector("#takeRoll .score");
        assert(await p.isHidden('[data-id="melody"]'));
        await p.click('[data-tab="melody"]');
        await p.evaluate(() => { const pull = document.getElementById("mel-pull"); pull.value = 1; pull.dispatchEvent(new Event("input")); });
        await p.click("#scoreEdit"); await p.waitForFunction(() => document.getElementById("takeVersion").textContent.includes("v1"));
        await p.click('[data-tab="tune"]');
        await p.click("#playBtn"); await p.waitForSelector("#takeRoll .kept");
        assert.equal(await p.locator("#takeRoll .varied").count(), 0);
        await p.locator("#takeRoll .kept").first().click();
        assert.match(await p.textContent("#takeDetail"), /^As written · .* · bar 1, beat /);
        assert.equal(await p.getAttribute("#takeRoll .playhead", "visibility"), "visible");
        await p.click("#takePrev"); assert(await p.isVisible("#takeFollow"));
        await p.click("#takeFollow"); await p.waitForSelector("#takeRoll .kept");
        await p.click('[data-tab="melody"]'); await p.click("#scoreEdit");
        await p.waitForFunction(() => document.getElementById("takeVersion").textContent.includes("v2") && document.querySelector("#takeRoll .kept"));
        await p.click("#playBtn"); await p.waitForSelector('#takeRoll .playhead[visibility="hidden"]', { state: "attached" });
        const count = await p.locator("#takeRoll .kept").count();
        await p.click("#takePrev"); await p.click("#takeNext");
        assert(count > 0 && await p.locator("#takeRoll .kept").count() === count);
        await p.click('#viewChips [data-value="art"]'); assert(await p.isHidden("#wheelMelody"));
        await p.click('#viewChips [data-value=""]'); await p.waitForSelector("#takeRoll .kept");
      } finally { await context.close(); }
    },
    "a link can open on the art, on a phone too": async () => {
      const phone = watch(await (await classicContext({ viewport: { width: 360, height: 640 }, reducedMotion: "reduce" })).newPage());
      await phone.goto(ours.url + "?study=Reflections#disco"); await phone.waitForSelector("#art canvas");
      assert.deepEqual(await seen(phone), ART("Reflections")); assert.equal(await phone.innerText("#playBtn"), "Play");
      const inSight = (what) => phone.evaluate((what) => { const at = document.querySelector(what).getBoundingClientRect(); return document.elementFromPoint(at.x + at.width / 2, at.y + at.height / 2)?.closest("button")?.textContent; }, what);
      assert.deepEqual([await inSight("#nowBtn"), await inSight("#fillPlay"), await inSight("#musicBtn"), await inSight("#artBtn")], ["DiscoChoose a tune", "Play", "Music", "Art"]);
      await phone.click("#artBtn"); assert.equal(await inSight("#artChips .sel"), "ReflectionsAkshay Nair"); const open = async (tab) => { await phone.click(`#artTabs >> text=${tab}`); return phone.evaluate(() => ["wall", "placard", "mix"].filter((x) => document.getElementById(x).offsetParent).join()); }; assert.deepEqual([await open("About"), await phone.innerText("#placard h3"), await open("Voices"), await inSight("#mix button"), await open("Gallery")], ["placard", "Reflections", "mix", "Bass", "wall"]);  // the others are one tap away, and what there is to say of it and what moves it are beside them
      await phone.click('#wall [data-value=""]'); assert.equal((await seen(phone)).art, null); assert.deepEqual(await phone.locator("#artTabs button:visible").allTextContents(), ["Gallery"]); await phone.click('#artChips >> text=Reflections'); assert.equal((await seen(phone)).art, "Reflections");
      await phone.setViewportSize({ width: 1280, height: 800 }); await phone.waitForTimeout(200); assert.deepEqual(await seen(phone), ART("Reflections")); assert.equal(await inSight('#viewChips [data-value=""]'), "Wheel"); assert.equal(await inSight("#playBtn"), "Play");
      await phone.context().close();
    },
    "a link to art that has another name now opens on that, and one to art that there is not on the wheel": async () => {
      const phone = watch(await (await classicContext({ viewport: { width: 360, height: 640 }, reducedMotion: "reduce" })).newPage());
      await phone.goto(ours.url + "?study=Epicycle#trance"); await phone.waitForSelector("#art canvas"); await phone.waitForFunction(() => !location.hash, null, { timeout: 9000 }); assert.deepEqual(await seen(phone), ART("In Passing"));
      await phone.goto(ours.url + "?study=Nothing#disco"); await phone.waitForSelector("#viewChips >> text=Art", { state: "attached" });
      assert.equal((await seen(phone)).art, null); await phone.waitForFunction(() => document.title === "Disco · Mode Collapse", null, { timeout: 9000 }); await phone.context().close();
    },
    "a picture that needs a graphics card is there only if there is one": async () => {
      for (const card of ["Google SwiftShader", "A card"]) {
        const context = await classicContext({ viewport: { width: 1000, height: 700 } }), other = watch(await context.newPage()); await other.addInitScript((card) => { const P = WebGL2RenderingContext.prototype, { getParameter } = P; P.getParameter = function (x) { const its = getParameter.call(this, x); return typeof its === "string" ? card : its; }; }, card);
        await other.goto(ours.url + "?study=Autumn+leaves+composite#disco"); await other.waitForSelector("#viewChips >> text=Art", { state: "attached" }); await other.waitForFunction(() => document.querySelector("#artChips button") && !document.getElementById("app").classList.contains("waiting"));
        const there = card === "A card", its = await other.evaluate(() => [[...document.querySelectorAll("#artChips button")].some((b) => b.dataset.value === "Autumn leaves composite"), !!document.querySelector("#art canvas"), document.getElementById("toast").textContent.includes("needs a graphics card")]); assert.deepEqual(its, [there, there, !there]); await context.close();
      }
    },
    ...Object.fromEntries([["a phone opens on a picture that has the screen, and Play; then on the one that was seen last", async (phone, open, is, swipe) => {
      await open(); await is("Licium Waves", "", "Perplexity Waltz, As written · 3/4");
      assert.equal(await phone.locator("#art canvas").evaluate(c => getComputedStyle(c).objectFit), "fill");
      assert((await phone.innerText("#fillCredit")).includes("Igor"));  // whose it is; and with a tune, as nothing was played here yet
      assert.equal(await phone.evaluate(() => document.querySelectorAll("#musicSheet .evo-pending").length), 0);  // that is no news
      await swipe(300, 400, 100, 410); await is("Pale Circles", ""); await swipe(100, 400, 300, 410); await phone.tap('#fillRow [data-step="-1"]'); await is("Harmongraph", ""); await phone.tap('#fillRow [data-step="1"]'); await is("Licium Waves", "");
      await phone.tap("#artBtn"); await phone.tap("#artChips >> text=SF12"); await phone.tap("#musicBtn"); await phone.tap("#pickTune >> text=Red Wing"); await phone.tap("#pickGenre >> text=Dub");
      await phone.waitForFunction(() => location.pathname.endsWith("/red-wing-dub/sf12/")); await phone.evaluate(() => history.replaceState(null, "", document.baseURI)); await open(); await is("SF12", "", "Red Wing, Dub");
      await open("mode-collapse/orb2/"); await is("Orb2", "");
      assert.equal(await phone.locator("#art canvas").evaluate(c => getComputedStyle(c).objectFit), "contain");
      }], ["on a phone the placard is a tap on the picture's name away, or a swipe up, and its words are at the top", async (phone, open, is, swipe) => {
      await open("mode-collapse-dub/entropy/"); await is("Entropy", "spread");
      const says = () => phone.evaluate(() => { const its = document.querySelector("#placard h3"), at = its.getBoundingClientRect(), pane = document.getElementById("artPane").getBoundingClientRect(); return its.offsetParent && at.top >= pane.top && at.top - pane.top < 30 ? its.textContent : null; });
      assert.equal(await says(), null); assert.equal(await phone.innerText("#workBtn"), "Entropy"); await phone.tap("#workBtn"); assert.equal(await says(), "Entropy");
      await phone.evaluate(() => { document.getElementById("artPane").scrollTop = 200; }); assert.equal(await says(), null); await phone.tap('#fillRow [data-step="1"]'); assert.equal(await says(), await phone.evaluate(() => document.querySelector("#artChips .sel").dataset.value));  // and the next one's, from its beginning
      await phone.tap("#sheetClose"); await phone.tap("#artBtn"); assert(await phone.isVisible("#wall")); await phone.tap("#artBtn"); assert.equal(await says(), null);  // "Art" is still the gallery
      await swipe(200, 420, 210, 300); assert(await says()); await swipe(200, 100, 205, 220); assert.equal(await says(), null); await swipe(200, 420, 205, 380); assert.equal(await says(), null);  // (that was hardly one)
      await phone.tap("#artBtn"); await phone.tap("#artTabs >> text=Voices"); await phone.tap("#sheetClose"); await phone.tap("#artBtn"); assert(await phone.isVisible("#mix"));  // or what was chosen there last
      }], ["on a phone the microphone is a tap away, and another turns it off", async (phone, open, is) => {
      await open("red-wing/sf12/"); await is("SF12", "", "Red Wing, As written · 4/4");
      await phone.evaluate(() => { window.tracks = []; window.refuse = true; navigator.mediaDevices.getUserMedia = async () => { if (refuse) throw new DOMException("no", "NotAllowedError"); const context = new AudioContext(); await context.resume(); const to = context.createMediaStreamDestination(); tracks.push(...to.stream.getTracks()); return to.stream; }; });
      const mic = async (on, says) => { await phone.waitForFunction(([on, says]) => { const b = document.getElementById("micBtn"); return !b.disabled && b.getAttribute("aria-pressed") === String(on) && document.getElementById("nowBtn").innerText.replace(/\s*\n\s*/g, ", ") === says; }, [on, says]); };
      await phone.tap("#micBtn"); await phone.waitForFunction(() => /may not use the microphone/.test(document.getElementById("toast").textContent)); await mic(false, "Red Wing, As written · 4/4");
      await phone.evaluate(() => { refuse = false; }); await phone.tap("#micBtn"); await mic(true, "Microphone, Not kept, not sent, not played"); assert.equal(await phone.isVisible("#sheet"), false); assert.equal(await phone.textContent("#toast"), ""); await is("SF12", "");  // the picture is what there is to see
      await phone.tap("#fillPlay"); await mic(false, "Microphone, Off"); await phone.tap("#micBtn"); await mic(true, "Microphone, Not kept, not sent, not played");
      await phone.tap("#micBtn"); await mic(false, "Red Wing, As written · 4/4"); assert.deepEqual(await phone.evaluate(() => tracks.map((t) => t.readyState)), ["ended", "ended"]);
      await phone.tap("#musicBtn"); await phone.tap("#playBoxBtn"); await phone.waitForTimeout(300); assert(await phone.evaluate(() => { const at = document.getElementById("playMic").getBoundingClientRect(); return document.elementFromPoint(at.x + at.width / 2, at.y + at.height / 2)?.id === "playMic"; }));  // the other way to it: its box is in sight as it opens
      }], ["on a phone the written melody fits, even a six-bar phrase, and a note can be read with a tap", async (phone, open) => {
      await phone.setViewportSize({ width: 360, height: 740 });
      await open("solventless-hop/"); await phone.tap("#musicBtn"); await phone.tap('[data-tab="melody"]');
      await phone.tap("#prevPhrase"); assert.equal(await phone.textContent("#phraseName"), "Part B · Phrase 4 of 4");
      assert.equal(await phone.locator("#scoreRoll .bar").count(), 6);
      await phone.locator("#scoreRoll .written").first().tap();
      assert.match(await phone.textContent("#scoreNote"), /bar 13, beat/);
      assert(await phone.evaluate(() => {
        const sheet = document.getElementById("musicSheet"), roll = document.getElementById("scoreRoll").getBoundingClientRect();
        return sheet.scrollWidth <= sheet.clientWidth && roll.x > 0 && roll.right < innerWidth && roll.bottom < sheet.getBoundingClientRect().bottom;
      }));
      await phone.tap("#scoreForm", { position: { x: 5, y: 22 } });
      assert.equal(await phone.textContent("#phraseName"), "Part A · Phrase 1 of 4");
      assert.equal(await phone.textContent("#playBtn"), "Play");
      }], ["on a phone the wheel and the melody fit together, also on its side", async (phone, open) => {
      await open("red-wing/"); await phone.tap("#artBtn"); await phone.tap('#wall [data-value=""]'); await phone.tap("#sheetClose");
      await phone.waitForSelector("#takeRoll .score");
      for (const [width, height] of [[390, 844], [360, 640], [320, 568], [568, 320], [844, 390]]) {
        // A wider system font used to push the phrase controls off a 320px phone.
        if (width === 320) await phone.addStyleTag({ content: '.takeHead { font-family: "DejaVu Sans", sans-serif }' });
        await phone.setViewportSize({ width, height });
        await phone.waitForFunction(() => {
          const stage = document.querySelector(".stage"), wheel = document.getElementById("wheel").getBoundingClientRect();
          const roll = document.getElementById("takeRoll").getBoundingClientRect(), header = document.querySelector(".takeHead");
          return stage.scrollHeight <= stage.clientHeight && header.scrollWidth <= header.clientWidth &&
            (wheel.bottom <= roll.y || wheel.right <= roll.x) && roll.bottom <= document.getElementById("fillRow").getBoundingClientRect().y;
        });
      }
      }], ["on a phone the music and the pictures come up over the picture, and go", async (phone, open, is, swipe) => {
      await open("#red-wing");
      // The music's controls come up over the lower half of it, with the key among them; a tap on what is left of the picture, or on what opened them, has them go
      const sheets = () => phone.evaluate(() => ["musicSheet", "artSheet", "keys"].map((id) => +!!document.getElementById(id).offsetParent).join(""));
      assert.equal(await sheets(), "000"); await phone.tap("#nowBtn"); assert.equal(await sheets(), "100"); await phone.tap("#pickTune >> text=Red Wing"); await phone.tap("#pickGenre >> text=Dub");
      await phone.waitForFunction(() => document.getElementById("nowBtn").textContent === "Red WingDub"); await phone.tap('#musicSheet [data-tab="harmony"]'); assert.equal(await sheets(), "101"); await phone.tap("#artBtn"); assert.equal(await sheets(), "010");
      await phone.tap("#artChips >> text=SF12"); assert.equal(await sheets(), "010"); await phone.waitForTimeout(400); await phone.touchscreen.tap(200, 150); assert.equal(await sheets(), "000"); await is("SF12", ""); await phone.tap("#musicBtn"); await phone.tap("#musicBtn"); assert.equal(await sheets(), "000");
      await phone.tap("#artBtn"); await phone.keyboard.press("Escape"); assert.equal(await sheets(), "000");
      if (which !== "firefox") { await phone.setViewportSize({ width: 844, height: 390 }); await is("SF12", ""); await phone.tap("#musicBtn"); assert.equal(await sheets(), "101"); await phone.tap("#sheetClose"); await phone.setViewportSize({ width: 390, height: 844 }); await is("SF12", ""); }  // on its side all of it is seen
      }]].map(([name, does]) => [name, async () => {
      const context = await classicContext({ viewport: { width: 390, height: 844 }, hasTouch: true, ...(which === "firefox" ? {} : { isMobile: true }) }), phone = watch(await context.newPage()); phone.setDefaultTimeout(9000);
      const open = async (link = "") => { await phone.goto("about:blank"); await phone.goto(ours.url + link); await phone.waitForSelector("#art canvas[data-ready]"); };
      const now = () => phone.evaluate(() => {
        const r = document.querySelector("#art canvas").getBoundingClientRect(), { classList } = document.getElementById("art");
        const its = document.querySelector("#artChips .sel").dataset.value;
        // For Licium the blank paper outside the threads extends beyond the phone.
        const margin = its === "Licium Waves" ? 70 / 1024 : 0;
        const fills = Math.round(r.left + r.width * margin) === 0 && Math.round(r.top + r.height * margin) === 0 &&
          Math.round(r.right - r.width * margin) === innerWidth && Math.round(r.bottom - r.height * margin) === innerHeight;
        return { its, fills, how: ["spread", "turned"].filter((x) => classList.contains(x)).join(" ") };
      });
      const is = async (its, how, says) => { await phone.waitForFunction((how) => ["spread", "turned"].filter((x) => document.getElementById("art").classList.contains(x)).join(" ") === how && ["x", "y"].every((d) => Math.round(document.getElementById("art").getBoundingClientRect()[d]) === 0), how); assert.deepEqual(await now(), { its, fills: true, how }); if (says) await phone.waitForFunction((t) => document.getElementById("nowBtn").innerText.replace(/\s*\n\s*/g, ", ") === t, says); };
      const swipe = (x0, y0, x1, y1) => phone.evaluate(([x0, y0, x1, y1]) => { const at = (type, clientX, clientY) => document.querySelector("#art canvas").dispatchEvent(new PointerEvent(type, { bubbles: true, isPrimary: true, clientX, clientY })); at("pointerdown", x0, y0); at("pointerup", x1, y1); }, [x0, y0, x1, y1]);
      await does(phone, open, is, swipe); await context.close();
    }])),
    ...Object.fromEntries([["on a phone, once it plays, what there is to press goes, until a tap", async (phone, quiet, goes) => {
        await goes(); assert.equal(await quiet(), "1111"); await phone.touchscreen.tap(200, 300); await phone.waitForTimeout(500); assert.equal(await quiet(), "0000"); await phone.touchscreen.tap(200, 300); await goes();  // and a second tap has it go at once
        await phone.touchscreen.tap(200, 300);
      }], ["but it stays while there is something open over the picture", async (phone, quiet) => { await phone.tap("#artBtn"); await phone.waitForTimeout(4200); assert.equal(await quiet(), "0000"); await phone.tap("#sheetClose"); }],
      ["and it stays with the wheel", async (phone, quiet) => { await phone.tap("#artBtn"); await phone.tap('#wall [data-value=""]'); await phone.tap("#sheetClose"); await phone.waitForTimeout(4200); assert.equal(await quiet(), "0010"); }]].map(([name, does]) => [name, async () => {
        const context = await classicContext({ viewport: { width: 390, height: 844 }, hasTouch: true }), phone = watch(await context.newPage()); phone.setDefaultTimeout(9000);
        await phone.goto(ours.url + "?study=SF12#disco"); await phone.waitForSelector("#art canvas"); await phone.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        const quiet = () => phone.evaluate(() => ["#phoneTop", "#nowBtn", "#fillCredit", "#fillPlay"].map((x) => { const e = document.querySelector(x); return +(getComputedStyle(e).visibility === "hidden" || x === "#fillCredit" && !e.textContent); }).join("")), goes = () => phone.waitForFunction(() => getComputedStyle(document.getElementById("fillPlay")).visibility === "hidden");
        await phone.tap("#fillPlay"); await phone.waitForFunction(() => document.getElementById("fillPlay").textContent === "Stop"); assert.equal(await quiet(), "0000"); await does(phone, quiet, goes);
        await phone.tap("#fillPlay"); await phone.waitForFunction(() => document.getElementById("fillPlay").textContent === "Play"); await context.close();
      }])),
    "on a tablet a tap on the picture has it fill the screen; a swipe goes to the next, and one down back": async () => {
      const context = await classicContext({ viewport: { width: 820, height: 1180 }, hasTouch: true, ...(which === "firefox" ? {} : { isMobile: true }) }), tablet = await context.newPage(); await tablet.addInitScript(() => { const P = WebGL2RenderingContext.prototype, { getParameter } = P; P.getParameter = function (x) { const its = getParameter.call(this, x); return typeof its === "string" ? "A card" : its; }; });  // so that all of the pictures are there
      tablet.setDefaultTimeout(8000); tablet.on("pageerror", (e) => said.push(`error ${e.message}`));  // (a browser may warn that such a late wish is not a finger's)
      await tablet.addInitScript(() => { for (const [of, name, ms] of [[Element, "requestFullscreen", 400], [Document, "exitFullscreen", 200]]) { const its = of.prototype[name]; if (its) of.prototype[name] = async function (o) { await new Promise((r) => setTimeout(r, ms)); return its.call(this, o); }; } });  // a browser that takes its time
      await tablet.goto(ours.url + "?study=SF12#disco"); await tablet.waitForSelector("#art canvas");
      const now = () => tablet.evaluate(() => { const box = document.getElementById("art"), r = box.querySelector("canvas").getBoundingClientRect(); return { its: document.querySelector("#artChips .sel").dataset.value, whole: Math.round(r.width) === innerWidth && Math.round(r.height) === innerHeight, turned: box.classList.contains("turned"), rest: document.getElementById("app").inert, quiet: box.classList.contains("quiet") }; });
      const is = async (its, whole, turned = false) => { await tablet.waitForFunction(([w, t]) => { const { classList } = document.getElementById("art"); return classList.contains("filled") === w && classList.contains("turned") === t; }, [whole, turned]); assert.deepEqual(await now(), { its, whole, turned, rest: whole, quiet: false }); };
      const swipe = (x0, y0, x1, y1) => tablet.evaluate(([x0, y0, x1, y1]) => {
        const box = document.getElementById("art");
        const at = (type, clientX, clientY) => box.querySelector("canvas").dispatchEvent(new PointerEvent(type, { bubbles: true, isPrimary: true, clientX, clientY }));
        at("pointerdown", x0, y0); at("pointerup", x1, y1);
        return new Promise(resolve => requestAnimationFrame(() => resolve(box.classList.contains("turned"))));
      }, [x0, y0, x1, y1]);
      await is("SF12", false); await tablet.tap("#art canvas"); await is("SF12", true); assert((await tablet.innerText("#fillCredit")).includes("Igor")); assert.equal(await tablet.evaluate(() => [...document.querySelectorAll(".phoneonly")].some((e) => e.offsetParent)), false);
      // Only the leaf texture turns. Keep the lettering and the horizon level.
      for (const name of ["Spectrogram", "The painted scroll", "Light & Ink", "Soundings", "Autumn leaves composite", "Harmonium", "Systems"]) {
        const turned = await swipe(100, 400, 300, 410);
        if (name === "Spectrogram") assert(!turned, "Spectrogram must be upright from the first frame");
        await is(name, true, name === "Autumn leaves composite");
      }
      for (const name of ["Harmonium", "Autumn leaves composite", "Soundings", "Light & Ink", "The painted scroll"]) {
        await swipe(300, 400, 100, 410); await is(name, true, name === "Autumn leaves composite");
      }
      await tablet.tap('#art [data-step="1"]'); await is("Spectrogram", true); await tablet.tap('#art [data-step="1"]'); await is("SF12", true); await swipe(200, 200, 205, 500); await is("SF12", false);  // down: back to the page
      await tablet.tap("#fillBtn"); await is("SF12", true); await tablet.waitForTimeout(700); await tablet.keyboard.press("Escape"); await is("SF12", false);
      await tablet.tap("#fillBtn"); await tablet.waitForTimeout(700); await is("SF12", true); await tablet.tap("#fillOut"); await is("SF12", false);  // at once again: what the browser says of the first time does not close it
      await context.close();
    },
    ...Object.fromEntries([["without the art there is the wheel, and it plays", /stray-signals\.js/, false], ["if the art fails there is the wheel, and it plays", /stray-signals-worker/, true]].map(([name, cut, there]) => [name, async () => {
        ours.cut = cut; const its = await (await classicContext({ viewport: { width: 1280, height: 800 } })).newPage();
        await its.goto(ours.url + "?study=SF12#disco"); await its.waitForFunction(() => /^(The art|SF12) could not be/.test(document.getElementById("toast").textContent), null, { timeout: 9000 }); ours.cut = null;
        assert.equal(await its.locator("#viewChips >> text=Art").count(), +there);
        await its.waitForFunction(() => document.getElementById("status").textContent === "stopped" && !location.hash);
        assert.deepEqual(await seen(its), { ...WHEEL, link: there ? "disco" : "sf12" });  // if none could be loaded, to load the page again is to try again
        await its.click("#playBtn"); await its.waitForFunction(() => document.getElementById("playBtn").textContent === "Stop");
        if (there) { await its.click("#viewChips >> text=Art"); await its.waitForSelector("#art canvas[data-ready]"); assert.equal((await seen(its)).art, "SF12"); }  // and it can be tried again
        else { await its.setViewportSize({ width: 390, height: 844 }); await its.waitForTimeout(200); assert.deepEqual(await its.evaluate(() => ["wheel", "nowBtn", "musicBtn", "fillPlay", "artBtn", "micBtn"].map((x) => getComputedStyle(document.getElementById(x)).visibility)), ["visible", "visible", "visible", "visible", "hidden", "hidden"]); await its.click("#fillPlay"); await its.waitForFunction(() => document.getElementById("fillPlay").textContent === "Play"); }
        await its.context().close();
      }])),
    "Spectrogram is turned by a drag, and a quick one goes to the next picture; the music goes on as it was, and that it is turned is in the link": async () => {
      const context = await classicContext({ viewport: { width: 390, height: 844 }, hasTouch: true, ...(which === "firefox" ? {} : { isMobile: true }) }); await context.addInitScript(HOOK); const phone = watch(await context.newPage()); phone.setDefaultTimeout(9000);
      await phone.goto(ours.url + "red-wing/spectrogram/"); await phone.waitForFunction(() => document.querySelector("#art canvas[data-ready]") && document.getElementById("status").textContent === "stopped"); const its = () => phone.evaluate(() => document.querySelector("#artChips .sel").dataset.value), rest = await phone.screenshot();
      const drag = (x0, y0, x1, y1, ms) => phone.evaluate(async ([x0, y0, x1, y1, ms]) => {
        const c = document.querySelector("#art canvas"), at = (type, k) => c.dispatchEvent(new PointerEvent(type, { bubbles: true, isPrimary: true, pointerType: "touch", clientX: x0 + k * (x1 - x0), clientY: y0 + k * (y1 - y0) }));
        at("pointerdown", 0); for (const k of [0.3, 0.7, 1]) { if (ms) await new Promise((r) => setTimeout(r, ms / 3)); at("pointermove", k); } at("pointerup", 1); c.click();
      }, [x0, y0, x1, y1, ms]);
      await phone.tap("#fillPlay"); await phone.waitForFunction(() => document.getElementById("playBtn").textContent === "Stop"); await phone.waitForTimeout(800); assert(!rest.equals(await phone.screenshot()));
      await drag(300, 300, 210, 330, 550); assert.equal(await its(), "Spectrogram"); await phone.waitForFunction(() => location.search === "?turn=-30&tilt=10");
      const { rms, bad } = await phone.evaluate(() => listen(0.6)); assert(rms > -45 && bad === 0, `${rms} dB`);
      await drag(300, 300, 150, 310, 0); assert.equal(await its(), "SF12"); await drag(150, 300, 300, 310, 0); assert.equal(await its(), "Spectrogram"); await phone.waitForFunction(() => location.search === "?turn=-30&tilt=10");  // as it was before that swipe
      await phone.evaluate(() => { for (const its of ["#artBtn", '#artTabs [value="mix"]']) document.querySelector(its).click(); }); assert.deepEqual(await phone.evaluate(() => [...document.querySelectorAll("#mix label")].map((l) => l.firstChild.textContent.trim())), ["Colour", "Height", "Soft sounds", "Time"]); assert.equal(await phone.locator("#mix button").count(), 0);  // no part of the music can be kept from it
      await context.close();
    },
    "where Spectrogram cannot be drawn, or not any more, there is the wheel": async () => {
      for (const never of [true, false]) {
        const its = await (await classicContext({ viewport: { width: 1280, height: 800 } })).newPage(); if (never) await its.addInitScript(() => { const { getContext } = HTMLCanvasElement.prototype; HTMLCanvasElement.prototype.getContext = function (kind, ...a) { return kind === "webgl2" ? null : getContext.call(this, kind, ...a); }; });
        await its.goto(ours.url + "?study=Spectrogram#disco"); if (!never) { await its.waitForSelector("#art canvas[data-ready]"); await its.evaluate(() => document.querySelector("#art canvas").getContext("webgl2").getExtension("WEBGL_lose_context").loseContext()); }
        await its.waitForFunction(() => /^Spectrogram could not be/.test(document.getElementById("toast").textContent), null, { timeout: 9000 }); assert.equal((await seen(its)).wheel, true); await its.context().close();
      }
    },
    "a page that is open when there is a newer version, and its files are gone, still has its art": async () => {
      const its = watch(await (await classicContext({ viewport: { width: 1280, height: 800 } })).newPage()), kept = its.waitForResponse(/stray-signals-worker/);
      await its.goto(ours.url + "#disco"); await its.waitForFunction(() => document.getElementById("status").textContent === "stopped"); await (await kept).finished(); await its.waitForTimeout(200);
      ours.cut = /\/app-/;
      try {
        for (const name of ["SF12", "Entropy", "The painted scroll"]) {
          await (name === "SF12" ? its.click("#viewChips >> text=Art") : pick(its, name));
          await its.waitForSelector("#art canvas[data-ready]");
          assert.equal((await seen(its)).art, name);
        }
        // A second worker can start after the picture is already on screen.
        await its.locator("#mix .inkPots button").nth(1).evaluate(b => b.click());
        await its.waitForSelector('#art canvas[data-scroll-ink="1"]:not([data-scroll-loading=true])');
      } finally { ours.cut = null; await its.context().close(); }
    },
    ...Object.fromEntries([["about the page is read over it, and the music goes on", 1280, async (its, { about, box, plays, home }) => {
      await its.keyboard.press("ArrowRight"); await its.keyboard.press("Escape"); await box(false); await home(); await plays();  // the picture is the one that it was
      await about(); await its.goBack(); await box(false); await home(); await plays(); await about(); await its.click("#aboutClose"); await box(false); await home();
      await its.evaluate(async () => { const wait = (ms) => new Promise((r) => setTimeout(r, ms)), it = document.getElementById("aboutBox"), link = document.querySelector("a.about"); for (const ms of [null, 0, 2, 4, 8]) { link.click(); await wait(60); it.close(); if (ms != null) await wait(ms); link.click(); await wait(150); if (!it.open) throw new Error(`opened again after ${ms} ms, it closed by itself`); it.close(); await wait(100); } }); await home();
    }], ["on a phone what there is to press is there when it was read, and the way back is the way back to the music", 390, async (its, { about, box, plays, home }) => {
      await its.waitForTimeout(4200); await its.goBack(); await box(false); await its.waitForTimeout(500); assert(await its.isVisible("a.about")); await home(); await plays();  // (it goes while music plays, but not while this is read)
    }], ["what is told of there is set here, and all else has a tab of its own", 1280, async (its, { about, box, plays, home }) => {
      const status = (on) => its.waitForFunction((on) => (document.getElementById("status").textContent === "playing") === on, on); await its.click("#aboutText a.play"); await box(false); await plays();
      await its.evaluate(() => document.getElementById("playBtn").click()); await status(false); await about(); await its.click("#aboutText a.play"); await box(false); await status(true); await home();  // "Play it" does
      await about(); await its.click('#aboutText a[href="./red-wing/fractals/"]'); await box(false); await its.waitForFunction(() => location.pathname.endsWith("/red-wing/fractals/") && document.title === "Red Wing · Mode Collapse"); await plays(); assert.equal((await seen(its)).art, "Fractals");
      assert.deepEqual(await its.evaluate(() => [...document.getElementById("aboutText").shadowRoot.querySelectorAll("a")].filter((a) => a.target !== "_blank" && !/^\.\/([a-z-]+\/[a-z-]+\/)?$/.test(a.getAttribute("href"))).map((a) => a.href)), []);
    }]].map(([name, width, does]) => [name, async () => {
      const its = watch(await (await classicContext({ viewport: { width, height: 800 }, ...(width < 500 ? { hasTouch: true } : {}) })).newPage()); its.setDefaultTimeout(9000);
      const box = (open) => its.waitForFunction((open) => document.getElementById("aboutBox").open === open, open), about = async () => { await its.evaluate(() => document.querySelector("a.about").click()); await box(true); };
      await its.goto(ours.url + "mode-collapse-dub/sf12/"); await its.waitForSelector("#art canvas[data-ready]"); await its.waitForFunction(() => document.getElementById("status").textContent === "stopped" && document.title === "Mode Collapse, dub"); const at = its.url(), home = () => its.waitForFunction((at) => location.href === at && !history.state, at);
      const plays = async () => assert.deepEqual(await its.evaluate(() => [window.same, document.getElementById("status").textContent]), [true, "playing"]); await its.evaluate(() => { window.same = true; document.getElementById("playBtn").click(); }); await its.waitForFunction(() => document.getElementById("status").textContent === "playing");
      await its.click("a.about"); await box(true); await plays(); assert.equal(await its.innerText("#aboutText h1"), "Mode Collapse"); assert(await its.isVisible("#aboutClose")); await does(its, { about, box, plays, home }); await its.context().close();
    }])),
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
