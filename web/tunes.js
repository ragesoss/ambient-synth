// Tunes of your own, for any page: tunes.md.
//
//   const tune = { key: "G", tempo: 120, chords: "G | C / D / | G", notes: [[0, 1, 67], [1, 1, 71], [2, 2, 74]] };
//   (await inspect(tune)).phrases;                       // what the musicians take it for
//   const one = await perform(state, { seed: 1, tune }); // perform-1.js: and what they play of it
//
// The synth's own Python reads them (ambient/material.py). A tune is plain JSON, and what is given is left as it was.

import { ask, load } from "./composer.js";
import { version } from "./presets.js";

export { load, version };

// A tune, laid out from its first beat to its last, with all that it did not say and that was found (`found` says what). It is a
// tune too, and what comes of it is the same
export const inspect = (tune) => ask("inspect", [tune]);
