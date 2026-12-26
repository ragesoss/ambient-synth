// A worker that renders single notes to samples (web/notes.js, `render`), as fast as it can compute them.
//
// It has one Csound for as long as the page lives: Safari does not give back the memory of one that is finished with,
// and slows to a crawl at the ninth. The library only runs on an audio thread, so this is one, as far as the library
// asks: the few things it uses are here, and `perform` calls for the sound.

import { boot, fill, start } from "./boot.js";
import { score, STOP } from "./notes.js";

const BLOCK = 128, PART = 375;  // how many samples to a block, and how many blocks are computed at a time
let Processor, processor, port;

Object.assign(globalThis, {
  window: globalThis, AudioContext: class {}, AudioNode: class {}, AudioWorkletGlobalScope: globalThis,
  AudioWorkletProcessor: class { constructor() { this.port = port; } },
  registerProcessor(name, type) { Processor = type; },
  AudioWorkletNode: class {
    constructor(context, name, options) {
      const ends = new MessageChannel();
      this.port = ends.port1;
      port = ends.port2;
      processor = new Processor(options);
    }
  },
});
const context = { state: "running", resume() {}, audioWorklet: { addModule: (url) => import(url) } };

let cs, blocks = 0, stops = 0;  // Csound; how many blocks it has computed, and how many stops it has been told of

// The next blocks of sound: left, right, and the number of each block
function perform(n) {
  const out = [0, 1, 2].map(() => new Float32Array(n * BLOCK));
  processor.process([[]], [out]);
  if (out[2][0] !== Math.fround(blocks + 1)) throw new Error("the sound engine lost count");
  blocks += n;
  return out;
}

const does = {
  async begin({ library, orchestra, rate }) {
    globalThis.sampleRate = rate;
    ({ cs } = await boot(context, library, orchestra, 3));
    await start(cs);
  },

  // a recording: [table, samples] each
  async keep({ tables }) { await fill(cs, tables, () => perform(1)); },

  // A part at a time, with the notes that begin in it: Csound keeps 16 KB for each note still to begin, and goes through
  // them all to place another
  async render({ notes, frames, rate }) {
    const length = Math.ceil(frames / BLOCK), parts = Array.from({ length: Math.ceil(length / PART) }, () => []);
    for (const n of notes) parts[Math.floor(n.frame / BLOCK / PART)]?.push({ ...n, stops });  // none that begins after the end
    const zero = -(blocks + 1) * BLOCK, left = new Float32Array(length * BLOCK), right = new Float32Array(length * BLOCK);
    for (const [i, part] of parts.entries()) {
      for (const lines of score(part, zero, rate)) await cs.inputMessage(lines);
      const [l, r] = perform(Math.min(PART, length - i * PART));
      left.set(l, i * PART * BLOCK);
      right.set(r, i * PART * BLOCK);
    }
    // whatever was cut off by the end does not reach into the next
    stops += 1;
    await cs.inputMessage(`i ${STOP} 0 0.01 ${stops}`);
    perform(8);
    return [left, right];
  },
};

let queue = Promise.resolve();
globalThis.onmessage = ({ data: { id, what, ...asked } }) => {
  queue = queue.then(() => does[what](asked)).then(
    (sound) => postMessage({ id, sound }, (sound || []).map((s) => s.buffer)), (e) => postMessage({ id, error: e.message }));
};
