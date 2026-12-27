// The synth's composer, for any page: README.md, "Composition from your own page".
//
//   const state = await preset("Solventless Hop");
//   const { state: next, changes } = await evolve(state, { seed: 1, target: { energy: 0.7, brightness: 0.3 }, pull: 1 });
//
// The synth's own Python answers (ambient/compose.py), in a worker (web/composer.js). States are plain JSON. An answer depends
// on what the call is given and on nothing else, and what it is given is left as it was.

import { ask, load } from "./composer.js";
import { presets, settings, version } from "./presets.js";

export { load, presets, settings, version };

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
