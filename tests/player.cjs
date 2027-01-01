// Drive the public in-page API against the built site or an extracted release.
const { site, browser, run, assert } = require("./site.cjs");

(async () => {
  const which = process.argv[2] || "chromium";
  const host = await site(process.argv[3]);
  const b = await browser(which, { kiosk: true });
  try {
    const context = await b.newContext({ viewport: { width:1280, height:800 } });
    await context.addInitScript(() => {
      window.clocks = [];
      window.AudioContext = class extends AudioContext {
        constructor(...args) { super(...args); clocks.push(this); }
        get state() { return this.stuck && super.state === "suspended" ? this.stuck : super.state; }
        get currentTime() { return this.frozenAt ?? super.currentTime; }
        resume() { return window.refuse ? Promise.reject(Error("Activation required")) : super.resume(); }
      };
      window.AudioWorkletNode = class extends AudioWorkletNode {
        constructor(context, name, options) {
          super(context, name, options);
          if (name === "guard") {
            context.guard = this;
            this.connect(context.meter = context.createAnalyser());
            this.port.addEventListener("message", e => { context.rendered = e.data.time; });
          }
        }
      };
      window.drewArt = false;
      new MutationObserver(() => {
        if (document.querySelector("#art canvas")) window.drewArt = true;
      }).observe(document, { childList:true, subtree:true });
      document.addEventListener("DOMContentLoaded", () => { window.atLoad = window.modeCollapse?.api; });
    });
    const p = await context.newPage(), errors = [];
    p.setDefaultTimeout(16000);
    p.on("pageerror", e => errors.push(e.message));
    p.on("request", r => { if (/^https?:/.test(r.url()) && !r.url().startsWith(host.url)) errors.push(r.url()); });
    const open = async query => {
      await p.goto(host.url + query);
      assert.equal(await p.evaluate(() => atLoad), 1);
      const s = await p.evaluate(() => modeCollapse.ready);
      assert(s.ready && !s.busy && !s.fault && !s.playing && !s.fading, JSON.stringify(s));
      return s;
    };
    const status = () => p.evaluate(() => modeCollapse.status());
    const ask = (action, value) => p.evaluate(([a,v]) => modeCollapse.command(a, v), [action, value]);
    const command = async (action, value) => {
      const { ok, error, state } = await ask(action, value);
      assert(ok && error === null && !state.busy, JSON.stringify({action, value, error, state}));
      return state;
    };
    const picture = () => p.locator(".resting").evaluate(el => getComputedStyle(el).backgroundImage);
    const stopped = () => p.waitForFunction(() => {
      const s = modeCollapse.status();
      return !s.playing && !s.fading && s.audio === "closed" && clocks.every(c => c.state === "closed");
    });
    process.exitCode = await run({
      "Silent still, menu and status are available without an audio or animation start": async () => {
        const s = await open("?display=still");
        assert.equal(await p.locator("#mark canvas").count(), 0);
        assert.equal(s.display, "still");
        assert.equal(s.tune, "Mode Collapse");
        assert.equal(s.audio, "closed");
        assert(s.dropouts === null || Number.isInteger(s.dropouts));
        assert(s.speeds === null || s.speeds.every(([n,label]) => typeof n === "number" && typeof label === "string"));
        const menu = await p.evaluate(() => modeCollapse.menu());
        for (const id of ["tune","genre","key","picture","display"]) assert(menu[id + "s"].includes(s[id]), id);
        await p.evaluate(() => { modeCollapse.menu().pictures.length = 0; });
        assert.deepEqual(await p.evaluate(() => modeCollapse.menu()), menu);
        assert.match(await picture(), /share\/.*\.jpg/);
        await p.keyboard.press("Shift");
        await p.keyboard.press("Escape");
        assert(await p.isVisible(".resting"));
        assert.deepEqual(await status(), s);
        assert(await p.evaluate(() => !drewArt && !clocks.length));
      },
      "Requests answer once, reject bad values and exclude overlapping changes": async () => {
        for (const [action,value] of [["tempo",49],["tempo",150.5],["volume",1.1],["key","bad"],["genre",null],
          ["display","mystery"],["tune","missing"],["picture","missing"],["evolve",1],["microphone",true]]) {
          const r = await ask(action,value);
          assert(!r.ok && r.error && !r.state.playing && r.state.fault === null);
        }
        const [a,b] = await p.evaluate(() => Promise.all([modeCollapse.command("volume",.39),modeCollapse.command("play")]));
        assert(a.ok && !b.ok && b.state.busy && /busy/.test(b.error));
        assert.equal((await status()).volume,.39);
        assert.equal((await command("tune","Chatbot Psychosis")).tune, "Chatbot Psychosis");
        assert.equal((await command("genre","acid techno")).genre, "acid techno");
        assert.equal((await command("picture","The painted scroll")).display,"still");
        assert.match(await picture(), /the-painted-scroll.jpg/);
        assert.equal((await command("picture","Kaleidoblot")).display,"still");
        assert.match(await picture(), /kaleidoblot.jpg/);
        assert.equal((await command("display","sound")).picture,"Kaleidoblot");
        assert.equal(await picture(),"none");
        assert.equal((await command("picture","Harmonium")).display, "sound");
        assert.equal(await picture(),"none");
        await command("display","still");
        assert.match(await picture(), /harmonium.jpg/);
        assert(await p.evaluate(() => !drewArt && !clocks.length));
      },
      "Play, live settings and Evolve drive the actual player": async () => {
        await p.keyboard.press("Shift");
        const s = await command("play");
        assert(s.playing && s.audio === "running");
        assert((await command("play")).playing);
        assert.equal(await p.evaluate(() => clocks.length),1);
        assert((await command("genre","dub")).playing);
        for (const [key,v] of [["key","Bb"],["tempo",106],["volume",.34],["amount",.85],["speed",.94]]) {
          assert.equal((await command(key,v))[key],v,key);
        }
        assert.equal((await command("evolve",false)).speed,0);
        assert.equal((await command("evolve",true)).speed,.94);
        assert((await command("once")).undo);
        await command("undo");
        assert.equal((await status()).fault,null);
        assert(await p.evaluate(() => !drewArt));
      },
      "An immediate restart keeps the clock. A complete Stop and Play replace it and restore sound": async () => {
        const fade = await command("stop");
        assert(fade.fading && !fade.playing && fade.audio === "running");
        await command("play");
        assert.equal(await p.evaluate(() => clocks.length),1);
        const was = await command("stop");
        await command("stop");
        await stopped();
        await p.keyboard.press("Shift");
        assert.equal((await status()).audio,"closed");
        const next = await command("play");
        assert.equal(await p.evaluate(() => clocks.length),2);
        for (const k of ["display","picture","tune","genre","key","tempo","volume","speed","amount","undo"]) {
          assert.equal(next[k],was[k],k);
        }
        await p.waitForFunction(() => {
          const clock = clocks.at(-1), samples = new Float32Array(clock.meter.fftSize);
          clock.meter.getFloatTimeDomainData(samples);
          return clock.currentTime > .25 && samples.some(x => Math.abs(x) > .001);
        });
        assert(await p.evaluate(() => !drewArt));
      },
      "Live art, placards, Wheel, still and sound share playback and release the canvas": async () => {
        assert.equal((await command("display","art")).display,"art");
        assert.equal(await p.locator("#mark canvas").count(), 1);
        await p.waitForSelector('#art[data-layout="playing"] canvas[data-ready]');
        assert.equal((await command("display","notes")).display,"notes");
        await p.waitForSelector('#art[data-layout="placards"]');
        assert.equal((await command("display","wheel")).display,"wheel");
        await p.waitForSelector("html.wheel-open");
        assert.equal((await command("picture","The painted scroll")).display,"art");
        await p.waitForSelector("#art canvas[data-scroll-ink]:not([data-scroll-loading=true])");
        assert.equal((await command("picture","Licium Waves")).display,"art");
        await p.waitForSelector("#art.licium canvas[data-ready]");
        assert((await command("display","still")).playing);
        assert.equal(await p.locator("#mark canvas").count(), 0);
        await p.waitForSelector("#art canvas",{state:"detached"});
        assert.match(await picture(), /licium-waves.jpg/);
        assert.equal((await command("display","sound")).audio,"running");
        assert.equal(await picture(),"none");
        await command("stop");
        await stopped();
        assert.deepEqual(errors,[]);
        assert.deepEqual(host.missing,[]);
      },
      "A stale page clock cannot strand the music and picture while audio is still rendering": async () => {
        await open("golden-land-o-dreams-techno/harmonium/?evolve=100");
        await command("play");
        await p.waitForFunction(() => clocks.at(-1).rendered > .5);
        await p.evaluate(() => { const clock = clocks.at(-1); clock.frozenAt = clock.currentTime; });
        await p.waitForFunction(() => {
          const clock = clocks.at(-1);
          return clock.rendered > clock.frozenAt + 5 || !modeCollapse.status().playing;
        });
        const s = await status();
        assert(s.playing && !s.fault, JSON.stringify(s));
        await p.waitForFunction(() => {
          const clock = clocks.at(-1), samples = new Float32Array(clock.meter.fftSize);
          clock.meter.getFloatTimeDomainData(samples);
          return samples.some(x => Math.abs(x) > .001);
        });
        await command("display","wheel");
        await p.waitForSelector("#takeRoll g.kept, #takeRoll g.varied");
        await command("stop");
        await stopped();
      },
      "A brief interruption recovers in place and a persistent one can be restarted with Play": async () => {
        await open("mode-collapse/harmonium/");
        await command("play");
        await p.waitForFunction(() => clocks.at(-1).currentTime > .5);
        await p.evaluate(() => clocks[0].suspend());
        await p.waitForTimeout(1800);
        await p.evaluate(() => clocks[0].resume());
        await p.waitForFunction(() => clocks[0].rendered > 1);
        assert((await status()).playing);
        await p.evaluate(async () => {
          const clock = clocks.at(-1);
          clock.stuck = "interrupted";
          await clock.suspend();
        });
        await stopped();
        assert.match((await status()).fault, /interrupted/i);
        await command("play");
        await p.waitForFunction(() => clocks.length === 2 && clocks.at(-1).rendered > 1);
        await command("stop");
        await stopped();
      },
      "An audio processor error releases the broken engine even if the clock advances": async () => {
        await open("mode-collapse/harmonium/");
        await command("play");
        await p.waitForFunction(() => clocks[0].rendered > .5);
        await p.evaluate(() => clocks[0].guard.dispatchEvent(new Event("processorerror")));
        await stopped();
        assert.match((await status()).fault, /output stopped/i);
        const next = await command("play");
        assert(next.playing && !next.fault);
        await p.waitForFunction(() => clocks.length === 2 && clocks.at(-1).rendered > 1);
        await command("stop");
        await stopped();
      },
      "A frozen audio clock releases the player for a new Play without losing the tune or art": async () => {
        await open("golden-land-o-dreams-techno/harmonium/");
        await command("evolve",false);
        await command("once");
        const was = await command("play");
        await p.waitForFunction(() => clocks.at(-1).currentTime > .5);
        // Suspend real rendering but keep reporting a running context.
        await p.evaluate(async () => {
          const clock = clocks.at(-1);
          clock.stuck = "running";
          await clock.suspend();
        });
        assert.equal((await status()).audio,"running");
        await stopped();
        assert.match((await status()).fault, /clock/i);
        const next = await command("play");
        assert(next.playing && !next.fault);
        for (const k of ["tune","genre","key","tempo","picture","undo"]) assert.equal(next[k],was[k],k);
        await p.waitForFunction(() => {
          const clock = clocks.at(-1), samples = new Float32Array(clock.meter.fftSize);
          clock.meter.getFloatTimeDomainData(samples);
          return clocks.length === 2 && clock.currentTime > .5 && samples.some(x => Math.abs(x) > .001);
        });
        await command("stop");
        await stopped();
        assert.deepEqual(errors,[]);
      },
      "Sound-only opening and denied activation leave no open audio context": async () => {
        const s = await open("?display=sound");
        assert.equal(await p.locator("#mark canvas").count(), 0);
        assert(s.display === "sound" && s.audio === "closed");
        assert.equal(await picture(),"none");
        // The browser's focus ring must not frame a black display.
        await p.keyboard.press("Shift");
        const frame = await p.screenshot();
        assert(await p.evaluate(async png => {
          const img = new Image();
          img.src = "data:image/png;base64," + png;
          await img.decode();
          const canvas = document.createElement("canvas");
          canvas.width = img.width; canvas.height = img.height;
          const ctx = canvas.getContext("2d");
          ctx.drawImage(img,0,0);
          return ctx.getImageData(0,0,img.width,img.height).data.every((value,i) => value === (i % 4 === 3 ? 255 : 0));
        }, frame.toString("base64")));
        await p.evaluate(() => { window.refuse = true; });
        const denied = await ask("play");
        assert(!denied.ok && /Activation required/.test(denied.error) && !denied.state.playing);
        assert.equal(denied.state.fault, denied.error);
        await stopped();
        assert.deepEqual(errors,[]);
        assert(await p.evaluate(() => !drewArt));
        await p.evaluate(() => { window.refuse = false; });
        await p.keyboard.press("Shift");
        const retry = await command("play");
        assert(retry.playing && !retry.fault);
        await command("stop");
      },
      "The worker keeps fractional clock readings intact beyond the iPad failure": async () => {
        await open("?display=sound");
        const readings = await p.evaluate(async () => {
          const { paths } = JSON.parse(document.getElementById("baked").textContent);
          const { Synth } = await import(new URL(paths.app + "/synth.js", document.baseURI));
          // Exercise the real Pyodide worker with an accelerated clock and no audio device.
          const synth = new Synth(paths, () => {}, null, { deferAudio: true });
          let at = .2;
          synth.resetting = true;
          synth.fetch = () => {};
          synth.engine = { time: () => at, latency: () => .003125, send() {} };
          const post = synth.post.bind(synth);
          synth.post = (name, now, latency, ...args) => {
            if (typeof now !== "string" || typeof latency !== "string") throw Error("Numeric clock crossed the bridge");
            return post(name, now, latency, ...args);
          };
          try {
            await synth.loaded;
            await synth.call("request", "POST", "/api/preset/Golden Land o' Dreams, techno");
            await synth.call("request", "POST", "/api/play");
            const check = async t => {
              at = t;
              const { score } = await synth.call("tick");
              if (score.now !== t - .2 || score.rejected || !(score.next > score.now && score.next < score.now + 1.31))
                throw Error(JSON.stringify({ t, score }));
            };
            for (let i = 3; i <= 2260; i++) await check(i / 10);
            // These time samples, if their low words were read as signed ints,
            // give all six score times in the b34f59f iPad report.
            const bits = new DataView(new ArrayBuffer(8)), words = [];
            for (const n of [127,217,223,227,233,239]) {
              const t = (226 * 375 + n - 42) / 375 + 42 / 375;
              bits.setFloat64(0, t);
              words.push(bits.getInt32(4) - .2);
              await check(t);
            }
            const before = synth.score.seq;
            for (let i = 2267; i <= 2700; i++) await check(i / 10);
            const { data } = await synth.call("request", "GET", "/api/events?since=" + before);
            if (data.audible !== at - .2 - .003125 || data.seq <= before) throw Error("Event timing stopped");
            return words;
          } finally { synth.worker.terminate(); }
        });
        assert.deepEqual(readings, [1534734979.8,1878332363.8,-2107397287.2,-469583091.2,-160345446.2,148892198.8]);
      },
      "Ordinary page presents the same API, and a worker failure answers with a fault": async () => {
        const s = await open("?study=Kaleidoblot");
        assert.equal(s.picture,"Kaleidoblot");
        await p.waitForSelector("#art canvas[data-ready]");
        const initial = await p.locator("#art canvas").elementHandle();
        await command("play");
        await command("stop");
        await stopped();
        await command("play");
        assert(await p.evaluate(() => clocks.length === 2 && clocks[0].state === "closed"));
        assert(await initial.evaluate(c => c === document.querySelector("#art canvas")));
        assert.equal((await command("display","still")).display,"still");
        await p.waitForSelector("#art canvas",{state:"detached"});
        await command("stop");
        await stopped();
        assert.deepEqual(errors,[]);
        assert.deepEqual(host.missing,[]);
        await p.route("**/worker.js", route => route.abort());
        await p.goto(host.url + "?display=still");
        const failed = await p.evaluate(() => modeCollapse.ready);
        assert(!failed.ready && failed.fault);
        const denied = await ask("play");
        assert(!denied.ok && denied.error && !denied.state.playing && denied.state.fault);
      }
    },40);
  } finally { await b.close(); host.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
