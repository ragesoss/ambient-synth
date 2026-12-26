// Between Csound and the speakers, on the audio thread: tells the page the time, five times a second (a timer would be
// slowed down in a hidden tab), and never lets invalid audio through.
class Guard extends AudioWorkletProcessor {
  constructor() {
    super();
    this.blocks = 0;
    this.bad = false;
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
    if (this.blocks++ % 75 === 0) {
      this.port.postMessage({ time: currentTime, bad: this.bad });
      this.bad = false;
    }
    return true;
  }
}
registerProcessor("guard", Guard);
