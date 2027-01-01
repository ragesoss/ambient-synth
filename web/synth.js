// The synth behind the page: the page's requests, answered by the conductor (worker.js, ambient/app.py), and the sound
// the conductor asks for (engine.js). It all runs in the browser; nothing is sent anywhere.

import { Engine } from "./engine.js";

const here = (path) => new URL(path, import.meta.url).href;
const KEPT = "ambient.kept";  // the settings and your own presets, in this browser
const TRIES = 4;  // to fetch a recording

export class Synth {
  // paths: csound (the library), pyodide and recordings (their folders), from the page
  constructor(paths, onFault, initial, { deferAudio = false, onAudio } = {}) {
    const url = (path) => new URL(path, document.baseURI).href;
    this.onFault = onFault;
    this.calls = new Map();
    const last = kept();
    this.fresh = !last?.state;  // a first visit, or just the library after Reset
    this.last = 0;
    const urls = { csound: url(paths.csound), guard: here("guard.js"), orchestra: here("synth.orc"),
                   recordings: url(paths.recordings) };
    this.onAudio = onAudio;
    this.pastDropouts = null;
    this.create = () => new Engine(urls, { onTime: () => this.tick(), onFault,
      onIdle: engine => this.retire(engine) });
    this.engine = deferAudio ? null : this.create();
    this.worker = new Worker(here("worker.js"), { type: "module" });
    this.worker.onmessage = ({ data }) => this.answered(data);
    this.worker.onerror = (e) => {
      this.failure = Error(`the conductor: ${e.message || "it did not start"}`);
      for (const { reject } of this.calls.values()) reject(this.failure);
      this.calls.clear();
      onFault(this.failure.message);
    };
    const opening = this.fresh && initial ? { ...last, state: initial, tuning: null } : last;
    const begun = this.post("begin", { pyodide: url(paths.pyodide), code: here("ambient.zip"), kept: JSON.stringify(opening) });
    this.loaded = Promise.all([this.engine?.load(), begun]);
    begun.then(() => { this.begun = true; }, () => {});
  }

  // As a web service would: (method, path, body) to its answer
  async request(method, path, body) {
    // Resume in the tap, but timestamp Play only once the conductor is
    // ready too. Otherwise its next tick can skip the time spent loading.
    if (path === "/api/play") {
      this.checkpoint = this.progress = null;
      if (!this.engine) {
        // WebKit can report "running" with a stopped clock after a
        // suspend. Open fresh audio in the gesture, keeping the worker (and
        // therefore the performance settings, the edited line and Undo).
        const engine = this.engine = this.create();
        try {
          await Promise.all([engine.resume(), this.loaded, this.call("fresh_audio")]);
          this.onAudio?.(engine);
        } catch (error) {
          this.retire(engine);
          throw error;
        }
      } else await Promise.all([this.engine.resume(), this.loaded]);
    }
    const { status, data } = await this.call("request", method, path, body && JSON.stringify(body));
    if (status >= 400) throw new Error(data.detail);
    return data;
  }

  // The page is looked at again: a phone may have stopped the sound meanwhile
  wake() {
    this.checkpoint = this.progress = null;
    if (this.playing) this.engine?.resume().catch(() => {});
  }

  // Check the actual audio clock on the page's existing once-a-second poll.
  // No signal from a worklet can tell us that the audio thread itself stopped.
  async poll() {
    const engine = this.engine, clock = engine?.context;
    if (!this.playing || document.hidden || !clock) {
      this.checkpoint = this.progress = null;
    } else {
      const at = engine.clock(), now = performance.now(), state = clock.state;
      if (this.checkpoint?.engine !== engine || this.checkpoint.at !== at || this.checkpoint.state !== state) {
        this.checkpoint = { engine, at, state, since: now };
      }
      // Let a short system interruption resolve on its own. A persistent
      // one needs a new gesture, just like a frozen "running" context.
      if (engine.failed || now - this.checkpoint.since >= (state === "running" ? 3000 : 6000)) {
        this.checkpoint = null;
        const why = engine.failed || (state === "running" ? "The audio clock stopped." : "Audio was interrupted.");
        this.onStall?.(why);
        const stopped = await this.request("POST", "/api/stop", { stalled: true });
        this.retire(engine);
        this.onFault(why + " Press Play to restart with the same settings.");
        return stopped;
      }
    }
    // Status itself runs a scheduling pass. Check its result, not the
    // picture's last poll, which may be paused or still in flight.
    const status = await this.request("GET", "/api/status");
    if (!status.playing || !this.playing || !this.score || !clock || this.engine !== engine || document.hidden) {
      this.progress = null;
      return status;
    }
    const { seq, now } = this.score, at = engine.clock();
    if (this.progress?.seq !== seq) {
      this.progress = { seq, at, now, rendered: engine.rendered };
    } else if (at - this.progress.at >= 2) {
      // Even a completely silent bar has a step event every sixteenth.
      // Let the worker resume at the missing step with the same players.
      this.onStall?.("Score stopped advancing");
      // If even the time the worker received stood still, use the audio
      // thread's timestamps directly for the rest of this context. They
      // share the original calibration and arrive five times a second.
      if (now <= this.progress.now && engine.rendered > this.progress.rendered) engine.useRenderTime = true;
      this.progress = null;
      return this.request("POST", "/api/realign", { seq });
    }
    return status;
  }

  // Keep the listener's library. A final tick while the home page loads
  // must not put the old performance back.
  forgetSettings() {
    this.resetting = true;
    const { saved, tunes } = kept() ?? {};
    if (tunes?.length || Object.keys(saved ?? {}).length) keep(JSON.stringify({ saved, tunes }));
    else try { localStorage.removeItem(KEPT); } catch {}
  }

  get dropouts() {
    const count = this.engine?.context?.playbackStats?.underrunEvents;
    return count == null ? this.pastDropouts : (this.pastDropouts ?? 0) + count;
  }

  // Inside

  retire(engine) {
    if (engine !== this.engine || this.playing) return;
    this.pastDropouts = this.dropouts;
    this.engine = null;
    if (engine.context) engine.close().catch(e => this.onFault(e.message));
    this.onAudio?.(null);
  }

  // While the sound runs, five times a second (guard.js); one at a time
  async tick() {
    if (!this.begun || this.ticking) return;
    this.ticking = true;
    try { await this.call("tick"); } catch (e) { this.onFault(`the conductor: ${e.message}`); }
    this.ticking = false;
  }

  call(name, ...args) {
    const engine = this.engine;
    this.lastSent = engine?.useRenderTime ? engine.rendered - engine.offset : engine?.time() ?? 0;
    // Keep doubles out of the JS → worker → Python argument conversion.
    // On iPad we saw the low 32 bits of a timestamp arrive as a signed
    // integer. Decimal strings round-trip the seconds without losing precision.
    return this.post(name, String(this.lastSent), String(engine?.latency() ?? 0), ...args);
  }

  post(name, ...args) {
    if (this.failure) return Promise.reject(this.failure);
    const id = ++this.last;
    return new Promise((resolve, reject) => {
      this.calls.set(id, { resolve, reject });
      this.worker.postMessage({ id, name, args });
    });
  }

  answered({ id, answer, error }) {
    if (!this.calls.has(id)) return;
    this.lastReply = id;
    const { resolve, reject } = this.calls.get(id);
    this.calls.delete(id);
    if (error) { reject(new Error(error)); return; }
    let a;
    try { a = JSON.parse(answer); }
    catch { reject(new Error("The conductor returned an unreadable reply.")); return; }
    if (a.data && "playing" in a.data) this.playing = a.data.playing;
    this.score = a.score;
    if (a.batch) this.engine?.send(a.batch);
    if (a.keep && !this.resetting) keep(JSON.stringify(a.keep));
    if (this.engine) for (const [name, parts] of Object.entries(a.wanted || {})) this.fetch(name, parts);
    resolve(a);
  }

  // A recorded instrument. Its voices play their synthesized models until it is in.
  async fetch(name, parts) {
    const engine = this.engine;
    for (let i = 1; ; i++) {
      if (engine !== this.engine) return;
      try { await engine.recording(name, parts); break; }
      catch (e) {
        if (engine !== this.engine) return;
        if (i === TRIES) { console.warn(`the recording ${name} did not load`, e); return; }
        await new Promise((r) => setTimeout(r, 5000 * i));
      }
    }
    if (engine === this.engine) await this.call("arrived", name);
  }
}

function kept() {
  try { return JSON.parse(localStorage.getItem(KEPT)) ?? undefined; } catch { return undefined; }
}
function keep(what) {
  try { localStorage.setItem(KEPT, what); } catch (e) {}
}
