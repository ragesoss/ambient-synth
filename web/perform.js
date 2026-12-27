// Performances to compare, for any page: README.md, "Performances to compare".
//
//   const one = await perform(state, { seed: 42 });
//   const other = await vary(one, { interventions: { change: "melody:24", midi: 62 } });
//   (await compare(one, other)).notes.changed;           // which notes are not the same
//   differing(await render(one), await render(other));   // and which samples
//
// The synth's own Python plays them (ambient/perform.py). A performance is plain JSON, with all that made it and all that
// it sounds of. An answer depends on what the call is given and on nothing else, and what it is given is left as it was.

import { ask, load } from "./composer.js";
import { render as sound } from "./notes.js";
import { version } from "./presets.js";
import { renderer } from "./voices.js";

export { load, renderer, version };

// Several phrases of what a state plays. options: seed, and if wanted tune, key, musicians, range, phrases, fidelity, density, moves,
// parts, recordings, timing, articulation
export const perform = (state, options = {}) => ask("perform", [state], options);

// The same with interventions in it. options: interventions, one or an array, and if wanted propagate: the players answer them
export const vary = (performance, options = {}) => ask("vary", [performance], options);

// What is different between two, and why. options: voices, if they are rendered with others (below)
export const compare = (one, other, options = {}) => ask("compare", [one, other], options);

// All there is about a performance, layer by layer; or about one thing in it, by its name
export const trace = (performance, of = null) => ask("trace", [performance, of]);

const PARTS = ["melody", "pad", "bass", "pulse", "drums", "texture"];

// A performance as sound: { mix, stems, sampleRate, duration, renderer }, the first an AudioBuffer. stems: true for one of every
// part, or which parts go into which, { band: ["pad", "bass"], lead: ["melody"] }. voices: others to play the same notes with,
// { Dobro: "Dobro (model)" }. The mix is always the parts' own sounds added up in the order of PARTS, whether or not they are
// wanted apart.
export async function render(performance, { sampleRate = 48000, stems = false, voices = {}, duration } = {}) {
  const events = performance.events.map((e) => ({ ...e, voice: voices[e.voice] ?? e.voice }));
  const there = PARTS.filter((part) => events.some((e) => e.part === part));
  const groups = Object.entries(stems === true ? Object.fromEntries(there.map((part) => [part, [part]])) : stems || {});
  for (const [name, parts] of groups) {
    const no = [parts].flat().find((part) => !PARTS.includes(part));
    if (no !== undefined) throw new Error(`the stem ${name} has no part ${JSON.stringify(no)}: there are ${PARTS.join(", ")}`);
  }
  const lasts = duration ?? events.reduce((t, e) => Math.max(t, e.start + e.duration), 0) + 0.01;  // (a note may be some samples longer than it says)
  const silence = () => new AudioBuffer({ length: Math.max(1, Math.round(lasts * sampleRate)), numberOfChannels: 2, sampleRate });
  const mix = silence(), own = Object.fromEntries(groups.map(([name]) => [name, silence()]));
  for (const part of there) {
    const its = await sound(events.filter((e) => e.part === part), { duration: lasts, sampleRate });
    for (const to of [mix, ...groups.filter(([, parts]) => [parts].flat().includes(part)).map(([name]) => own[name])]) {
      for (const side of [0, 1]) {
        const x = to.getChannelData(side), y = its.getChannelData(side);
        for (let i = 0; i < x.length; i++) x[i] += y[i];
      }
    }
  }
  return { mix, stems: own, sampleRate, duration: mix.duration, renderer };
}

// Where two sounds, each from render() or an AudioBuffer, are not the same: { samples: how many are not, first and last: which,
// sound: the stretches, [from, to] in seconds }. Stretches nearer than `gap` seconds are one.
export function differing(one, other, { gap = 0.01 } = {}) {
  const [a, b] = [one, other].map((x) => x.mix ?? x), rate = a.sampleRate;
  if (rate !== b.sampleRate) throw new Error(`the sounds have different sample rates: ${rate} and ${b.sampleRate}`);
  const sides = Array.from({ length: Math.max(a.numberOfChannels, b.numberOfChannels) },
    (_, i) => [a, b].map((x) => x.getChannelData(Math.min(i, x.numberOfChannels - 1))));
  const both = Math.min(a.length, b.length), out = [];
  let samples = 0;
  for (let i = 0, n = Math.max(a.length, b.length); i < n; i++) {
    if (sides.every(([x, y]) => (i < both ? x[i] === y[i] : !(i < x.length ? x : y)[i]))) continue;
    samples += 1;
    if (out.length && i - out.at(-1)[1] <= gap * rate) out.at(-1)[1] = i + 1;
    else out.push([i, i + 1]);
  }
  return { samples, first: out[0]?.[0] ?? null, last: samples ? out.at(-1)[1] - 1 : null, sound: out.map((x) => x.map((i) => i / rate)) };
}
