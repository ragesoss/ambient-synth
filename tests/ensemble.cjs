// Musicians who hear each other (web/ensemble.js), as another site's page would use them:  node tests/ensemble.cjs [chromium|webkit]
// What they do in the browser is compared with what they do in Python here.
const path = require("path"), { serve, site, browser, here, examples, example, run, assert } = require("./site.cjs");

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
      const [E, P, C] = await Promise.all(["ensemble-1.js", "perform-1.js", "compose-1.js"].map((name) => import(url + name)));
      Object.assign(window, { E, P, C, refusal: (call) => call.then(() => "answered", (e) => `${e.constructor.name}: ${e.message}`) });
    }, ours.url);
    return page;
  };
  const page = await open();
  const compared = (tape) => {
    const native = here(tape.map(([call]) => call));
    tape.forEach(([call, answer], i) => { if (JSON.stringify(answer) !== JSON.stringify(native[i].answer)) assert.deepStrictEqual({ answer }, native[i], JSON.stringify(call).slice(0, 80)); });
  };
  // Each with a mishap of its own, and all that there is to what they hear and do
  const MUSICIANS = [
    { melody: { waits: { bass: 2 }, follows: { pad: 0.2 } }, bass: { mishaps: [{ before: 16, pause: 0.8 }], follows: { melody: { phase: 0.3, tempo: 0.1 } } }, pad: { follows: { melody: { phase: 0.4, tempo: 0.3 } }, steady: 0.1 } },
    { melody: { mishaps: [{ before: 20, to: 8 }], unsteady: 0.02, follows: { all: { phase: 1 / 3, beyond: { seconds: 0.5, phase: 1 } } } }, band: { plays: ["pad", "bass"], follows: 0.3, hears: { latency: 0.05, jitter: 0.02, misses: 0.1, mishears: 0.1 }, waits: { most: 1, at: "bar" } } },
    { melody: { pace: 0.9 }, pad: { follows: { melody: { phase: 0.5, tempo: 0.2, allows: 0.03, sure: 0 } }, hears: { all: { latency: 0.03, place: true } }, reaction: 0.3, knows: { bass: 2 } }, bass: { follows: { pad: 0.7 }, begins: 0.5 } }];

  const failed = await run({
    "nothing more than the code is fetched before the first call": async () => {
      const got = asked.filter((u) => u.startsWith(ours.origin)).map((u) => path.basename(u));
      assert.deepEqual([...new Set(got)].sort(), ["boot.js", "compose-1.js", "compose.js", "composer.js", "curves.js", "ensemble-1.js", "ensemble.js", "notes.js", "perform-1.js", "perform.js", "presets.js", "voices.js"]);
      assert(await page.evaluate(() => E.version === P.version && E.version === C.version));
    },
    "musicians do here what they do in Python": async () => {
      const [tape, took] = await page.evaluate(async (MUSICIANS) => {
        const tape = [], took = [];
        const ask = async (name, given, options = {}) => { const answer = await (name === "ensemble" ? E : P)[name](...given, options); tape.push([[name, given, options], answer]); return answer; };
        window.plans = [];
        for (const [k, options] of [["Solventless Hop", {}], ["Cherokee Shuffle", { articulation: { vibrato: 0.2, slide: { leaves: -0.2 } }, timing: { tempo: [[0, 120], [16, 100]], musicians: { all: { jitter: 0.01, hesitate: 0.1 } } } }], ["Mode Collapse", { articulation: {} }]].entries()) {
          const plan = await P.perform(await C.preset(options[0]), { seed: k, phrases: 2, ...options[1] });
          plans.push(plan);
          let before = plan;
          for (const [i, musicians] of MUSICIANS.entries()) {
            const t = performance.now(), one = await ask("ensemble", [plan], { seed: i + 7, musicians, ...(i === 2 ? { until: 9 } : {}) });
            took.push(performance.now() - t);
            await ask("compare", [before, one]);
            await ask("trace", [one, i % 2 ? one.reactions.at(-1).id : one.notes[20 + k].id]);
            before = one;
          }
        }
        window.together = tape[0][1];
        return [tape, took.reduce((a, x) => a + x) / took.length]; }, MUSICIANS);
      compared(tape);
      return `${tape.length} of them, ${took.toFixed(0)} ms for one ensemble`;
    },
    "one of them plays with a page as it does with the others": async () => {
      const [tape, same, took, sizes] = await page.evaluate(async (musicians) => {
        const plan = plans[0], name = "melody", { bass, ...rest } = musicians, whole = await E.ensemble(plan, { seed: 7, musicians });
        const others = whole.notes.filter((n) => n.part !== name), own = whole.notes.filter((n) => n.part === name);
        const options = { seed: 7, plays: name, ...musicians[name] }, tape = [], notes = [], reactions = [], took = [];
        let player = await E.musician(plan, options), i = 0, number = 1;
        tape.push([["musician", [1, plan], options], { name: player.name, plays: player.plays, now: player.now, next: player.next, ended: player.ended }]);
        while (player.next !== null || i < others.length) {
          const until = player.now + 0.2 + 0.05 * (i % 7), heard = [];
          while (i < others.length && others[i].start <= until) heard.push(others[i++]);
          for (const one of heard.slice(1)) player.observe(one);
          player.observe(heard.slice(0, 1));
          const t = performance.now(), did = await player.advance(until);
          took.push(performance.now() - t);
          tape.push([["advance", [number, until, [...heard.slice(1), ...heard.slice(0, 1)]], {}], did]);
          notes.push(...did.notes); reactions.push(...did.reactions);
          if (took.length % 20 === 0) {  // and goes on from a snapshot
            const snapshot = await player.snapshot();
            tape.push([["snapshot", [number, []], {}], snapshot]);
            player = await E.musician(plan, { snapshot }); number += 1;
            tape.push([["musician", [number, plan], { snapshot }], { name: player.name, plays: player.plays, now: player.now, next: player.next, ended: player.ended }]);
          }
        }
        const record = await player.record();
        tape.push([["record", [number, []], {}], record]);
        const is = (a, b) => JSON.stringify(a) === JSON.stringify(b);
        return [tape, [is(notes.sort((a, b) => a.start - b.start), own), is(reactions, whole.reactions.filter((r) => r.who === name)), is(record.notes, own), player.ended], took.sort((a, b) => a - b), number]; }, MUSICIANS[0]);
      assert.deepEqual(same, [true, true, true, true]);
      compared(tape);
      return `${took.length} steps, ${sizes} players, ${took[took.length >> 1].toFixed(1)} ms for a step, ${took.at(-1).toFixed(1)} ms at most`;
    },
    "what they play is a performance like any other": async () => {
      const r = await page.evaluate(async () => {
        const plan = plans[0], [a, b] = [await P.render(plan), await P.render(together, { stems: true })], { sound, first, notes, reactions } = await P.compare(plan, together);
        const heard = P.differing(a, b), alone = P.differing(b, await P.render(together));
        return [heard.first / 48000 - first.start, alone.samples, Object.keys(b.stems), new Set(Object.values(notes.because).flat()).size, reactions.added.length === together.reactions.length, sound.length > 0,
          await refusal(P.vary(together, { interventions: { omit: "melody:4" } }))]; });
      assert(r[0] > -2e-5 && r[0] < 0.02, String(r[0]));  // (a note of the bass that is held longer: it had begun to fade out gently)
      assert.deepEqual(r.slice(1, 6), [0, ["melody", "pad", "bass"], 1, true, true]); assert.match(r[6], /musicians who heard each other played this/);
    },
    "what makes no sense is refused in words, and the others go on": async () => {
      const r = await page.evaluate(async () => {
        const [plan] = plans, player = await E.musician(plan, { seed: 1, plays: "melody", follows: { you: 0.5 } });
        const said = await Promise.all([E.ensemble(plan, { seed: 1 }), E.ensemble(plan, { seed: 1, musicians: { melody: { follows: { drums: 1 } } } }), E.ensemble(together, { seed: 1, musicians: { melody: {} } }), E.musician(plan, { seed: 1 }), E.musician(plan, { seed: 1, plays: "harp" })].map(refusal));
        player.observe({ who: "you" });
        said.push(await refusal(player.advance(1)));
        const did = await player.advance(1);
        said.push(await refusal(player.advance(0.5)));
        return [said, did.notes.length, player.now]; });
      const words = [/ensemble needs musicians/, /there is nobody of that name: there are pad, bass$/, /a plan is what perform\(\) or vary\(\) gives/, /musician needs plays/, /there is no part "harp"/, /what is heard is \{ who, at \}/, /it does not go back to 0\.5/];
      assert.equal(r[0].length, words.length); r[0].forEach((e, i) => { assert.match(e, /^Error: /); assert.match(e, words[i]); });
      assert(r[1] > 2); assert.equal(r[2], 1);
    },
    ...Object.fromEntries(examples("ensemble.md", /ensemble-1\.js/).map((code, i) => [`ensemble.md: example ${i + 1} runs`, async () => {
      const its = await open(), r = await example(its, code, ours.url);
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
