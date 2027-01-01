// The Python in ambient/, run by Pyodide on a thread of its own, so that it and the page never wait for each other. It
// serves the synth's page (ambient/app.py) or another site's (ambient/calls.py): each message is a call to that
// module's App, and is answered with the JSON it returns.

let app = null, runtime;

async function begin({ pyodide, code, module = "app", kept }) {
  // Pyodide goes on without a part that it could not fetch, and then is never ready: this says so instead
  const { fetch } = globalThis;
  let python, zip;
  try {
    [python, zip] = await new Promise((yes, no) => {
      globalThis.fetch = async (url, ...more) => {
        try {
          const r = await fetch(url, ...more);
          if (!r.ok) throw new Error(`${url}: ${r.status}`);
          return new Response(await r.arrayBuffer(), { headers: { "Content-Type": r.headers.get("Content-Type") } });
        } catch (e) { no(e); throw e; }
      };
      Promise.all([import(`${pyodide}pyodide.mjs`).then(({ loadPyodide }) => loadPyodide({ indexURL: pyodide })),
        globalThis.fetch(code).then((r) => r.arrayBuffer())]).then(yes, no);
    });
  } finally { globalThis.fetch = fetch; }
  python.unpackArchive(zip, "zip");
  runtime = python._module;
  return python.pyimport(`ambient.${module}`).App(kept);
}

onmessage = async ({ data: { id, name, args } }) => {
  // A preview can ask for the allocator footprint inside Pyodide's Wasm
  // memory. Keep it out of the call/reply sequence and off the score clock.
  if (name === "memory") {
    let heap = null;
    try { heap = runtime?._malloc_footprint?.() ?? null; } catch {}
    postMessage({ memory: { heap, wasm: runtime?.memory?.buffer.byteLength ?? null } });
    return;
  }
  try {
    if (name === "begin") app = begin(...args);
    const conductor = await app;  // calls made before it is there wait, in order
    postMessage({ id, answer: name === "begin" ? "{}" : conductor[name](...args) });
  } catch (e) {
    postMessage({ id, error: String(e.message || e) });
  }
};
