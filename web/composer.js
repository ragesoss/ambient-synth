// What the synth's own Python answers (ambient/calls.py), for web/compose.js, web/perform.js, web/tunes.js and web/ensemble.js: in a
// worker that the first call starts, one for the page. What is given and what is answered is plain JSON.

import { paths } from "./presets.js";

const at = (path) => new URL(path, import.meta.url).href;

// Fetch and start what answers. The first call does it by itself: this is for doing it sooner.
export async function load() { await answering().ready; }

export async function ask(name, given, options = {}) {
  const { answer, error } = JSON.parse(await answering().call("answer", JSON.stringify([name, given, options])));
  if (error) throw new Error(error);
  return answer;
}

let composer = null;
const answering = () => (composer ||= new Composer());

class Composer {
  constructor() {
    this.asked = [];
    // by way of a blob: a page may not start a worker from another site's address, but a worker may import from one
    const code = new Blob([`import ${JSON.stringify(at("worker.js"))};`], { type: "text/javascript" });
    this.worker = new Worker(URL.createObjectURL(code), { type: "module" });
    this.worker.onmessage = ({ data: { id, answer, error } }) => (error ? this.asked[id].no(new Error(error)) : this.asked[id].yes(answer));
    this.worker.onerror = (e) => this.gone(new Error(`the composer did not load: ${e.message || at("worker.js")}`));
    this.ready = this.call("begin", { pyodide: at(paths.pyodide), code: at("ambient.zip"), module: "calls" });
    this.ready.catch((e) => this.gone(e));
  }

  call(name, ...args) {
    return new Promise((yes, no) => { this.worker.postMessage({ id: this.asked.push({ yes, no }) - 1, name, args }); });
  }

  // It could not start: whoever waits is told, and the next to ask tries again
  gone(error) {
    if (composer === this) composer = null;
    this.worker.terminate();
    this.asked.forEach(({ no }) => no(error));
  }
}
