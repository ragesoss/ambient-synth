// Pictures that the music moves. They are from Stray Signals (stray-signals.js; the README says which version, and how to take a newer one), which draws them and
// knows nothing of this music: a picture takes signals, by name, and the time. Here is which of our notes is which signal, and when one is given.
// The notes are the conductor's events (ambient/conductor.py), and the time is that of what is heard, in seconds, from its beginning.
import { mountStudy, studies as theirs, studyInfo as theirInfo, placardFor as theirPlacard, collectionInfo } from "./stray-signals.js";
import { position, noteLength } from "./melody.js";
import * as spectrogram from "./spectrogram.js";
import * as cover from "./cover.js";
import * as scroll from "./scroll.js";
export { scroll };
export { collectionInfo };
// Pictures of our own, that are not in the collection. Each has its INFO, as studyInfo() of the collection says it, and a mount(). They are given the sound, and what the notes are in
export const UNRAVEL = cover.INFO.name;
const OWN = new Map([cover, spectrogram].map((its) => [its.INFO.name, its])), all = [...theirs, ...OWN.keys()];
const BLOT = "Kaleidoblot", AFIELD_DRIFT = 0.36;
export const INK = "Light & Ink";
const INKS = [
  { key: "mark", label: "Mark", options: { pair: "M and S", m: "Mode Collapse", s: "Stray Signals" } },
  { key: "palette", label: "Palette", options: { triad: "Triad", complement: "Split complement", quarter: "Quarter turns",
    split: "Split accents", fifths: "Analogous", tonal: "Tonal" } },
];
const FRAMING = [
  { key: "movingCenter", label: "Moving center", initial: false },
  { key: "zoom", label: "Zoom", initial: true },
];
// Autumn leaves composite has one additional control for its photographs.
const LEAVES = "Autumn leaves composite", PHOTOS = { key: "photos", label: "Photographs", min: 0, max: 1, initial: 0.5 };
export const studyInfo = (name) => {
  const its = OWN.get(name)?.INFO ?? theirInfo(name);
  if (name === scroll.title) return { ...its, link: scroll.link };
  if (name === INK) return { ...its, choices: INKS, switches: [{ key: "holdVoices", label: "Hold voice colours", initial: true }] };
  if (name === BLOT) return { ...its, switches: FRAMING, controls: its.controls.map(c => c.key === "drift" ? { ...c, initial: AFIELD_DRIFT } : c) };
  return name === LEAVES ? { ...its, controls: [PHOTOS, ...its.controls] } : its;
};
export const placardFor = (name, pattern) => OWN.get(name)?.INFO.placard ?? theirPlacard(name, pattern);
// Those of the collection that are not shown here, and the one that a link to such a one opens now (web/share/views.json, `was`, has its page do so too)
export const INSTEAD = { Licium: "Licium Waves" };
// These prints are drawn by the graphics card, if there is one. Where there is none a browser may do its work in software, and not say that it is slow: then the page
// comes to a crawl, with seven pictures a second, and without WebGL there are forty (see mountStudy, `renderer`). So it is asked for its name. But Safari's is always the
// same, and a card may be slow too: so it is also seen how many pictures a second there are (`#keepUp`)
const BY_CARD = new Set(["Entropy", "Flow", BLOT, "Fractals", "Pale Circles", "Orb2"]);
let software = null, webgl = false;
function inSoftware() {
  if (software == null) {
    const gl = document.createElement("canvas").getContext("webgl2"), its = gl?.getExtension("WEBGL_debug_renderer_info");
    software = /swiftshader|llvmpipe|softpipe|basic render/i.test(gl?.getParameter(its?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER) ?? "");
    webgl = !!gl; gl?.getExtension("WEBGL_lose_context")?.loseContext();
  }
  return software;
}
// Autumn leaves composite cannot do without: it is sixteen photographs, laid over each other in each frame, and in software there are two pictures a second. So then it is not shown
export const NEEDS_CARD = new Set([LEAVES]);
export const missing = (name) => NEEDS_CARD.has(name) && (inSoftware() || !webgl);

// The gallery: what one artist made is side by side, and the artists are in the order in which they came
export const artistOf = (name) => placardFor(name).artist;
const shown = all.filter((name) => !Object.hasOwn(INSTEAD, name) && !missing(name)), artists = [...new Set(shown.map(artistOf))];
export const studies = artists.flatMap((artist) => shown.filter((name) => artistOf(name) === artist));
// The logos and the extra download for Unravel are explicit choices.
export const openings = studies.filter(name => name !== INK && name !== UNRAVEL);
export { HEARD, OURS } from "./placards.js";  // what is said there is how it is done here

// Most pictures are drawn by a worker, from a file beside this one, that Stray Signals asks for whenever one is begun. But a page may be open for days, and when there is
// a newer version of the site the files of this one are gone. So the file is fetched now, and each worker is made from what the page has kept
const FILE = new URL("./stray-signals-worker.js", import.meta.url).href;
let kept = null;  // its address, within the page
fetch(FILE).then(async (r) => { if (r.ok) kept = URL.createObjectURL(new Blob([await r.arrayBuffer()], { type: "text/javascript" })); }).catch(() => {});
// The sixteen photographs of Autumn leaves composite are asked for beside this file too, as it is begun. They are the same in every version, and so they have a place of their own
const LEAF = new URL("./autumn-leaves/", import.meta.url).href;
// They are laid over each other with WebGL, which not every browser lets a worker have: Safari before 17 does not, and another WebKit crashed at the question. So there it is drawn by the
// page, without a worker, and anywhere else if it fails with one
let onPage = /Apple/.test(navigator.vendor);
// The scroll can start another worker on a seek, a restart or a change of paper.
// Reuse the same worker script even if a new site has replaced the old files.
const SavedWorker = globalThis.Worker && class extends Worker {
  constructor(url, how) { super(kept && String(url) === FILE ? kept : url, how); }
};
function withWorker(worker, draw) {
  const previous = globalThis.Worker;
  globalThis.Worker = worker;
  try { return draw(); } finally { globalThis.Worker = previous; }
}
function mount(...given) {
  const { fetch } = globalThis;
  const worker = onPage && given[1] === LEAVES ? undefined : SavedWorker;
  globalThis.fetch = (url, how) => fetch(String(url).startsWith(LEAF) ? new URL(`../autumn-leaves/${String(url).slice(LEAF.length)}`, import.meta.url) : url, how);
  try {
    const view = withWorker(worker, () => mountStudy(...given));
    if (given[1] === scroll.title) {
      const draw = view.frame;
      view.frame = (...args) => withWorker(worker, () => draw(...args));
    }
    return view;
  } finally { globalThis.fetch = fetch; }
}

// The signals that are parts of the music, as listeners know them. There is one more, "clock": the beat goes on through a rest
export const VOICES = { bass: "Bass", chord: "Chords", melody: "Melody", pluck: "Arp", drum: "Drums" };

// Each kind of event: its signal, and how strong it is, 0 to 1, where the event does not say
const KINDS = {
  bass: ["bass", 0.8], bassheld: ["bass", 1], chord: ["chord", 0.8], stab: ["chord", 0.6],
  melody: ["melody", 0.8], arp: ["pluck", 0.65], glint: ["pluck", 0.5], drum: ["drum", 0.8],
};
const centsOf = ({ at, octave = 0 }) => at == null ? undefined : at + 1200 * octave;  // above the home note that is under middle C
// chord: the last there was; one that is struck again is on its root too. each: a chord is each of its notes, and what has no pitch is left out, but for the drums. Then it is
// softer each time that it is struck again, or there would be so much of it that nothing else is seen
const AGAIN = 0.4;
// The score and the lead use the same pitch grid. Fine tuning and the ring of
// the instrument change the sound without changing what was played.
const pitchOf = (midi, key) => 100 * (midi - 48 - key);
const lineOf = (score, key) => ({
  beats: score.beats,
  notes: score.notes.filter(n => n.how !== "double").map(n => [n.beat, n.beats, pitchOf(n.midi, key)]),
});
export function signals(events, chord = null, each = false, score = null, painting = false) {
  const out = [];
  for (const e of events) {
    const { kind, t, v, dur, part, ghost } = e;
    if (ghost) continue;  // an echo, for the wheel
    if (kind === "step") {
      const clock = { name: "clock", t, beats: 0.25 };
      if (score && e.bar >= 0) clock.position = position(score, e);
      out.push(clock);
      continue;
    }
    if (!Object.hasOwn(KINDS, kind)) continue;
    const [name, strong] = KINDS[kind];
    if (kind === "chord") chord = e;
    const its = { name, t, amount: v ?? strong, pitch: name !== "chord" ? centsOf(e) : chord ? 100 * chord.root : undefined, duration: dur, source: part ?? kind };
    if (painting && chord) {
      const key = chord.key ?? 0;
      if (its.pitch != null) its.pitch += 100 * key;
      // Score symbols keep their identity through inversions and restrikes. A recording has only an estimated root.
      if (name === "chord" && chord.tones) {
        const slots = new Set([chord.root, ...(chord.tones[chord.pos] ?? [])]);
        its.tones = [...slots].map(slot => 100 * ((key + slot) % 12));
      }
    }
    if (score && name === "melody" && e.line?.bar >= 0 && !e.line.double) {
      its.position = position(score, e.line);
      its.length = noteLength(score, e.line);
      its.pitch = pitchOf(e.line.midi, score.key);
    }
    if (!each) out.push(its); else if (name === "chord") out.push(...(chord?.notes ?? []).map((n) => ({ ...its, amount: its.amount * (kind === "stab" ? AGAIN : 1), pitch: centsOf(n) }))); else if (its.pitch != null || name === "drum") out.push(its);
  }
  return out;
}

// When the music stops a picture goes back to how it was, to rest; but one that is drawn a line at a time stays, to be looked at, until there is music again
const STAYS = new Set(["Substrate", "Harmonium"]);
// Keep a complete print when the frame, the outline or the placement of
// pitches matters. Extend its paper into the margins. A changing or divided
// background gets a dark surround. Fields of marks can run to the screen edge.
export const FRAMES = new Map([
  [UNRAVEL, "#101617"],
  [scroll.title, "#101617"],
  ["SF12", "#cac4a2"], ["Overtone", "#cac4a2"], ["Harmongraph", "#101617"],
  ["Licium Waves", "#1b2a2e"], ["Pale Circles", "#1a1a1a"], ["Rects Over", "#2a2727"],
  ["Rugae", "#33332d"], ["Awaking", "#33332d"], ["Orb2", "#33332d"],
  ["Autobiography", "#eae7df"], ["Harmonium", "#09131c"], ["Reflections", "#001721"],
  ["Constraints", "#101617"], ["Fractals", "#002424"], ["Systems", "#0a1a29"],
]);
// The only parts that are given to a picture. Substrate is drawn by the melody: a line for every note, so that a fast passage is seen to be one. A line is the stronger if
// its note is on the beat. Licium Waves has a thread for every pitch, two octaves down and more than two up: so each note that is heard has its own, those of a chord too,
// and the drums, that have no pitch, have none. Harmonium goes without the arpeggio, which would fill the sheet within seconds, and hide what the bass and the melody draw
export const LEADS = { Substrate: ["melody"], "Licium Waves": ["bass", "chord", "melody", "pluck", "clock"], Harmonium: ["bass", "chord", "melody", "drum", "clock"],  // these two go by the beat
  Soundings: ["bass", "chord", "melody", "pluck", "drum"], [LEAVES]: ["bass", "chord", "melody", "pluck", "drum"] };  // and these by the phrase, as Voyage and Rounds say
// Those that are given each note of a chord, as they have a place for each; the others have its root
const EACH_NOTE = new Set(["Licium Waves", "Pale Circles", "Rects Over", "Autobiography"]);
// Those that have a place for a note as it sounds, and not for what it is in the key: from middle C. So in another key all is somewhere else
const AS_IT_SOUNDS = new Set(["Pale Circles", "Rugae", "Awaking", "Orb2", "Rects Over", "Autobiography"]);
// They have a place for a drum too: each kind has its own, always the same, in semitones from C. Most of them go round like a clock, with C at the top: so the snare is across from the kick
const DRUM_AT = { kick: 0, tom: 2, rim: 4, snare: 6, clap: 7, hat: 9, ohat: 10 }, OTHER_DRUM = 11;
const asItSounds = (s, key = 0) => (s.name === "drum" ? { ...s, pitch: 100 * (DRUM_AT[s.source] ?? OTHER_DRUM) } : s.pitch == null ? s : { ...s, pitch: s.pitch + 100 * key - 1200 });
// Awaking is as large as all that sounds is strong, and with the whole band it would be at its largest all the time. So the others are soft there, and it is the melody that opens it
const SOFT = { Awaking: { bass: 0.3, chord: 0.22, pluck: 0.22, drum: 0.2 } };
// Rugae has the colour of a chord for as long as that sounds, but for eight seconds at the most: so a longer one is given again, too softly for anything to move
const HELD = "Rugae", AGAIN_AFTER = 6;  // in seconds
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

// Soundings raises an island, step by step, and takes it down again, and then there is the next. Each is made from a name, and the first is made from that of the tune: so a tune has an island of
// its own, that is there when the music begins, whatever the genre; and those after it are always the same ones too. It would take 22 seconds to raise one, and as many to take it down. Here it
// goes by the phrase: an island is finished just as one ends, is whole for the first bar of the next, and is gone at the end of that. A phrase is the part of the tune, a half or a quarter or
// whichever has whole bars, that comes nearest to the 22 seconds, or to what Pace makes of them. So most tunes have an island for each time through
// A melody note goes down one of the rivers, from left to right by where it is in the octave. A phone that is held upright shows the middle of the island, and then they are those that are there
const midmost = (pitch) => 1200 * (0.23 + 0.54 * ((pitch / 1200 % 1 + 1) % 1));
// Which bar it is, from the first that was heard, and what is known of the tune: the bar that it began in (`top`), and how many it has (`form`, or null)
class Bars {
  #bar = 0; #since = null; top = 0; form = null;  // #since: when the bar began, or null if there was no beat yet
  get begun() { return this.#since != null; }
  at(t, long) { return this.#bar + (t - this.#since) / long; }  // long: a bar, in seconds
  // Returns whether the tune is another, or begins somewhere else, than was thought
  hear(events, beat, metre) {
    let other = false;
    for (const e of events) if (e.kind === "step" && (e.k === 0 || !this.begun)) { if (this.begun) this.#bar++; this.#since = e.t - e.k * beat / 4; }
    for (const { kind, t, form, pos } of events) {
      if (kind !== "chord" || !this.begun) continue;
      const bars = form?.[1] ?? null;
      if (bars !== this.form) { this.form = bars; other = true; }
      const top = Math.round(this.at(t, beat * metre)); if (bars && pos === 0 && form[0] === 0 && (top - this.top) % bars) { this.top = top; other = true; }
    }
    return other;
  }
}
const ISLANDS = "Soundings", STEPS = [22, 1.5, 22], PHRASES = [2, 4, 8, 16, 32, 64];  // in the picture's own seconds: up, whole, and down. In bars: the phrases, where the music has no form
// How fast it can go: its Pace is 1.5 at the most, and it goes by a clock too, up to 2.4 times as fast as it would. So it is given one that has it do that all the time: QUICK beats in a second
const SLIDER = 1.5, BY_CLOCK = 2.4, QUICK = 4.8, FASTEST = SLIDER * BY_CLOCK;
export class Voyage {
  #bars = new Bars(); #last = null; #frames = 0; #gone = 0; #step = 0; #to = STEPS[0]; #end = null;  // #gone: how far the picture is, and #to: how far it will be in bar #end
  // What it is to be given for the time since the last frame: its Pace, and a clock
  pace(now, events, beat, metre, wanted = 1) {
    const long = beat * metre; if (this.#bars.hear(events, beat, metre)) this.#end = null;
    const passed = this.#last == null ? 0 : now - this.#last; this.#last = now; this.#frames++;
    const clock = passed ? [{ name: "clock", t: now, beats: QUICK * passed }] : [];
    if (!wanted) this.#end = null;
    if (!wanted || !passed) return { drift: 0, clock };
    const quick = this.#frames > 3 ? BY_CLOCK : 1;  // it knows how fast a clock is from its second beat on
    if (!this.#bars.begun) { this.#gone += wanted * passed; return { drift: Math.min(SLIDER, wanted / quick), clock }; }  // no beat yet
    const here = this.#bars.at(now, long);
    if (this.#end == null) this.#plan(here - passed / long, long, wanted);
    const drift = Math.max(0, Math.min(SLIDER, (this.#to - this.#gone) / Math.max(1e-6, (this.#end - here) * long + passed) / quick));
    this.#gone += drift * quick * passed;
    if (here >= this.#end) { this.#end = null; if (this.#to - this.#gone < 0.5) this.#to += STEPS[++this.#step % 3]; }
    return { drift, clock };
  }
  #plan(here, long, wanted) {
    const least = (this.#to - this.#gone) / FASTEST / long, off = (n) => Math.abs(Math.log(n * long * wanted / STEPS[0]));  // in bars
    if (this.#step % 3 === 1) { this.#end = Math.round(here) + Math.ceil(least); return; }
    const { form, top } = this.#bars, all = form ? [...Array.from({ length: form }, (_, i) => i + 1).filter((n) => n > 1 && form % n === 0), 2 * form, 4 * form, 8 * form] : PHRASES;
    const phrase = all.filter((n) => (n - 1) * long * FASTEST >= STEPS[0]).sort((a, b) => off(a) - off(b))[0] ?? all.at(-1);
    this.#end = top + phrase * Math.ceil((here + least - 0.02 - top) / phrase);
  }
}

// Autumn leaves composite has seven patterns, that are not seven pictures but seven ways in which the photographs answer the notes. So one is there for long enough to be known: for a time through
// the tune, or a half or a quarter of a long one, or more than one of a short one, that takes from 30 seconds to a minute. The next has fully arrived as that ends, after a change of some
// eight seconds. The first shows a photograph for each note; then it goes to and fro between those that show them and those that show their colours
// But unless one is chosen, or IN_TURN, it is in "Equal parts" all the time: all sixteen are there alike, and so none can be made out, and each goes a way of its own
export const IN_TURN = "in-turn", EVEN = "Equal parts";
const ROUND = 30, TURN = 8, WAYS = ["Surfacing", "Embers", "Ensemble", "Sixteenths", "Focus", "Siblings", "Equal parts"];
// In "Equal parts" a note gives one of the photographs a push, and a chord bends them all. But they are slow: some go to and fro once in a minute and a half. So here their time goes faster, the
// more is played, against what there was in the last while: with each note, and most with a bass or a drum. With nothing to hear it goes as it does by itself. In the other patterns it always does
const PUSH = { bass: 1, drum: 0.8, chord: 0.8, melody: 0.7, pluck: 0.35 }, SPENT = 0.2, WHILE = 12, FASTER = 3;  // how much each counts, for how long, and how long the while is, in seconds
export class Sway {
  #at = 0; #level = 0; #usual = 1;
  time(passed, given, even) {
    this.#level *= Math.exp(-passed / SPENT); for (const { name, amount = 1 } of given) this.#level += amount * (PUSH[name] ?? 0);
    this.#usual += (this.#level - this.#usual) * (1 - Math.exp(-passed / WHILE));
    return this.#at += passed * (even ? 1 + FASTER * Math.min(2, this.#level / Math.max(0.3, this.#usual)) : 1);
  }
}
export class Rounds {
  #bars = new Bars(); #i = 0; #end = null; #long = 0; #mix = 0; #last = null;  // #end: the bar in which the next has arrived, and #long: how many this one has
  between(now, events, beat, metre) {
    const long = beat * metre, bars = this.#bars, passed = now - (this.#last ?? now); this.#last = now; if (bars.hear(events, beat, metre)) this.#end = null;
    if (bars.begun) {
      const here = bars.at(now, long);
      if (this.#end == null) {
        let n = bars.form ?? 8; while (n % 2 === 0 && n / 2 * long >= ROUND) n /= 2; while (n * long < ROUND) n *= 2;
        this.#long = n; this.#end = bars.top + n * (Math.floor((here - bars.top) / n + 1e-6) + 1);
      }
      if (here >= this.#end) { this.#i++; this.#mix = 0; this.#end = null; }
      else { const turn = Math.min(TURN / long, this.#long / 4), wanted = eased(here, this.#end - turn, turn), step = passed / 2; this.#mix += Math.max(-step, Math.min(step, wanted - this.#mix)); }  // where it is another tune, the change goes back, or on, but not at once
    }
    return { from: WAYS[this.#i % WAYS.length], to: WAYS[(this.#i + 1) % WAYS.length], mix: this.#mix };
  }
}

// Harmonium turns the next stroke through a right angle at a drum, so that it makes a fan and not a ring. If it had every drum, nearly all would be turned; and most of the
// tunes have none. So here a stroke is turned if its note is on the backbeat: with a strong snare, clap or rim shot; or, while nobody plays the drums, with a chord that the
// band strikes between the notes of the bass. Its chords are as they sound, from C, so that one has the same curves in any key
const BACK = new Set(["snare", "clap", "rim"]), STRONG = 0.45, WITH = 0.06, NO_DRUMMER = 4;  // WITH: players are not quite together. In seconds
export class Backbeat {
  #at = -Infinity; #drummer = -Infinity; #bass = -Infinity;  // when the last one was, the last drum of any kind, and the last note of the bass
  // given: signals(events), but for those of the parts that are muted
  turn(events, given, key = 0) {
    const out = [], last = (kind) => events.findLast((e) => e.kind.startsWith(kind))?.t; this.#bass = last("bass") ?? this.#bass; this.#drummer = last("drum") ?? this.#drummer;
    for (const s of [...given].sort((a, b) => a.t - b.t || (b.name === "chord") - (a.name === "chord"))) {
      if (s.name === "drum") { if (BACK.has(s.source) && s.amount >= STRONG) this.#at = s.t; continue; }
      if (s.source === "stab" && s.t - this.#drummer > NO_DRUMMER && Math.abs(s.t - this.#bass) >= WITH) this.#at = s.t;
      if (["bass", "melody"].includes(s.name) && s.t - this.#at < WITH) out.push({ name: "drum", t: s.t, amount: 1, source: "backbeat" });
      // Harmonium learns the contour of the first melody and the length
      // of the bass notes. Keep their sounding pitches through key changes.
      out.push(s.name === "chord" && s.pitch != null ? { ...s, pitch: s.pitch + 100 * key } : asItSounds(s, key));
    }
    return out;
  }
}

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

// Entropy has ten patterns, and it can be told which two it is between, and how far. So can some others. So here they go with the harmony, in one of two ways: ByChord, or, if
// SHUFFLED is chosen where a pattern can be, Changes. Both go on from the pattern that is seen
export const LED = new Set(["Entropy", "Flow", "Harmongraph", "Constraints", BLOT, "Fractals", "Systems"]), SHUFFLED = "shuffled";
// Fractals has only three. So there they are not for chords but for what chords do in the key: at home (I, iii, vi and what stands for them in minor), on the way back to it
// (V, vii° and the ♭II that can take the V's place), or away (the others)
const DOES = [..."HBAHHAABAHAB"].map((x) => ({ H: "home", A: "away", B: "back" })[x]);  // by the root, from the home note
const FEW = new Set(["Fractals"]);
export function waysOf(name) {
  if (name === LEAVES) return [["", EVEN], [IN_TURN, "One after another"]];
  if (!LED.has(name)) return [["", "One after another"]];
  return [["", byChord(name)], [SHUFFLED, "In random order"]];
}
export const byChord = (name) => (FEW.has(name) ? "Home, away and back" : "One for each chord");

// By chance, and so that every change that there can be, from each to each of the others, is seen once before any is seen again: a way through all of them
// (Hierholzer's), that ends where it begins, at `first`
export function everyChange(names, first) {
  const shuffled = (list) => list.map((x) => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(([, x]) => x);
  const left = new Map(names.map((n) => [n, shuffled(names.filter((m) => m !== n))])), path = [first], order = [];
  while (path.length) { const next = left.get(path.at(-1)).pop(); if (next) path.push(next); else order.unshift(path.pop()); }
  return order.slice(0, -1);
}
// And both go with the harmony: the new pattern has fully arrived as the chord changes. So a change has to begin before, and it can, as a chord says how long it is and
// which progression it is in. Where the next cannot be told, as the harmony is made up on the way, the change begins with the chord
// A chord's name, as it sounds: its root, from C, and its kind, from its numeral. So the V of C and the I of G are one. In a recording (recording.js) it has a name and no numeral
const named = (numeral, root, key = 0) => `${(root + key) % 12}${numeral.replace(/^[♭♯]+|\/.*$/g, "").replace(/^[IV]+|^[iv]+/, (x) => (x < "a" ? "" : "m"))}`;
const called = (e) => e.name ?? named(e.prog?.[e.pos] ?? "", e.root, e.key);
// The chord after `e`, or null. From the last of a progression it is the first, if that is known to come round: `before` is the progression there was at the last chord
function following(e, before) {
  if (!e.prog || (e.pos + 1 === e.prog.length && before !== e.prog.join())) return null;
  const i = (e.pos + 1) % e.prog.length; return { chord: named(e.prog[i], e.roots?.[i], e.key), root: e.roots?.[i] };
}
// Entropy and Kaleidoblot can blend several prints at once. A note outside
// the chord pulls in some ink from the other chords that contain it.
const PULLED = new Set(["Entropy", BLOT]);
// The notes of the chord `e`, in semitones above the home note: those that are heard, and those that its numeral says
const notesOf = (e) => [...new Set([...(e.notes ?? []).map((n) => ((Math.round(n.at / 100) % 12) + 12) % 12), ...(e.tones?.[e.pos] ?? [])])];
const eased = (now, at, long) => { const x = long ? Math.min(1, Math.max(0, (now - at) / long)) : 1; return x * x * (3 - 2 * x); };

// In random order. A change takes most of the time that the chord has, but not longer than the piece's own (4.8 s). Where chords go by fast, there is time to see each
// pattern before the next change arrives; where the harmony stays, there is one with a bar, after a while
const LONGEST = 4.8, APART = 3.6, A_WHILE = 15;
export class Changes {
  #order; #i = 0; #at = 0; #long = 0; #due = null; #chord = null; #prog = null; #told = false;  // #at, #long: when the last change began, and how long it takes; #due: the next, if it is known; #told: whether what comes after #chord could be told
  constructor(name, seen) { const { patterns, rotation } = studyInfo(name); this.#order = everyChange(patterns, seen ?? rotation[0]); }
  #begin(at, long) { this.#i++; this.#at = at; this.#long = long; this.#due = null; }
  // Which patterns it is between, and how far
  between(now, events) {
    const due = (t) => { if (this.#due && t >= this.#due.at) this.#begin(this.#due.at, this.#due.long); };
    for (const e of events) {
      due(e.t); const over = this.#at + this.#long;
      if (e.kind === "chord") {
        const chord = called(e), after = following(e, this.#prog), arrives = e.t + e.dur, long = Math.min(LONGEST, 0.8 * e.dur); this.#due = null;
        if (this.#chord != null && chord !== this.#chord && !this.#told && e.t >= over + (this.#long && APART)) this.#begin(e.t, long);
        else if (after && after.chord !== chord && arrives >= over + APART) { const at = Math.max(over, arrives - long); this.#due = { at, long: arrives - at }; }
        this.#chord = chord; this.#prog = e.prog?.join(); this.#told = !!after;
      } else if (e.kind === "step" && e.k === 0 && !this.#due && e.t >= over + A_WHILE) this.#begin(e.t, LONGEST);
    }
    due(now);
    const n = this.#order.length; return { from: this.#order[(this.#i + n - 1) % n], to: this.#order[this.#i % n], mix: eased(now, this.#at, this.#long) };
  }
}

// A pattern for each chord, that is there whenever the chord is, so that from one chord to another it is always the same change. It is the chord's as it sounds, whatever
// it is in the key: so another key has another for its tonic, and with the key the tonic has its own again. The first tonic's is another each time, by chance; or it is
// chosen, `tonics`, for each key. The others are given out as the chords come for the first time. There are few tunes with more chords than there are
// patterns; but then, or after some keys, a new chord has that of the one that was heard the longest ago, though never that of the tonic there is, and those of other
// tonics last. A change takes the last half of the chord before, and not more than 2.4 s
export class ByChord {
  #blot; #departure = null;
  #seen; #names; #of = new Map(); #homes = new Map(); #home = null; #key = null;  // patterns by their place in #names; #of: of each chord, the one heard last at the end; #homes: of each that has been the tonic, for good; #home: the tonic there is, in #key
  #from = null; #to = null; #at = 0; #long = 0; #due = null; #prog = null;  // #from: null for the one that was seen before, #seen; #due: the next change, if it is known
  #chord = null; #map = null;  // #map: the chord that sounds and the others of its progression, as [pattern, notes], for live()
  #few;  // whether it is for what chords do, and not for chords: then these are "home", "away" and "back", in any key
  constructor(name, seen) {
    this.#blot = name === BLOT;
    this.#few = FEW.has(name);
    const { rotation } = studyInfo(name); seen ??= rotation[0];  // (a worker may not have drawn it yet)
    const others = rotation.filter((n) => n !== seen), first = rotation.indexOf(others[Math.floor(Math.random() * others.length)]);
    this.#seen = seen; this.#names = [...rotation.slice(first), ...rotation.slice(0, first)];
  }
  #free(home) {  // the first is kept for the first tonic
    const used = new Set(this.#of.values()), kept = new Set(this.#homes.values()), all = this.#names.map((_, i) => i).filter((i) => i || home || this.#homes.size);
    const oldest = [...this.#of].filter(([chord]) => chord !== this.#home).map(([, its]) => its);
    return all.find((i) => !used.has(i) && !kept.has(i)) ?? oldest.find((i) => !kept.has(i)) ?? all.find((i) => !used.has(i)) ?? oldest[0];
  }
  #place(chord, root, key) {
    if (this.#few) [chord, root] = [DOES[root], DOES[root] === "home" ? 0 : root || 1];
    if (key !== this.#key) { this.#key = key; this.#home = null; }
    const home = root === 0 && this.#home == null;  // there may be others on the same note, as a I6 beside a I
    if (home) this.#home = chord;
    const its = this.#homes.get(chord) ?? this.#of.get(chord) ?? this.#free(home);
    if (chord === this.#home) this.#homes.set(chord, its);
    for (const [other, one] of this.#of) if (one === its) this.#of.delete(other);
    this.#of.set(chord, its);
    return its;
  }
  #begin(to, at, long) { this.#from = this.#to; this.#to = to; this.#at = at; this.#long = long; this.#due = null; }
  between(now, events, tonics) {
    const due = (t) => { if (this.#due && t >= this.#due.at) this.#begin(this.#due.to, this.#due.at, this.#due.long); };
    for (const e of events) {
      if (e.kind !== "chord") continue;
      due(e.t); this.#due = null;
      const previousKey = this.#key;
      const chord = called(e), its = this.#place(chord, e.root, e.key), after = following(e, this.#prog), long = Math.min(2.4, 0.5 * e.dur); this.#prog = e.prog?.join();
      // For an unannounced chord keep the departing print first. The
      // incoming tones then pull the folds forward, even on a recording.
      if (this.#blot && chord !== this.#chord) {
        this.#departure = null;
        if (this.#map && its !== this.#to && this.#map[0][0] !== its) {
          const [place, pitches] = this.#map[0], delta = (previousKey ?? 0) - (e.key ?? 0);
          const old = pitches.map(n => (n + delta + 12) % 12), next = notesOf(e);
          if (!old.every(n => next.includes(n))) this.#departure = [place, old];
        }
      }
      if (its !== this.#to) this.#begin(its, e.t, long);  // it was not told, or this is the first
      if (after && after.chord !== chord) this.#due = { to: this.#place(after.chord, after.root, e.key), at: e.t + e.dur - long, long };
      if (this.#blot || chord !== this.#chord || !this.#map) this.#map = this.#mapped(e, its);
      this.#chord = chord;
    }
    due(now);
    const names = this.#names, home = this.#homes.get(this.#home), other = names.indexOf(tonics?.[this.#key]);
    if (home != null && other >= 0 && other !== home) {
      [names[home], names[other]] = [names[other], names[home]];
      if (!this.#blot) this.#map = null;
    }
    return { from: names[this.#from] ?? this.#seen, to: names[this.#to] ?? this.#seen, mix: eased(now, this.#at, this.#long) };
  }
  // The chord `e`, first, and those of its progression that have been heard, or are next. One that is all in it is left out: it would be there for as long as the chord is
  #mapped(e, its) {
    const notes = notesOf(e), map = [[its, notes]]; if (notes.length < 2) return null;
    if (!e.prog || !e.tones) return map;
    const chart = new Map(e.prog.map((numeral, i) => [named(numeral, e.roots?.[i], e.key), e.tones[i] ?? []]));
    // Kaleidoblot can fold in a print before its first chord arrives.
    // Reserve the places already in use, including a triad under its seventh.
    const taken = new Set([...chart.keys()].map(c => this.#of.get(c)));
    taken.add(its);
    const spare = this.#blot ? this.#names.map((_, i) => i).filter(i => !taken.has(i)) : [];
    for (const [chord, tones] of chart) {
      const place = this.#of.get(chord) ?? spare.shift();
      if (place != null && place !== its && !tones.every(n => notes.includes(n))) map.push([place, tones]);
    }
    if (spare.length) {
      // As in Far afield, share pitches outside the entire chart among
      // unused prints. A vote needs at least two distinct pitch classes.
      const used = new Set([...notes, ...e.tones.flat()]);
      const outside = Array.from({ length: 12 }, (_, i) => ((e.roots?.[0] ?? 0) + i) % 12).filter(n => !used.has(n));
      const extra = spare.slice(0, Math.floor(outside.length / 2));
      extra.forEach((place, i) => map.push([place, outside.filter((_, j) => j % extra.length === i)]));
    }
    return map;
  }
  get notes() { return this.#map?.[0][1]; }  // of the chord that sounds
  // What between() said, for a picture that is PULLED. The picture begins each new map at the first of it, all of that: and so it is, as the chord has just arrived
  live({ from, to, mix }, shift = 0) {
    if (!this.#map) return { from, to, mix };
    const here = to === this.#names[this.#map[0][0]];
    const map = this.#departure ? [this.#departure, ...this.#map.filter(([i]) => i !== this.#departure[0])] : this.#map;
    const chords = Object.fromEntries(map.map(([i, notes]) => [this.#names[i], notes.map(n => 100 * (n + shift))]));
    if (here && this.#departure) return { chords };
    return !here ? { chords, to, mix } : mix < 1 ? { chords, to: from, mix: 1 - mix } : { chords };
  }
}

export class Art {
  study = null;           // what is seen, one of `studies`, or null
  muted = new Set();      // the signals that are kept from it
  settings = {};          // each one's own, by its name: studyInfo(name).control and .patterns; and `tonics`, their patterns ByChord, for each key, from C, that one was chosen in
  #still = matchMedia("(prefers-reduced-motion: reduce)");  // then a picture stays at one pattern
  #root; #failed; #sound; #view = null; #last = null; #k = 0; #pace = null; #backbeat = null; #changes = null; #way; #chord = null; #held = 0; #tune; #voyage = null; #rounds = null; #sway = null; #timed = null; #take;  // #last: the time it was given last, or null at rest; #k: the step that sounds; #way: the pattern that is chosen, or how they change; #held: when the chord was last given; #timed: since when, and how many pictures there were
  // Start with the score at Play. During a take, a written edit reaches the
  // print only when the player gets there. Stop returns to the latest score.
  #score = null; #opening = null; #bound = null; #running = false;
  #remembers = false; #catchUp = false; #previous = []; #turn = []; #step = null;
  get melody() { return this.#view?.melody ?? null; }
  setScore(data, key) {
    const s = data?.current, start = this.#opening;
    if (!s && !this.#score) return;
    this.#score = s ? {
      name: s.name, metre: s.metre, in_two: s.in_two, key,
      written: lineOf(s, key), binding: data.original ? lineOf(data.original, key) : undefined,
    } : null;
    // A 1×/2× change still plays the same written beats. Each clock tick
    // and attack carries the speed of the bar that produced it.
    if (!this.#running || !s || !start || s.name !== start.name || s.metre !== start.metre ||
        s.beats !== start.written.beats) this.#begin();
  }
  #begin() {
    this.#opening = this.#score;
    this.#previous = []; this.#turn = []; this.#step = null;
    this.#bind();
  }
  #bind() {
    const score = this.#view && this.#remembers && !this.muted.has("melody") ? this.#opening : null;
    if (score === this.#bound) return;
    this.#view.setMelody(score && { written: score.written, binding: score.binding });
    this.#bound = score;
    this.#catchUp = !!score;
  }
  // Changing pictures mid-tune (or changing renderer) starts a fresh clock.
  // Only the last pass and this one can still contribute notes to the print.
  // Unravel also hears the clocks through rests and the accompaniment.
  #prefix() { return this.#previous.concat(this.#turn); }
  #remember(e) {
    if (e.ghost) return;
    if (e.kind === "step" && e.bar >= 0) {
      const score = this.#opening, span = score.written.beats, pass = Math.floor(position(score, e) / span);
      if (this.#step && pass !== Math.floor(position(score, this.#step) / span)) {
        this.#previous = this.#turn;
        this.#turn = [];
      }
      this.#step = e;
    } else if (!(e.kind === "melody" && e.line?.bar >= 0) && !["bass", "bassheld", "chord", "stab"].includes(e.kind)) {
      return;
    }
    this.#turn.push(e);
  }
  // Notes heard while the tab was hidden are too old for a gesture, but
  // still belong to the tune when the picture comes back.
  skipped(e) {
    if (!this.#opening) return;
    this.#remember(e);
    if (this.study === UNRAVEL) this.#view?.skipped();
    if (this.#bound) this.#catchUp = true;
  }

  // What plays, by name. Another tune is another island
  set tune(name) {
    if (name === this.#tune) return;
    this.#tune = name;
    if (this.study === ISLANDS) this.show(ISLANDS);
  }

  // Where the sound comes from: the engine, or a recording (recording.js). What is seen begins again with it
  set sound(its) { if (its === this.#sound) return; this.#sound = its; this.setScore(null); this.show(this.study); }

  // The same performance can acquire a new audio clock. Only the
  // spectrogram taps its samples. Keep the other drawings on their canvas.
  replaceEngine(engine) {
    this.#sound = engine;
    if (OWN.has(this.study)) this.show(this.study);
  }

  // root: the element that it fills. failed(name): it could not be drawn. sound: the engine (engine.js), for those that are drawn from it
  constructor(root, failed, sound) {
    this.#root = root; this.#failed = failed; this.#sound = sound;
    this.#still.addEventListener("change", () => { this.show(this.study); this.badge(this.#badgeRoot); });
  }
  // The small M and the gallery print share the attacks as heard, before
  // a picture chooses its own voices, changes pitches or stretches time.
  #badgeRoot; #badge; #inkTime = null; #inkChord;
  get liveMark() { return this.#still.matches ? null : this.#badge?.canvas; }
  badge(root) {
    this.#badge?.dispose();
    this.#badge = null;
    this.#badgeRoot = root;
    if (!root) return;
    try {
      this.#badge = mountStudy(root, INK, {
        values: { mark: "m", medium: "rgb", transparent: true, relativePitch: true },
        onError: () => { this.#badge = null; },
      });
    } catch { /* The header falls back to its static icon. */ }
  }
  #ink(now, events, key, held, reset) {
    const print = this.study === INK ? this.#view : null;
    const badge = this.#badge?.canvas.width > 1 ? this.#badge : null;
    if (reset || (now == null && this.#inkTime != null)) {
      this.#badge?.frame(null);
      print?.frame(null);
      this.#inkTime = this.#inkChord = null;
    }
    // Keep the last instant of a paused recording on screen even if the
    // listener changes palette or switches between letters.
    if (held && now != null) { now = this.#inkTime ?? 0; events = []; }
    // Small corrections to the audio clock must not restart a stroke.
    if (now != null && this.#inkTime > now && this.#inkTime - now < 1) now = this.#inkTime;
    this.#inkTime = now;
    const previous = this.#inkChord;
    if (now != null) this.#inkChord = events.findLast(e => e.kind === "chord") ?? previous;
    if (!print && !badge) return [];
    const pulses = now == null || !events.length ? [] : signals(events, previous, true);
    const tonic = now == null ? key : this.#inkChord?.key ?? key;
    // A zero-time frame lets changes of key or palette repaint a still.
    badge?.frame(now ?? 0, pulses, { tonic });
    if (!print) return [];
    const given = pulses.filter(s => !this.muted.has(s.name) && s.name !== "clock" && s.name !== "drum");
    print.frame(now ?? 0, given, { ...this.values, tonic, relativePitch: true });
    return given;
  }
  show(name) {
    this.#view?.dispose();
    this.#view = this.#last = this.#bound = null; this.study = name;
    this.#catchUp = false;
    this.#remembers = name && studyInfo(name)?.supportsMelody;
    if (!name) return;
    if (name === BLOT) this.values.drift ??= AFIELD_DRIFT;
    this.#mount();
  }
  #mount() {
    const name = this.study; this.#timed = null;
    const onError = () => { if (this.study !== name) return; if (name !== LEAVES || onPage) { this.#failed(name); return; } onPage = true; this.#mount(); };
    try {
      this.#view = OWN.get(name)?.mount(this.#root, { onError, sound: this.#sound, still: this.#still.matches, prefix: () => this.#prefix() }) ??
        mount(this.#root, name, { onError, quality: "playback", ...(BY_CARD.has(name) && inSoftware() ? { renderer: "canvas" } : {}), values: this.#named });
      if (name === INK) this.#view.canvas.dataset.ready = "true";  // drawn synchronously
    } catch (e) { queueMicrotask(onError); }
    this.#bound = null;
    if (this.#view) this.#bind();
    this.#edge = null; if (this.beside && this.#byCard) this.#look();
  }
  get #byCard() { return this.#root.querySelector("canvas")?.dataset.renderer === "webgl2"; }
  // Once a frame, while there is music: with fewer than twenty pictures a second, for two seconds, it goes on without the card, and so do those that are seen after it
  #keepUp() {
    if (!BY_CARD.has(this.study) || software || !this.#byCard) return;
    const now = performance.now(), its = this.#timed;
    if (!its || now - its.last > 1000) { this.#timed = { from: now, last: now, n: 0 }; return; }  // (the page was not in front)
    its.last = now; its.n++; if (now - its.from < 2000) return;
    if (1000 * its.n < 20 * (now - its.from)) { software = true; this.#view.dispose(); this.#view = null; this.#mount(); } else this.#timed = null;
  }
  // The colour at the picture's edge, as [red, green, blue], for what is beside it. What the card has drawn can be read only until it is on the screen: so then it is read
  // as it is drawn, when the picture begins, when the music stops, and in between if somebody has asked since. That holds the page up a little: so only if there is something `beside` it
  beside = false; #edge = null; #asked = false;
  get edge() { if (this.#byCard) this.#asked = true; else this.#look(); return this.#edge; }
  #look() {
    const c = this.#root.querySelector("canvas"); this.#asked = false; if (!c) return;
    try {
      const g = Object.assign(document.createElement("canvas"), { width: 1, height: 1 }).getContext("2d"); g.drawImage(c, 1, c.height / 2, 2, 2, 0, 0, 1, 1);
      const [r, green, b, there] = g.getImageData(0, 0, 1, 1).data; if (there === 255) this.#edge = [r, green, b];
    } catch (e) {}
  }
  get #named() {
    if (this.#remembers || this.study === scroll.title) return this.values;  // a pinned print is there before Play
    return this.study === ISLANDS && this.#tune ? { seed: this.#tune } : {};
  }
  get island() { const { seed, phase, loading } = (this.study === ISLANDS && this.#root.querySelector("canvas")?.dataset) || {}; return seed && !loading ? { name: seed, phase } : null; }  // the one that is seen, and what is being done to it
  get even() { return this.study === LEAVES && !this.values.pattern; }  // then no part of it is more than another
  get pattern() { return this.#root.querySelector("canvas")?.dataset.pattern; }  // the one that is seen, or most of it, in a picture that has patterns
  get blend() { return this.#view?.blend ?? []; }  // all that are, and how much of it each is
  get values() { return this.settings[this.study] ??= {}; }
  previewScroll() {
    if (this.study === scroll.title && !this.#running) this.#view?.frame(0, [], this.values);
  }
  // Once a frame: the time, or null if there is no music, the events that have come due since the last, and of the music: its scale, in cents above
  // the home note, how long a beat is, and how many a bar has; its key, from C, and the root of the chord, from the home note. Of a recording also whether it is held, and then the picture stands
  // still, and `take`: with another it begins again. Returns the signals it was given
  frame(now, events, how) {
    if (this.#running && now == null) this.#begin();
    this.#running = now != null;
    if (this.#remembers && this.#view) this.#bind();
    const given = this.#given(now, events, how);
    if (this.#running && this.#opening) for (const e of events) this.#remember(e);
    if (this.#asked && now != null && this.#byCard) this.#look();
    return given;
  }
  #given(now, events, { scale = [], beat = 0.5, metre = 4, key = 0, root = 0, held = false, take } = {}) {
    const reset = take !== this.#take;
    if (reset) { this.#take = take; this.#last = this.#chord = null; }
    if (this.study === INK) return this.#ink(now, events, key, held, reset);
    if (this.#badge) this.#ink(now, events, key, held, reset);
    if (!this.#view) return [];
    if (this.study === UNRAVEL) {
      this.#view.frame(now, events, { score: this.#opening, name: this.#tune,
        wheel: document.documentElement.classList.contains("wheel-open") }, this.values);
      return [];
    }
    if (now != null && !this.#root.clientWidth) {  // on a phone another tab may be in front
      if (this.#bound) this.#catchUp = true;
      return [];
    }
    if (held && now != null) { now = OWN.has(this.study) ? null : this.#last; events = []; }
    if (OWN.has(this.study)) { this.#view.frame(now, events, { scale, beat, metre, key, root }, this.values); return []; }
    if (now == null) {
      if (this.#last != null && !STAYS.has(this.study)) { this.#view.frame(null); if (this.beside && this.#byCard) this.#look(); }
      this.#last = null;
      return [];
    }
    if (this.#catchUp && this.#last != null) this.#view.frame(null);
    if (this.#last == null) { this.#changes = null; this.#backbeat = this.study === "Harmonium" ? new Backbeat() : null; this.#view.frame(null); this.#voyage = this.study === ISLANDS ? new Voyage() : null; this.#rounds = this.study === LEAVES ? new Rounds() : null; this.#sway = this.#rounds && new Sway(); this.#pace = MOVES[this.study] ? new Pace(this.study) : null; if (this.#pace) this.#view.frame(0); }
    else if (now < this.#last && this.#last - now < 1) now = this.#last;  // the page's clock is put right now and then, by a little; to a picture an earlier time is a new beginning
    const passed = this.#last == null ? 0 : now - this.#last; this.#last = now; this.#keepUp(); if (!this.#view) return [];
    const lead = LEADS[this.study];
    this.#k = events.findLast((e) => e.kind === "step")?.k ?? this.#k;
    let given = signals(events, this.#chord, EACH_NOTE.has(this.study), this.#bound, this.study === scroll.title)
      .filter(({ name }) => !this.muted.has(name) && (!lead || lead.includes(name)));
    this.#chord = events.findLast((e) => e.kind === "chord") ?? this.#chord;
    if (AS_IT_SOUNDS.has(this.study)) given = given.map((s) => asItSounds(s, this.#chord?.key));
    if (this.#voyage && this.#root.clientWidth < 0.75 * this.#root.clientHeight) {
      given = given.map((s) => (s.name === "melody" && s.pitch != null ? { ...s, pitch: midmost(s.pitch) } : s));
    }
    const soft = !this.muted.has("melody") && SOFT[this.study];
    if (soft) given = given.map((s) => ({ ...s, amount: s.amount * (soft[s.name] ?? 1) }));
    if (this.study === HELD && this.#chord && !this.muted.has("chord")) {
      const { t, dur = 0, root, key = 0 } = this.#chord, left = t + dur - now;
      if (given.some((s) => s.name === "chord")) this.#held = now;
      else if (now - this.#held > AGAIN_AFTER && left > 0) { given.push(asItSounds({ name: "chord", t: now, amount: 0.001, pitch: 100 * root, duration: left, source: "held" }, key)); this.#held = now; }
    }
    if (this.study === "Substrate") given = given.map((s) => ({ ...s, amount: ON_THE_BEAT[this.#k % 4] }));
    if (this.study === LEAVES) given = given.filter((s) => s.source !== "stab").map((s) => (s.name === "melody" ? { ...s, amount: ON_THE_BEAT[this.#k % 4] } : s));  // a chord once, as it comes; and in two of the patterns only a strong note of the melody shows a photograph: so those on the beat do
    if (this.#backbeat) given = this.#backbeat.turn(events, given, this.#chord?.key);
    const way = this.values.pattern ?? "";
    if (way !== this.#way) { this.#changes = null; this.#way = way; }
    if (LED.has(this.study) && !this.#still.matches && !this.#changes) {
      if (way === SHUFFLED) this.#changes = new Changes(this.study, this.pattern);
      else if (!way) this.#changes = new ByChord(this.study, this.pattern);
    }
    let pattern = this.#changes?.between(now, this.muted.has("chord") ? events.filter((e) => e.kind !== "chord") : events, this.values.tonics);
    // The remembered lead is measured from the opening key. After a
    // modulation keep the chord votes and other voices on that same grid.
    const shift = this.study === BLOT && this.#bound ? (this.#chord?.key ?? key) - this.#bound.key : 0;
    if (shift) given = given.map(s => s.pitch != null && s.position == null ? { ...s, pitch: s.pitch + 100 * shift } : s);
    if (PULLED.has(this.study) && this.#changes?.live) {
      pattern = this.#changes.live(pattern, shift); const { notes } = this.#changes;
      if (pattern.chords) given = given.flatMap((s) => (s.name === "chord" ? notes.map((n) => ({ ...s, pitch: 100 * (n + shift) })).reverse() : s));  // the root is the last
    }
    if (this.#voyage) { const { drift, clock } = this.#voyage.pace(now, events, beat, metre, this.values.drift); this.#view.frame(now, [...given, ...clock], { ...this.#named, drift }); return given; }
    if (this.#rounds) {
      const { from, to, mix } = this.#rounds.between(now, events, beat, metre), t = this.#sway.time(passed, given, !way);
      const pattern = !way ? EVEN : way !== IN_TURN ? way : this.#still.matches ? WAYS[0] : mix ? { from, to, mix } : from;
      this.#view.frame(t, given.map((s) => ({ ...s, t })), { drift: this.values.drift, tune: { photos: this.values.photos ?? PHOTOS.initial }, pattern });
      return given;
    }
    if (!this.#pace) {
      let pulses = given;
      if (this.#catchUp) {
        const past = this.#prefix().filter(e => e.kind === "melody" || e === this.#step);
        pulses = signals(past, null, false, this.#bound).concat(given);
        this.#catchUp = false;
      }
      this.#view.frame(now, pulses, pattern ? { ...this.values, pattern } : this.values);
      return given;
    }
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
