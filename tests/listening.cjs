// Exercise the default page at a subpath, including the same controls on a phone.
// node tests/listening.cjs chromium
const { site, browser, run, assert } = require("./site.cjs");
const made = require("./made.cjs");

(async () => {
  const ours = await site(), b = await browser(process.argv[2] || "chromium");
  const errors = [];
  const context = await b.newContext({ viewport:{width:1280,height:800} });
  await context.addInitScript(() => {
    if (location.protocol !== "http:") return;
    window.requests = 0;
    navigator.mediaDevices.getUserMedia = async () => {
      ++window.requests;
      if (!window.allow) throw new DOMException("denied", "NotAllowedError");
      const stream = new AudioContext().createMediaStreamDestination().stream;
      window.track = stream.getAudioTracks()[0];
      return stream;
    };
  });
  const p = await context.newPage();
  p.setDefaultTimeout(7500);
  p.on("pageerror", e => errors.push(e.message));
  p.on("request", r => { if (/^https?:/.test(r.url()) && !r.url().startsWith(ours.origin)) errors.push(r.url()); });
  const root = p.locator("#listening");
  const click = sel => root.locator(sel).click();
  const text = sel => root.locator(sel).textContent();
  const ready = () => p.waitForFunction(() => document.getElementById("status")?.textContent === "stopped" && document.getElementById("listening")?.shadowRoot);
  const state = () => p.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state);
  const wait = sel => root.locator(sel).waitFor();
  const chose = name => p.waitForFunction(name => document.getElementById("listening").shadowRoot.getElementById("song").textContent === name, name);
  const at = async (width,height) => p.setViewportSize({width,height});
  const failed = await run({
    "Play during loading keeps both opening bars in time": async () => {
      const fresh = await b.newContext();
      const q = await fresh.newPage();
      let release;
      const blocked = new Promise(resolve => { release = resolve; });
      try {
        // Let the audio clock get well past the one-second lookahead while
        // the conductor is still loading. A tap must unlock audio immediately.
        await q.route("**/ambient.zip", async route => { await blocked; await route.continue(); });
        await q.goto(ours.url+"?study=Aestus+Lagoon", {waitUntil:"domcontentloaded"});
        await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { Synth } = await import(new URL(app+"/synth.js", document.baseURI));
          const { request } = Synth.prototype;
          window.steps = [];
          Synth.prototype.request = async function(method, path, body) {
            if (path === "/api/play") window.audio = this.engine.context;
            const data = await request.call(this, method, path, body);
            if (data.events) for (const e of data.events) if (e.kind === "step") steps.push(e.t);
            return data;
          };
        });
        await q.click("#play");
        await q.waitForFunction(() => window.audio?.currentTime > 1.6, null, {timeout:8000});
        release();
        await q.waitForFunction(() => steps.length >= 24, null, {timeout:12000});
        const times = await q.evaluate(() => steps.slice(0,24));
        for (const [i,t] of times.entries()) assert(Math.abs(t - times[0] - i * .1) < .001, times.join(", "));
      } finally { release(); await fresh.close(); }
    },
    "Orb2 keeps its rim clear of controls and Licium fills the height as the screen turns": async () => {
      const q = await b.newPage({viewport:{width:390,height:844}, reducedMotion:"reduce"});
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?study=Orb2");
        await q.waitForSelector("#art canvas[data-ready]");
        const art = q.locator("#art canvas");
        const disc = async () => {
          const r = await art.evaluate(c => {
            const s = getComputedStyle(c), box = c.getBoundingClientRect();
            const l = box.left + parseFloat(s.paddingLeft), t = box.top + parseFloat(s.paddingTop);
            const w = box.right - parseFloat(s.paddingRight) - l, h = box.bottom - parseFloat(s.paddingBottom) - t;
            // Orb2 draws a circle of radius 400 in a 1024-unit square.
            const radius = Math.min(w,h) * 400 / 1024;
            return {fit:s.objectFit, x:l+w/2, y:t+h/2, radius};
          });
          assert.equal(r.fit, "contain");
          assert(r.radius > 75);
          return r;
        };
        const box = id => q.locator("#listening").locator(id).boundingBox();
        let r = await disc();
        assert(r.y + r.radius < (await box("#play")).y);
        await q.click("#play");
        await q.waitForSelector('#silence[aria-label="Stop"]');
        r = await disc();
        assert(r.y + r.radius < (await box("#pocket")).y);
        await q.click("#notesToggle");
        await q.click("#pair [data-action=voices]");
        await q.waitForSelector("#wheelDesk #mix");
        r = await disc();
        const views = await box("#views");
        assert(r.y - r.radius >= views.y + views.height);
        assert(r.y + r.radius <= (await q.locator("#wheelDesk").boundingBox()).y);
        await q.click("#collapsePanel");
        await q.setViewportSize({width:844,height:390});
        r = await disc();
        assert(r.x + r.radius < (await box("#dock")).x);
        await q.setViewportSize({width:1024,height:768});
        await q.waitForSelector("#notes .tune");
        r = await disc();
        assert(r.x + r.radius < (await box("#notes")).x);
        await q.click("#notesToggle");
        assert.equal((await disc()).x, 512);
        const choose = async name => {
          await q.click("#dock [data-action=gallery]");
          await q.click('[data-picture="' + name + '"]');
          await q.waitForSelector("#art canvas[data-ready]");
          return art.evaluate(c => getComputedStyle(c).objectFit);
        };
        assert.equal(await choose("Licium Waves"), "fill");
        const threads = () => art.evaluate(c => {
          const s = getComputedStyle(c), rect = c.getBoundingClientRect();
          // The artwork clips the threads 70 units in from each edge.
          const x = rect.width * 70 / 1024, y = rect.height * 70 / 1024;
          return [rect.left+x, rect.top+y, rect.right-x, rect.bottom-y, parseFloat(s.paddingBottom)].map(Math.round);
        });
        await q.setViewportSize({width:390,height:844});
        await q.waitForSelector("#pocket");
        assert.deepEqual(await threads(), [0,0,390,844,0]);
        await q.setViewportSize({width:844,height:390});
        assert.deepEqual(await threads(), [227,0,617,390,0]);
        await q.setViewportSize({width:390,height:844});
        assert.equal(await choose("Pale Circles"), "contain");
        assert.equal(await choose("Systems"), "contain");
        assert.equal(await choose("Aestus Lagoon"), "cover");
        assert.equal(await art.evaluate(c => getComputedStyle(c).padding), "0px");
      } finally { await q.close(); }
    },
    "Techno can hold a blend, cue a destination and give way to a fixed style": async () => {
      const q = await b.newPage({viewport:{width:390,height:844}, reducedMotion:"reduce"});
      q.on("pageerror", e => errors.push(e.message));
      const ui = q.locator("#listening"), click = sel => ui.locator(sel).click();
      try {
        await q.goto(ours.url+"mode-collapse-techno/kaleidoblot/?evolve=0");
        await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
        await click("#play");
        await q.waitForSelector('#silence[aria-label="Stop"]');
        await click("#liveGenre");
        await ui.locator("#techno").waitFor();
        assert.equal(await ui.locator("#blend").textContent(), "UK garage");
        assert.match(await ui.locator("#formPosition").textContent(), /2× chart · Pass 1/);
        assert.equal(await ui.locator("#cueStyle option[value]:not([value=''])").count(), 7);
        await click("#holdStyle");
        await ui.locator('#holdStyle[aria-pressed="true"]').waitFor();
        await ui.locator("#cueStyle").selectOption("future bass");
        await ui.locator('#holdStyle[aria-pressed="false"]').waitFor();
        assert.equal(await ui.locator("#cueStyle").inputValue(), "future bass");
        await click("#fixedStyles summary");
        await click('#genres [aria-label="Dubstep"]');
        await q.waitForFunction(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.melody.line?.source === "Mode Collapse, dubstep");
        await click("#liveGenre");
        assert(await ui.locator("#techno").isHidden());
        assert(await ui.locator("#chartSpeed").isVisible());
        assert.equal(await q.textContent("#status"), "playing");
      } finally { await q.close(); }
    },
    "Tune and genre changes leave the same performance running, including the phone shortcut": async () => {
      const q = await b.newPage({reducedMotion:"reduce"});
      q.on("pageerror", e => errors.push(e.message));
      const shell = q.locator("#listening"), click = sel => shell.locator(sel).click();
      const selected = source => q.waitForFunction(source =>
        JSON.parse(localStorage.getItem("ambient.seen")).status.state.melody.line?.source === source, source);
      try {
        await q.goto(ours.url + "?study=Aestus+Lagoon");
        await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
        await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { Synth } = await import(new URL(app+"/synth.js", document.baseURI));
          const request = Synth.prototype.request;
          window.transport = [];
          Synth.prototype.request = function(method, path, body) {
            if (path === "/api/play" || path === "/api/stop") transport.push(path);
            return request.call(this,method,path,body);
          };
        });
        await click("#play");
        await q.waitForSelector('#silence[aria-label="Stop"]');
        await click("#dock [data-action=music]");
        await click('[data-tune="Red Wing"]');
        assert.equal(await shell.locator("#styles button").count(), 12);
        assert.equal(await shell.locator('#styles [data-genre="techno"]').count(), 1);
        await click('[data-genre="dub"]');
        assert.equal(await shell.locator("#apply").textContent(), "Switch");
        await click("#apply");
        await selected("Red Wing, dub");
        // Make a key choice that would be lost if the full preset were loaded.
        await q.evaluate(() => document.querySelector('#keys [data-value="Eb"]').click());
        await q.waitForFunction(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.key === "Eb");
        await click("#notes [data-action=genre]");
        await click('#genres [aria-label="Tango"]');
        await selected("Red Wing, tango");
        await q.setViewportSize({width:320,height:568});
        const dock = await shell.locator("#dock").boundingBox();
        assert(dock.x >= 0 && dock.x + dock.width <= 320);
        await click("#liveGenre");
        await click('#genres [aria-label="As written"]');
        await selected("Red Wing");
        const state = await q.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state);
        assert.equal(state.key, "Eb");
        assert.equal(state.evolve.rate, .45);
        assert.equal(await q.textContent("#status"), "playing");
        assert.deepEqual(await q.evaluate(() => transport), ["/api/play"]);
        await q.evaluate(() => document.getElementById("undo").click());
        await selected("Red Wing, tango");
        await click("#liveGenre");
        await click('#genres [aria-label="Irish traditional"]');
        await selected("Red Wing, Irish traditional");
        assert.equal(await q.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.beat.chords), "Irish strum");
        // The new band and the old standalone Trap beat have different patterns.
        for (const [label, genre, pattern] of [["Trap", "trap", "Trap rolls"], ["UK garage", "UK garage", "UK garage"]]) {
          await click("#liveGenre");
          if (!await shell.locator("#fixedStyles").evaluate(el => el.open)) await click("#fixedStyles summary");
          await click('#genres [aria-label="' + label + '"]');
          await selected("Red Wing, " + genre);
          const beat = await q.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.beat);
          assert.deepEqual([beat.chords, beat.bass, beat.drums], [pattern, pattern, pattern]);
        }
        assert.deepEqual(await q.evaluate(() => transport), ["/api/play"]);
        assert.equal(await q.textContent("#status"), "playing");
      } finally { await q.close(); }
    },
    "Two written bars per beat pattern, from a link and in the live genre panel": async () => {
      const q = await b.newPage({viewport:{width:390,height:844},reducedMotion:"reduce"});
      q.on("pageerror", e => errors.push(e.message));
      const ui = q.locator("#listening"), click = sel => ui.locator(sel).click();
      const seen = () => q.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status);
      try {
        await q.goto(ours.url + "mode-collapse-dubstep/?chart=2");
        await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
        await click("#play");
        await q.waitForSelector('#silence[aria-label="Stop"]');
        await click("#liveGenre");
        const before = await seen();
        assert.equal(before.explain.harmony.chart_speed, 2);
        for (const speed of [1, 2]) {
          const sel = '#chartSpeed button[data-speed="' + speed + '"]';
          await click(sel);
          await ui.locator(sel + '[aria-pressed=true]').waitFor();
          const now = await seen();
          assert.equal(now.explain.harmony.loop_bars, 32 / speed);
          assert.equal(now.state.shape.tempo, before.state.shape.tempo);
          assert.deepEqual(now.state.beat, before.state.beat);
          assert.equal(await q.textContent("#status"), "playing");
        }
        await click('#genres [aria-label="Trap"]');
        await q.waitForFunction(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.beat.drums === "Trap rolls");
        assert.equal((await seen()).explain.harmony.chart_speed, 2);
        await click("#liveGenre");
        await click('#genres [aria-label="Future bass"]');
        await q.waitForFunction(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.beat.drums === "Future bass");
        assert.equal((await seen()).explain.harmony.chart_speed, 1);
      } finally { await q.close(); }
    },
    "Amount and Speed change the individual controls, keep the line and work during play": async () => {
      const q = await b.newPage({viewport:{width:390,height:844},reducedMotion:"reduce"});
      q.on("pageerror", e => errors.push(e.message));
      try {
        const ui = q.locator("#listening"), click = s => ui.locator(s).click();
        await q.goto(ours.url + "?study=Aestus+Lagoon");
        await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
        await click("#choices .adjust");
        assert.equal(await ui.locator("#evAmount").inputValue(), "30");
        assert.equal(await ui.locator("#evSpeed").inputValue(), "3");
        assert.equal(await ui.locator("#speedText").textContent(), "Once per pass");
        await ui.locator("#evAmount").fill("100");
        await q.waitForFunction(() => document.getElementById("ev-count").value === "1");
        assert.equal(await q.inputValue("#ev-size"), "1");
        assert.equal(await q.inputValue("#ev-rate"), "3");
        assert.equal(await q.inputValue("#ev-melody"), "0.35");
        await q.keyboard.press("Escape");
        await click("#play");
        await ui.locator('#silence[aria-label="Stop"]').waitFor();
        await click("#dock .adjust");
        await ui.locator("#evSpeed").press("ArrowRight");
        await q.waitForFunction(() => document.getElementById("ev-rate").value === "4");
        assert.equal(await ui.locator("#speedText").textContent(), "Every section");
        await ui.locator("#evSpeed").press("End");
        await q.waitForFunction(() => document.getElementById("ev-rate").value === "7");
        assert.equal(await ui.locator("#speedText").textContent(), "Every bar");
        await click("#quickEvolve .evolve");
        await ui.locator('#quickEvolve [aria-checked="false"]').waitFor();
        await click("#quickStep");
        await ui.locator("#quickUndo:enabled").waitFor();
        await click("#quickUndo");
        await click("#quickEvolve .evolve");
        await q.waitForFunction(() => document.getElementById("ev-rate").value === "7");
        await click("[data-action=evolution]");
        await q.waitForSelector("#ev-size");
        assert(await q.isChecked("#ev-form"));
        await q.uncheck("#ev-form");
        await q.waitForFunction(() => document.getElementById("ev-rate").max === "1");
        assert.match(await q.textContent("#ev-rate-value"), /5 s/);
        assert.equal(await q.textContent("#status"), "playing");
        await q.click("#collapsePanel");
        await click("#wheelView");
        await q.setViewportSize({width:1000,height:660});
        await q.waitForSelector("#wheelAdjust");
        assert(await q.evaluate(() => {
          const box = id => document.getElementById(id).getBoundingClientRect();
          return box("evoRing").width > 0 && box("evoRing").right <= box("evoStrip").right;
        }));
        await q.click("#wheelAdjust");
        assert.equal(await ui.locator("#evAmount").inputValue(), "100");
        await ui.locator("#evAmount").fill("30");
        await q.waitForFunction(() => document.getElementById("ev-count").value === "0");
        assert.equal(await q.inputValue("#ev-size"), "0.3");
        assert.equal(await q.inputValue("#ev-rate"), "1");
        await q.keyboard.press("Escape");
        await q.click("#playBtn");
      } finally { await q.close(); }
    },
    "a silent chord part leaves the Wheel and the next picture moving": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.route("**/page.js*", async route => {
          const response = await route.fetch();
          await route.fulfill({response, body:await response.text() + `
            window.noChords = () => patch({harmony:{size:0}, evolve:{rate:0}});
            window.heard = () => [lastStep.t, heardChord?.notes.length, wheelGeo?.chordPts];
          `});
        });
        await q.goto(ours.url + "?study=Kaleidoblot&wheel=1");
        await q.waitForFunction(() => window.noChords && document.getElementById("status").textContent === "stopped");
        await q.evaluate(() => noChords());
        await q.click("#playBtn");
        await q.waitForFunction(() => heard()[0] > 0 && heard()[1] === 0 && !heard()[2]);
        const then = await q.evaluate(() => heard()[0]);
        await q.waitForFunction(t => heard()[0] > t + .3, then);
        await q.click("#artView");
        await q.waitForFunction(t => heard()[0] > t + .8, then);
        await q.waitForSelector("#art canvas[data-ready]");
        await q.click("#silence");
      } finally { await q.close(); }
    },
    "Reset to home stops a shared performance and opens the unconfigured site on a phone": async () => {
      const fresh = await b.newContext({viewport:{width:390,height:844}});
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "red-wing-dub/light-ink/?key=D&tempo=119&evolve=100&palette=quarter");
        const before = await q.evaluate(() => modeCollapse.ready);
        assert.equal(before.tune, "Red Wing");
        assert.equal(before.speed, 1);
        await q.evaluate(async () => {
          await modeCollapse.command("volume", .15);
          localStorage.setItem("ambient.rate", "1");
          localStorage.setItem("unrelated", "stay");
        });
        await q.click("#play");
        await q.click("#dock [data-action=music]");
        const [request] = await Promise.all([
          q.waitForRequest(r => r.isNavigationRequest()), q.waitForEvent("load"), q.click("#resetHome")
        ]);
        assert.equal(request.url(), ours.url);
        const after = await q.evaluate(() => modeCollapse.ready);
        assert(!after.playing && !after.fading && !after.fault && !after.undo);
        assert.deepEqual([after.tune, after.genre, after.key, after.speed, after.display], ["Mode Collapse", "", "A", .45, "notes"]);
        assert.equal(after.volume, await q.evaluate(() => JSON.parse(document.getElementById("baked").textContent).first.state.volume));
        assert(after.picture && after.picture !== "Light & Ink");
        assert(await q.isVisible("#play") && await q.isChecked("#ev-line-on"));
        assert.deepEqual(await q.evaluate(() => ["ambient.rate","ambient.kept","unrelated"].map(k => localStorage.getItem(k))), [null,null,"stay"]);
      } finally { await fresh.close(); }
    },
    "Reset from About leaves an imported score and saved preset usable": async () => {
      const fresh = await b.newContext();
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?classic=1&study=Light+%26+Ink");
        await q.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        await q.setInputFiles("#bringFile", made.file("a.musicxml",made.score));
        const own = '#pickTune .own.sel';
        await q.waitForSelector(own, {state:"attached"});
        await q.click("#moodsBtn");
        await q.fill("#saveName", "Keep this");
        await q.click("#saveBtn");
        await q.waitForSelector('#yours [data-value="Keep this"]');
        await q.click("#moodsClose");
        await q.click("a.about");
        await Promise.all([q.waitForEvent("load"), q.click("#aboutReset")]);
        assert.equal((await q.evaluate(() => modeCollapse.ready)).tune, "Mode Collapse");
        await q.click("#wheelView");
        await q.click("#moodsBtn");
        await q.click('#yours [data-value="Keep this"]');
        assert.equal(await q.textContent(own), "Brought & Played");
      } finally { await fresh.close(); }
    },
    "About animates silently on its own and mirrors the playing M until closed": async () => {
      const fresh = await b.newContext();
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      const moving = async () => {
        const before = await q.locator("#aboutMark canvas").evaluate(c => c.toDataURL());
        await q.waitForFunction(first => {
          const root = document.getElementById("aboutText")?.shadowRoot ?? document;
          return root.querySelector("#aboutMark canvas").toDataURL() !== first;
        }, before);
      };
      try {
        await q.goto(ours.url + "about.html");
        await moving();
        await q.goto(ours.url + "mode-collapse/light-ink/");
        await q.evaluate(() => modeCollapse.ready);
        await q.click(".brand");
        await moving();
        assert(!(await q.evaluate(() => modeCollapse.status().playing)));
        await q.emulateMedia({reducedMotion:"reduce"});
        await q.waitForSelector("#aboutMark:empty");
        await q.click("#aboutClose");
        await q.emulateMedia({reducedMotion:"no-preference"});
        await q.click("#play");
        await q.waitForFunction(() => modeCollapse.status().playing);
        await q.click(".brand");
        await moving();
        await q.waitForFunction(() => {
          const source = document.getElementById("listening").shadowRoot.querySelector("#mark canvas");
          const copy = document.getElementById("aboutText").shadowRoot.querySelector("#aboutMark canvas");
          return source.toDataURL() === copy.toDataURL();
        });
        await q.click("#aboutClose");
        await q.waitForSelector("#aboutMark canvas", { state:"detached" });
      } finally { await fresh.close(); }
    },
    "The painted scroll remembers the chord through a new voicing and hears the recording's estimated root": async () => {
      const fresh = await b.newContext({ hasTouch:true, viewport:{width:1024,height:768}, deviceScaleFactor:2 });
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?study=Light+%26+Ink");
        await q.evaluate(() => modeCollapse.ready);
        const result = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { Art, scroll } = await import(new URL(app + "/art.js", document.baseURI));
          const root = document.createElement("div");
          root.style.cssText = "position:fixed;width:480px;height:210px";
          document.body.append(root);
          const fail = [], art = new Art(root, name => fail.push(name));
          art.settings[scroll.title] = {colorBy:"chord"};
          art.show(scroll.title);
          const canvas = root.querySelector("canvas");
          const ink = async expected => {
            for (const until = performance.now() + 5000; performance.now() < until; ) {
              if (!canvas.dataset.scrollLoading && canvas.dataset.scrollInk === String(expected)) return true;
              await new Promise(r => setTimeout(r, 25));
            }
            return false;
          };
          const chord = {kind:"chord", key:9, root:0, pos:1, tones:[[2,5,9],[0,3,7]]};
          const first = art.frame(0, [{...chord,t:0}]);
          const seen = [await ink(0)];
          // On a touch screen the paper moves between brush passes, even during a rest.
          art.frame(1/64, []);
          const rest = Number(canvas.dataset.at);
          art.frame(2/64, [], {held:true});
          const held = Number(canvas.dataset.at);
          art.frame(1, [{...chord,t:1,tones:[[],[0,4,7]]}]);
          seen.push(await ink(1));
          const back = art.frame(2, [{...chord,t:2,notes:[{at:700},{at:1200},{at:1500}]}]);
          seen.push(await ink(0));
          const hits = art.frame(3, [{kind:"stab",t:3}]);
          const recorded = art.frame(4, [{kind:"chord",key:2,root:3,t:4}]);
          art.muted.add("chord");
          const muted = art.frame(5, [{...chord, t:5}]);
          art.show(null);
          return {first, back, hits, seen, recorded, muted, fail, rest, held,
            invalid:scroll.link.read(new URLSearchParams("seed=1e5&inks=VanGogh,Klein,Bay,unknown&colorBy=4"))};
        });
        assert.deepEqual(result.fail, []);
        assert.deepEqual(result.seen, [true,true,true]);
        assert.equal(result.rest, 0.5);
        assert.equal(result.held, result.rest);
        for (const sent of [result.first, result.back, result.hits]) assert.deepEqual(sent[0].tones, [900,0,400]);
        assert.equal(result.recorded[0].pitch, 500);
        assert(!("tones" in result.recorded[0]));
        assert.deepEqual(result.muted, []);
        assert.deepEqual(result.invalid, {});
      } finally { await fresh.close(); }
    },
    "The painted scroll opens a shared landscape and changes the paint without stopping the music": async () => {
      const fresh = await b.newContext();
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "mode-collapse/the-painted-scroll/?seed=61&inks=Hokusai2,Hokusai3,Hokusai1,Hiroshige&colorBy=chord");
        const s = await q.evaluate(() => modeCollapse.ready);
        assert.equal(s.picture, "The painted scroll");
        const drawn = () => q.waitForSelector("#art.framed canvas[data-scroll-ink]:not([data-scroll-loading=true])");
        await drawn();
        assert.equal(await q.locator('#mix [data-by="chord"]').getAttribute("aria-pressed"), "true");
        assert.equal(await q.locator('#mix [aria-label="Palette 1"] option').count(), 105);
        assert.equal(await q.locator("#placard a[href='https://protonk.github.io/redsky/']").count(), 1);
        await q.click("#play");
        await q.click("#notes [data-action=voices]");
        await q.click('button[aria-label="Hold Lake Suwa"]');
        await q.waitForFunction(() => new URL(location.href).searchParams.get("colorBy") === "0");
        await q.click(".scrollTools summary");
        await q.waitForFunction(() => document.querySelector(".scrollTools input").value === "61");
        await q.fill(".scrollTools input", "221");
        await q.selectOption(".scrollTools select[name=set]", "pnw");
        assert.equal(new URL(q.url()).searchParams.get("seed"), "61");
        await q.click('.scrollTools button[type="submit"]');
        await drawn();
        await q.waitForSelector('#mix [aria-label="Hold Shuksan"][aria-current=true]');
        const link = new URL(q.url());
        assert.equal(link.searchParams.get("seed"), "221");
        assert.equal(link.searchParams.get("inks"), "Shuksan,Cascades,Sunset,Bay");
        assert.equal(link.searchParams.get("colorBy"), "0");
        await q.click('#mix [data-by="phrase"]');
        assert(!new URL(q.url()).searchParams.has("colorBy"));
        assert(await q.evaluate(() => modeCollapse.status().playing && !modeCollapse.status().fault));
        await q.goto(link.href);
        await drawn();
        assert.equal(await q.locator('[aria-label="Hold Shuksan"]').getAttribute("aria-pressed"), "true");
      } finally { await fresh.close(); }
    },
    "Unravel uses the written print until Play, keeps one worker and releases it on exit": async () => {
      const fresh = await b.newContext({ viewport:{width:1024,height:768}, hasTouch:true });
      const q = await fresh.newPage(), extra = [];
      q.on("pageerror", e => errors.push(e.message));
      q.on("request", r => { if (r.url().includes("/unravel-")) extra.push(r.url()); });
      await q.addInitScript(() => {
        window.workers = window.peak = window.opened = 0;
        window.Worker = class extends Worker {
          constructor(url, options) {
            const cover = String(url).includes("/unravel-");
            if (cover && window.failCover) throw Error("No worker available");
            super(url, options);
            if (!cover) return;
            this.cover = true;
            window.peak = Math.max(peak, ++window.workers);
            this.addEventListener("message", ({data}) => {
              if (data.opening) {
                window.opened++;
                const a = document.querySelector(".coverStill").getContext("2d").getImageData(0,0,256,256).data;
                window.difference = a.reduce((n, x, i) => n + Math.abs(x - data.opening[i]), 0) / a.length;
              }
            });
          }
          terminate() {
            if (this.cover) window.workers--;
            super.terminate();
          }
        };
      });
      try {
        await q.goto(ours.url + "golden-land-o-dreams-techno/harmonium/");
        await q.evaluate(() => modeCollapse.ready);
        await q.tap("#choices [data-action=gallery]");
        await q.waitForSelector('[data-picture="Unravel"] img[src*="golden-land-o-dreams-spindle-"]');
        await q.tap('[data-picture="Unravel"]');
        await q.waitForSelector("#art .coverStill[data-ready]");
        assert.equal((await q.evaluate(() => modeCollapse.status())).picture, "Unravel");
        assert.deepEqual(extra, []);
        await q.emulateMedia({reducedMotion:"reduce"});
        await q.tap("#play");
        await q.waitForFunction(() => modeCollapse.status().playing);
        await q.waitForTimeout(500);
        assert.deepEqual(extra, []);
        await q.emulateMedia({reducedMotion:"no-preference"});
        await q.waitForFunction(() => window.opened && document.querySelector('#art canvas[aria-label="Evolving cover"][data-ready]'));
        assert(await q.evaluate(() => difference < 6 && workers === 1));
        const command = async (name,value) => assert((await q.evaluate(([a,v]) => modeCollapse.command(a,v), [name,value])).ok);
        await command("genre","dub");
        await q.waitForFunction(() => modeCollapse.status().genre === "dub");
        await q.waitForTimeout(500);
        assert(await q.evaluate(() => workers === 1 && opened === 1));
        await command("display","wheel");
        await q.waitForFunction(() => !workers);
        await command("display","art");
        await q.waitForFunction(() => opened === 2);
        await command("picture","Harmonium");
        assert.equal(await q.evaluate(() => workers), 0);
        await q.evaluate(() => { window.failCover = true; });
        await command("picture","Unravel");
        await q.waitForSelector("#art .coverStill[data-ready]");
        await q.waitForFunction(() => document.querySelector(".coverNote")?.textContent.includes("unavailable"));
        assert(await q.evaluate(() => !workers && peak === 1 && modeCollapse.status().playing && !modeCollapse.status().fault));
        await q.evaluate(() => { window.failCover = false; });
        await q.tap("#dock [data-action=gallery]");
        await q.tap('[data-picture="Unravel"]');
        await q.waitForFunction(() => opened === 3 && workers === 1);
        await command("stop");
        await q.waitForFunction(() => !workers);
        await q.waitForSelector("#art .coverStill[data-ready]");
      } finally { await fresh.close(); }
    },
    "Unravel hears variations before it opens, ignores future notes and comes home on a faithful repeat": async () => {
      const q = await context.newPage();
      try {
        await q.goto(ours.url + "?study=Harmonium");
        await q.evaluate(() => modeCollapse.ready);
        const checks = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { Art } = await import(new URL(app + "/art.js", document.baseURI));
          const box = document.createElement("div");
          document.body.append(box);
          const art = new Art(box, name => { throw Error(name); });
          const line = { name:"Test", beats:4, metre:4, notes:[{beat:0,beats:1,midi:60}] };
          const step = (bar,k,t) => ({kind:"step",t,bar,k});
          const note = (bar,midi,t) => ({kind:"melody",t,line:{bar,k:0,midi,length:4}});
          const live = () => box.querySelector('canvas[aria-label="Evolving cover"][data-ready]');
          const pixels = () => live().toDataURL();
          const wait = async until => {
            const end = performance.now() + 4000;
            while (!until()) {
              if (performance.now() > end) throw Error("Cover did not update");
              await new Promise(resolve => setTimeout(resolve,20));
            }
          };
          try {
            art.tune = "Mode Collapse";
            art.setScore({current:line},0);
            art.frame(0.5,[step(0,0,0),note(0,65,0),step(0,4,0.5)],{});
            art.show("Unravel");
            await wait(() => { art.frame(1,[],{}); return live(); });
            await wait(() => box.querySelector('canvas[aria-hidden="true"]'));
            const different = pixels(), played = art.melody.played.notes;
            art.frame(2,[note(1,60,4)],{});
            const early = pixels();
            art.frame(4,[step(1,0,4),note(1,60,4)],{});
            await wait(() => pixels() !== different);
            const home = pixels();
            art.frame(5,[step(1,8,5)],{});
            return [played[0][2], early === different, home === pixels(), art.melody.played.notes[0][2]];
          } finally { art.show(null); box.remove(); }
        });
        assert.deepEqual(checks, [1700,true,true,1200]);
      } finally { await q.close(); }
    },
    "Light & Ink stays out of random openings, and the tab follows the M during play": async () => {
      const fresh = await b.newContext();
      const q = await fresh.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url);
        await q.evaluate(() => modeCollapse.ready);
        const { pool, choices, selected } = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { openings } = await import(new URL(app + "/art.js", document.baseURI));
          return { pool:openings, choices:modeCollapse.menu().pictures, selected:modeCollapse.status().picture };
        });
        assert(pool.includes(selected) && choices.includes("Light & Ink"));
        assert(choices.includes("Unravel"));
        assert.deepEqual(pool, choices.filter(name => !["Light & Ink","Unravel"].includes(name)));
        await q.click("#choices [data-action=gallery]");
        await q.click('[data-picture="Light & Ink"]');
        await q.waitForSelector("#art.ink canvas");
        const icon = q.locator('link[rel="icon"]');
        const still = await icon.getAttribute("href");
        assert.equal(still, "icon.svg");
        const changed = previous => q.waitForFunction(last => {
          const url = document.querySelector('link[rel="icon"]').href;
          return url.startsWith("data:image/png") && last !== url;
        }, previous);
        const restored = () => q.waitForSelector('link[rel="icon"][href="icon.svg"]', {state:"attached"});
        await q.click("#play");
        await changed(still);
        const first = await icon.getAttribute("href");
        await q.click("#wheelView");
        await changed(first);
        await q.emulateMedia({reducedMotion:"reduce"});
        await restored();
        await q.emulateMedia({reducedMotion:"no-preference"});
        await changed(still);
        await q.evaluate(() => modeCollapse.command("stop"));
        await restored();
        assert.equal(await icon.count(), 1);
      } finally { await fresh.close(); }
    },
    "Light & Ink shares the clock and key with the header M, which keeps its own voices": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "mode-collapse/light-ink/?mark=m&palette=quarter&holdVoices=0");
        await q.waitForSelector("#mark canvas");
        const s = await q.evaluate(() => modeCollapse.ready);
        assert.equal(s.picture, "Light & Ink");
        assert(!s.playing && !s.fault);
        assert.deepEqual(await q.locator("#mix select").evaluateAll(all => all.map(x => x.value)), ["m", "quarter"]);
        assert.equal(await q.getAttribute('#mix [data-value="holdVoices"]', "aria-pressed"), "false");
        await q.click(".brand");
        await q.waitForSelector("#aboutBox[open]");
        await q.click("#aboutClose");
        const result = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const { Art, INK } = await import(new URL(app + "/art.js", document.baseURI));
          const [main, badge] = [240,60].map(width => {
            const root = document.createElement("div");
            root.style.cssText = `position:fixed;width:${width}px;height:${width / 1.5}px`;
            document.body.append(root);
            return root;
          });
          const art = new Art(main);
          art.badge(badge); art.show(INK);
          const image = root => root.querySelector("canvas").toDataURL();
          const read = (t, events = [], key = 9) => {
            const sent = art.frame(t, events, {key});
            return { sent, mark:image(badge), pair:image(main) };
          };
          const start = read(null);
          const hit = {kind:"chord", t:1, root:0, key:9, notes:[0,300,700].map(at => ({at}))};
          const chord = read(1, [hit, {kind:"melody",t:1,at:1200,ghost:1}]);
          const lit = read(1.4);
          art.frame(0, [], {held:true, key:9});
          const held = image(main) === lit.pair;
          art.values.mark = "s";
          art.frame(0, [], {held:true, key:9});
          const changedMark = image(main) !== lit.pair;
          delete art.values.mark;
          const stopped = read(null);
          art.muted.add("chord");
          read(1, [hit]);
          const muted = read(1.4);
          read(null);
          const moved = read(null, [], 2);
          art.badge(null); art.show(null);
          const disposed = !badge.childElementCount && !main.childElementCount;
          main.remove(); badge.remove();
          return { pitches:chord.sent.map(p => p.pitch), held, changedMark, lit:lit.pair !== start.pair && lit.mark !== start.mark,
            cleared:stopped.pair === start.pair && stopped.mark === start.mark,
            independent:muted.pair === start.pair && muted.mark === lit.mark,
            changedKey:moved.mark !== start.mark && moved.pair !== start.pair, disposed };
        });
        assert.deepEqual(result, { pitches:[0,300,700], held:true, changedMark:true, lit:true, cleared:true, independent:true, changedKey:true, disposed:true });
      } finally { await q.close(); }
    },
    "Kaleidoblot follows chords and a changed note leaves a mark until Stop": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "mode-collapse/kaleidoblot/");
        await q.waitForSelector("#art canvas[data-ready]");
        await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
        assert.equal(await q.textContent("#mix select option:checked"), "One for each chord");
        assert.equal(await q.inputValue("#mix input[type=range]"), "36");
        assert.equal(await q.getAttribute("#art canvas", "data-pattern"), "p3");
        // Hold p3 still and let each immediate gesture fade. Only the
        // remembered variation can change the print between comparisons.
        const result = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const {mountStudy} = await import(new URL(app + "/stray-signals.js", document.baseURI));
          const worker = window.Worker, root = document.createElement("div");
          const written = {beats:4, notes:[[0,1,0],[1,1,100],[2,1,200],[3,1,300]]};
          const play = reducedMotion => {
            const v = mountStudy(root, "Kaleidoblot", {quality:"playback", renderer:"canvas",
              reducedMotion, values:{pattern:"p3", drift:0}, melody:{written}});
            const image = () => v.canvas.toDataURL(), before = image();
            v.frame(0,[{name:"melody",position:0,length:1,pitch:0,duration:.1}]);
            v.frame(16);
            const exact = image() === before;
            v.frame(17,[{name:"melody",position:1,length:1,pitch:700,duration:.1}]);
            v.frame(33);
            const changed = image() !== before;
            v.frame(null);
            const restored = image() === before;
            v.dispose();
            return [exact,changed,restored];
          };
          try {
            window.Worker = undefined;  // synchronous Canvas rendering
            return [play(false),play(true)];
          } finally { window.Worker = worker; }
        });
        assert.deepEqual(result, [[true,true,true],[true,false,true]]);
      } finally { await q.close(); }
    },
    "Kaleidoblot still understands fixed patterns and tonic links": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        const open = async (query = "") => {
          await q.goto(ours.url + "mode-collapse/kaleidoblot/" + query);
          await q.waitForSelector("#art canvas[data-ready]");
          await q.waitForFunction(() => document.getElementById("status")?.textContent === "stopped");
          return q.evaluate(() => {
            const all = document.querySelector("#mix select"), home = document.getElementById("tonicMix");
            return [all.selectedOptions[0].textContent, document.querySelector("#art canvas").dataset.pattern,
              home.hidden ? null : home.querySelector("select").value];
          });
        };
        const moving = q.locator('#mix [data-value="movingCenter"]'), zoom = q.locator('#mix [data-value="zoom"]');
        assert.deepEqual(await open("?pattern=p2&drift=72&movingCenter=1&zoom=0"), ["p2","p2",null]);
        assert.equal(await q.inputValue("#mix input[type=range]"), "72");
        assert.equal(await moving.getAttribute("aria-pressed"), "true");
        assert.equal(await zoom.getAttribute("aria-pressed"), "false");
        await q.waitForFunction(() => location.pathname.endsWith("/kaleidoblot/") && location.search.includes("movingCenter=1") && location.search.includes("zoom=0"));
        await moving.evaluate(b => b.click());
        await zoom.evaluate(b => b.click());
        await q.waitForFunction(() => !location.search.includes("movingCenter") && !location.search.includes("zoom="));
        assert.deepEqual(await open("?pattern=chords&tonic=p5"), ["One for each chord","p3","p5"]);
        assert.equal(await moving.getAttribute("aria-pressed"), "false");
        assert.equal(await zoom.getAttribute("aria-pressed"), "true");
        await q.waitForFunction(() => new URLSearchParams(location.search).get("tonic") === "p5");
        await q.click("#play");
        await q.waitForSelector('#art canvas[data-pattern="p5"]');
        await q.click("#silence");
      } finally { await q.close(); }
    },
    "Harmonium and Kaleidoblot follow a performance through new keys and chart speeds": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?study=Harmonium");
        await q.waitForSelector("#art canvas[data-ready]");
        const result = await q.evaluate(async () => {
          const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
          const {Art, ByChord} = await import(new URL(app + "/art.js", document.baseURI));
          const box = document.createElement("div");
          box.style.width = box.style.height = "256px";
          document.body.append(box);
          const errors = [], art = new Art(box, e => errors.push(e));
          const turn = new ByChord("Kaleidoblot", "p3");
          const chart = {kind:"chord", dur:4, key:0, prog:["I","V","IV"], roots:[0,7,5], tones:[[0,4,7],[7,11,2],[5,9,0]]};
          const chord = (t,pos,key=0) => ({...chart,t,pos,key,root:chart.roots[pos]});
          const play = (t,...events) => turn.live(turn.between(t, events));
          play(0,chord(0,0));
          const there = play(3);
          play(4,chord(4,1));
          play(8,chord(8,0));
          const first = play(10);
          const two = {name:"Test", beats:8, metre:4, in_two:true, notes:[{beat:0,beats:1,midi:60},{beat:4,beats:1,midi:62}]};
          const step = (t,bar,in_two) => ({kind:"step",t,bar,k:0,in_two});
          const attack = (t,bar,in_two,midi) => ({kind:"melody",t,at:0,line:{bar,k:0,in_two,midi,length:in_two?2:4}});
          art.show("Harmonium");
          const sheet = box.querySelector("canvas");
          const pulses = art.frame(0,[step(0,0,true),chord(0,0,5),{kind:"bass",t:0,at:0,dur:.35},attack(0,0,true,53)]);
          art.frame(1,[{kind:"stab",t:1},attack(1,0,true,53)]);
          art.frame(2,[step(2,2,false),chord(2,1,5)]);
          art.frame(null,[]);
          const kept = sheet === box.querySelector("canvas");
          art.show("Kaleidoblot");
          art.setScore({current:two},0);
          art.frame(0,[step(0,0,true),chord(0,0),attack(0,0,true,60)]);
          art.frame(1,[{...step(1,0,true),k:8},{kind:"melody",t:1,at:400,line:{bar:0,k:8,in_two:true,midi:64,length:2}}]);
          art.setScore({current:{...two,in_two:false}},5);
          const incoming = art.frame(2,[step(2,2,false),chord(2,0,5),attack(2,2,false,65)]);
          const played = art.melody.played.notes;
          art.show(null);
          box.remove();
          return {errors,kept,pulses,there,first,played,incoming};
        });
        assert.deepEqual(result.errors, []);
        assert(result.kept);
        const at = name => result.pulses.find(p => p.name === name);
        assert.equal(at("clock").beats, .25);
        assert.equal(at("bass").duration, .35);
        assert.equal(at("bass").pitch, -700);
        assert.equal(at("melody").pitch, -700);
        assert.equal(at("chord").pitch, 500);
        assert.equal(result.there.mix,.5);
        assert.deepEqual(result.there.chords[result.there.to],[700,1100,200]);
        assert.equal(Object.keys(result.first.chords).length,5);
        assert.equal(new Set(Object.values(result.first.chords).flat()).size,12);
        assert.deepEqual(result.played,[[0,1,1700],[4,1,1600]]);
        assert.equal(result.incoming.find(p=>p.name==="melody").position,8);
        assert.deepEqual(result.incoming.filter(p=>p.name==="chord").map(p=>p.pitch),[1200,900,500]);
      } finally { await q.close(); }
    },
    "Entropy, Flow and Kaleidoblot remember the lead across changes, rests, repeats and picture switches": async () => {
      const q = await b.newPage();
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.route("**/page.js*", async route => {
          const response = await route.fetch();
          await route.fulfill({response, body: await response.text() + "\nwindow.pictureView = () => art;"});
        });
        await q.goto(ours.url + "?study=Entropy");
        await q.waitForFunction(() => window.pictureView?.()?.melody && document.getElementById("status").textContent === "stopped");
        const opening = await q.evaluate(() => pictureView().melody);
        assert(opening.written.notes.length > 40);
        assert.deepEqual(opening.played, opening.written);
        await q.evaluate(() => {
          const art = pictureView(), frame = art.frame.bind(art);
          art.frame = (...args) => {
            const given = frame(...args);
            for (const pulse of given) if (pulse.name === "melody" && pulse.position >= 0) {
              window.attack = [pulse.position, pulse.length, pulse.pitch];
            }
            return given;
          };
        });
        await q.click("#play");
        await q.waitForFunction(() => window.attack && pictureView().melody.played.notes.some(
          n => n.every((value, i) => Math.abs(value - attack[i]) < .001)));
        await q.click("#silence");
        await q.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        await q.evaluate(() => document.getElementById("scoreEdit").click());
        await q.waitForFunction(() => {
          const {written, binding} = pictureView().melody;
          return JSON.stringify(written) !== JSON.stringify(binding);
        });
        const edited = await q.evaluate(() => pictureView().melody);
        // An edit can introduce triplets. The score rounds to six decimal
        // places and Stray Signals stores the take at 960 ticks per beat.
        const onGrid = beat => Math.round(beat * 960) / 960;
        const notes = edited.written.notes.map(([at, length, pitch]) => [onGrid(at), onGrid(length), pitch]);
        assert.deepEqual(edited.played, { ...edited.written, notes });
        assert.deepEqual(edited.binding.notes.map(n => n.slice(0,2)), opening.written.notes.map(n => n.slice(0,2)));

        // Give the real mount one short form in two. Musical positions are
        // independent of seconds, tuning, instrument decay and visual echoes.
        const at = await q.evaluate(() => {
          const art = pictureView(), snapshots = {};
          const note = (beat, midi, how) => ({beat, beats:1, midi, how});
          const original = {name:"Test", metre:2, in_two:true, beats:4,
            notes:[note(0,60),note(0,55,"double"),note(1,62),note(2,65),note(3,67)]};
          const current = {...original, notes:[...original.notes.slice(0,-1),note(3,68)]};
          const step = (bar,k) => ({kind:"step",bar,k});
          const hit = (bar,k,midi,length=2) => ({kind:"melody", at:297, dur:1, line:{bar,k,length,midi}});
          const hear = (t,...events) => art.frame(t,events.map(e=>({...e,t})));
          const save = name => snapshots[name] = art.melody?.played.notes ?? null;
          art.setScore({current:original}, 5);
          hear(0,step(-1,0),hit(-1,0,62));
          const second = hit(0,0,55);
          second.line.double = true;
          hear(.1,step(0,0),hit(0,0,60),second,{...hit(0,0,72),ghost:1});
          save("exact");
          art.setScore({current, original},5);
          hear(.2,hit(0,1,61,1),step(0,2));
          save("fill");
          hear(.3,step(0,3));
          save("rest");
          art.show("Flow");
          hear(.4,step(0,4),hit(0,4,64));
          save("flow");
          art.show("Kaleidoblot");
          hear(.5);
          save("mirrors");
          art.show("Entropy");
          hear(.6,step(0,6),hit(0,6,68));
          save("back");
          hear(.8,step(1,0),hit(1,0,60));
          save("next");
          hear(.9,step(1,2),hit(1,2,62));
          save("repair");
          art.muted.add("melody");
          hear(1,step(1,4),hit(1,4,65));
          save("muted");
          art.muted.delete("melody");
          hear(1.1);
          save("unmuted");
          art.skipped({...hit(1,6,66), t:1.2});
          hear(4, step(2,0));
          save("resumed");
          hear(null);
          save("stop");
          art.setScore(null);
          hear(2,step(0,0),hit(0,0,60));
          save("noScore");
          return snapshots;
        });
        const original = [[0,1,700],[1,1,900],[2,1,1200],[3,1,1400]];
        const fill = [.5,.5,800], changed = [2,1,1100], edit = [3,1,1500];
        assert.deepEqual(at.exact, original);
        assert.deepEqual(at.fill, [original[0],fill,...original.slice(1)]);
        assert.deepEqual(at.rest, [original[0],fill,...original.slice(2)]);
        assert.deepEqual(at.flow, [original[0],fill,changed,original[3]]);
        assert.deepEqual(at.mirrors, at.flow);
        assert.deepEqual(at.back, [original[0],fill,changed,edit]);
        assert.deepEqual(at.next, at.back);
        assert.deepEqual(at.repair, [...original.slice(0,2),changed,edit]);
        assert.equal(at.muted, null);
        assert.deepEqual(at.unmuted, [...original.slice(0,3),edit]);
        assert.deepEqual(at.resumed, [...original.slice(0,3),[3,1,1300]]);
        assert.deepEqual(at.stop, at.unmuted);
        assert.equal(at.noScore, null);
      } finally { await q.close(); }
    },
    "the Wheel leads to the exact chord, voice, key, beat and melody controls without changing the performance": async () => {
      const q = await b.newPage({ viewport:{width:1440,height:900} });
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?study=Licium&wheel=1");
        await q.waitForSelector("#wheelDesk .tabhead [data-tab=tune].sel");
        await q.waitForFunction(() => document.getElementById("status").textContent === "stopped");
        for (const sel of ["#playBtn","#volume","#keys","#sleep","#shareBtn","#evolveBtn","#stepOnce","#stepBack"]) {
          assert(await q.isVisible(sel),sel);
        }
        assert(await q.isHidden("#parts"));
        assert(await q.isHidden("#silence"));
        await q.click("#playBtn");
        await q.waitForSelector("#cornerProg .c");
        // The chord colour reaches the padding on both sides and below the score.
        await q.waitForFunction(() => {
          const field = document.getElementById("field"), r = field.getBoundingClientRect();
          const ctx = field.getContext("2d"), w = field.width, h = field.height;
          const painted = (x,y) => ctx.getImageData(x,y,1,1).data[3] > 0;
          return r.left === 0 && r.top === 0 && r.bottom === innerHeight &&
            r.right === document.getElementById("layout").getBoundingClientRect().right &&
            painted(1,h/2) && painted(w-2,h/2) && painted(w/2,h-2);
        });
        const music = () => q.evaluate(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state);
        const before = await music();
        const go = async (link,control) => {
          await q.click(link);
          await q.waitForSelector(control + ":focus");
          assert(await q.locator(control + ":focus").evaluate(el => {
            const box = el.getBoundingClientRect(), panel = el.closest(".panel").getBoundingClientRect();
            return box.bottom <= panel.bottom + 1 && box.top >= panel.top - 1;
          }),control);
        };
        await go('#cornerProg [data-chord="3"]','#loopEdit [data-i="3"].sel');
        await go("#rhythmNow","#degPick .duration.sel");
        await go('#legendSide [data-layer=bass]','#layer-bass button.sel');
        await go('#legendSide [data-layer=drums]','#pat-drums button.sel');
        await go("#scaleName","#presets .sel");
        await go("#tuningName","#families .sel");
        await go("#wheel .tonic","#keys .sel");
        await go("#wheel .bandlab","#metre .sel");
        await q.press("#tempoNow","Enter");
        assert(await q.isVisible("#shape-tempo:focus"));
        await go(".takeKey .varied","#mel-pull");
        await go(".takeKey .score","#scoreForm");
        await go("#evoRing","#ev-rate");
        assert.deepEqual(await music(),before);
        assert.equal(await q.textContent("#status"),"playing");
        await q.click("#playBtn");
      } finally { await q.close(); }
    },
    "the side by side controls fit a small laptop and shortcuts open drawers on a phone": async () => {
      const q = await b.newPage({viewport:{width:1000,height:620}});
      q.on("pageerror", e => errors.push(e.message));
      try {
        await q.goto(ours.url + "?study=Licium&wheel=1");
        await q.waitForSelector("#wheelMelody");
        await q.waitForSelector("#wheelDesk .tabhead .sel");
        await q.waitForFunction(() => {
          const rect = sel => document.querySelector(sel).getBoundingClientRect();
          const dock = document.getElementById("listening").shadowRoot.querySelector("#dock").getBoundingClientRect();
          return rect("#bar a").right < dock.left && rect("#takeRoll").bottom <= innerHeight &&
            rect(".tabhead").top >= dock.bottom && rect("#wheel").right < rect("#wheelDesk").left;
        });
        await q.click("#takeNext");
        await q.click("#takePlace");
        assert.match(await q.textContent("#phraseName"),/Phrase 2 /);
        assert(await q.isVisible("#scoreForm:focus"));
        await q.setViewportSize({width:390,height:844});
        await q.waitForSelector("#partBar");
        await q.waitForFunction(() => {
          const field = document.getElementById("field");
          return field.width === innerWidth * devicePixelRatio && field.height === innerHeight * devicePixelRatio;
        });
        await q.click("#tempoNow");
        await q.waitForSelector("#wheelDesk #shape-tempo:focus");
        await q.keyboard.press("Escape");
        await q.waitForSelector("#partBar");
        await q.click("#wheel .tonic");
        await q.waitForSelector("#wheelDesk #keys .sel:focus");
        await q.click("#collapsePanel");
        await q.waitForSelector("#partBar");
        await q.click("#cornerTonesLock .lock");
        assert(await q.isHidden("#presets"));
        await q.press("#scaleName","Space");
        await q.waitForSelector("#wheelDesk #presets .sel:focus");
      } finally { await q.close(); }
    },
    "a first visit is quiet, with Mode Collapse, Evolve and a supported artwork": async () => {
      await p.goto(ours.url);
      await ready();
      await wait("#play");
      assert.equal((await text("#opening")).trim(), "Play");
      assert.equal((await text("#choices .transport")).trim(), "Evolve");
      assert(await p.isChecked("#ev-line-on"));
      assert(await p.isChecked("#ev-form"));
      assert.equal(await p.inputValue("#ev-rate"), "3");
      assert.equal(await p.inputValue("#ev-melody"), "0.35");
      assert.equal(new URL(p.url()).searchParams.get("evolve"), "45");
      assert.equal(await text("#song"), "Mode Collapse");
      assert(await text("#art"));
      assert.equal(await p.evaluate(() => requests), 0);
      assert(await p.isHidden("#wheel"));
      assert(await p.isVisible("#art canvas"));
      assert.equal(await p.evaluate(() => performance.getEntriesByType("resource").filter(r => r.name.includes("/covers/")).length), 0);
      await click("#choices [data-action=gallery]");
      assert(await root.locator(".picture").count() > 10);
      await wait('[data-picture="Unravel"] img[src*="mode-collapse-spindle-"]');
      await click('[data-picture="Aestus Lagoon"]');
      await p.evaluate(() => { window.original = document.querySelector("#art canvas"); });
    },
    "a draft can be discarded, and the sleeve and credits stay with the composition": async () => {
      const requested = await p.evaluate(() => performance.getEntriesByType("resource").filter(r => r.name.includes("/covers/")).map(r => r.name));
      assert(requested.every(url => url.includes("/covers/mode-collapse-spindle-")));
      await click("#choices [data-action=music]");
      await wait("#pick[open]");
      const prints = root.locator("#tunes img.cover");
      assert.equal(await prints.count(), 13);
      const covers = await prints.evaluateAll(images => Promise.all(images.map(async image => {
        image.loading = "eager";
        await image.decode();
        return [image.src, image.naturalWidth, image.naturalHeight];
      })));
      assert(covers.every(([src, w, h]) => src.endsWith(".webp") && w === 256 && h === 256));
      assert.equal(new Set(covers.map(([src]) => src)).size, 13);
      await click('[data-tune="Lando\'s Wager"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Sage Ross.*CC BY 4\.0/s);
      assert.match(await text("#liner"), /two beats to the band/);
      await p.keyboard.press("Escape");
      await click('[data-tune="Golden Land o\' Dreams"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Sage Ross.*CC BY 4\.0/s);
      assert.match(await text("#liner"), /twelve bars, the second thirteen and the third fourteen/);
      await p.keyboard.press("Escape");
      await click('[data-tune="Shitposter\'s Hornpipe"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Sage Ross.*CC BY 4\.0/s);
      assert.match(await text("#liner"), /D sharp over the B7 chord/);
      await p.keyboard.press("Escape");
      await click('[data-tune="Em\'s Dash"]');
      await click("#readTune");
      assert.match(await text("#liner"), /6\/8/);
      assert.match(await text("#liner"), /Sage Ross.*CC BY 4\.0/s);
      await p.keyboard.press("Escape");
      await click('[data-tune="Chatbot Psychosis"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Sage Ross.*CC BY 4\.0/s);
      await p.keyboard.press("Escape");
      await click('[data-tune="Big Sciota"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Composer unknown/);
      assert.equal(await root.locator("#liner a[href*='agpedia']").getAttribute("href"), "https://agpedia.org/big-sciota");
      await p.keyboard.press("Escape");
      await click('[data-tune="Cedar Point Reel"]');
      const selected = await root.locator('#tunes [aria-pressed="true"] img.cover').getAttribute("src");
      await click("#genre");
      await click('#genres [aria-label="Dub"]');
      await click("#readTune");
      assert.equal(await root.locator("#liner img.cover").getAttribute("src"), selected);
      assert.match(await text("#liner"), /Unravel · Stray Signals/);
      assert.match(await text("#liner"), /Marcel Ardans.*No licence was given/);
      await click("#tuneInfo .close");
      await click("#pick .close");
      assert.equal(await text("#song"), "Mode Collapse");
    },
    "the same canvas spans Play, placards and Wheel, and the live roll already knows what was played": async () => {
      await click("#choices .evolve");
      await wait('#choices [aria-checked="false"]');
      await click("#play");
      await wait("#notes .tune");
      assert.match(await text("#notes"), /Sage Ross.*Aestus Lagoon/s);
      // Hear the first phrase without painting it behind the art. The notes
      // must be there immediately on opening the Wheel, even before a new attack.
      await p.evaluate(async () => {
        const app = JSON.parse(document.getElementById("baked").textContent).paths.app;
        const { Art } = await import(new URL(app + "/art.js", document.baseURI));
        const original = Art.prototype.frame;
        window.heardNotes = 0;
        Art.prototype.frame = function(now, events, how) {
          heardNotes += events.filter(e => e.line && !e.ghost).length;
          if (heardNotes >= 2) Art.prototype.frame = original;
          return original.call(this, now, events, how);
        };
      });
      await p.waitForFunction(() => heardNotes >= 2);
      const played = p.locator("#takeRoll g.kept,#takeRoll g.varied");
      assert.equal(await played.count(), 0);
      await click("#notesToggle");
      await click("#wheelView");
      await p.waitForSelector("#wheelMelody");
      assert(await played.count() >= 2);
      assert(await p.evaluate(() => original === document.querySelector("#art canvas") && original.clientWidth === innerWidth));
      assert.equal(await p.textContent("#status"), "playing");
      await click("#artView");
      await click("#notesToggle");
      await click("#notes [data-action=voices]");
      await p.waitForSelector("#wheelDesk #mix");
      await p.click("#collapsePanel");
      await click("#notes [data-action=story]");
      await p.waitForSelector("#wheelDesk #placard");
      await p.click("#collapsePanel");
      await click("#silence");
      await ready();
      assert(await p.evaluate(() => original === document.querySelector("#art canvas")));
      await click("#wheelView");
      // A new phrase may have just started. Earlier attacks remain available.
      if (!await played.count()) await p.click("#takePrev");
      assert(await played.count() > 0);
      assert.equal(await p.getAttribute("#takeRoll .playhead", "visibility"), "hidden");
      await click("#artView");
    },
    "The Music placard keeps two evolutions, follows Undo and opens their settings on a phone": async () => {
      await click("#play");
      await wait('#silence[aria-label="Stop"]');
      const entries = root.locator("#changes button");
      assert.equal(await entries.count(), 0);
      const ids = () => entries.evaluateAll(nodes => nodes.map(b => b.dataset.step));
      const step = async (id, last) => {
        await p.evaluate(id => document.getElementById(id).click(), id);
        await p.waitForFunction(last => {
          const top = document.getElementById("listening").shadowRoot.querySelector("#changes button");
          return top && top.dataset.step !== last;
        }, last);
        return (await ids())[0];
      };
      const a = await step("nudge", null), b = await step("nudge", a), c = await step("nudge", b);
      assert.deepEqual(await ids(), [c,b]);
      await step("undo", c);
      assert.deepEqual(await ids(), [b,a]);
      await wait("#shell.quiet #notes .tune #changes button:first-child");
      await p.waitForFunction(() => {
        const root = document.getElementById("listening").shadowRoot;
        return getComputedStyle(root.getElementById("dock")).opacity === "0" &&
          getComputedStyle(root.getElementById("changes")).opacity === "1";
      });
      await p.mouse.move(100,200);
      await click("#notesToggle");
      await entries.first().waitFor({state:"hidden"});
      assert.equal(await root.locator("#live #changes").count(), 0);
      await click("#notesToggle");
      await wait("#notes .tune #changes button:first-child");
      if (await p.evaluate(() => document.fullscreenEnabled)) {
        await click("#dock [data-action=gallery]");
        await click("#fullScreen");
        await p.waitForFunction(() => !!document.fullscreenElement);
        await entries.first().waitFor({state:"hidden"});
        await p.evaluate(() => document.exitFullscreen());
        await wait("#notes .tune #changes button:first-child");
      }
      await at(390,844);
      await entries.first().waitFor({state:"hidden"});
      await click("#pocket button:first-child");
      await wait("#pair .tune #changes button:first-child");
      assert.deepEqual(await ids(), [b,a]);
      await entries.first().click();
      assert(await root.locator("#about").isHidden());
      await p.waitForSelector("html.wheel-open.show-detail");
      await at(1280,800);
      await p.waitForSelector("#wheelDesk .tabhead .sel");
      assert(await p.isHidden("#collapsePanel"));
      await click("#artView");
      await click("#silence");
      await ready();
      assert.equal(await entries.count(), 0);
    },
    "a different genre keeps the line, Evolve off and the chosen artwork": async () => {
      await click("#choices [data-action=music]");
      await click('[data-tune="Red Wing"]');
      await click("#genre");
      await click('#genres [aria-label="Dub"]');
      await click("#apply");
      await chose("Red Wing · Dub");
      const s = await state();
      assert.equal(s.melody.line.source,"Red Wing, dub");
      assert.equal(s.evolve.rate,0);
      assert(await p.evaluate(() => original === document.querySelector("#art canvas")));
      await click("#wheelView");
      for (const id of ["harmony","beat","sound","tune","flow","melody"]) {
        await p.click('#wheelDesk [data-tab="'+id+'"]');
        assert(await p.isVisible('[data-id="'+id+'"]'));
        assert(await p.isVisible("#bar #volume"));
      }
      await p.click("#scoreEdit");
      await p.waitForFunction(() => document.getElementById("scoreVersion").textContent.includes("1 edit"));
      await p.click("#stepBack");
      await p.waitForFunction(() => !JSON.parse(localStorage.getItem("ambient.seen")).status.state.melody.line.generation);
    },
    "a shared snapshot reopens in Wheel, including the melody, then the same controls fit a phone": async () => {
      const before = await state();
      assert.equal(new URL(p.url()).searchParams.get("wheel"), "1");
      const link = p.url();
      await p.goto("about:blank");
      await p.goto(link);
      await ready();
      await p.waitForSelector("#wheelMelody");
      assert.deepEqual((await state()).melody.line, before.melody.line);
      assert.equal((await state()).evolve.rate, 0);
      for (const [width,height] of [[320,568],[844,390],[390,844]]) {
        await at(width,height);
        await p.waitForSelector("#partBar [data-part=melody]");
        await p.waitForFunction(() => {
          const rect = id => document.getElementById(id).getBoundingClientRect();
          return rect("takeRoll").bottom <= rect("partBar").top + 1 && rect("wheel").bottom <= rect("partBar").top;
        });
      }
      await p.click("#partBar [data-part=overview]");
      await p.click("#parts [data-part=sound]");
      await p.click("#collapsePanel");
      await click("#artView");
      await click("#play");
      await click("#pocket button:first-child");
      assert.match(await text("#pair"), /Kerry Mills/);
      await click("#about .close");
      await click("#silence");
      await ready();
    },
    "microphone denial keeps the player intact, and Stop releases a simulated input": async () => {
      const mic = async () => {
        await click("#choices [data-action=music]");
        await click("[data-input=listen]");
        await click("#useMic");
      };
      await mic();
      await p.waitForFunction(() => document.getElementById("toast").textContent.includes("may not use"));
      await chose("Red Wing · Dub");
      await p.evaluate(() => { window.allow = true; });
      await mic();
      await wait('#silence[aria-label="Stop"]');
      assert(await root.locator("#wheelView").isHidden());
      assert(await root.locator("#liveGenre").isHidden());
      await click("#silence");
      await ready();
      assert.equal(await p.evaluate(() => track.readyState), "ended");
    },
    "a local file has playback controls and no borrowed credits": async () => {
      await click("#choices [data-action=music]");
      await click("[data-input=upload]");
      await click('[data-file="playBoxBtn"]');
      await p.waitForSelector("#playChoose");
      await p.setInputFiles("#playFile", { name:"Test.wav", mimeType:"audio/wav", buffer:made.wav(made.music(made.CHORDS)) });
      await chose("Test");
      await click("#play");
      await wait('#silence[aria-label="Pause"]');
      assert.doesNotMatch(await text("#pocket"), /Kerry Mills/);
      assert(await root.locator("#liveGenre").isHidden());
      await click("#silence");
      await click("#audioOptions");
      await p.waitForSelector("#where");
      await p.click("#collapsePanel");
      await click("#choices [data-action=music]");
      await click("#apply");
      await chose("Red Wing · Dub");
    },
    "a score of your own has a written melody on the Wheel": async () => {
      await click("#choices [data-action=music]");
      await click("[data-input=upload]");
      await click('[data-file="bringBtn"]');
      await p.waitForSelector("#bringChoose");
      await p.setInputFiles("#bringFile", made.file("a.musicxml",made.score));
      await chose("Brought & Played");
      assert((await state()).melody.line.source.startsWith("Brought & Played"));
      await p.click("#collapsePanel");
      await p.waitForSelector("#wheelMelody");
      assert(!p.url().includes("Brought"));
      await click("#artView");
      await click("#play");
      await wait("#pocket");
      assert.equal(await root.locator("#pocket button").count(), 1);
      await click("#liveGenre");
      assert.equal(await text("#genreTitle"), "Brought & Played");
      await click('#genres [aria-label="Ambient"]');
      await p.waitForFunction(() => JSON.parse(localStorage.getItem("ambient.seen")).status.state.melody.line?.source === "Brought & Played, ambient");
      assert.equal(await p.textContent("#status"), "playing");
      await click("#silence");
      await ready();
    },
    "the music still works if the artwork module is unavailable": async () => {
      await p.route("**/art.js", route => route.abort());
      await p.goto(ours.url + "?study=Tidal");
      await ready();
      await p.waitForSelector("#wheel");
      const play = await p.isVisible("#playBtn") ? "#playBtn" : "#silence";
      await p.click(play);
      await p.waitForFunction(() => document.getElementById("status").textContent === "playing");
      await p.click(play);
      await ready();
    },
    "no page errors, missing assets or outside requests": async () => {
      assert.deepEqual(errors, []);
      assert.deepEqual(ours.missing, []);
    }
  }, 25);
  await b.close(); ours.close();
  process.exitCode = failed ? 1 : 0;
})().catch(e => { console.error(e); process.exit(1); });
