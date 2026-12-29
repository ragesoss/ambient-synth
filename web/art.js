// Pictures that the music moves. They are from Stray Signals (stray-signals.js; the README says which version, and how to take a newer one), which draws them and
// knows nothing of this music: a picture takes signals, by name, and the time. Here is which of our notes is which signal, and when one is given.
// The notes are the conductor's events (ambient/conductor.py), and the time is that of what is heard, in seconds, from its beginning.
import { mountStudy, studies, studyInfo } from "./stray-signals.js";
export { studies, studyInfo };

// The signals that are parts of the music, as listeners know them. There is one more, "clock": the beat goes on through a rest
export const VOICES = { bass: "Bass", chord: "Chords", melody: "Melody", pluck: "Arp", drum: "Drums" };

// Each kind of event: its signal, and how strong it is, 0 to 1, where the event does not say
const KINDS = {
  bass: ["bass", 0.8], bassheld: ["bass", 1], chord: ["chord", 0.8], stab: ["chord", 0.6],
  melody: ["melody", 0.8], arp: ["pluck", 0.65], glint: ["pluck", 0.5], drum: ["drum", 0.8],
};
export function signals(events) {
  const out = [];
  for (const { kind, t, v, at, root, dur, part, ghost } of events) {
    if (ghost) continue;  // an echo, for the wheel
    if (kind === "step") { out.push({ name: "clock", t, beats: 0.25 }); continue; }
    if (!Object.hasOwn(KINDS, kind)) continue;
    const [name, strong] = KINDS[kind];
    out.push({ name, t, amount: v ?? strong, pitch: kind === "chord" ? 100 * root : at, duration: dur, source: part ?? kind });  // pitch: in cents above the home note
  }
  return out;
}

// When the music stops a picture goes back to how it was, to rest; but one that is drawn a line at a time stays, to be looked at, until there is music again
const STAYS = new Set(["Substrate"]);
// It is the melody that draws it, and nothing else: a line for every note, so that a fast passage is seen to be one. A line is the stronger if its note is on the beat
export const LEADS = { Substrate: "melody" };
const ON_THE_BEAT = [1, 0.6, 0.8, 0.6];  // by the sixteenth of the beat

// Glider and In Passing go a move at a time, by the time that they are given, and what they are given is up to us: so each move arrives on a beat, and takes as many
// of them as come nearest to how long it is. (Just after the beat: so a note on the beat of a meeting is in time to change it.) In seconds: when the first move
// arrives, and how long it is from each arrival to the next. In Glider every fourth is a meeting, which takes two moves. A note from outside turns the next one, and
// then there is one traveller, and no meetings, until another such note makes it two
const MOVES = { "In Passing": { first: 0.8265, move: 1.45, next: () => [1.45, 1] },
  Glider: { first: 1.74, move: 1.18, next(its) {
    const met = its.alone ? its.outside : ++its.calls === 4;
    if (!met) return [1.18, 1];
    if (its.outside) { its.alone = !its.alone; its.outside = false; }
    its.calls = 0; return [2.34, 2];
  } } };
const AFTER = 0.05;
export class Pace {
  its = { calls: 0, alone: false, outside: false };  // of Glider
  #kind; #beat; #at = null; #moves;  // #at: when the last beat was; #moves: how many moves there had been by then
  #from = 0; #to; #since = 0; #until = 1;  // the picture's time at the last arrival and at the next, and by how many moves
  constructor(name) { this.#kind = MOVES[name]; this.#to = this.#kind.first; this.#from = this.#to - this.#kind.move; }
  // The picture's time, from 0. `beat`: how long one is; `metre`: how many a bar has
  time(now, events, beat, metre) {
    const off = (n) => Math.abs(Math.log(n * beat / this.#kind.move)), per = [1, 2, 3, 4, 6].filter((n) => ![3, 4].includes(metre) || n % metre === 0 || metre % n === 0).sort((a, b) => off(a) - off(b))[0];
    for (const e of events) if (e.kind === "step" && e.k % 4 === 0) { this.#moves = this.#at == null ? e.k / 4 / per % 1 : this.#moves + 1 / per; this.#at = e.t; }
    this.#beat = beat;
    if (this.#at == null) return 0;
    const moves = this.#moves + (Math.min(beat, now - this.#at) - AFTER) / beat / per;
    while (moves >= this.#until) { const [long, many] = this.#kind.next(this.its); this.#from = this.#to; this.#to += long; this.#since = this.#until; this.#until += many; }
    return Math.max(0, this.#from + (moves - this.#since) / (this.#until - this.#since) * (this.#to - this.#from));
  }
  onBeat(t) { return this.#at != null && Math.abs((t - this.#at) / this.#beat - Math.round((t - this.#at) / this.#beat)) < 0.15; }
}

export class Art {
  study = null;           // what is seen, one of `studies`, or null
  muted = new Set();      // the signals that are kept from it
  settings = {};          // each one's own, by its name: studyInfo(name).control and .patterns
  #root; #failed; #view = null; #last = null; #k = 0; #pace = null;  // #last: the time it was given last, or null at rest; #k: the step that sounds

  // root: the element that it fills. failed(name): it could not be drawn
  constructor(root, failed) {
    this.#root = root; this.#failed = failed;
    matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", () => this.show(this.study));
  }
  show(name) {
    this.#view?.dispose();
    this.#view = this.#last = null; this.study = name;
    if (!name) return;
    const onError = () => { if (this.study === name) this.#failed(name); };
    try { this.#view = mountStudy(this.#root, name, { onError }); } catch (e) { queueMicrotask(onError); }
  }
  get values() { return this.settings[this.study] ??= {}; }
  // Once a frame: the time, or null if there is no music, the events that have come due since the last, and of the music: its scale, in cents above
  // the home note, how long a beat is, and how many a bar has. Returns the signals it was given
  frame(now, events, { scale = [], beat = 0.5, metre = 4 } = {}) {
    if (!this.#view || !this.#root.clientWidth) return [];  // on a phone another tab may be in front
    if (now == null) {
      if (this.#last != null && !STAYS.has(this.study)) this.#view.frame(null);
      this.#last = null;
      return [];
    }
    if (this.#last == null) { this.#view.frame(null); this.#pace = MOVES[this.study] ? new Pace(this.study) : null; if (this.#pace) this.#view.frame(0); }
    else if (now < this.#last && this.#last - now < 1) now = this.#last;  // the page's clock is put right now and then, by a little; to a picture an earlier time is a new beginning
    this.#last = now;
    const lead = LEADS[this.study];
    this.#k = events.findLast((e) => e.kind === "step")?.k ?? this.#k;
    let given = signals(events).filter(({ name }) => !this.muted.has(name));
    if (lead) given = given.filter(({ name }) => name === lead).map((s) => ({ ...s, amount: ON_THE_BEAT[this.#k % 4] }));
    if (!this.#pace) { this.#view.frame(now, given, this.values); return given; }
    // These two go another way at a note from outside the scale. That is for what is heard as one: a note of the melody, on the beat. The rest is without its pitch, and only lights them
    const t = this.#pace.time(now, events, beat, metre);
    this.#view.frame(t, given.map((s) => {
      const outside = s.name === "melody" && this.#pace.onBeat(s.t) && !scale.some((x) => { const d = ((s.pitch - x) % 1200 + 1200) % 1200; return Math.min(d, 1200 - d) <= 25; });
      if (outside) this.#pace.its.outside = true;
      return { ...s, t, pitch: outside ? s.pitch : undefined };
    }), { ...this.values, stablePitches: scale, tolerance: 25 });
    return given;
  }
}
