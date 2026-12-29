// Pictures that the music moves. They are from Stray Signals (stray-signals.js; the README says which version, and how to take a newer one), which draws them and
// knows nothing of this music: a picture takes signals, by name, and the time. Here is which of our notes is which signal, and when one is given.
// The notes are the conductor's events (ambient/conductor.py), and the time is that of what is heard, in seconds, from its beginning.
import { mountStudy, studies, studyInfo, placardFor, collectionInfo } from "./stray-signals.js";
export { studies, studyInfo, placardFor, collectionInfo };
export { OURS } from "./placards.js";  // what is said there is how it is done here

// Most pictures are drawn by a worker, from a file beside this one, that Stray Signals asks for whenever one is begun. But a page may be open for days, and when there is
// a newer version of the site the files of this one are gone. So the file is fetched now, and each worker is made from what the page has kept
const FILE = new URL("./stray-signals-worker.js", import.meta.url).href;
let kept = null;  // its address, within the page
fetch(FILE).then(async (r) => { if (r.ok) kept = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type: "text/javascript" })); }).catch(() => {});
function mount(...given) {
  const { Worker } = globalThis;
  if (!kept || !Worker) return mountStudy(...given);
  globalThis.Worker = class extends Worker { constructor(url, how) { super(String(url) === FILE ? kept : url, how); } };
  try { return mountStudy(...given); } finally { globalThis.Worker = Worker; }
}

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

// Entropy has ten patterns, and it can be told which two it is between, and how far. So here it goes with the harmony, in one of two ways: ByChord, or, if SHUFFLED is
// chosen where a pattern can be, Changes. Both go on from the pattern that is seen
export const LED = new Set(["Entropy"]), SHUFFLED = "shuffled";

// By chance, and so that every change that there can be, from each to each of the others, is seen once before any is seen again: a way through all of them
// (Hierholzer's), that ends where it begins, at `first`
export function everyChange(names, first) {
  const shuffled = (list) => list.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(([, x]) => x);
  const left = new Map(names.map((n) => [n, shuffled(names.filter((m) => m !== n))])), path = [first], order = [];
  while (path.length) { const next = left.get(path.at(-1)).pop(); if (next) path.push(next); else order.unshift(path.pop()); }
  return order.slice(0, -1);
}
// And it goes with the harmony: a change begins as the chord changes, and takes most of the time that the chord has, but is neither a blink nor longer than the piece's
// own (4.8 s). Where chords go by fast, the next begins with the first chord after there has been time to see the pattern; where the harmony stays, with a bar, after a while
const called = (e) => e.prog?.[e.pos] ?? e.root;  // a chord's name, as it is in any key
const SHORTEST = 2.4, LONGEST = 4.8, APART = 3.6, A_WHILE = 15;
export class Changes {
  #order; #i = 0; #at = 0; #long = 0; #chord = null;  // #at, #long: when the last change began, and how long it takes
  constructor(name, seen) { const { patterns, rotation } = studyInfo(name); this.#order = everyChange(patterns, seen ?? rotation[0]); }
  // Which patterns it is between, and how far
  between(now, events) {
    for (const e of events) {
      const chord = e.kind === "chord" ? called(e) : this.#chord, moves = this.#chord != null && chord !== this.#chord;
      this.#chord = chord;
      if (e.t < this.#at + (this.#long && Math.max(APART, this.#long)) || !(moves || e.kind === "step" && e.k === 0 && e.t >= this.#at + A_WHILE)) continue;
      this.#i++; this.#at = e.t; this.#long = moves ? Math.min(LONGEST, Math.max(SHORTEST, 0.8 * e.dur)) : LONGEST;
    }
    const n = this.#order.length, x = this.#long ? Math.min(1, Math.max(0, (now - this.#at) / this.#long)) : 1;
    return { from: this.#order[(this.#i + n - 1) % n], to: this.#order[this.#i % n], mix: x * x * (3 - 2 * x) };
  }
}
// A pattern for each chord, that is there whenever the chord is, so that from one chord to another it is always the same change. The tonic's is another each time, by
// chance, or the one that is chosen for it, `tonic`. The others are given out as the chords are first heard; there are few tunes with more chords than there are
// patterns, and in those a new one has that of the chord that was heard the longest ago, but never the tonic's. A change is as good as over halfway through its chord,
// however short that is
export class ByChord {
  #seen; #names; #home = null; #free; #of = new Map(); #from = null; #to = null; #at = 0; #long = 0; #chord = null;  // patterns by their place in #names, the tonic's (#home) the first; null: the one that was seen before, #seen; #of: of each other chord, the one heard last at the end
  constructor(name, seen) {
    const { rotation } = studyInfo(name), others = rotation.filter((n) => n !== seen), first = rotation.indexOf(others[Math.floor(Math.random() * others.length)]);
    this.#seen = seen ?? rotation[0]; this.#names = [...rotation.slice(first), ...rotation.slice(0, first)]; this.#free = this.#names.map((_, i) => i).slice(1);
  }
  #place(chord, root) {
    if (root === 0) this.#home ??= chord;  // there may be others on the same note, as a I6 beside a I
    if (chord === this.#home) return 0;
    const [oldest] = this.#of.keys(), its = this.#of.get(chord) ?? this.#free.shift() ?? this.#of.get(oldest);
    if (!this.#of.has(chord) && its === this.#of.get(oldest)) this.#of.delete(oldest);
    this.#of.delete(chord); this.#of.set(chord, its);
    return its;
  }
  between(now, events, tonic = this.#names[0]) {
    for (const e of events) {
      if (e.kind !== "chord" || called(e) === this.#chord) continue;
      this.#chord = called(e);
      this.#from = this.#to; this.#to = this.#place(this.#chord, e.root); this.#at = e.t; this.#long = Math.min(SHORTEST, 0.5 * e.dur);
    }
    const x = this.#long ? Math.min(1, Math.max(0, (now - this.#at) / this.#long)) : 1;
    const pattern = (place) => { if (place == null) return this.#seen; const its = this.#names[place]; return place === 0 ? tonic : its === tonic ? this.#names[0] : its; };  // two that change places
    return { from: pattern(this.#from), to: pattern(this.#to), mix: x * x * (3 - 2 * x) };
  }
}

export class Art {
  study = null;           // what is seen, one of `studies`, or null
  muted = new Set();      // the signals that are kept from it
  settings = {};          // each one's own, by its name: studyInfo(name).control and .patterns; and `tonic`, its pattern ByChord
  #still = matchMedia("(prefers-reduced-motion: reduce)");  // then a picture stays at one pattern
  #root; #failed; #view = null; #last = null; #k = 0; #pace = null; #changes = null; #way;  // #last: the time it was given last, or null at rest; #k: the step that sounds; #way: the pattern that is chosen, or how they change

  // root: the element that it fills. failed(name): it could not be drawn
  constructor(root, failed) {
    this.#root = root; this.#failed = failed;
    this.#still.addEventListener("change", () => this.show(this.study));
  }
  show(name) {
    this.#view?.dispose();
    this.#view = this.#last = null; this.study = name;
    if (!name) return;
    const onError = () => { if (this.study === name) this.#failed(name); };
    try { this.#view = mount(this.#root, name, { onError }); } catch (e) { queueMicrotask(onError); }
  }
  get pattern() { return this.#root.querySelector("canvas")?.dataset.pattern; }  // the one that is seen, or most of it, in a picture that has patterns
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
    if (this.#last == null) { this.#changes = null; this.#view.frame(null); this.#pace = MOVES[this.study] ? new Pace(this.study) : null; if (this.#pace) this.#view.frame(0); }
    else if (now < this.#last && this.#last - now < 1) now = this.#last;  // the page's clock is put right now and then, by a little; to a picture an earlier time is a new beginning
    this.#last = now;
    const lead = LEADS[this.study];
    this.#k = events.findLast((e) => e.kind === "step")?.k ?? this.#k;
    let given = signals(events).filter(({ name }) => !this.muted.has(name));
    if (lead) given = given.filter(({ name }) => name === lead).map((s) => ({ ...s, amount: ON_THE_BEAT[this.#k % 4] }));
    const way = this.values.pattern ?? "";
    if (way !== this.#way) { this.#changes = null; this.#way = way; }
    if ((!way || way === SHUFFLED) && LED.has(this.study) && !this.#still.matches) this.#changes ??= new (way ? Changes : ByChord)(this.study, this.pattern);
    const pattern = this.#changes?.between(now, this.muted.has("chord") ? events.filter((e) => e.kind !== "chord") : events, this.values.tonic);
    if (!this.#pace) { this.#view.frame(now, given, pattern ? { ...this.values, pattern } : this.values); return given; }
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
