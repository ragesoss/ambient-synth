// The conductor's thread: the Python in ambient/, run by Pyodide, apart from the page so that neither waits for the
// other. Each message is a call to ambient/app.py's App, and is answered with the JSON it returns.

let app = null;

async function begin({ pyodide, code, kept }) {
  const [{ loadPyodide }, zip] = await Promise.all([import(`${pyodide}pyodide.mjs`), fetch(code).then((r) => {
    if (!r.ok) throw new Error(`${code}: ${r.status}`);
    return r.arrayBuffer();
  })]);
  const python = await loadPyodide({ indexURL: pyodide });
  python.unpackArchive(zip, "zip");
  return python.pyimport("ambient.app").App(kept);
}

onmessage = async ({ data: { id, name, args } }) => {
  try {
    if (name === "begin") app = begin(...args);
    const conductor = await app;  // calls made before it is there wait, in order
    postMessage({ id, answer: name === "begin" ? "{}" : conductor[name](...args) });
  } catch (e) {
    postMessage({ id, error: String(e.message || e) });
  }
};
