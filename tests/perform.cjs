// Performances to compare (web/perform.js), as another site's page would use them:  node tests/perform.cjs [chromium|webkit]
// What is answered in the browser is compared with what Python answers here, and what is said to differ with the samples.
const path = require("path"), { serve, site, browser, here, few, together, examples, example, run, assert } = require("./site.cjs");

(async () => {
  const which = process.argv[2] || "chromium", ours = await site(), b = await browser(which);
  const other = await serve((q, r) => { r.writeHead(200, { "Content-Type": "text/html" }); r.end("<!DOCTYPE html><title>Another site</title>"); });
  const said = [], asked = [];
  const open = async () => {
    const page = await (await b.newContext()).newPage();
    page.on("console", (m) => said.push(`${m.type()} ${m.text()}`));
    page.on("pageerror", (e) => said.push(`error ${e.message}`));
    page.on("request", (r) => asked.push(r.url()));
    await page.goto(other.origin);
    await page.evaluate(async (url) => {
      const [P, C, T] = await Promise.all(["perform-1.js", "compose-1.js", "tunes-1.js"].map((name) => import(url + name)));
      Object.assign(window, { P, C, T, one: null, refusal: (call) => call.then(() => "answered", (e) => `${e.constructor.name}: ${e.message}`) });
    }, ours.url);
    return page;
  };
  const page = await open();

  // What the documents show, each in a page of its own
  const shown = ["README.md", "performances.md", "tunes.md"].flatMap((doc) => examples(doc, /(perform|tunes)-1\.js/).map((code, i) => [doc, i, code]));
  const runs = async (code) => { const its = await open(), r = await example(its, code, ours.url).catch((e) => `FAULT ${e.message}`); await its.close(); return r; };

  const failed = await run({
    "nothing more than the code is fetched before the first call": async () => {
      const got = asked.filter((u) => u.startsWith(ours.origin)).map((u) => path.basename(u));
      assert.deepEqual([...new Set(got)].sort(), ["boot.js", "compose-1.js", "compose.js", "composer.js", "curves.js", "notes.js", "perform-1.js", "perform.js", "presets.js", "tunes-1.js", "tunes.js", "voices.js"]);
      const [composer, renderer, same] = await page.evaluate(() => [P.version, P.renderer, P.version === C.version && P.version === T.version]);
      assert(same && /^[0-9a-f]{12}$/.test(composer) && /^[0-9a-f]{12}$/.test(renderer) && composer !== renderer);
    },
    "every answer is the one Python gives here": async () => {
      const its = few(await page.evaluate(() => C.presets.map((p) => p.name)), 14);
      const [tape, took, n] = await page.evaluate(async (its) => {
        const tape = [], took = {};
        const ask = async (name, given, options) => {
          const t = performance.now(), answer = await (name === "perform" || name === "vary" ? P[name](given[0], options) : P[name](...given));
          (took[name] ||= []).push(performance.now() - t); tape.push([[name, given, options || {}], JSON.stringify(answer)]); return answer;
        };
        for (const [k, name] of its.entries()) {
          const timing = [undefined, { tempo: [[0, 90], [4, 90.123456789]], phrases: { slowing: 0.2 }, musicians: { all: { drift: 0.02, jitter: 0.01, touch: 2, hesitate: 0.05, miss: 0.05 } } }, undefined,
            { rubato: 0.05, seed: k, pauses: [{ before: 3, seconds: 1 / 3 }], musicians: { all: { behind: [[0, 0.01], [7, 0.1 / 3]], pace: [[0, 1], [8, 0.95]], swell: 3 } } }][k % 4];
          const articulation = [undefined, { vibrato: { depth: [0.1, 1 / 3], least: 0.2 }, slide: { leaves: [-0.2, -0.1], path: "early" }, hammer: 0.2, off: 7 }][+(k % 5 < 2)];
          const state = await C.preset(name), p = await ask("perform", [state], { seed: k, phrases: 2, recordings: k % 2 === 0, timing, articulation });
          const c = p.composition, note = p.notes[7 * k % p.notes.length], bar = c.bars[1].id, d = p.decisions.filter((d) => !d.id.endsWith(":choice"))[3 * k % 11];
          const kinds = [{ omit: note.id }, { change: note.id, gain: 0.1 }, { repeat: bar }, { omit: bar }, { change: c.chords.at(-1).id, to: "Dm" }, { insert: { beats: 1 }, at: 3 },
            { branch: 5, seed: 9 }, { change: note.id, late: 0.02 }, { timing: { pace: 0.9, seed: 3 } }, { articulation: { slideIn: { speed: 1 / 0.07 }, vibrato: 0.1 } }, ...(d ? [{ decide: d.id, seed: 3 }] : []), { change: note.part, voice: p.musicians[note.part].voice }];
          const q = await ask("vary", [p], { interventions: [kinds[k % kinds.length], [{ insert: { beats: 2 }, at: 2 }, { change: "chord:0", to: "G7" }][k % 2]], propagate: k % 3 === 0 });
          await ask("compare", [p, q]); await ask("trace", [q, k % 2 ? null : q.notes[0].id]);
        }
        return [JSON.stringify(tape), Object.entries(took).map(([k, x]) => `${k} ${(x.reduce((a, y) => a + y) / x.length).toFixed(0)} ms`).join(", "), tape.length]; }, its);
      const calls = JSON.parse(tape), native = here(calls.map(([call]) => call));
      calls.forEach(([call, answer], i) => { if (answer !== JSON.stringify(native[i].answer)) assert.deepStrictEqual({ answer: JSON.parse(answer) }, native[i], JSON.stringify(call).slice(0, 80)); });
      return `${n} of them: ${took}`;
    },
    "tunes of others' are played as Python plays them here": async () => {
      const tape = await page.evaluate(async () => {
        const N = Array.from({ length: 40 }, (_, i) => [i * 2 / 3, 2 / 3, 60 + (i * 7) % 13]), out = [];
        const moves = [{ fill: 0.5, ornament: { "slide-in": 0.3, double: 0.4 } }, { approach: { chromatic: 1 }, "walk-up": 0 }, { free: 0.3, lick: 1, passing: 0.9 }];
        const tunes = [{ key: "Am", notes: N }, { key: "Bb", chords: "Bb | Gm7 | Cm7 F7 | Bb/D" }, { key: "D", bars: [4, 4, 3, 5, 4, 4, 4], tempo: 210.5, notes: [[-0.5, 0.5, 61], ...N], phrases: [3, 4], chords: "D | G | A | D | G A | % | D" },
          { key: "G", metre: 3, form: "AAB", sections: { A: { notes: [[-1, 1, 62], [0, 2, 67], [2, 1, 71]], endings: [{ notes: [[0, 3, 69]] }, { bars: [3, 2], notes: [[0, 5, 67]] }] }, B: { notes: [[0, 3, 74], [3, 3, 72]] } } }, { notes: N }];
        for (const [k, tune] of tunes.entries()) {
          const keep = async (name, given, options = {}) => { const answer = await (name === "inspect" ? T : P)[name](...given, options).catch((e) => ({ error: e.message })); out.push([[name, given, options], JSON.stringify(answer)]); return answer; };
          await keep("inspect", [tune]);
          const p = await keep("perform", [await C.preset(["Cognitive Surrender", "Solventless Hop", "Dawn"][k % 3])], { seed: k, tune, phrases: 5, musicians: { melody: ["Fiddle", "Dobro"][k % 2] }, ...(k % 2 ? { key: "E", range: [50, 80] } : { moves: moves[k % 3] }) });
          if (!p.error) await keep("vary", [p], { interventions: [{ change: "melody", voice: "Banjo" }, { omit: p.composition.bars[2].id }, { moves: moves[(k + 1) % 3] }, { branch: 7, seed: 2 }], propagate: true });
        }
        return JSON.stringify(out); });
      const calls = JSON.parse(tape), native = here(calls.map(([[name, given, options]]) => [name, given, options]));
      calls.forEach(([call, answer], i) => { if (answer !== JSON.stringify(native[i].answer ?? native[i])) assert.deepStrictEqual(JSON.parse(answer), native[i].answer ?? native[i], JSON.stringify(call).slice(0, 80)); });
      assert.equal(calls.filter(([, answer]) => answer.startsWith('{"error"')).length, 2);
      return `${calls.length} of them`;
    },
    "a tune is altered as Python alters it here, and measured": async () => {
      const [tape, took] = await page.evaluate(async () => {
        const N = Array.from({ length: 40 }, (_, i) => [i * 2 / 3, 2 / 3, 60 + (i * 7) % 13]), out = [], took = [];
        const slid = await C.tune(await C.preset("Cognitive Surrender")), step = (i) => slid.notes[i].midi - slid.notes[i - 1]?.midi;
        slid.notes.forEach((n, i) => { if (i % 5 === 0 && step(i) >= 1 && step(i) <= 4) n.how = "hammer"; else if (i % 3 === 0 && step(i) && Math.abs(step(i)) <= 5) n.how = "slide"; });
        const tunes = [slid, await C.tune(await C.preset("Mode Collapse")), { key: "D", bars: [4, 4, 3, 5, 4, 4, 4], notes: [[-0.5, 0.5, 61], ...N], phrases: [3, 4], chords: "D | G | A | D | G A | % | D" }, { key: "C", chords: "C" }];
        const ways = [{}, { contour: 0.5, rhythm: 0.6, keep: ["strong"] }, { intervals: 1, arrivals: 1, ornaments: 0.5, keep: ["rhythm"] }, { chords: 0.7, keep: "melody" }, { chords: 0.5, contour: 1, strong: 0.35 }, { contour: 2 }];
        for (const [k, tune] of tunes.entries()) for (const [i, way] of ways.entries()) {
          const keep = async (name, given, options = {}) => { const answer = await T[name](...given, options).catch((e) => ({ error: e.message })); out.push([[name, given, options], JSON.stringify(answer)]); return answer; };
          const t = performance.now(), other = await keep("alter", [tune], { seed: k + 7, ...way });
          took.push(performance.now() - t);
          if (other.error) continue;
          await keep("likeness", [tune, other]);
          if (i % 2) await keep("likeness", [other, await P.perform(await C.preset("Cognitive Surrender"), { seed: 3, tune: other, fidelity: 0.5, phrases: 9 })], { time: 1 });
        }
        return [JSON.stringify(out), took.reduce((a, x) => a + x) / took.length]; });
      const calls = JSON.parse(tape), native = here(calls.map(([call]) => call));
      calls.forEach(([call, answer], i) => { if (answer !== JSON.stringify(native[i].answer ?? native[i])) assert.deepStrictEqual(JSON.parse(answer), native[i].answer ?? native[i], JSON.stringify(call).slice(0, 80)); });
      assert.equal(calls.filter(([, answer]) => answer.startsWith('{"error"')).length, 11);  // no melody, no ornaments, a dose of 2
      return `${calls.length} of them, ${took.toFixed(0)} ms to alter one`;
    },
    "all forty melody edits, weighted choices, refusals and inverses agree with native Python": async () => {
      const cases = JSON.parse(require("child_process").execFileSync("python3", ["-B", path.join(__dirname, "mutation_cases.py")]));
      const [tape, names, ms] = await page.evaluate(async (cases) => {
        const out = [], names = [], took = [];
        const keep = async (name, given, options) => {
          const start = performance.now(), answer = await T[name](...given, ...(options ? [options] : []));
          if (name === "mutate") took.push(performance.now() - start);
          out.push([[name, given, options || {}], answer]);
          return answer;
        };
        const choices = await keep("mutations", []);
        for (const [tune, ask, weighted, refused] of cases) {
          const { tune: child, edit } = await keep("mutate", [tune], ask);
          const either = await keep("mutate", [tune], weighted), no = await keep("mutate", [tune], refused);
          if (!edit || either.edit?.move !== ask.move || no.edit || !no.reason) throw new Error(ask.move);
          names.push(edit.move);
          await keep("applyEdit", [tune, JSON.parse(JSON.stringify(edit))]);
          await keep("applyEdit", [child, await keep("invertEdit", [edit])]);
        }
        const tune = cases.find(([, o]) => o.move === "resemble")[0];
        const one = await keep("mutate", [tune], { seed: 3, move: "diatonic", site: { ids: ["1"] }, repeats: "spread" });
        await keep("spread", [one.tune, one.edit.later]);
        const chain = await C.tune(await C.preset("Perplexity Waltz"));
        let current = chain;
        for (let seed = 1; seed <= 6; seed++) {
          const other = await keep("mutate", [current], { original: chain, seed, mix: "full", attachment: 0.6 });
          if (!other.edit) throw new Error(other.reason);
          current = other.tune;
        }
        return [JSON.stringify(out), [names, choices.map((x) => x.name)], took.slice(-6).reduce((a, b) => a + b) / 6];
      }, cases);
      assert.equal(names[0].length, 40);
      assert.deepStrictEqual(...names);
      const calls = JSON.parse(tape), native = here(calls.map(([call]) => call));
      calls.forEach(([call, answer], i) => assert.deepStrictEqual(answer, native[i].answer, JSON.stringify(call).slice(0, 80)));
      return `${calls.length} calls, ${ms.toFixed(0)} ms per waltz edit`;
    },
    "the same performance is the same samples, and its parts are the mix": async () => {
      const r = await page.evaluate(async () => {
        window.one = await P.perform(await C.preset("Solventless Hop"), { seed: 42, phrases: 2, recordings: false });
        const t = performance.now(), a = await P.render(one, { stems: true }), took = (performance.now() - t) / 1000;
        const b = await P.render(JSON.parse(JSON.stringify(one)), { stems: { band: ["bass", "pad"], lead: "melody" } });
        window.its = a.mix;
        let off = 0, apart = 0;
        for (const side of [0, 1]) {
          const [mix, melody, pad, bass] = [a.mix, a.stems.melody, a.stems.pad, a.stems.bass].map((x) => x.getChannelData(side)), band = b.stems.band.getChannelData(side);
          for (let i = 0; i < mix.length; i++) { off += Math.fround(Math.fround(melody[i] + pad[i]) + bass[i]) !== mix[i]; apart += Math.fround(pad[i] + bass[i]) !== band[i]; }
        }
        const peak = a.mix.getChannelData(0).reduce((m, x) => Math.max(m, Math.abs(x)), 0);
        return { off, apart, peak, same: P.differing(a, b), lead: P.differing(a.stems.melody, b.stems.lead).samples, names: Object.keys(a.stems), of: [a.renderer === P.renderer, a.sampleRate, a.duration >= one.duration], took }; });
      assert.deepEqual([r.off, r.apart, r.lead, r.same], [0, 0, 0, { samples: 0, first: null, last: null, sound: [] }]);
      assert.deepEqual([r.names, r.of], [["melody", "pad", "bass"], [true, 48000, true]]);
      assert(r.peak > 0.1 && r.peak < 1, String(r.peak));
      return `${r.took.toFixed(1)} s`;
    },
    "only the samples that it says are different": async () => {
      const r = await page.evaluate(async () => {
        const d = one.decisions.find((d) => d.outcome === "slide-in"), out = [];
        const kinds = { note: { change: "melody:8", midi: 62 }, omitted: { omit: "bass:8" }, "put in": { insert: { part: "melody", midi: 64, beat: 4.25, beats: 0.25 } }, decision: { decide: d.id, as: false },
          chord: { change: "chord:8", to: "Dm" }, later: { change: "melody:12", beat: 12.25 }, louder: { change: one.notes.find((n) => n.part === "pad").id, gain: 0.3 }, branch: { branch: 16, seed: 2 }, late: { change: "melody:8", late: 0.05 }, behind: { timing: { musicians: { bass: { behind: 0.03 } } } }, "a beat more": { insert: { beats: 1 }, at: 24 } };
        for (const [what, interventions] of Object.entries(kinds)) {
          const two = await P.vary(one, { interventions }), { sound, first, notes } = await P.compare(one, two), heard = P.differing(its, await P.render(two, { duration: its.duration }));
          const stray = heard.sound.filter(([x, y]) => !sound.some(([u, v]) => x >= u - 2e-5 && y <= v + 0.003));  // (a note lasts a whole number of blocks)
          out.push([what, stray, heard.first / 48000 - first.start, heard.samples, notes.changed.length + notes.added.length + notes.gone.length]);
        }
        return out; });
      for (const [what, stray, late, samples] of r) assert(!stray.length && late > -2e-5 && late < 0.004 && samples > 500, `${what}: ${JSON.stringify([stray, late, samples])}`);
      return r.map(([what, , , samples, notes]) => `${what} ${notes} notes ${samples} samples`).join(", ");
    },
    "what the hands do is heard from where it says": async () => {
      const r = await page.evaluate(async (every) => {
        const out = [], all = { vibrato: 0.2, slide: { leaves: -0.15 } }, line = await C.preset("Big Sciota");
        line.melody.style = "Phrases";  // made up over its chords, with more slides in it than the tune has
        for (const [by, recordings, voices] of [["recorded", true, {}], ["model", false, {}], ["strings", true, { Dobro: "Dobro (string)" }]]) {
          const p = await P.perform(line, { seed: 5, phrases: 4, parts: ["melody"], articulation: all, recordings }), its = (await P.render(p, { voices })).mix;
          const slid = p.gestures.find((g) => g.notes.length > 1), long = p.gestures.find((g) => g.until - g.at > 1 && g.notes[0].fret), at = long.at;
          const kinds = { path: [{ change: slid.notes[1].id, slide: { leaves: -0.15, path: "late" } }, slid.notes[1].at - 0.15], louder: [{ change: long.id, level: [[0.5, 0], [0.7, -9]] }, at + 0.5], again: [{ change: long.id, again: 0.5 }, at + 0.49],
            bent: [{ change: long.id, off: [[0.3, 0], [0.4, 30]] }, at + 0.3], damped: [{ change: long.id, rings: 0.6 }, at + 0.6], shaken: [{ change: long.id, vibrato: 0.4 }, at + 0.15], "all otherwise": [{ articulation: { vibrato: null, damp: 0.1 } }, null],
            ...(by === "strings" ? { picked: [{ change: long.id, pick: 0.4 }, at] } : {}) };
          for (const [what, [interventions, from]] of Object.entries(kinds)) {
            if (!every && !{ recorded: ["path", "louder", "bent", "all otherwise"], model: ["path"], strings: ["picked"] }[by].includes(what)) continue;
            const two = await P.vary(p, { interventions }), { sound, first } = await P.compare(p, two, { voices }), heard = P.differing(its, await P.render(two, { duration: its.duration, voices }));
            const stray = heard.sound.filter(([x, y]) => !sound.some(([u, v]) => x >= u - 3e-5 && y <= v + 0.003));
            out.push([`${what} ${by}`, stray, heard.first / 48000 - first.start, heard.samples, from === null ? 0 : first.start - from]);
          }
        }
        return out; }, !!process.env.EVERY);
      // (a vibrato grows from nothing, and the model's string takes its pitch in small steps: that is when it can be heard a little later)
      for (const [what, stray, late, samples, off] of r) assert(!stray.length && late > -3e-5 && late < 0.05 && samples > 500 && Math.abs(off) < 0.004, `${what}: ${JSON.stringify([stray, late, samples, off])}`);
      return `${r.length} of them, at most ${Math.max(...r.map((x) => 1000 * x[2])).toFixed(0)} ms after it says`;
    },
    "where two sounds differ is counted by the sample": async () => {
      const r = await page.evaluate(() => {
        const sound = (n, ...at) => { const x = new AudioBuffer({ length: n, numberOfChannels: 2, sampleRate: 48000 }); for (const [i, side] of at) x.getChannelData(side)[i] = 1e-9; return x; };
        const faults = [() => P.differing(sound(9), new AudioBuffer({ length: 9, numberOfChannels: 2, sampleRate: 44100 }))].map((f) => { try { return f(); } catch (e) { return e.message; } });
        return [P.differing(sound(4800), sound(4800, [10, 0], [12, 1], [2000, 1])), P.differing(sound(4800), sound(4800, [10, 0], [12, 1]), { gap: 0 }), P.differing(sound(100), sound(4800)), P.differing(sound(100), sound(4800, [4799, 0])), faults]; });
      assert.deepEqual(r[0], { samples: 3, first: 10, last: 2000, sound: [[10 / 48000, 13 / 48000], [2000 / 48000, 2001 / 48000]] });
      assert.deepEqual(r[1].sound.length, 2);
      assert.deepEqual([r[2].samples, r[3].first, r[4]], [0, 4799, ["the sounds have different sample rates: 48000 and 44100"]]);
    },
    "the recorded instruments play, and others can play their notes": async () => {
      const r = await page.evaluate(async () => {
        const p = await P.perform(await C.preset("Cognitive Surrender"), { seed: 1, phrases: 1, parts: ["melody", "bass"] });
        const [a, b] = [await P.render(p), await P.render(p, { voices: { Dobro: "Dobro (model)" } })], c = await P.render(p, { stems: true, voices: { Dobro: "Dobro (model)" } });
        return [p.voices, P.differing(a, b).samples / a.mix.length, P.differing(b, c).samples, await refusal(P.render(p, { voices: { Dobro: "Kazoo" } })), await refusal(P.render(p, { stems: { all: ["kazoo"] } }))]; });
      assert.deepEqual([r[0], r[2]], [["Dobro", "Upright"], 0]); assert(r[1] > 0.5); assert.match(r[3], /no voice "Kazoo"/); assert.match(r[4], /the stem all has no part "kazoo"/);
    },
    "what makes no sense is refused in words": async () => {
      const r = await page.evaluate(async () => Promise.all([P.perform(await C.preset("Dawn")), P.perform({ key: "H" }, { seed: 1 }), P.vary(one, { interventions: { change: "melody:8.1", midi: 60 } }), P.vary(one), P.vary({}, { interventions: [] }),
        P.compare(one), P.trace(one, "melody:999")].map(refusal)));
      const words = [/needs a seed/, /unknown key 'H'/, /there is no note melody:8\.1 in this performance: near it are/, /needs interventions/, /a performance is an object/, /a performance is an object/, /there is no melody:999/];
      r.forEach((e, i) => { assert.match(e, /^Error: /); assert.match(e, words[i]); });
    },
    ...together(shown.map(([doc, i, code]) => [`${doc}: example ${i + 1} runs`, async () => assert.equal(await runs(code), "ran")])),
    "nothing was said, missing, or asked of another site": async () => {
      assert.deepEqual(said, []); assert.deepEqual(ours.missing, []);
      assert.deepEqual(asked.filter((u) => ![ours.origin, other.origin, "blob:"].some((o) => u.startsWith(o))), []);
    },
  }, 40);
  await b.close(); ours.close(); other.close();
  console.log(`${which}: ${failed ? `${failed} failed` : "all passed"}`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log("FAIL", e.message.slice(0, 1500)); process.exit(1); });
