// Musicians who hear each other, for any page: ensemble.md.
//
//   const plan = await perform(state, { seed: 1 });     // perform-1.js: what they mean to play
//   const together = await ensemble(plan, { seed: 1, musicians: {
//     bass: { mishaps: [{ before: 16, pause: 0.8 }] }, melody: { waits: { bass: 2 } }, pad: { follows: { melody: 0.3 } } } });
//   together.reactions;                                 // what each of them heard, and did about it
//
//   const player = await musician(plan, { seed: 1, plays: "melody", follows: { you: 0.3 } });
//   player.observe({ who: "you", at: 0.36 });           // what you play
//   (await player.advance(0.5)).notes;                  // and what it decides to play until then
//
// The synth's own Python plays them (ambient/ensemble.py), by a clock that is only a number: as fast as it can. What they do depends
// on what they are given and on nothing else, not on when, nor in how many steps they are advanced.

import { ask, load } from "./composer.js";
import { version } from "./presets.js";

export { load, version };

// What musicians make of a performance who hear each other: a performance too (perform-1.js), with `reactions`. options: seed,
// musicians: what each goes by, by the name of its part, and if wanted until: when to break off, s
export const ensemble = (plan, options = {}) => ask("ensemble", [plan], options);

// One of them, to play with. options: seed, plays: its part or parts, and what it goes by. Or a snapshot of one, and what is otherwise
// from then on
export async function musician(plan, options = {}) {
  const number = come += 1;
  return new Musician(number, await ask("musician", [number, plan], options));
}

let come = 0;
const left = new FinalizationRegistry((number) => ask("leaves", [number]).catch(() => {}));  // nobody has it any more

class Musician {
  #number;
  #heard = [];

  constructor(number, is) {
    this.#number = number;
    Object.assign(this, is);  // name, plays, now: until when it has been advanced, next: when it does the next thing, ended
    left.register(this, number);
  }

  // What others play, at any time from now on: { who, at }, with `midi` if it has a pitch, and with `beat` if it is to know which that is; or
  // notes as another musician plays them. One, or an array
  observe(notes) { this.#heard.push(...[notes].flat()); }

  // All that it does until a time, s: { notes: what it decides to play, events: the single notes of that, as notes-1.js takes them, and those
  // said before that sound otherwise from now on, or not at all (gone: true), reactions: what it heard, and did about it, now, next, ended }
  advance(until) { return this.#does("advance", [until, this.#heard.splice(0)]); }

  // From now on it means to play something else: its plan with `interventions` in it, as vary() of perform-1.js takes them, and `propagate`. What
  // it has decided on already stays as it is. What comes of that at once, as advance() gives it
  vary(options = {}) { return this.#does("changes", [this.#heard.splice(0)], options); }

  // What it means to play now, as a performance: what others play can have brought it to another chord
  plan() { return ask("plan", [this.#number]); }

  // As it is now, as plain JSON: musician(plan, { snapshot }) goes on from there
  snapshot() { return ask("snapshot", [this.#number, this.#heard.splice(0)]); }

  // All that it has played so far, as a performance (perform-1.js); with an array of others, what they have played as well
  record(others = []) { return ask("record", [this.#number, others.map((other) => other.#number)]); }

  async #does(what, given, options) {
    const did = await ask(what, [this.#number, ...given], options);
    for (const k of ["now", "next", "ended"]) this[k] = did[k];
    return did;
  }
}
