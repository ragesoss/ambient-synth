// The synth's composer, for any page: README.md, "Composition from your own page".
//
//   const state = await preset("Solventless Hop");
//   const { state: next, changes } = await evolve(state, { seed: 1, target: { energy: 0.7, brightness: 0.3 }, pull: 1 });
//
// The synth's own Python answers (ambient/compose.py), in a worker that the first call starts. States are plain JSON. An
// answer depends on what the call is given and on nothing else, and what it is given is left as it was.

import { paths, presets, settings, version } from "./presets.js";

export { presets, settings, version };

const at = (path) => new URL(path, import.meta.url).href;

// Fetch and start what answers. The first call does it by itself: this is for doing it sooner.
export async function load() { await answering().ready; }

// A preset's state
export const preset = (name) => ask("preset", [name]);

// Where a state is on the map: { energy, brightness }
export const position = (state) => ask("position", [state]);

// One step of Evolve: { state, position, changes: [{ path, from, to, text }] }.
// options: seed, and if wanted size, changes, target, pull, locks
export const evolve = (state, options = {}) => ask("evolve", [state], options);

// The tune whose chords a state plays: its name, credit, key, metre, tempo, swing, length, parts, phrases, chords and notes.
// null if it plays none
export const tune = (state) => ask("tune", [state]);

// A phrase of what a state plays, as notes for notes-1.js: { events, duration, bars, beats, index, pass, phrase, fidelity,
// density, departure, voices, tune, credit }. options: seed, and if wanted index, fidelity, density, parts, recordings
export const phrase = (state, options = {}) => ask("phrase", [state], options);

async function ask(name, given, options = {}) {
  const { answer, error } = JSON.parse(await answering().call("answer", JSON.stringify([name, given, options])));
  if (error) throw new Error(error);
  return answer;
}

let composer = null;  // one for the page
const answering = () => (composer ||= new Composer());

class Composer {
  constructor() {
    this.asked = [];
    // by way of a blob: a page may not start a worker from another site's address, but a worker may import from one
    const code = new Blob([`import ${JSON.stringify(at("worker.js"))};`], { type: "text/javascript" });
    this.worker = new Worker(URL.createObjectURL(code), { type: "module" });
    this.worker.onmessage = ({ data: { id, answer, error } }) => (error ? this.asked[id].no(new Error(error)) : this.asked[id].yes(answer));
    this.worker.onerror = (e) => this.gone(new Error(`the composer did not load: ${e.message || at("worker.js")}`));
    this.ready = this.call("begin", { pyodide: at(paths.pyodide), code: at("ambient.zip"), module: "compose" });
    this.ready.catch((e) => this.gone(e));
  }

  call(name, ...args) {
    return new Promise((yes, no) => { this.worker.postMessage({ id: this.asked.push({ yes, no }) - 1, name, args }); });
  }

  // It could not start: whoever waits is told, and the next to ask tries again
  gone(error) {
    if (composer === this) composer = null;
    this.worker.terminate();
    this.asked.forEach(({ no }) => no(error));
  }
}
