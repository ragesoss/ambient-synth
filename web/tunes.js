// Tunes of your own, for any page: tunes.md.
//
//   const tune = { key: "G", tempo: 120, chords: "G | C / D / | G", notes: [[0, 1, 67], [1, 1, 71], [2, 2, 74]] };
//   (await inspect(tune)).phrases;                       // what the musicians take it for
//   const one = await perform(state, { seed: 1, tune }); // perform-1.js: and what they play of it
//   const other = await alter(tune, { seed: 1, contour: 0.5, keep: ["rhythm"] });
//   (await likeness(tune, other)).contour.share;         // how much of it there still is
//
// The synth's own Python reads them (ambient/material.py) and alters them (ambient/alter.py). A tune is plain JSON, and what is given
// is left as it was.

import { ask, load } from "./composer.js";
import { version } from "./presets.js";

export { load, version };

// A tune, laid out from its first beat to its last, with all that it did not say and that was found (`found` says what). It is a
// tune too, and what comes of it is the same
export const inspect = (tune) => ask("inspect", [tune]);

// A tune like this one, in which some properties of its melody are not as they were, each at a share of its places: `rhythm`, `contour`,
// `intervals`, `strong` (the strong beats), `arrivals`, `ornaments` and `chords` (what is in its chord), from 0 to 1. `keep`: those that
// are the same everywhere. The rest changes as little as it can. The same `seed`, the same tune
export const alter = (tune, options = {}) => ask("alter", [tune], options);

// How much of a tune's melody is in another tune, or in a performance: of each property the share of its places at which both are the
// same, how many places there are (`of`), and the notes at which they `differ`. `options.time`: which time through, of a performance
export const likeness = (tune, other, options = {}) => ask("likeness", [tune, other], options);

// One bounded, reversible change to a written melody. The dice and controls are separate from those of a performance.
// mutations() lists the choices. mutate() returns { tune, edit, reason }; no edit means no generation was taken.
export const mutations = () => ask("mutations", []);
export const mutate = (tune, options = {}) => ask("mutate", [tune], options);
export const applyEdit = (tune, edit) => ask("applyEdit", [tune, edit]);
export const invertEdit = (edit) => ask("invertEdit", [edit]);
export const spread = (tune, later) => ask("spread", [tune, later]);
