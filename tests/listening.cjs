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
    "a first visit is quiet, with Mode Collapse, Evolve and a supported artwork": async () => {
      await p.goto(ours.url);
      await ready();
      await wait("#play");
      assert(await p.isChecked("#ev-line-on"));
      assert.equal(await p.inputValue("#ev-rate"), "0.66");
      assert.equal(await p.inputValue("#ev-melody"), "0.55");
      assert.equal(new URL(p.url()).searchParams.get("evolve"), "66");
      assert.equal(await text("#song"), "Mode Collapse");
      assert(await text("#art"));
      assert.equal(await p.evaluate(() => requests), 0);
      assert(await p.isHidden("#wheel"));
      assert(await p.isVisible("#art canvas"));
      await click("#choices [data-action=gallery]");
      assert(await root.locator(".picture").count() > 10);
      await click('[data-picture="Aestus Lagoon"]');
      await p.evaluate(() => { window.original = document.querySelector("#art canvas"); });
    },
    "a draft can be discarded, and the sleeve and credits stay with the composition": async () => {
      await click("#choices [data-action=music]");
      await wait("#pick[open]");
      assert.equal(await root.locator(".cover").count(), 8);
      await click('[data-tune="Big Sciota"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Composer unknown/);
      assert.equal(await root.locator("#liner a[href*='agpedia']").getAttribute("href"), "https://agpedia.org/big-sciota");
      await p.keyboard.press("Escape");
      await click('[data-tune="Cedar Point Reel"]');
      await click("#genre");
      await click('#genres [aria-label="Dub"]');
      await click("#readTune");
      assert.match(await text("#liner"), /Marcel Ardans.*No licence was given/);
      await click("#tuneInfo .close");
      await click("#pick .close");
      assert.equal(await text("#song"), "Mode Collapse");
    },
    "the same canvas spans Play, placards and Wheel, and the live roll already knows what was played": async () => {
      await click("#opening .evolve");
      await wait('#opening [aria-checked="false"]');
      await click("#play");
      await wait("#notes .tune");
      assert.match(await text("#notes"), /Sage Ross.*Aestus Lagoon/s);
      await p.waitForSelector("#takeRoll g.kept,#takeRoll g.varied", {state:"attached"});
      await click("#notesToggle");
      await click("#wheelView");
      await p.waitForSelector("#wheelMelody");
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
      for (const id of ["harmony","beat","sound","tune","options","flow"]) {
        await p.click('#parts [data-part="'+id+'"]');
        assert(await p.isVisible(id === "options" ? "#volume" : '[data-id="'+id+'"]'));
        await p.click("#collapsePanel");
      }
      await p.click("#parts [data-part=melody]");
      await p.click("#scoreEdit");
      await p.waitForFunction(() => document.getElementById("scoreVersion").textContent.includes("1 edit"));
      await p.click("#collapsePanel");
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
      await click("#silence");
      await ready();
    },
    "the music still works if the artwork module is unavailable": async () => {
      await p.route("**/art.js", route => route.abort());
      await p.goto(ours.url + "?study=Tidal");
      await ready();
      await p.waitForSelector("#wheel");
      await click("#silence");
      await wait('#silence[aria-label="Stop"]');
      await click("#silence");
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
