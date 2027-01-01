// The sound: Csound, compiled to WebAssembly, on the browser's audio thread (@csound/browser, single-threaded).
//
// Time here is the conductor's: seconds, in step with the AudioContext's own clock. It is put back a little at each start,
// so that the first note, asked for as Play was tapped, is still to come when Csound is ready for it.

import { boot, decode, fetchOk, fill, RATE, start, turn } from "./boot.js";

const RELAY = 3, FRESH = 4;  // the orchestra's instruments for the page
const VALUES = 15;  // that a note can carry: six for its instrument, four for its own way through the mixing desk, and five for how a horn is blown
const TAIL_MS = 2500;  // after a stop, the notes already sent are let pass, silent, before the clock stops
const CHANNELS = 5;  // that the orchestra has: left, right, and in three more six parts by themselves, which only a picture is given (guard.js)
const READY_S = 0.06;  // how long before it sounds a first note is sent

export class Engine {
  // urls: csound (the library), guard, orchestra, recordings (their folder)
  constructor(urls, { onTime = () => {}, onFault = () => {}, onIdle } = {}) {
    this.urls = urls;
    this.onTime = onTime;
    this.onFault = onFault;
    this.onIdle = onIdle;
    this.offset = null;  // from this time to the context's
    this.context = null;
  }

  // A page can preload in a suspended context, or open the device on Play.
  load(context, activate = false) {
    this.context = context || new AudioContext({ latencyHint: "playback", sampleRate: RATE });
    if (navigator.audioSession) navigator.audioSession.type = "playback";  // a phone's: music, whatever its mute switch says
    // Csound also calls resume on Safari. When opening on Play, get the
    // browser's answer before starting Csound or attaching any worklets.
    this.queue = this.loaded = activate ? this.activate().then(() => this.prepare()) : this.prepare();
    return this.loaded;
  }

  async prepare() {
    const [orchestra] = await Promise.all([
      fetchOk(this.urls.orchestra).then((r) => r.text()), this.context.audioWorklet?.addModule(this.urls.guard)]);
    const { cs, node } = await boot(this.context, this.urls.csound, orchestra, CHANNELS);
    this.cs = cs;
    this.guard = new AudioWorkletNode(this.context, "guard", {
      channelCount: CHANNELS, channelCountMode: "explicit", channelInterpretation: "discrete", outputChannelCount: [2] });
    node.addEventListener("processorerror", () => { this.failed = "The synthesizer stopped."; });
    this.guard.addEventListener("processorerror", () => { this.failed = "Audio output stopped."; });
    this.guard.port.onmessage = ({ data }) => {
      this.rendered = data.time;
      if (data.signal) this.lastSignal = data.time;
      if (data.bad) this.onFault("the sound went wrong and was silenced: Stop and Play start it again");
      if (this.offset != null) this.onTime(data.time - this.offset);
    };
    node.connect(this.guard).connect(this.context.destination);
    await start(cs);
  }

  async activate() {
    let timer;
    const limit = new Promise((_, no) => {
      timer = setTimeout(no, 8000, new Error("the browser did not let the sound start: tap Play again"));
    });
    try { await Promise.race([this.context.resume(), limit]); }
    finally { clearTimeout(timer); }
  }

  // In a tap: let the sound run. Settles when it does.
  async resume() {
    clearTimeout(this.suspending);
    if (this.context) await Promise.all([this.activate(), this.loaded]);
    else await this.load(null, true);
    if (this.offset == null) await this.measure();
  }

  // How far Csound's own clock is behind the context's: known to within the narrowest of a few looks at both.
  async measure() {
    let low = -Infinity, high = Infinity;
    for (let i = 0; i < 6; i++) {
      const before = this.clock(), score = await this.cs.getScoreTime(), after = this.clock();
      low = Math.max(low, before - score);
      high = Math.min(high, after - score);
    }
    this.behind = this.offset = (low + high) / 2;
  }

  // The page and the guard see the same AudioContext at different times.
  // A render already delivered is a lower bound even if the page's reading
  // has stalled. Never advance either clock by guessing from wall time.
  clock() { return Math.max(this.context.currentTime, this.rendered ?? 0); }

  time() { return this.offset == null ? 0 : this.clock() - this.offset; }

  // Seconds from computing a sound to hearing it
  latency() { return this.offset == null ? 0 : this.context.outputLatency || this.context.baseLatency || 0; }

  // A MessagePort that is sent all that goes to the speakers, as it is made, for a picture of it, and each part by itself (guard.js); or null, and then nothing is, and
  // the orchestra does not keep the parts apart
  tap(port) {
    const its = this.tapped = {};
    this.loaded.then(() => { if (this.tapped === its) { this.cs.setControlChannel("apart", port ? 1 : 0); this.guard.port.postMessage({ tap: port }, port ? [port] : []); } }, () => {});
  }

  // What the conductor sent: {start, set: {channel: value}, notes: [[at, instrument, length, ...values]], stop}, in
  // that order, after everything sent before
  send(batch) {
    this.queue = this.queue.then(() => this.apply(batch)).catch((e) => this.onFault(`the sound engine: ${e.message || e}`));
    return this.queue;
  }

  async apply({ start, set, notes, stop }) {
    const cs = this.cs;
    if (start) {
      clearTimeout(this.suspending);
      await this.wipe();
      const late = this.time() + READY_S - Math.min(...(notes || []).map(([at]) => at));
      if (late > 0) this.offset += late;
    }
    for (const [name, value] of Object.entries(set || {})) cs.setControlChannel(name, value);
    if (notes && notes.length) {
      cs.inputMessage(notes.map(([at, instrument, length, ...values]) => {
        while (values.length < VALUES) values.push(0);
        return ["i", RELAY, 0, 0.01, instrument, (at + this.offset - this.behind).toFixed(5), length, ...values].join(" ");
      }).join("\n"));
    }
    if (stop) this.suspending = setTimeout(() => {
      if (this.onIdle) this.onIdle(this);
      else this.context.suspend();
    }, TAIL_MS);
  }

  close() {
    clearTimeout(this.suspending);
    if (this.guard) {
      this.guard.port.onmessage = null;
      this.guard.disconnect();
    }
    return this.context.close();
  }

  // A fresh start: every note off, the reverb's and the echo's tails gone. The output's fade begins at nothing.
  async wipe() {
    await this.cs.setControlChannel("fade", 0);
    this.cs.inputMessage(`i ${FRESH} 0 1`);
    const begun = await this.cs.getScoreTime();
    for (let i = 0; i < 50 && await this.cs.getScoreTime() < begun + 0.02; i++) await new Promise((r) => setTimeout(r, 5));
  }

  // A recorded instrument: fetched, decoded by the browser, and put in Csound's tables. parts: [[table, from, length], ...]
  async recording(name, parts) {
    const sound = await decode(`${this.urls.recordings}${name}.flac`);
    await this.loaded;
    if (this.context.state === "closed") return;
    await fill(this.cs, parts.map(([table, from, length]) => [table, sound.slice(from, from + length)]), () => turn(this.context, this.cs));
  }
}
