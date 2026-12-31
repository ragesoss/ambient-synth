// The composer (web/compose.js), as another site's page would use it:  node tests/compose.cjs [chromium|webkit]
// What it answers in the browser is compared with what Python answers here.
const path = require("path"), { serve, site, browser, here, few, together, examples, example, run, assert } = require("./site.cjs");

(async () => {
  const which = process.argv[2] || "chromium", ours = await site(), b = await browser(which);
  const other = await serve((q, r) => { r.writeHead(200, { "Content-Type": "text/html" }); r.end("<!DOCTYPE html><title>Another site</title>"); });
  const said = [], asked = [];
  // a page of the other site's, with `compose`, and `ask`: a call that is kept on `tape` with its answer
  const open = async (context) => {
    const page = await context.newPage();
    page.on("console", (m) => said.push(`${m.type()} ${m.text()}`));
    page.on("pageerror", (e) => said.push(`error ${e.message}`));
    page.on("request", (r) => asked.push(r.url()));
    await page.goto(other.origin);
    await page.evaluate(async (url) => {
      Object.assign(window, { compose: await import(url), tape: [] });
      window.ask = async (name, given, options = {}) => { const answer = await compose[name](given, options); tape.push([name, [given], options, answer]); return answer; };
      window.refusal = (call) => call.then(() => "answered", (e) => `${e.constructor.name}: ${e.message}`);
    }, `${ours.url}compose-1.js`);
    return page;
  };
  const page = await open(await b.newContext());

  const failed = await run({
    "the presets and the settings are there at once, and nothing more is fetched for them": async () => {
      const { presets, settings, version } = await page.evaluate(() => ({ ...compose }));
      assert(presets.length === 211 && settings.length === 43 && /^[0-9a-f]{12}$/.test(version), version);
      assert.deepEqual(presets.find((p) => p.name === "Mode Collapse").credit.text, "Composed by Sage Ross");
      assert.deepEqual(asked.filter((u) => u.startsWith(ours.origin)).map((u) => path.basename(u)), ["compose-1.js", "compose.js", "composer.js", "presets.js"]);
    },
    "the first call fetches what answers": async () => {
      const [state, took] = await page.evaluate(async () => { const t = performance.now(); return [await ask("preset", "Dawn"), performance.now() - t]; });
      assert.equal(state.key, "E");
      return `${(took / 1000).toFixed(1)} s`;
    },
    "every answer is the one Python gives here": async () => {
      const its = few(await page.evaluate(() => compose.presets.map((p) => p.name)), 14);
      const [steps, took, phrases, long] = await page.evaluate(async (its) => {
        const presets = compose.presets.filter((p) => its.includes(p.name));
        for (const p of presets) {
          const state = await ask("preset", p.name), { energy, brightness } = await ask("position", state), tune = await ask("tune", state);
          if (energy !== p.energy || brightness !== p.brightness || !!tune !== p.tune) throw new Error(p.name);
        }
        let steps = 0; const t = performance.now();
        for (const [k, { name }] of presets.entries()) {
          let state = await compose.preset(name);
          for (let i = 0; i < 12; i++, steps++) {
            const options = [{}, { size: i / 11, changes: 1 + i % 8 }, { target: { energy: i / 11, brightness: 1 - i / 11 }, pull: 1, locks: ["key", "tones"] }][(i + k) % 3];
            ({ state } = await ask("evolve", state, { seed: `${name}/${i}`, ...options }));
          }
        }
        const took = performance.now() - t, t1 = performance.now(), parts = ["melody", "pad", "bass", "pulse", "drums", "texture"];
        let phrases = 0;
        for (const [k, p] of presets.entries()) {
          const state = await compose.preset(p.name);
          for (const options of [{ index: k % 5, recordings: k % 2 === 0, parts }, ...(p.tune ? [0, 0.35, 0.7, 1] : []).map((fidelity, i) => ({ index: 3 * i, fidelity, density: 1 - fidelity }))]) {
            await ask("phrase", state, { seed: p.name, ...options }); phrases++;
          }
        }
        return [steps, took, phrases, performance.now() - t1]; }, its);
      const tape = await page.evaluate(() => tape), native = here(tape.map(([name, given, options]) => [name, given, options]));
      tape.forEach(([name, , options, answer], i) => assert.deepStrictEqual({ answer }, native[i], `${name} ${JSON.stringify(options)}`));
      return `${tape.length} of them, ${(took / steps).toFixed(1)} ms a step of Evolve, ${(long / phrases).toFixed(0)} ms a phrase`;
    },
    "the same hundred melody edits over the same tune, in the worker and here": async () => {
      const [start, took, bytes, generation] = await page.evaluate(async () => {
        const start = tape.length, t = performance.now();
        let s = await compose.preset("Mode Collapse");
        s.melody.line = true;
        Object.assign(s.evolve, { melody: 1, mix: "full" });
        for (let i = 0; i < 100; i++) {
          const { state, changes } = await ask("evolve", s, { seed: i });
          if (changes.length !== 1 || changes[0].path !== "melody.line") throw new Error("missed step " + i);
          s = state;
        }
        const took = performance.now() - t;
        await ask("tune", s);
        await ask("phrase", s, { seed: 1, fidelity: 1 });
        return [start, took, new TextEncoder().encode(JSON.stringify(s)).length, s.melody.line.generation];
      });
      assert.equal(generation, 100);
      const calls = await page.evaluate((i) => tape.slice(i), start), native = here(calls.map(([name, given, options]) => [name, given, options]));
      calls.forEach(([name, , , answer], i) => assert.deepStrictEqual({ answer }, native[i], name + " " + i));
      return `${(took / 100).toFixed(1)} ms an edit, ${bytes} bytes in the final state`;
    },
    "notes-1.js takes a phrase as it is": async () => {
      const [took, levels] = await page.evaluate(async (url) => {
        const { render } = await import(url), parts = ["melody", "pad", "bass", "pulse", "drums", "texture"], t = performance.now(), levels = [];
        for (const { name } of compose.presets) await render((await compose.phrase(await compose.preset(name), { seed: 1, index: 1, parts, recordings: false })).events, { duration: 0.01 });
        const took = performance.now() - t;
        for (const recordings of [true, false]) {  // and one is heard, all through
          const { events, duration, voices } = await compose.phrase(await compose.preset("Cognitive Surrender"), { seed: 1, parts, recordings });
          const sound = (await render(events, { duration })).getChannelData(0), n = sound.length / 16 | 0;
          const rms = Array.from({ length: 16 }, (_, i) => Math.sqrt(sound.subarray(i * n, (i + 1) * n).reduce((a, x) => a + x * x, 0) / n));
          levels.push([Math.min(...rms), Math.max(...rms), sound.reduce((a, x) => Math.max(a, Math.abs(x)), 0), voices.join()]);
        }
        return [took, levels]; }, `${ours.url}notes-1.js`);
      for (const [least, most, peak] of levels) assert(least > 0.01 && most < 0.4 && peak < 1, levels.join(" / "));
      assert.deepEqual(levels.map((l) => l[3]), ["Banjo,Acoustic guitar,Dobro,Upright", ""]);
      return `${(took / 1000).toFixed(1)} s for all 40; one: ${levels.map((l) => l.slice(0, 3).map((x) => x.toFixed(2)).join(" to ")).join(", ")}`;
    },
    "calls made at once each get their own answer": async () => {
      const [alone, together] = await page.evaluate(async () => {
        const s = await compose.preset("Techno"), seeds = [...Array(20).keys()], alone = [];
        for (const seed of seeds) alone.push(await compose.evolve(s, { seed }));
        return [alone, await Promise.all(seeds.map((seed) => compose.evolve(s, { seed })))]; });
      assert.deepStrictEqual(together, alone);
    },
    "what makes no sense is refused in words": async () => {
      const r = await page.evaluate(async () => { const s = await compose.preset("Dawn");
        return Promise.all([compose.preset("Kazoo"), compose.preset(), compose.position(), compose.evolve(s), compose.evolve(s, { seed: NaN }), compose.evolve(s, { seed: 1, size: 0.1 / 0 }),
          compose.evolve(s, { seed: 1, target: [0.1, 0.2] }), compose.evolve({ ...s, key: "H" }, { seed: 1 }),
          compose.phrase(s), compose.phrase(s, { seed: 1, fidelity: 0.5 }), compose.phrase(s, { seed: 1, parts: ["kazoo"] })].map(refusal)); });
      const words = [/no preset "Kazoo"/, /no preset null/, /a state is an object/, /needs a seed/, /a number or a string/, /size is a number/, /\{ energy, brightness \}/, /unknown key 'H'/,
        /needs a seed/, /a line that plays a tune/, /no part "kazoo"/];
      r.forEach((e, i) => { assert.match(e, /^Error: /); assert.match(e, words[i]); });
    },
    "when it cannot be fetched the call says so, and the next one tries again": async () => {
      const fresh = await open(await b.newContext()), before = said.length;
      for (const cut of [/worker\.js/, /pyodide\.mjs/, /asm\.mjs/, /\.wasm/, /stdlib/, /lock\.json/, /ambient\.zip/]) {
        ours.cut = cut;
        const r = await fresh.evaluate(() => Promise.all([compose.preset("Dawn"), compose.load()].map(refusal)));
        for (const e of r) assert.match(e, /^Error: .+/, String(cut));
      }
      ours.cut = null;
      assert.equal(await fresh.evaluate(async () => (await compose.preset("Dawn")).key), "E");
      said.splice(before);  // the browser says what it could not fetch
      await fresh.close();
    },
    ...together(examples("README.md", /compose/).filter((code) => !/(perform|ensemble)-1\.js/.test(code)).map((code, i) => [`the README's example ${i + 1} runs`, async () => {
      const its = await open(await b.newContext()), from = `import * as compose from "https://modecollapse.ragesoss.com/compose-1.js";\n`;
      const r = await example(its, code.includes("import ") ? code : from + code, ours.url);
      await its.close();
      assert.equal(r, "ran");
    }])),
    "nothing was said, missing, or asked of another site": async () => {
      assert.deepEqual(said, []); assert.deepEqual(ours.missing, []);
      assert.deepEqual(asked.filter((u) => ![ours.origin, other.origin, "blob:"].some((o) => u.startsWith(o))), []);
    },
  }, 40);
  await b.close(); ours.close(); other.close();
  console.log(`${which}: ${failed ? `${failed} failed` : "all passed"}`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log("FAIL", e.message.slice(0, 1500)); process.exit(1); });
