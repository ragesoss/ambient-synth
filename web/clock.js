// On the audio thread: Csound kept to the context's clock, and the notes it makes.
//
// Csound counts the blocks it has computed, and a browser does not always ask for every one: as a suspended context goes
// on, Chrome often runs for two to four blocks before its audio worklets join in. Each would leave Csound, and every note
// it has been sent, that much late from then on. So Csound computes here as many blocks as the clock has moved on: its
// block n is always the one that begins n blocks after the same frame.

const BLOCK = 128, AT_ONCE = 8;  // samples to a block, and how many blocks it computes at one time, at most, to catch up
let zero = null;  // that frame: where block 0 would have begun

const kept = (Csound) => class extends Csound {
  #frame = -Infinity;  // the first of the block that the context is at
  #block = 0;  // the last that Csound computed

  process(inputs, outputs) {
    // the clock, too, stands still for a block or two now and then, while the page changes its nodes, and is then right again
    this.#frame = Math.max(currentFrame, this.#frame + BLOCK);
    if (zero === null) {
      this.#compute(inputs, outputs);
      if (this.#block) zero = this.#frame - this.#block * BLOCK;
    } else for (let n = 0; n < AT_ONCE && zero + this.#block * BLOCK < this.#frame; n++) this.#compute(inputs, outputs);
    return true;
  }

  #compute(inputs, outputs) {
    super.process(inputs, outputs);
    const count = outputs[0][2]?.[0];  // the orchestra's own, on a third channel, from 1. Past 2 ** 24 (12 hours) it is rounded
    this.#block = count < 2 ** 24 ? count : this.#block + 1;
  }
};

const { registerProcessor } = globalThis;
globalThis.registerProcessor = (name, Processor) => {
  const csound = name === "csound-singlethread-worklet-processor";  // the library's, which comes after this
  if (csound) globalThis.registerProcessor = registerProcessor;
  registerProcessor.call(globalThis, name, csound ? kept(Processor) : Processor);
};

// After it: the sound without the count. Tells the page that frame, once Csound has begun
registerProcessor("clock", class extends AudioWorkletProcessor {
  told = null;

  process([input], [output]) {
    if (zero !== this.told) this.port.postMessage(this.told = zero);
    output.forEach((side, i) => input[i] && side.set(input[i]));
    return true;
  }
});
