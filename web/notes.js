// Single notes from the synth's voices, for any page: README.md, "Single notes from your own page".
//
//   const synth = await open(context, { voices: ["Dobro"] });
//   synth.output.connect(context.destination);
//   synth.note({ voice: "Vibes", frequency: 440, start: context.currentTime + 0.1, duration: 1.5, gain: 0.5, pan: -0.5 });
//
// A note is a function of its own values: the same values give the same samples, whatever else sounds and whenever it
// is played. It begins on the frame of the context's clock nearest its start.

import { boot, decode, fetchOk, fill, start, turn } from "./boot.js";
import { changes, points } from "./curves.js";
import { paths, table } from "./voices.js";

export { noteAt } from "./curves.js";

const BLOCK = 128;  // Csound's, and the browser's
const RELAY = 3;  // the orchestra's instruments for these (tools/notes.py)
export const STOP = 5;
const at = (path) => new URL(path, import.meta.url).href;

// What there is to play: { name, about, recorded, pitched }
export const voices = Object.entries(table).map(([name, v]) => Object.freeze(
  { name, about: v.about, recorded: !!v.recording, pitched: v.kind !== "texture" && (v.kind !== "drum" || /kick/i.test(name)) }));

// The voices in a page's AudioContext. voices: the recorded ones it will play, each a download of up to 4 MB. A context
// has one synth: opening it again gives the same one, with any more recorded voices added.
export async function open(context, { voices: recorded = [] } = {}) {
  if (context instanceof OfflineAudioContext) throw new Error("an OfflineAudioContext takes a buffer from render()");
  const recordings = recorded.map((name) => voice(name).recording);
  if (!synths.has(context)) synths.set(context, new Notes(context));
  const synth = synths.get(context);
  await Promise.all([synth.ready, ...recordings.map((r) => synth.keep(r))]);
  return synth;
}

const synths = new WeakMap();  // by context

// The same notes as an AudioBuffer, faster than they would play, and with no need of a tap. Their starts count from its
// beginning; it lasts until the last has ended, or for `duration` seconds.
export async function render(notes, { duration, sampleRate = 48000 } = {}) {
  const checked = notes.map((n) => check(n, sampleRate));
  const frames = duration == null ? Math.max(1, ...checked.map((n) => n.frame + n.frames)) : Math.max(1, Math.round(duration * sampleRate));
  const buffer = new AudioBuffer({ length: frames, numberOfChannels: 2, sampleRate });
  if (!renderers.has(sampleRate)) renderers.set(sampleRate, new Renderer(sampleRate));
  const renderer = renderers.get(sampleRate);
  await Promise.all([renderer.ready, ...notes.map((n) => renderer.keep(table[n.voice].recording))]);
  const sides = await renderer.ask({ what: "render", notes: checked, frames, rate: sampleRate });
  sides.forEach((x, i) => buffer.copyToChannel(x.subarray(0, frames), i));
  return buffer;
}

const renderers = new Map();  // by sample rate

// What one that plays and one that renders have in common: `ready`, and the recordings they are given
class Player {
  kept = new Map();  // each recording asked for, and when it is there
  has = new Set();  // those that are

  // Settles when the recording is there to be played
  keep(recording) {
    if (recording && !this.kept.has(recording)) {
      const there = Promise.all([samples(recording), this.ready]).then(([tables]) => this.put(tables)).then(() => { this.has.add(recording); });
      there.catch(() => this.kept.delete(recording));  // the next to ask tries again
      this.kept.set(recording, there);
    }
    return this.kept.get(recording);
  }
}

class Renderer extends Player {
  constructor(rate) {
    super();
    this.asked = [];
    // by way of a blob: a page may not start a worker from another site's address, but a worker may import from one
    const code = new Blob([`import ${JSON.stringify(at("render.js"))};`], { type: "text/javascript" });
    this.worker = new Worker(URL.createObjectURL(code), { type: "module" });
    this.worker.onmessage = ({ data: { id, sound, error } }) => (error ? this.asked[id].no(new Error(error)) : this.asked[id].yes(sound));
    this.worker.onerror = (e) => this.asked.forEach(({ no }) => no(new Error(`the renderer did not load: ${e.message || at("render.js")}`)));
    this.ready = fetchOk(at("notes.orc")).then((r) => r.text())
      .then((orchestra) => this.ask({ what: "begin", library: at(paths.csound), orchestra, rate }));
    this.ready.catch(() => renderers.delete(rate));
  }

  ask(message, transfer = []) {
    return new Promise((yes, no) => { this.worker.postMessage({ id: this.asked.push({ yes, no }) - 1, ...message }, transfer); });
  }

  put(tables) { return this.ask({ what: "keep", tables }, tables.map(([, sound]) => sound.buffer)); }
}

// A recording as Csound's tables: [table, samples] each
async function samples(recording) {
  const sound = await decode(at(`${paths.recordings}${recording}.flac`));
  return paths.parts[recording].map(([n, from, length]) => [n, sound.slice(from, from + length)]);
}

// The lines that ask for notes, in batches, from a Csound whose block 0 would have begun at the frame `zero`
export function score(notes, zero, rate) {
  const batches = [];
  let room = 0;  // for how many more characters there is in the last of them: Csound keeps what it has not read in 32 KB
  for (const n of notes) {
    const into = n.frame - zero, block = Math.floor(into / BLOCK);
    const line = ["i", RELAY, 0, 0.01, block, n.instrument, n.frames / rate, ...n.values,
      into - block * BLOCK, n.left, n.right, n.brightness, n.motion, n.seed, n.stops, ...n.changes].join(" ");
    if (line.length > room) batches.push([]), room = 10000;
    batches.at(-1).push(line);
    room -= line.length + 1;
  }
  return batches.map((lines) => lines.join("\n"));
}

class Notes extends Player {
  constructor(context) {
    super();
    this.context = context;
    this.output = new GainNode(context);  // the notes, in stereo: connect it to where they should go
    this.stops = 0;
    this.waiting = [];  // notes asked for before the context first ran
    this.ready = this.begin();
    this.ready.catch(() => synths.delete(context));
  }

  async begin() {
    const { context } = this;
    const [orchestra] = await Promise.all([fetchOk(at("notes.orc")).then((r) => r.text()), context.audioWorklet?.addModule(at("clock.js"))]);
    const { cs, node } = await boot(context, at(paths.csound), orchestra, 3);
    const clock = new AudioWorkletNode(context, "clock", {
      channelCount: 3, channelCountMode: "explicit", channelInterpretation: "discrete", outputChannelCount: [2] });
    clock.port.onmessage = ({ data }) => { this.zero = data; this.send(this.waiting.splice(0)); };
    node.connect(clock).connect(this.output);
    // a browser computes only what reaches its speakers: this always does, silently
    clock.connect(new GainNode(context, { gain: 0 })).connect(context.destination);
    await start(cs);
    this.cs = cs;
  }

  put(tables) { return fill(this.cs, tables, () => turn(this.context, this.cs)); }

  // One note, or an array of them: { voice, frequency, start, duration, gain, pan }, and if wanted { brightness, motion,
  // seed, attack, release, vibrato }, and on strings { string, open, pick }. Returns the time it starts, in the context's seconds: `start`, or as soon as it can if
  // that has passed or was left out.
  note(note) {
    if (Array.isArray(note)) return note.map((n) => this.note(n));
    const n = check(note, this.context.sampleRate), { recording } = table[note.voice];
    if (recording && !this.has.has(recording)) throw new Error(`${note.voice} is a recording: open(context, { voices: ["${note.voice}"] })`);
    n.stops = this.stops;
    if (this.zero == null) this.waiting.push(n);
    else this.send([n]);
    return n.frame / this.context.sampleRate;
  }

  // Everything sent so far: what sounds is let go within a few milliseconds, what is still to come never begins.
  stop() {
    this.stops += 1;
    this.waiting = [];
    this.cs.inputMessage(`i ${STOP} 0 0.01 ${this.stops}`);
  }

  send(notes) {
    const { sampleRate, currentTime, baseLatency } = this.context;
    // the audio thread works ahead of currentTime by a buffer
    const soon = Math.ceil((currentTime + (baseLatency || 0) + 0.01) * sampleRate);
    for (const n of notes) n.frame = Math.max(n.frame, soon);
    for (const lines of score(notes, this.zero, sampleRate)) this.cs.inputMessage(lines);
  }
}

function voice(name) {
  if (!Object.hasOwn(table, name)) throw new Error(`no voice ${JSON.stringify(name)}: there are ${Object.keys(table).join(", ")}`);
  return table[name];
}

function check(note, rate) {
  const { instrument, kind, level, low: lowest = 16, strings, pick } = voice(note.voice);
  const number = (key, usual, low, high) => {
    const x = note[key] ?? usual;
    if (typeof x !== "number" || !(x >= low && x <= high)) throw new Error(`a note's ${key} is a number from ${low} to ${high}, not ${x}`);
    return x;
  };
  const { pitched } = voices.find((v) => v.name === note.voice), bends = pitched && kind !== "drum";
  const pitch = points(note, "frequency", pitched ? undefined : 440, lowest, 12000), hz = pitch[0][1];
  if (!bends && (pitch.length > 1 || note.vibrato)) throw new Error(`the pitch of a ${note.voice} does not change`);
  const loud = points(note, "gain", 1, 0, 100), bright = points(note, "brightness", 0.5, 0, 1);
  // whole blocks: a note's length must not depend on where in a block it begins
  const blocks = (seconds) => Math.max(1, Math.round(seconds * rate / BLOCK)) * BLOCK;
  const frames = blocks(number("duration", undefined, 0.01, 3600)), meant = blocks(number("meant", note.duration, 0.01, 3600)), seconds = meant / rate;
  const gain = loud.length > 1 ? 1 : loud[0][1], pan = number("pan", 0, -1, 1);
  let string;
  if (strings) {  // which one, what it sounds if it is open, and where it is picked: if it does not say, on the highest that has it
    const k = number("string", strings.findIndex((x) => x <= hz * 1.03) + 1 || strings.length, 1, strings.length);
    if (!Number.isInteger(k)) throw new Error(`a note's string is a whole number from 1 to ${strings.length}, not ${k}`);
    string = [k, number("open", Math.min(strings[k - 1], hz), 1, 12000), number("pick", pick, 0.001, 0.999)];
  }
  return {
    instrument, frames, frame: Math.round(number("start", 0, 0, 1e9) * rate),
    values: values(kind, hz, level, seconds, number("attack", Math.min(kind === "bass" ? 0.004 : 0.3, seconds / 4), 0.001, 60),
      number("release", Math.min(kind === "bass" ? 0.05 : 0.6, seconds / 3), 0.001, 60), string),
    // equal power, as a StereoPannerNode; one curve for both sides, so that a note and its mirror image are exactly that
    left: gain * side(-pan), right: gain * side(pan),
    brightness: bright[0][1], motion: number("motion", 0.5, 0, 1), seed: Math.round(number("seed", 1, 1, 1e9)),
    changes: [...changes(pitch, loud, bright, note.vibrato), meant === frames ? 0 : seconds],
  };
}

const side = (pan) => Math.sin((1 + pan) * Math.PI / 4);

// p4 to p9 of the voice's instrument (tools/notes.py, `values`)
function values(kind, hz, level, seconds, attack, release, string) {
  switch (kind) {
    case "held": case "texture": return [hz, level, attack, release, 0, 0];
    case "bass": return [hz, level, attack, release, 0, 0.5];
    case "stab": return [hz, level, 0, Math.max(seconds - 0.02, 0.01), 0, 0];
    case "drum": return [level, Math.max(seconds - 0.01, 0.01), hz, 0, 0, 0];
    case "string": return [hz, level, ...string, 0];
    default: return [hz, level, 0, 0, 0, 0];
  }
}
