// The synth behind the page: the page's requests, answered by the conductor (worker.js, ambient/app.py), and the sound
// the conductor asks for (engine.js). It all runs in the browser; nothing is sent anywhere.

import { Engine } from "./engine.js";

const here = (path) => new URL(path, import.meta.url).href;
const KEPT = "ambient.kept";  // the settings and your own presets, in this browser
const TRIES = 4;  // to fetch a recording

export class Synth {
  // paths: csound (the library), pyodide and recordings (their folders), from the page
  constructor(paths, onFault, initial) {
    const url = (path) => new URL(path, document.baseURI).href;
    this.onFault = onFault;
    this.calls = new Map();
    this.fresh = kept() === undefined;  // nothing was played in this browser before
    this.last = 0;
    this.engine = new Engine({ csound: url(paths.csound), guard: here("guard.js"), orchestra: here("synth.orc"),
                               recordings: url(paths.recordings) }, { onTime: () => this.tick(), onFault });
    this.worker = new Worker(here("worker.js"), { type: "module" });
    this.worker.onmessage = ({ data }) => this.answered(data);
    this.worker.onerror = (e) => onFault(`the conductor: ${e.message || "it did not start"}`);
    const begun = this.post("begin", { pyodide: url(paths.pyodide), code: here("ambient.zip"), kept: kept() ?? (initial && JSON.stringify({ state: initial, tuning: null })) });
    this.loaded = Promise.all([this.engine.load(), begun]);
    begun.then(() => { this.begun = true; }, () => {});
  }

  // As a web service would: (method, path, body) to its answer
  async request(method, path, body) {
    // Resume in the tap, but timestamp Play only once the conductor is
    // ready too. Otherwise its next tick can skip the time spent loading.
    if (path === "/api/play") await Promise.all([this.engine.resume(), this.loaded]);
    const { status, data } = await this.call("request", method, path, body && JSON.stringify(body));
    if (status >= 400) throw new Error(data.detail);
    return data;
  }

  // The page is looked at again: a phone may have stopped the sound meanwhile
  wake() {
    if (this.playing) this.engine.resume().catch(() => {});
  }

  // Inside

  // While the sound runs, five times a second (guard.js); one at a time
  async tick() {
    if (!this.begun || this.ticking) return;
    this.ticking = true;
    try { await this.call("tick"); } catch (e) { this.onFault(`the conductor: ${e.message}`); }
    this.ticking = false;
  }

  call(name, ...args) { return this.post(name, this.engine.time(), this.engine.latency(), ...args); }

  post(name, ...args) {
    const id = ++this.last;
    return new Promise((resolve, reject) => {
      this.calls.set(id, { resolve, reject });
      this.worker.postMessage({ id, name, args });
    });
  }

  answered({ id, answer, error }) {
    const { resolve, reject } = this.calls.get(id);
    this.calls.delete(id);
    if (error) { reject(new Error(error)); return; }
    const a = JSON.parse(answer);
    if (a.data && "playing" in a.data) this.playing = a.data.playing;
    if (a.batch) this.engine.send(a.batch);
    if (a.keep) keep(JSON.stringify(a.keep));
    for (const [name, parts] of Object.entries(a.wanted || {})) this.fetch(name, parts);
    resolve(a);
  }

  // A recorded instrument. Its voices play their synthesized models until it is in.
  async fetch(name, parts) {
    for (let i = 1; ; i++) {
      try { await this.engine.recording(name, parts); break; }
      catch (e) {
        if (i === TRIES) { console.warn(`the recording ${name} did not load`, e); return; }
        await new Promise((r) => setTimeout(r, 5000 * i));
      }
    }
    await this.call("arrived", name);
  }
}

function kept() {
  try { return localStorage.getItem(KEPT) ?? undefined; } catch (e) { return undefined; }
}
function keep(what) {
  try { localStorage.setItem(KEPT, what); } catch (e) {}
}
