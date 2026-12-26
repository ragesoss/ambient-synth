// On the audio thread, after Csound: the notes, and which block of Csound's each block of the context's is.
// Csound counts its blocks on a third channel, from 1.

registerProcessor("clock", class extends AudioWorkletProcessor {
  process([input], [output]) {
    const block = input.length > 2 ? input[2][0] : 0;
    if (!block) return true;
    const origin = currentFrame - block * input[2].length;  // the frame block 0 would have begun at
    if (origin !== this.origin && block < 2 ** 24) this.port.postMessage(this.origin = origin);  // past that (12 hours) the count is rounded
    output.forEach((side, i) => side.set(input[i]));
    return true;
  }
});
