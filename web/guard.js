// Between Csound and the speakers, on the audio thread: tells the page the time, five times a second (a timer would be
// slowed down in a hidden tab), and never lets invalid audio through. While a picture is drawn from the sound (spectrogram.js) that is sent
// what the speakers get: both sides as one, 1024 samples at a time, and when the first of them is.
const MANY = 1024;
class Guard extends AudioWorkletProcessor {
  constructor() {
    super();
    this.blocks = 0;
    this.bad = false;
    this.tap = null;
    this.heard = new Float32Array(MANY);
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
    }
    if (this.tap) {
      const [left, right] = output;
      for (let i = 0; i < left.length; i++) this.heard[this.many++] = (left[i] + right[i]) / 2;
      if (this.many === MANY) { this.tap.postMessage({ at: (currentFrame + left.length - MANY) / sampleRate, sound: this.heard }); this.many = 0; }
    }
    if (this.blocks++ % 75 === 0) {
      this.port.postMessage({ time: currentTime, bad: this.bad });
      this.bad = false;
    }
    return true;
  }
}
registerProcessor("guard", Guard);
