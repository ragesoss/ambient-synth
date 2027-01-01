// Between Csound and the speakers, on the audio thread: tells the page the time, five times a second (a timer would be
// slowed down in a hidden tab), and never lets invalid audio through. While a picture is drawn from the sound (spectrogram.js) that is sent
// what the speakers get: both sides as one, 1024 samples at a time, and when the first of them is. And so are, one after the other, the channels
// that Csound has beside the two that are heard: the parts by themselves (gkApart in ambient.orc). They go no further than this.
const MANY = 1024, HEARD = 2;
class Guard extends AudioWorkletProcessor {
  constructor() {
    super();
    this.blocks = 0;
    this.bad = false;
    this.signal = false;
    this.tap = null;
    this.heard = new Float32Array(MANY);
    this.parts = null;
    this.port.onmessage = ({ data }) => { this.tap?.close(); this.tap = data.tap; this.many = 0; };
  }

  process([input], [output]) {
    for (let c = 0; c < output.length; c++) {
      const from = input[c] || input[0], to = output[c];
      if (!from) continue;
      for (let i = 0; i < to.length; i++) {
        const x = from[i];
        if (x - x === 0) to[i] = x;  // false for NaN and the infinities
        else { to[i] = 0; this.bad = true; }
      }
      // A level check once per block, without copying samples off this thread.
      if (Math.abs(to[0]) > .0001) this.signal = true;
    }
    if (this.tap) {
      const [left, right] = output;
      if (input.length > HEARD) this.parts ||= new Float32Array((input.length - HEARD) * MANY);
      for (let c = HEARD, to = this.many; to < this.parts?.length; c++, to += MANY) {
        const from = input[c];
        for (let i = 0; i < left.length; i++) { const x = from ? from[i] : 0; this.parts[to + i] = x - x === 0 ? x : 0; }
      }
      for (let i = 0; i < left.length; i++) this.heard[this.many++] = (left[i] + right[i]) / 2;
      if (this.many === MANY) { this.tap.postMessage({ at: (currentFrame + left.length - MANY) / sampleRate, sound: this.heard, parts: this.parts }); this.many = 0; }
    }
    if (this.blocks++ % 75 === 0) {
      this.port.postMessage({ time: currentTime, bad: this.bad, signal: this.signal });
      this.bad = this.signal = false;
    }
    return true;
  }
}
registerProcessor("guard", Guard);
