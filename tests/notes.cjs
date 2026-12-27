// Single notes (web/notes.js), as another site's page would use them:  node tests/notes.cjs [chromium|webkit]
const fs = require("fs"), path = require("path"), { execFileSync } = require("child_process"), { serve, site, browser, run, assert } = require("./site.cjs");

(async () => {
  const which = process.argv[2] || "chromium", ours = await site(), b = await browser(which);
  // the other site's page: it opens the voices by itself, before anyone has tapped, and tapes what they play
  const other = await serve((q, r) => { r.writeHead(200, { "Content-Type": "text/html" }); r.end(`<!DOCTYPE html><button>Play</button><script type="module">
    import { open } from "${ours.url}notes-1.js";
    try {
      const context = window.context = new AudioContext({ sampleRate: 48000 }), began = performance.now();
      window.before = context.state;
      const synth = await open(context, { voices: ["Dobro"] });
      window.took = performance.now() - began;
      window.after = context.state;
      await context.audioWorklet.addModule("data:text/javascript," + encodeURIComponent(\`registerProcessor("tape", class extends AudioWorkletProcessor {
        process([i]) { // the clock there can stand still for a block or two, and is then right again
          this.at = Math.max(currentFrame, (this.at ?? -128) + 128);
          this.port.postMessage([this.at, (i[0] || new Float32Array(128)).slice(), (i[1] || new Float32Array(128)).slice()]); return true; } })\`));
      const node = new AudioWorkletNode(context, "tape"), tape = [];
      node.port.onmessage = ({ data }) => tape.push(data);
      synth.output.connect(node).connect(context.destination);
      // what sounded from a frame of the context's on
      window.cut = (frame, length, side = 0) => { const out = new Float32Array(length); for (const t of tape) { const o = t[0] - frame; if (o > -128 && o < length) for (let i = 0; i < 128; i++) if (o + i >= 0 && o + i < length) out[o + i] = t[1 + side][i]; } return out; };
      // how far that is from what should have, by the blocks there are: a browser may leave some out as a context goes on
      window.apart = (frame, want) => { let worst = 0, blocks = 0; for (const [at, sound] of tape) { const o = at - frame; if (o < 0 || o + 128 > want.length) continue; blocks++; for (let i = 0; i < 128; i++) worst = Math.max(worst, Math.abs(sound[i] - want[o + i])); } return [worst, blocks * 128 / want.length]; };
      window.synth = synth;
    } catch (e) { window.fault = e.message; }
  </script>`); });
  const page = await b.newPage(), said = [];
  page.on("console", (m) => said.push(`${m.type()} ${m.text()}`));
  page.on("pageerror", (e) => said.push(`error ${e.message}`));
  await page.goto(other.origin);

  const failed = await run({
    "opened before a tap: it waits, and says nothing": async () => {
      // by the page's own script: what a test runs in the page counts as a tap
      await page.waitForFunction(() => window.synth || window.fault, null, { timeout: 12000 });
      assert.equal(await page.evaluate(() => window.fault), undefined);
      await page.waitForTimeout(2300);
      assert.deepEqual(said, []);
      const [took, before, after] = await page.evaluate(() => [window.took, window.before, window.after]);
      if (which === "chromium") assert.deepEqual([before, after], ["suspended", "suspended"]);
      return `ready in ${(took / 1000).toFixed(1)} s, the context ${before}, then ${after}`;
    },
    "a page of another site can import it": async () => {
      await page.evaluate(async (url) => {
        Object.assign(window, await import(url));
        window.same = (a, b, n = a.length) => { let d = 0; for (let i = 0; i < n; i++) d = Math.max(d, Math.abs(a[i] - b[i])); return d; };
        window.sides = (s) => [s.getChannelData(0), s.getChannelData(1)];
        window.peak = (x) => x.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
        window.first = (x) => x.findIndex((v) => v !== 0);
        window.last = (x) => x.findLastIndex((v) => v !== 0);
        window.company = [{ voice: "Warm", frequency: 196, start: 0, duration: 1.4 }, { voice: "Pluck", frequency: 392, start: 0.31, duration: 0.6 },
          { voice: "Rain", start: 0, duration: 1.2 }, { voice: "Choir", frequency: 233, start: 0.05, duration: 1.1 }];
        // notes whose numbers are long: some 150 of them fill the 32 KB in which Csound keeps what it has not read yet
        window.many = (count, seconds) => Array.from({ length: count }, (_, i) => ({ voice: ["Vibes", "Pluck", "Marimba", "Bell", "Organ"][i % 5],
          frequency: 220 * 2 ** (i * 7 % 36 / 12), start: Math.floor(i * 0.618034 % 1 * seconds * 48000) / 48000, duration: 0.08 + i % 7 / 97,
          gain: 0.05 + i % 11 / 371, pan: Math.sin(i), brightness: Math.abs(Math.cos(i)), motion: 0.31234567, seed: 1 + i }));
      }, ours.url + "notes-1.js");
    },
    "a string: which one, how it is tuned, where it is picked": async () => {
      const [r, refused] = await page.evaluate(async () => {
        const note = (more) => ({ voice: "Dobro (string)", frequency: 246.94, start: 0, duration: 1, gain: 0.5, ...more }), x = async (more) => (await render([note(more)])).getChannelData(0);
        const [plain, second, third, middle, slack, long] = await Promise.all([{}, { string: 2, open: 246.94 }, { string: 3 }, { pick: 0.5 }, { string: 1, open: 220 }, { duration: 2 }].map(x));
        const refused = await Promise.all([{ string: 7 }, { string: 1.5 }, { string: "2" }, { open: 0 }, { pick: 1 }].map((bad) => x(bad).catch((e) => e.message)));
        return [{ usual: same(plain, second), third: same(plain, third), middle: same(plain, middle), slack: same(plain, slack), longer: same(plain, long, 0.92 * 48000) }, refused];
      });
      assert.deepEqual([r.usual, r.longer], [0, 0]);  // left out: the highest string that has it, as a dobro is tuned
      assert(r.third > 0.01 && r.middle > 0.01 && r.slack > 0.01, JSON.stringify(r));
      assert.deepEqual(refused, ["a note's string is a number from 1 to 6, not 7", "a note's string is a whole number from 1 to 6, not 1.5", "a note's string is a number from 1 to 6, not 2",
        "a note's open is a number from 1 to 12000, not 0", "a note's pick is a number from 0.001 to 0.999, not 1"]);
    },
    "many renders at once, of recordings not yet fetched": async () => {
      const r = await page.evaluate(async () => { const n = { voice: "Banjo", frequency: 392, start: 0, duration: 0.5 };
        const all = await Promise.all(Array.from({ length: 12 }, (_, i) => render([i % 3 ? n : { ...n, voice: "Harmonica" }])));
        const x = all.map((s) => s.getChannelData(0)); return x.map((s, i) => [peak(s) > 0.02, same(s, x[i % 3 ? 1 : 0])]); });
      assert(r.every(([sounds, differs]) => sounds && differs === 0), JSON.stringify(r));
    },
    "every voice: the same note, later and in company, is the same samples": async () => {
      const found = await page.evaluate(async () => {
        const out = [], names = voices.map((v) => v.name), GAP = 1;
        // each voice's note alone in its second, on whole blocks; then all again, each moved by an odd number of frames,
        // with other notes sounding throughout; and those others alone
        const note = (voice, i, by) => ({ voice, frequency: 330, start: (i * GAP * 48000 + by) / 48000, duration: 0.6, gain: 0.5, pan: -0.4 });
        const long = Array.from({ length: Math.ceil(names.length * GAP / 1.3) }, (_, i) => company.map((n) => ({ ...n, start: n.start + 1.3 * i }))).flat();
        const duration = names.length * GAP + 2, by = (i) => 128 * (i % 5) + 1 + (i * 37) % 127;
        const [plain, mixed, others] = await Promise.all([render(names.map((v, i) => note(v, i, 0)), { duration }),
          render([...long, ...names.map((v, i) => note(v, i, by(i)))], { duration }), render(long, { duration })]);
        const [a, b, c] = [plain, mixed, others].map((s) => s.getChannelData(0));
        names.forEach((name, i) => {
          let worst = 0, top = 0, late = 0; const from = i * GAP * 48000;
          for (let k = 0; k < 0.6 * 48000; k++) { top = Math.max(top, Math.abs(a[from + k])); worst = Math.max(worst, Math.abs(b[from + by(i) + k] - c[from + by(i) + k] - a[from + k])); }
          for (let k = 0.6 * 48000; k < GAP * 48000; k++) late = Math.max(late, Math.abs(a[from + k]));
          out.push({ name, worst, top, late });
        });
        return out;
      });
      // the difference of two sums, each rounded to 24 bits
      const bad = found.filter((f) => f.worst > 5e-7 || f.top < 0.01 || f.late > 0);
      assert.deepEqual(bad, []);
      return `${found.length} voices, ${Math.max(...found.map((f) => f.worst)).toExponential(1)} at most`;
    },
    "every voice is the same samples as ever, in every browser": async () => {  // tests/notes.json: made anew with SAMPLES=new, when an instrument is meant to change
      const got = await page.evaluate(async () => {
        const T = Array.from({ length: 256 }, (_, i) => { for (let k = 0; k < 8; k++) i = i & 1 ? 0xedb88320 ^ (i >>> 1) : i >>> 1; return i; });
        const checksums = async (voices, more) => {
          const notes = voices.map((v, i) => ({ voice: v.name, frequency: 220, start: i, duration: 0.8, gain: 0.5, pan: 0.25, seed: 7, ...more }));
          const sound = (await render(notes, { duration: notes.length })).getChannelData(0);
          return Object.fromEntries(voices.map(({ name }, i) => [name, ~new Uint8Array(sound.buffer, 192000 * i, 192000).reduce((c, b) => T[(c ^ b) & 255] ^ (c >>> 8), -1) >>> 0]));
        };
        window.bending = voices.filter((v) => v.pitched && !/kick/i.test(v.name));
        return { plain: await checksums(voices), curved: await checksums(bending, { frequency: [[0, 220], [0.1, 220], [0.3, 329.6]], gain: [[0, 0.5], [0.5, 0.1]],
          brightness: [[0, 0.9], [0.6, 0.2]], vibrato: { depth: 0.4, rate: 6, from: 0.3, over: 0.2 } }) }; });
      const file = path.join(__dirname, "notes.json");
      if (process.env.SAMPLES === "new") fs.writeFileSync(file, `${JSON.stringify(got, null, 1)}\n`);
      assert.deepEqual(got, JSON.parse(fs.readFileSync(file, "utf8")));
    },
    "two renders are equal, sample for sample": async () => {
      assert.equal(await page.evaluate(async () => { const [a, b] = await Promise.all([render(company), render(company)]);
        return Math.max(same(...[a, b].map((s) => s.getChannelData(0))), same(...[a, b].map((s) => s.getChannelData(1)))); }), 0);
    },
    "a large score is the sum of its parts": async () => {
      // at a rate, so in a Csound, of its own: whether one that writes where it should not is caught at it depends on what
      // it did before. When messages did not end their lines, 1,200 notes and more always were.
      const r = await page.evaluate(async () => Promise.all([2000, 300].map(async (count) => {
        const notes = many(count, 3), groups = Array.from({ length: count / 100 }, (_, i) => notes.slice(100 * i, 100 * i + 100));
        const [all, ...parts] = (await Promise.all([notes, ...groups].map((n) => render(n, { duration: 3.3, sampleRate: 44100 })))).map((s) => s.getChannelData(0));
        return [count, same(all, all.map((_, k) => parts.reduce((sum, p) => sum + p[k], 0))), peak(all)]; })));
      for (const [count, differs, top] of r) { assert(top > 0.05); assert(differs < 1e-6, `${count} notes: ${differs} apart`); }
    },
    "twenty thousand notes: each is there, on its frame": async () => {
      const r = await page.evaluate(async () => {
        const APART = 480, x = (await render(Array.from({ length: 20000 }, (_, i) => ({ voice: "Hat", start: i * APART / 24000, duration: 0.016 })), { sampleRate: 24000 })).getChannelData(0);
        let differ = 0; for (let i = APART; i < x.length; i++) if (x[i] !== x[i % APART]) differ++;
        return [x.length / 24000, differ, peak(x.subarray(0, APART))]; });
      assert(r[0] > 399.9); assert.equal(r[1], 0); assert(r[2] > 0.01);
    },
    "a note and its mirror image are exactly equal, and a note on one side is silent on the other": async () => {
      const r = await page.evaluate(async () => {
        const n = { voice: "Bell", frequency: 443.7, start: 0.0123, duration: 0.9, gain: 0.158, pan: -0.86 };
        const [pair, one, hard] = await Promise.all([render([n, { ...n, pan: 0.86 }]), render([n]), render([{ ...n, pan: 1 }])]);
        const [l, r] = sides(one);
        return { pair: same(...sides(pair)), pan: peak(r) / peak(l), hard: sides(hard).map(peak) };
      });
      assert.equal(r.pair, 0); assert.equal(r.hard[0], 0); assert(r.hard[1] > 0.02);
      assert(Math.abs(r.pan - Math.tan(0.14 * Math.PI / 4)) < 1e-6, `balance ${r.pan}`);
    },
    "gain is exact": async () => {
      assert.equal(await page.evaluate(async () => { const n = { voice: "Vibes", frequency: 440, start: 0, duration: 0.5, gain: 0.25 };
        const [a, b] = await Promise.all([render([n]), render([{ ...n, gain: 0.5 }])]);
        return same(a.getChannelData(0).map((v) => 2 * v), b.getChannelData(0)); }), 0);
    },
    "a note follows its curves": async () => {
      const r = await page.evaluate(async () => {
        const n = { voice: "Sub", frequency: [[0, 200], [0.4, 200], [0.7, 300], [1, 250]], gain: [[0, 0.1], [0.5, 0.4], [0.5, 0.2], [1.8, 0]],
          vibrato: [{ depth: 0.5, rate: 5.5, from: 1.1, over: 0.3 }, { depth: 0.3, rate: 7, from: 0.05, until: 0.37 }], start: 0.0123, duration: 2, brightness: 0, attack: 0.001, release: 0.001 }, flat = { ...n, gain: 1 };
        const [x, y] = (await Promise.all([render([n]), render([flat])])).map((s) => s.getChannelData(0)), from = Math.round(0.0123 * 48000);
        // the sound against a sine that goes as the curve says: what is left is to stand still
        const turns = [0]; for (let i = 0; i < 1.9 * 48000; i++) turns.push(turns[i] + noteAt(n, (i + 0.5) / 48000).frequency / 48000);
        const left = (at, w = 960) => { let re = 0, im = 0; for (let i = 0; i < w; i++) { const k = at + i, h = 1 - Math.cos(2 * Math.PI * i / w), p = 2 * Math.PI * turns[k]; re += h * x[from + k] * Math.cos(p); im -= h * x[from + k] * Math.sin(p); } return Math.atan2(im, re); };
        const drift = []; for (let at = 960; at < 1.7 * 48000; at += 960) { const d = (left(at + 960) - left(at)) / (2 * Math.PI); drift.push(1200 * Math.log2(1 + (d - Math.round(d)) / 0.02 / noteAt(n, at / 48000 + 0.02).frequency)); }
        const loud = [0.1, 0.45, 0.6, 1.2].map((t) => { let a = 0, b = 0; for (let i = -240; i < 240; i++) { a += x[from + Math.round(t * 48000) + i] ** 2; b += y[from + Math.round(t * 48000) + i] ** 2; } return Math.sqrt(a / b) / noteAt(n, t).gain; });
        return [Math.max(...drift.map(Math.abs)), drift.reduce((a, b) => a + b) / drift.length, loud]; });
      assert(r[0] < 6 && Math.abs(r[1]) < 0.05, `cents off: ${r[0]} at most, ${r[1]} on average`);
      assert(r[2].every((x) => Math.abs(x - 1) < 0.002), `gains: ${r[2]}`);
      return `within ${r[0].toFixed(1)} cents, ${r[1].toFixed(3)} on average`;
    },
    "Python has the same curves": async () => {
      const notes = [{ frequency: [[0, 200], [0, 220], [0.3, 440.1], [0.3, 330], [1.7, 329.63]], gain: [[0.2, 0.1], [0.9, 1 / 3]], brightness: [[0, 0], [1, 1]] },
        { frequency: 440, vibrato: [{ depth: 0.4, rate: 5.37, from: 0.1, over: 0.33, until: 1.234 }, { depth: 1, rate: 3, from: 1.3 }] }, { frequency: [[0.4, 100], [0.8, 100]], vibrato: { depth: 2, rate: 0 } }];
      const code = `import json, sys; sys.path.insert(0, ${JSON.stringify(path.join(__dirname, ".."))}); from ambient.curves import note_at, values
print(json.dumps([[values(n), [note_at(n, k / 16) for k in range(40)]] for n in json.load(sys.stdin)]))`;
      const native = JSON.parse(execFileSync("python3", ["-c", code], { input: JSON.stringify(notes), encoding: "utf8" }));
      const got = await page.evaluate(async ([url, notes]) => { const { changes, points } = await import(url); const all = (n) => ["frequency", "gain", "brightness"].map((k) => points(n, k, k === "gain" ? 1 : 0.5, 0, 12000));
        return notes.map((n) => [changes(...all(n), n.vibrato), Array.from({ length: 40 }, (_, k) => noteAt(n, k / 16))]); }, [`${ours.url}${fs.readdirSync(path.join(__dirname, "..", "_site")).find((f) => f.startsWith("app-"))}/curves.js`, notes]);
      const close = (a, b) => (Array.isArray(a) ? a.length === b.length && a.every((x, i) => close(x, b[i])) : typeof a === "object" ? Object.keys(a).every((k) => close(a[k], b[k])) : Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a)));
      native.forEach((n, i) => assert(close(n, got[i]), JSON.stringify([n, got[i]]).slice(0, 900)));
    },
    "a note with curves is the same samples wherever it begins, and one that stays is a number": async () => {
      const r = await page.evaluate(async () => {
        const n = { frequency: [[0, 220], [0.2, 247], [0.2, 330], [0.5, 294]], gain: [[0.1, 0.3], [0.6, 0.1]], brightness: [[0, 1], [0.5, 0]], vibrato: { depth: 0.3, rate: 5 }, start: 0, duration: 0.7 };
        const out = [];
        for (const { name: voice } of bending) {
          const from = 128 * 70 + 77, [a, b] = (await Promise.all([{ ...n, voice }, { ...n, voice, start: from / 48000 }].map((m) => render([m])))).map((s) => s.getChannelData(0));
          if (same(a, b.subarray(from)) > 0 || peak(a) < 0.005) out.push(voice);
        }
        const m = { voice: "Dobro", frequency: 294, start: 0.01, duration: 0.5, gain: 0.4, brightness: 0.2 };
        const [p, q] = (await Promise.all([m, { ...m, frequency: [[0, 294], [1, 294]], gain: [[0, 0.7], [0, 0.4]], brightness: [[0.3, 0.2]], vibrato: { depth: 0, rate: 5 } }].map((m) => render([m])))).map((s) => s.getChannelData(0));
        return [out, same(p, q), bending.length]; });
      assert.deepEqual(r.slice(0, 2), [[], 0]);
      return `${r[2]} voices`;
    },
    "a note can have 900 points, also when it is played live beside others": async () => {
      const r = await page.evaluate(async () => {
        const course = Array.from({ length: 900 }, (_, i) => [i / 600 + 1e-7 * i, 440 * 2 ** (Math.sin(i / 25) / 12.345678)]), notes = Array.from({ length: 30 }, (_, i) => ({ voice: "Vibes", frequency: course.map(([t, hz]) => [t, hz * (1 + i / 30)]), start: 0, duration: 1.5, gain: 0.05 }));
        const [all, ...each] = (await Promise.all([notes, ...notes.map((n) => [n])].map((n) => render(n)))).map((s) => s.getChannelData(0));
        return [same(all, all.map((_, k) => each.reduce((sum, x) => sum + x[k], 0))), peak(all)]; });
      assert(r[0] < 1e-6, `${r[0]} apart`); assert(r[1] > 0.05);
    },
    "a note begins on its frame and is over at its end": async () => {
      const r = await page.evaluate(async () => Promise.all([0, 1, 127, 128, 12345].map(async (frame) => {
        // a sine: its first sample is 0, its second is not
        const x = (await render([{ voice: "Marimba", frequency: 500, start: frame / 48000, duration: 0.4 }], { duration: 1 })).getChannelData(0);
        return [frame, first(x) - frame, last(x) - frame]; })));
      for (const [frame, begins, ends] of r) { assert.equal(begins, 1, `asked for ${frame}, began ${begins} later`); assert(ends < 0.4 * 48000 && ends > 0.39 * 48000, `ends ${ends}`); }
    },
    "every voice: a note that ends sooner or later than it was meant to is the same until shortly before": async () => {
      const r = await page.evaluate(async () => {
        const slow = { Flute: 0.6, Strings: 0.4, Voice: 0.35, Lead: 0.3, Brass: 0.2, Harp: 0.15 }, note = { frequency: 220, attack: 0.05, release: 0.08, seed: 7, meant: 0.5 };
        const [short, long] = (await Promise.all([0.75, 1].map((duration) => render(voices.map((v, i) => ({ ...note, voice: v.name, start: 1.25 * i, duration })))))).map((s) => s.getChannelData(0));
        const out = voices.map(({ name }, i) => { const [a, b] = [short, long].map((x) => x.subarray(60000 * i, 60000 * (i + 1))), until = 35840 - (slow[name] ?? 0.1) * 48000;  // (it is a whole number of blocks long)
          return [name, same(a.subarray(0, until), b), peak(a) > 0.005, last(a) < 36128, last(b) < 48128]; }).filter(([, differs, ...fine]) => differs || fine.includes(false));
        const brass = { voice: "Brass", frequency: 330, start: 0, duration: 0.8 }, [plain, meant, other] = (await Promise.all([{}, { meant: 0.8 }, { meant: 2 }].map((more) => render([{ ...brass, ...more }])))).map((s) => s.getChannelData(0));
        return [out, same(plain, meant), same(plain, other), await render([{ ...brass, meant: 0 }]).catch((e) => e.message)]; });
      assert.deepEqual(r.slice(0, 2), [[], 0], JSON.stringify(r[0])); assert(r[2] > 0.001);
      assert.equal(r[3], "a note's meant is a number from 0.01 to 3600, not 0");
    },
    "the frequency asked for is the one that sounds": async () => {
      const r = await page.evaluate(async () => Promise.all([["Vibes", 441.3], ["Pluck", 880], ["Pluck", 82.4], ["Sub", 61.7], ["Dobro", 261.63], ["Acoustic guitar", 220]].map(async ([voice, hz]) => {
        const x = (await render([{ voice, frequency: hz, start: 0, duration: 1.2, motion: 0 }])).getChannelData(0), n = 9600;
        // how far the partial at hz gets ahead in 200 frames
        const at = (from) => { let re = 0, im = 0; for (let i = 0; i < n; i++) { const w = 0.5 - 0.5 * Math.cos(2 * Math.PI * i / n), p = 2 * Math.PI * hz * i / 48000; re += w * x[from + i] * Math.cos(p); im -= w * x[from + i] * Math.sin(p); } return Math.atan2(im, re); };
        let sum = 0, k = 0; for (let from = 4800; from + n + 200 < 28800; from += 200, k++) { let d = at(from + 200) - at(from) - 2 * Math.PI * hz * 200 / 48000; sum += d - 2 * Math.PI * Math.round(d / (2 * Math.PI)); }
        return [voice, hz, 1200 * Math.log2(1 + sum / k / (2 * Math.PI * 200 / 48000) / hz)]; })));
      for (const [voice, hz, cents] of r) assert(Math.abs(cents) < (/Dobro|guitar/.test(voice) ? 6 : 0.7), `${voice} at ${hz}: ${cents.toFixed(2)} cents off`);
      return r.map(([v, , c]) => `${v} ${c.toFixed(2)}`).join(", ") + " cents";
    },
    "what cannot be played is refused": async () => {
      const r = await page.evaluate(async () => { const n = { voice: "Vibes", frequency: 440, start: 0, duration: 1 };
        return Promise.all([{ voice: "Kazoo" }, { frequency: undefined }, { frequency: NaN }, { duration: undefined }, { pan: 2 }, { gain: "loud" }, { voice: "Fiddle (model)", frequency: 41 },
          { frequency: [] }, { frequency: [[0, 440], [1, 13000]] }, { frequency: [[0.5, 440], [0.2, 220]] }, { gain: [[0, 1], 2] }, { voice: "Kick", frequency: [[0, 50], [1, 60]] }, { voice: "Rain", vibrato: { depth: 1, rate: 5 } },
          { vibrato: { depth: 1 } }, { gain: Array.from({ length: 901 }, (_, i) => [i, i % 2]) }].map((o) =>
          render([{ ...n, ...o }]).then(() => "played", (e) => e.message))); });
      assert(r.every((m) => m !== "played"), r.join(" | "));
      assert(/no voice "Kazoo"/.test(r[0]) && /frequency/.test(r[1]), r.join(" | "));
    },
    "opened again, it is the same one, with the voices added": async () => {
      assert.deepEqual(await page.evaluate(async () => [await open(context) === synth, await open(context, { voices: ["Upright", "Dobro"] }) === synth, [...synth.has].sort()]), [true, true, ["dobro", "upright"]]);
    },
    "a note asked for before the tap sounds when it comes": async () => {
      await page.evaluate(() => { window.asked = Math.round(context.currentTime * 48000); synth.note({ voice: "Upright", frequency: 98, duration: 0.6, gain: 0.5 }); });
      await page.click("button"); await page.evaluate(() => context.resume());
      const r = await page.evaluate(async () => { await new Promise((r) => setTimeout(r, 900)); const y = (await render([{ voice: "Upright", frequency: 98, start: 0, duration: 0.6, gain: 0.5 }])).getChannelData(0);
        const all = cut(asked, 48000), from = first(all) - first(y); return [from / 48000, peak(y), same(all.slice(from, from + y.length), y)]; });
      assert(r[0] >= 0 && r[0] < 0.2, `began at ${r[0]}`); assert(r[1] > 0.05); assert.equal(r[2], 0);
    },
    "voices added while a note sounds leave it as it was": async () => {
      const differs = await page.evaluate(async () => { const n = { voice: "Organ", frequency: 220, start: context.currentTime + 0.1, duration: 2.5, gain: 0.4 }; synth.note(n);
        await new Promise((r) => setTimeout(r, 300)); await open(context, { voices: ["Banjo", "Fiddle"] }); const added = context.currentTime;
        await new Promise((r) => setTimeout(r, Math.max(0, n.start + 2.8 - context.currentTime) * 1000));
        const y = (await render([{ ...n, start: 0 }])).getChannelData(0); return [added < n.start + 2.5, same(cut(Math.round(n.start * 48000), y.length), y), peak(y)]; });
      assert(differs[0], "they took longer to come than the note lasted"); assert(differs[2] > 0.05); assert.equal(differs[1], 0);
    },
    "played live, a note is the samples it renders to, on its own frame": async () => {
      const r = await page.evaluate(async () => {
        const later = (s) => new Promise((r) => setTimeout(r, s * 1000)), out = [];
        const t = context.currentTime + 0.25, asked = [
          { voice: "Dobro", frequency: 293.7, start: t, duration: 0.5, gain: 0.5, pan: -1 }, { voice: "Vibes", frequency: 523.3, start: t + 0.0371, duration: 0.7, gain: 0.5, pan: 1 }];
        const given = synth.note(asked);
        await later(1.5);
        for (const [i, n] of asked.entries()) {
          const frame = Math.round(n.start * 48000), x = cut(frame, 0.75 * 48000, i), y = (await render([{ ...n, start: 0 }], { duration: 0.75 })).getChannelData(i);
          out.push([given[i] - frame / 48000, same(x, y), peak(x)]);
        }
        return out;
      });
      for (const [late, differs, top] of r) { assert(Math.abs(late) < 1e-9, `late ${late}`); assert(top > 0.05); assert.equal(differs, 0); }
    },
    "hundreds asked for at once, and not read before the context runs again, are the samples they render to": async () => {
      const r = await page.evaluate(async () => {
        const later = (s) => new Promise((r) => setTimeout(r, s * 1000)), notes = many(600, 1.5);
        await context.suspend();
        const from = Math.ceil((context.currentTime + 0.4) * 48000);
        synth.note(notes.map((n) => ({ ...n, start: (from + Math.round(n.start * 48000)) / 48000 })));
        await later(0.2); await context.resume();
        while (context.currentTime * 48000 < from + 1.9 * 48000) await later(0.05);
        const y = (await render(notes, { duration: 1.7 })).getChannelData(0); return [same(cut(from, y.length), y), peak(y)]; });
      assert(r[1] > 0.05); assert(r[0] < 1e-6, `${r[0]} apart`);
    },
    "what was asked for keeps its frames when the context is suspended and goes on, again and again": async () => {
      // Chrome often goes on for two to four blocks without its audio worklets. WebKit does not, and Playwright's, on Linux,
      // stops for good after a few of these, whatever plays
      if (which === "webkit") return "not tried here";
      const r = await page.evaluate(async () => {
        const later = (s) => new Promise((r) => setTimeout(r, s * 1000)), from = Math.ceil((context.currentTime + 0.1) * 48000);
        const notes = [{ voice: "Organ", frequency: 220, start: 0, duration: 2.2, gain: 0.3 }, ...many(40, 0.7).map((n) => ({ ...n, start: n.start + 1.2 }))];
        synth.note(notes.map((n) => ({ ...n, start: (from + Math.round(n.start * 48000)) / 48000 })));
        for (let i = 0; i < 10; i++) { await later(0.06); await context.suspend(); await later(0.03); await context.resume(); }
        const early = context.currentTime * 48000 < from + 1.2 * 48000;
        while (context.currentTime * 48000 < from + 2.6 * 48000) await later(0.05);
        const y = (await render(notes, { duration: 2.4 })).getChannelData(0); return [early, ...apart(from, y), peak(y)]; });
      assert(r[0], "the suspends were not over when the short notes began"); assert(r[2] > 0.95, `${r[2]} of it was heard`); assert(r[3] > 0.05); assert(r[1] < 1e-6, `${r[1]} apart`);
    },
    "notes asked for while the page makes nodes begin on their frames": async () => {
      // which holds up the clock on Chrome's audio thread, now and then, for a block or two
      const r = await page.evaluate(async () => {
        const later = (s) => new Promise((r) => setTimeout(r, s * 1000)), notes = [], from = Math.ceil((context.currentTime + 1.4) * 48000);
        for (const began = performance.now(); performance.now() - began < 1200 && notes.length < 150;) {
          for (let k = 0; k < 150; k++) { const g = new GainNode(context); g.connect(context.destination); g.disconnect(); }
          await later(0);
          const i = notes.push({ voice: "Marimba", frequency: 300 + 5 * notes.length, start: notes.length / 100, duration: 0.16, gain: 0.1 }) - 1;
          synth.note({ ...notes[i], start: (from + 480 * i) / 48000 });
        }
        while (context.currentTime * 48000 < from + 480 * notes.length + 0.4 * 48000) await later(0.05);
        const y = (await render(notes)).getChannelData(0); return [notes.length, ...apart(from, y), peak(y)]; });
      assert(r[0] > 20, `${r[0]} notes`); assert(r[2] > 0.95); assert(r[3] > 0.02); assert(r[1] < 1e-6, `${r[1]} apart`);
      return `${r[0]} notes`;
    },
    "with no start it begins at once, and stop() ends everything asked for": async () => {
      const r = await page.evaluate(async () => {
        const later = (s) => new Promise((r) => setTimeout(r, s * 1000));
        const now = context.currentTime, a = synth.note({ voice: "Organ", frequency: 220, duration: 5, attack: 0.01 }), b = synth.note({ voice: "Organ", frequency: 330, start: now + 0.6, duration: 1 });
        await later(0.4); const stopped = context.currentTime; synth.stop();
        const c = synth.note({ voice: "Vibes", frequency: 880, start: now + 0.8, duration: 0.3, gain: 0.5 });
        await later(0.9);
        const x = cut(Math.round(now * 48000), 1.2 * 48000);
        const level = (from, to) => peak(x.slice(Math.round((from - now) * 48000), Math.round((to - now) * 48000)));
        return { late: a - now, before: level(a + 0.1, stopped), after: level(stopped + 0.08, now + 0.79), next: level(c, c + 0.3) };
      });
      assert(r.late > 0 && r.late < 0.15, `began ${r.late} s after`); assert(r.before > 0.05); assert.equal(r.after, 0); assert(r.next > 0.05);
      return `${(1000 * r.late).toFixed(0)} ms from asking to its first sample`;
    },
    "a recorded voice that was not opened is refused": async () => {
      assert.match(await page.evaluate(() => { try { synth.note({ voice: "Harmonica", frequency: 440, duration: 1 }); return "played"; } catch (e) { return e.message; } }), /open\(context/);
    },
    "nothing was said or missing": async () => { assert.deepEqual(said, []); assert.deepEqual(ours.missing, []); },
  });
  await b.close(); ours.close(); other.close();
  console.log(`${which}: ${failed ? `${failed} failed` : "all passed"}`);
  process.exit(failed ? 1 : 0);
})().catch((e) => { console.log("FAIL", e.message.slice(0, 1500)); process.exit(1); });
