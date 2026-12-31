// A silent TV player and a phone with no audio engine, on separate browser profiles.
// Run after tools/build.py, with the same environment as tests/listening.cjs.
const { browser, run, assert } = require("./site.cjs");
const { spawn } = require("child_process");
const { createInterface } = require("readline");
const path = require("path");

(async () => {
  const root = path.resolve(__dirname, "..");
  const server = spawn("python3", ["tv/server.py", "--port", "0"], { cwd: process.env.TV_ROOT || root, stdio:["ignore","pipe","inherit"] });
  let b;
  try {
    const lines = createInterface({input:server.stdout});
    const base = await new Promise((ok, bad) => {
      lines.on("line", l => { if (l.startsWith("Screen")) ok(new URL(l.split(/ +/)[1]).origin + "/"); });
      server.on("exit", () => bad(Error("No TV server")));
    });
    const which = process.argv[2] || "chromium";
    const kiosk = which === "chromium" && !process.env.TV_GESTURE;
    b = await browser(which, { kiosk });
    const screenContext = await b.newContext({ viewport:{width:1920,height:1080} });
    // On the unit, resuming a previously suspended context can leave its
    // clock frozen. A desktop audio device need not reproduce the stall.
    await screenContext.addInitScript(() => {
      window.tvContexts = [];
      window.AudioContext = class extends AudioContext {
        constructor(...args) { super(...args); window.tvContexts.push(this); }
      };
      // Measure the synth's output before the test browser silences it.
      window.AudioWorkletNode = class extends AudioWorkletNode {
        constructor(context, name, options) {
          super(context, name, options);
          if (name === "guard") this.connect(context.meter = context.createAnalyser());
        }
      };
      window.drewArt = false;
      new MutationObserver((_, observer) => {
        if (!document.querySelector("#art canvas")) return;
        window.drewArt = true;
        observer.disconnect();
      }).observe(document, { childList: true, subtree: true });
    });
    const tv = await screenContext.newPage();
    const phone = await (await b.newContext({ viewport:{width:390,height:844}, hasTouch:true })).newPage();
    const errors = [], requests = [];
    for (const p of [tv, phone]) {
      p.setDefaultTimeout(12000);
      p.on("pageerror", e => errors.push(e.stack));
      p.on("request", r => { if (/^https?:/.test(r.url()) && !r.url().startsWith(base)) errors.push(r.url()); });
    }
    phone.on("request", r => requests.push(r.url()));
    const state = async () => (await phone.request.get(base + "remote/status")).json();
    const summary = async () => (await phone.request.get(base + "api/status")).json();
    const command = async (action, value, screen) => phone.request.post(base + "remote/command", {
      headers: { "X-MC": "1" }, data: { screen, action, value }
    });
    const done = async act => {
      const answer = phone.waitForResponse(r => r.url() === base + "remote/command");
      await act();
      const response = await answer;
      const s = await response.json();
      assert(response.ok(), JSON.stringify(s));
      await phone.waitForFunction(() => !document.querySelector("#controls").disabled);
      return s;
    };
    const click = id => done(() => phone.click("#" + id));
    const choose = (id, value) => done(() => phone.selectOption("#" + id, value));
    const slider = (id, value) => done(() => phone.locator("#" + id).evaluate((el, value) => {
      el.value = value;
      for (const name of ["input", "change"]) el.dispatchEvent(new Event(name));
    }, value));
    const shot = async (p, name) => {
      if (process.env.TV_SHOTS) await p.screenshot({path:path.join(process.env.TV_SHOTS, name + ".png")});
    };
    process.exitCode = await run({
      "No remote start before the TV is present. Opening the TV is silent": async () => {
        await phone.goto(base + "remote/");
        assert.equal((await state()).ready, false);
        assert.equal((await command("play")).status(), 409);
        await tv.goto(base + "?tv=1");
        await phone.waitForSelector("#tune", { timeout: 30000 });
        const s = await state();
        assert.equal(s.playing, false);
        assert.equal(s.tune, "Mode Collapse");
        assert.equal(s.speed, .45);
        assert.equal(s.audio, "closed");
        assert.equal(s.display, "still");
        const info = await summary();
        assert.equal(info.state, "idle");
        assert.equal(info.contract, "collapse/1");
        assert(info.dropouts === null || Number.isInteger(info.dropouts));
        if (process.env.TV_ROOT) {
          assert.match(info.commit, /^[0-9a-f]{40}$/);
          assert(info.version.startsWith(info.commit.slice(0,12)));
        }
        assert.equal((await command("play", null, "old")).status(), 409);
        assert.equal((await command("microphone", true, s.screen)).status(), 400);
        assert.equal((await command("tempo", 190, s.screen)).status(), 400);
        assert.equal((await phone.request.post(base + "remote/command", { data: {action:"play", screen:s.screen} })).status(), 403);
        assert.equal((await state()).playing, false);
        if (!kiosk) {
          // Do this before any Playwright interaction with the TV document.
          const blocked = await command("play", null, s.screen);
          assert.equal(blocked.status(), 400);
          assert.match((await blocked.json()).error, /Press Play on the TV/);
          assert.equal((await state()).playing, false);
          await tv.locator("#tv-rest button").click();
          await phone.waitForSelector('#transport[aria-label="Stop"]');
          await click("transport");
          await phone.waitForSelector("#controls:enabled");
        }
      },
      "The controller selects the artwork, tune and genre on the TV": async () => {
        await choose("picture", "Kaleidoblot");
        await choose("tune", "Chatbot Psychosis");
        await choose("genre", "acid techno");
        const s = await state();
        assert.equal(s.tune, "Chatbot Psychosis");
        assert.equal(s.genre, "acid techno");
        assert.equal(s.picture, "Kaleidoblot");
        assert.equal(s.display, "still");
        assert.equal(s.playing, false);
        await shot(phone, "remote");
      },
      "One real audio clock on the muted TV, with the gallery, Wheel and live genre switching": async () => {
        const s = await click("transport");
        assert(s.playing);
        assert.equal(s.audio, "running");
        assert.equal((await summary()).state, "playing");
        // First interaction with the TV document itself in the kiosk test.
        assert.equal(await tv.evaluate(() => window.drewArt), false);
        assert.match(await tv.locator("#tv-rest").evaluate(el => el.style.backgroundImage), /kaleidoblot.jpg/);
        await shot(tv, "still");
        assert((await tv.locator("#listening #song").textContent()).includes(s.tune));
        assert((await command("play", null, s.screen)).ok());
        assert((await state()).playing);
        await click("art");
        await tv.waitForSelector('#art[data-layout="playing"] canvas[data-ready]');
        await tv.waitForFunction(() => document.getElementById("listening").shadowRoot.getElementById("surface").closest("#shell").classList.contains("quiet"));
        await tv.waitForTimeout(1800);
        await shot(tv, "playing");
        await click("notes");
        await tv.waitForSelector('#art[data-layout="placards"]');
        await click("wheel");
        await tv.waitForSelector("html.wheel-open");
        await tv.waitForFunction(() => !!document.querySelector("#cornerProg .now"));
        await choose("genre", "dub");
        assert.equal((await state()).playing, true);
        await choose("picture", "Licium Waves");
        assert.equal((await state()).display, "art");
        await tv.waitForSelector('#art.licium canvas[data-ready]');
        await click("next");
        assert.equal((await click("back")).picture, "Licium Waves");
      },
      "Still image and sound alone release the canvas while the synth keeps playing": async () => {
        assert.equal((await click("still")).display, "still");
        await tv.waitForSelector("#tv-rest");
        await tv.waitForSelector("#art canvas", {state:"detached"});
        assert.match(await tv.locator("#tv-rest").evaluate(el => el.style.backgroundImage), /licium-waves.jpg/);
        await click("sound");
        assert.equal((await summary()).display, "sound");
        assert.equal(await tv.locator("#tv-rest").evaluate(el => el.style.backgroundImage), "none");
        await choose("picture", "Kaleidoblot");
        assert.equal((await state()).display, "sound");
        assert.equal(await tv.locator("#art canvas").count(), 0);
        assert.equal((await click("art")).playing, true);
        await tv.waitForSelector("#art canvas[data-ready]");
        assert.equal(await tv.locator("#tv-rest").count(), 0);
        assert.equal((await state()).audio, "running");
      },
      "Changing the settings in the remote uses the TV's actual player": async () => {
        assert.equal((await choose("key","Bb")).key, "Bb");
        assert.equal((await slider("tempo", 106)).tempo, 106);
        assert.equal((await slider("volume", 39)).volume, .39);
        assert.equal((await slider("amount", 85)).amount, .85);
        assert.equal((await slider("speed", 94)).speed, .94);
        assert.equal((await click("evolve")).speed, 0);
        assert.equal((await click("evolve")).speed, .94);
        assert((await click("once")).undo);
        await click("undo");
        const kept = await tv.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state);
        assert.equal(kept.volume, .39);
        assert.equal(kept.evolve.size, .85);
        assert.equal(kept.evolve.rate, .94);
      },
      "Reconnect and restart during the fade without replacing a running clock": async () => {
        const previous = await state();
        await phone.reload();
        await phone.waitForSelector('#transport[aria-label="Stop"]');
        const s = await state();
        assert(s.playing && previous.screen === s.screen);
        for (const width of [320, 390, 768]) {
          await phone.setViewportSize({width, height:844});
          assert(await phone.evaluate(() => document.body.scrollWidth <= innerWidth));
        }
        await click("still");
        const count = await tv.evaluate(() => tvContexts.length);
        assert.equal((await click("transport")).playing, false);
        assert((await click("transport")).playing);
        assert.equal(await tv.evaluate(() => tvContexts.length), count);
      },
      "Stop releases the old clock. Shift is inert. Play starts a new clock in the same session": async () => {
        await click("once");
        const s = await click("transport");
        assert(!s.playing && s.undo);
        assert((await command("stop", null, s.screen)).ok());
        assert.equal((await state()).playing, false);
        assert.equal((await summary()).state, "playing"); // the fade and quiet tail
        for (let i = 0; i < 32 && (await summary()).state === "playing"; i++) await phone.waitForTimeout(250);
        assert.equal((await summary()).state, "idle");
        assert.equal((await state()).audio, "closed");
        await tv.waitForFunction(() => tvContexts.length && tvContexts.every(c => c.state === "closed"));
        const count = await tv.evaluate(() => tvContexts.length);
        await tv.keyboard.press("Shift");
        assert.equal(await tv.evaluate(() => tvContexts.length), count);
        assert.equal((await state()).playing, false);
        const next = await click("transport");
        assert(next.playing && next.audio === "running");
        for (const k of ["screen", "display", "picture", "tune", "genre", "key", "tempo", "volume", "speed", "amount", "undo"]) {
          assert.equal(next[k], s[k], k);
        }
        assert.equal(await tv.evaluate(() => tvContexts.length), count + 1);
        const start = await tv.evaluate(() => tvContexts.at(-1).currentTime);
        await tv.waitForFunction(t => {
          const clock = tvContexts.at(-1);
          if (clock.currentTime <= t + .25) return false;
          const samples = new Float32Array(clock.meter.fftSize);
          clock.meter.getFloatTimeDomainData(samples);
          return samples.some(x => Math.abs(x) > .001);
        }, start, {timeout:3000});
        assert.equal(await tv.locator("#art canvas").count(), 0);
        assert.equal((await click("transport")).playing, false);
      },
      "A room that offers only stills and sound has just those two buttons": async () => {
        await phone.setViewportSize({width:390, height:844});
        await phone.route("**/remote/status", async route => {
          const s = await state();
          s.menu.displays = ["still", "sound"];
          await route.fulfill({json:s});
        });
        await phone.waitForSelector("#views #art", {state:"hidden"});
        assert.deepStrictEqual(await phone.locator("#views button:visible").allTextContents(), ["Still image", "Sound only"]);
        await shot(phone, "room");
        await phone.unroute("**/remote/status");
      },
      "Reject controls after the screen leaves": async () => {
        const s = await state();
        assert(requests.every(url => url.startsWith(base + "remote/")), requests.join(" "));
        assert.deepStrictEqual(errors, []);
        await tv.close();
        await phone.waitForFunction(() => document.querySelector("#controls").disabled);
        assert.equal((await command("play", null, s.screen)).status(), 409);
      },
      "Reload the screen silently and stop if the local control service goes away": async () => {
        const again = await screenContext.newPage();
        await again.goto(base + "?tv=1");
        await phone.waitForSelector("#controls:enabled", { timeout: 30000 });
        await again.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        assert.equal((await state()).playing, false);
        assert.equal(await again.evaluate(() => tvContexts.length), 0);
        await again.keyboard.press("Shift");
        assert((await click("transport")).playing);
        server.kill();
        await again.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        await again.close();
      }
    }, 50);
  } finally {
    server.kill();
    if (b) await b.close();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
