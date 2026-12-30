// The microphone, that moves the pictures as a recording of your own does (recording.js). What it hears goes to what listens for notes, and to the picture that is drawn from the sound. It goes
// nowhere else: it is not kept, not sent, and not played. The adapter of Stray Signals learns how loud the room is by itself, which takes it most of a second, and hears what stands out from that.
import { RATE } from "./boot.js";
import { Heard } from "./recording.js";

// Browsers do to a microphone's sound what is good for a call. That takes much of the music away
const AS_IT_IS = { echoCancellation: false, noiseSuppression: false, autoGainControl: false };
const WRONG = {
  NotAllowedError: "This page may not use the microphone. Allow it in your browser's settings for this site, then try again.", NotFoundError: "No microphone was found. Connect one, then try again.",
  NotReadableError: "The microphone could not be opened. Another program may be using it.",
};
const off = (stream) => { for (const track of stream?.getTracks() ?? []) { track.onended = null; track.stop(); } };

export class Microphone extends Heard {
  live = true; name = "Microphone"; long = 0;
  #input; #stream = null; #source = null; #since = 0; #before = 0; #turn = 0; #changed; #fault;
  // onChange: it listens, or not any more. onFault(what is wrong): it has stopped by itself
  constructor(guard, { onChange = () => {}, onFault = () => {} } = {}) { super(guard, true); this.#changed = onChange; this.#fault = onFault; this.#on({ sampleRate: RATE }); }
  #on(rate) { const context = new AudioContext({ latencyHint: "interactive", ...rate }); this.#input = new GainNode(context); this.sit(context, this.#input, this.#input); }

  get playing() { return !!this.#source; }
  get at() { return this.#before + (this.#source ? this.context.currentTime - this.#since : 0); }  // for how long it has listened, s
  latency() { return 0; }  // who plays to it has heard it already
  // The browser asks whoever is there, if it has not before, and that can take as long as they like. An Error says in words what is wrong
  async play() {
    const turn = ++this.#turn; let stream;
    this.context.resume().catch(() => {});  // (now, in the tap; it can be that it is only let once there is a microphone)
    if (!navigator.mediaDevices?.getUserMedia) throw new Error("This browser gives no microphone to this page.");
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: AS_IT_IS }); } catch (e) { throw new Error(WRONG[e.name] ?? "The microphone could not be opened."); }
    if (turn !== this.#turn) { off(stream); return; }  // not wanted any more
    this.#stream = stream;
    try {
      let source;
      try { source = this.context.createMediaStreamSource(stream); } catch (e) {  // Firefox wants the computer's own rate
        if (this.begun) throw new Error("The microphone is another one now. Choose it again.");
        this.context.close(); this.#on(); source = this.context.createMediaStreamSource(stream);
      }
      await this.context.resume(); if (turn !== this.#turn) { off(stream); return; }
      this.#source = source; source.connect(this.#input); this.#since = this.context.currentTime;
    } catch (e) { off(stream); if (turn === this.#turn) this.pause(); throw e instanceof DOMException ? new Error("The microphone could not be listened to.") : e; }
    if (this.begun) this.again(); this.begun = true;
    stream.getAudioTracks()[0].onended = () => { this.pause(); this.#fault("The microphone was disconnected."); };
    this.#changed();
  }
  pause() {  // it is off then, and not only unheard; also if it was only just let
    this.#turn++; const at = this.at; off(this.#stream); this.#stream = null; if (!this.#source) return;
    this.#before = at; this.#source.disconnect(); this.#source = null; this.context.suspend(); this.#changed();
  }
  dispose() { this.#changed = this.#fault = () => {}; this.pause(); this.context.close(); }
}
