// A recording of your own, that moves the pictures as our music does. It is played as it is, by the browser, and it stays there: nothing of it is sent anywhere.
//
// Nobody knows its notes. The adapter of Stray Signals (stray-signals-audio.js) hears where something begins, in the bass, in the middle, or as a drum does, and what may be the beat. Here
// that is made into what the conductor would say of our own music (ambient/conductor.py), and so art.js can do with it all that it does with that: which chord it is and which key is worked
// out here. All of these are guesses. It stands in for the engine (engine.js) too, for a picture that is drawn from the sound (spectrogram.js): context, offset, latency() and tap().
import { detector } from "./stray-signals-audio.js";
import { RATE } from "./boot.js";

const SHORT = 1024, LONG = 4096;  // samples: a short piece of the sound shows when a note begins, and a long one which it is
const between = (x, a, b) => Math.min(b, Math.max(a, x)), round12 = (n) => ((Math.round(n) % 12) + 12) % 12;

// Which chord is in the sound, a major or a minor triad: {root, minor, notes}, from C, in semitones; or null. bins: how loud, in dB, each frequency is, `hz` apart
const TRIADS = Array.from({ length: 24 }, (_, i) => ({ root: i % 12, minor: i > 11, notes: [0, i > 11 ? 3 : 4, 7].map((n) => (i + n) % 12) }));
export function chordIn(bins, hz) {
  const has = new Float64Array(12);
  for (let i = Math.max(2, Math.ceil(90 / hz)); i * hz < 1550 && i < bins.length - 2; i++) {
    const [left, top, right] = [bins[i - 1], bins[i], bins[i + 1]]; if (!(top > -72 && top > left && top >= right && top - Math.max(bins[i - 2], bins[i + 2]) > 6)) continue;
    const off = (left - right) / 2 / (left - 2 * top + right) || 0; has[round12(69 + 12 * Math.log2(hz * (i + off) / 440))] += 10 ** (top / 20);
  }
  const all = has.reduce((a, b) => a + b), much = ({ root, notes }) => notes.reduce((sum, n) => sum + has[n], 0.2 * has[root]);
  if (!all) return null;
  const best = TRIADS.reduce((a, b) => (much(b) > much(a) ? b : a)); return much(best) > 0.5 * all ? best : null;
}

// Which key it is in, from the notes of the last half minute or so: that whose own notes are the most of them (the weights are Krumhansl's and Kessler's, 1982). Another has to be clearly better
const KEPT = 30, ENOUGH = 8, CLEARLY = 0.06, SCALES = [[0, 2, 4, 5, 7, 9, 11], [0, 2, 3, 5, 7, 8, 10]];
const WEIGHTS = [[6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88], [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]];
const even = (all) => { const mean = all.reduce((a, b) => a + b) / 12, off = all.map((x) => x - mean), size = Math.hypot(...off) || 1; return off.map((x) => x / size); }, SHAPES = WEIGHTS.map(even);
export class Key {
  #has = Array(12).fill(0); #at = 0; #is = null;
  hear(t, notes, much = 1) { const less = Math.exp(-Math.max(0, t - this.#at) / KEPT); this.#at = t; this.#has = this.#has.map((x) => x * less); for (const n of notes) this.#has[round12(n)] += much; }
  // {home: from C, scale: in cents above it}; before there is enough to go by, C, and every note is in it
  get now() {
    if (this.#has.reduce((a, b) => a + b) >= ENOUGH) {
      const has = even(this.#has), like = (home, minor) => has.reduce((sum, x, n) => sum + x * SHAPES[minor][(n - home + 12) % 12], 0); let best = this.#is, most = best ? like(best.home, best.minor) + CLEARLY : -Infinity;
      for (let i = 0; i < 24; i++) { const its = like(i % 12, i > 11 ? 1 : 0); if (its > most) { most = its; best = { home: i % 12, minor: i > 11 ? 1 : 0 }; } }
      this.#is = best;
    }
    return this.#is ? { home: this.#is.home, scale: SCALES[this.#is.minor].map((n) => 100 * n) } : { home: 0, scale: Array.from({ length: 12 }, (_, n) => 100 * n) };
  }
}

// The beat, in sixteenths, four beats to a bar: some pictures go by nothing else, and would stand still. So where none is heard it goes on as it was, and it begins with two a second. `heard`:
// when the adapter had a beat, and `bpm`, how many it takes there to be in a minute. Then the beat that is the nearest is moved to it
export class Beat {
  long = 0.5; #next = null; #k = 0;  // long: of a beat, in seconds; #next: when sixteenth #k is due
  until(now, heard = [], bpm = null) {
    this.#next ??= now; const out = [];
    for (const t of heard) { if (bpm) this.long = 60 / bpm; const one = this.long / 4, k = 4 * Math.round((this.#k + (t - this.#next) / one) / 4); this.#next = t + (this.#k - k) * one; }
    for (; this.#next <= now; this.#next += this.long / 4) out.push({ kind: "step", t: this.#next, k: this.#k++ % 16 });
    return out;
  }
}

// What the adapter heard, as the conductor's events: from the pulses of one frame, and the two spectra that they were found in
const AS = { bass: "bass", melody: "melody", pluck: "arp", drum: "drum" }, MIDDLE = 1200;  // cents, from the home note under middle C
export class Listener {
  #detect; #rate; #key = new Key(); #beat = new Beat(); #chord = null;
  key = 0; scale = this.#key.now.scale;
  constructor(rate) { this.#rate = rate; this.#detect = detector(rate); }
  get beat() { return this.#beat.long; }
  hear(time, short, long) {
    const { pulses, bpm } = this.#detect(time, short, long), out = [], at = (cents) => cents - 100 * this.key + MIDDLE;
    for (const { name, t, amount, pitch } of [...pulses].sort((a, b) => (b.name === "chord") - (a.name === "chord"))) {  // the chord first, as it may bring another key
      if (name === "clock") continue;
      if (name !== "chord") {
        if (pitch != null) this.#key.hear(t, [pitch / 100], amount);
        out.push({ kind: AS[name], t, v: amount, ...(pitch != null && { at: at(pitch) }), ...(name === "drum" && { part: this.#drum(short) }) }); continue;
      }
      const its = chordIn(long, this.#rate / 2 / long.length) ?? { root: round12(pitch / 100), notes: [round12(pitch / 100)] }, last = this.#chord; this.#key.hear(t, its.notes);
      ({ home: this.key, scale: this.scale } = this.#key.now); this.#chord = { t };
      const above = its.notes.map((n) => (n - this.key + 12) % 12), root = above[0];  // each at the root or over it
      out.push({ kind: "chord", t, v: amount, key: this.key, root, name: `${its.root}${its.minor ? "m" : ""}`, notes: above.map((n) => ({ at: 100 * (n < root ? n + 12 : n) })), dur: between(t - (last?.t ?? t - 2), 0.8, 4) });
    }
    return [...out, ...this.#beat.until(time, pulses.filter((p) => p.name === "clock").map((p) => p.t), bpm)].sort((a, b) => a.t - b.t);
  }
  #drum(bins) {  // a cymbal, or a snare drum, by whether most of it is over 6 kHz; the adapter has no more than these
    const hz = this.#rate / 2 / bins.length, some = (from, to) => { let sum = 0; for (let i = Math.ceil(from / hz); i < to / hz && i < bins.length; i++) sum += 10 ** (bins[i] / 10); return sum; }; return some(6000, 18000) > some(150, 6000) ? "hat" : "snare";
  }
}

export class Recording {
  parts = false;  // it is not known who plays what
  offset = 0;  // from its time to the context's
  #audio = new Audio(); #guard; #quiet; #short; #long; #hear; #queue = []; #clock = null; #begun = false; #take = 0; #sleep; #gone = false; #url; #tapping = null;
  // file: a File. guard: where guard.js is. onChange: it plays, or not any more, or how long it is has become known. onFault(what is wrong): it cannot be played
  constructor(file, guard, { onChange = () => {}, onFault = () => {} } = {}) {
    this.name = file.name.replace(/\.[^.]+$/, ""); this.#guard = guard;
    const a = this.#audio, context = this.context = new AudioContext({ latencyHint: "playback", sampleRate: RATE });
    const from = context.createMediaElementSource(a), look = (size) => { const node = new AnalyserNode(context, { fftSize: size, smoothingTimeConstant: 0 }), bins = new Float32Array(size / 2); from.connect(node); return () => { node.getFloatFrequencyData(bins); return bins; }; };
    this.#short = look(SHORT); this.#long = look(LONG); this.#quiet = new GainNode(context); from.connect(this.#quiet).connect(context.destination);
    for (const what of ["play", "pause", "durationchange", "ended"]) a.addEventListener(what, () => { if (!this.#gone) onChange(); });
    a.addEventListener("ended", () => { this.#begun = false; this.#anew(); });
    a.addEventListener("seeking", () => this.#anew());
    let asked = 0; const url = this.#url = URL.createObjectURL(file);
    a.addEventListener("error", () => { if (!this.#gone && asked++ < 3) setTimeout(() => { if (!this.#gone) a.src = url; }, 150 * asked); else if (!this.#gone) onFault("This browser cannot play that file."); });  // (WebKit on Linux refuses one now and then, and plays it when it is asked again)
    this.#anew(); a.preload = "auto"; a.src = url;
  }
  #anew() { this.#hear = new Listener(this.context.sampleRate); this.#queue = []; this.#clock = null; this.#take++; }

  get playing() { return !this.#audio.paused && !this.#audio.ended; }
  get held() { return this.#begun && !this.playing; }  // it goes on from there
  get at() { return this.#audio.currentTime; }
  set at(t) { this.#audio.currentTime = t; }
  get long() { return Number.isFinite(this.#audio.duration) ? this.#audio.duration : 0; }  // seconds; 0: not known (yet)
  set volume(db) { this.#quiet.gain.setTargetAtTime(Number.isFinite(db) ? 10 ** (db / 20) : 0, this.context.currentTime, 0.02); }
  // In a tap, as a browser lets sound begin only there
  async play() { clearTimeout(this.#sleep); this.#begun = true; await Promise.all([this.context.resume(), this.#audio.play()]); }
  pause() { this.#audio.pause(); this.#sleep = setTimeout(() => this.context.suspend(), 1000); }
  dispose() {
    this.#gone = true; clearTimeout(this.#sleep); this.#audio.pause(); this.#audio.removeAttribute("src"); this.#audio.load(); URL.revokeObjectURL(this.#url); this.context.close();
  }

  // Seconds from when a sound is made to when it is heard
  latency() { return this.context.outputLatency || this.context.baseLatency || 0; }
  // As the engine's: a port that is sent all that is heard, or null. The guard is beside the way to the speakers here, and not in it
  tap(port) {
    const its = this.#tapping = {};
    this.#beside().then((node) => { if (this.#tapping === its) node.port.postMessage({ tap: port }, port ? [port] : []); }, () => {});
  }
  #beside() {
    return this.guarded ??= this.context.audioWorklet.addModule(this.#guard).then(() => {
      const node = new AudioWorkletNode(this.context, "guard", { channelCount: 2, channelCountMode: "explicit", outputChannelCount: [2] });
      this.#quiet.connect(node).connect(new GainNode(this.context, { gain: 0 })).connect(this.context.destination); return node;
    });
  }

  // Once a frame, what art.js is to be given: {now, events, how}. now: null before it is played and when it is over. What is found in the sound is found before that is heard, and waits until then
  frame() {
    const a = this.#audio, page = performance.now() / 1000, how = { take: this.#take, held: !this.playing, beat: this.#hear.beat, metre: 4, key: this.#hear.key, scale: this.#hear.scale };
    if (!this.#begun) return { now: null, events: [], how };
    if (!this.playing || a.seeking || a.readyState < 2) { this.#clock = null; return { now: 0, events: [], how: { ...how, held: true } }; }
    this.#queue.push(...this.#hear.hear(a.currentTime, this.#short(), this.#long()));
    this.offset = this.context.currentTime - a.currentTime;
    const its = a.currentTime - this.latency() - page; this.#clock = this.#clock == null || Math.abs(its - this.#clock) > 0.25 ? its : this.#clock + (its - this.#clock) * 0.05;  // (in some browsers its time goes in steps)
    const now = Math.max(0, this.#clock + page), n = this.#queue.findIndex((e) => e.t > now);
    return { now, events: this.#queue.splice(0, n < 0 ? this.#queue.length : n), how };
  }
}
