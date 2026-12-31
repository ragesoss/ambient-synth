// Csound, compiled to WebAssembly, in an AudioContext: how the page (engine.js) and single notes (notes.js) both begin.

export const RATE = 48000;  // the recordings', and the synth's own

// { cs, node, messages }: Csound with its orchestra compiled, not yet started, and the node it comes out of
export async function boot(context, library, orchestra, channels) {
  if (!context.audioWorklet) throw new Error("this browser has no AudioWorklet, which the sound needs");
  const { Csound } = await import(library);
  const cs = await Csound({
    audioContext: context, useWorker: false, useSPN: false, useSAB: false, outputChannelCount: channels, autoConnect: false,
  });
  if (!cs) throw new Error("Csound did not load");
  const messages = [];
  cs.removeAllListeners("message");  // the library's own, which logs them all
  cs.on("message", (m) => { messages.push(m); messages.splice(0, messages.length - 30); });
  // Every message must end its line. Csound 6.18 keeps those it has not read yet in 32 KB; when another does not fit, it
  // makes room for exactly that one, and then writes an end of line that is missing one byte past the room it made.
  const { inputMessage } = cs;
  cs.inputMessage = (lines) => inputMessage(`${lines}\n`);
  for (const option of ["-odac", "-d", "-m0"]) await cs.setOption(option);
  if (await cs.compileOrc(orchestra) !== 0) throw new Error("the orchestra did not compile:\n" + messages.join("\n"));
  await cs.readScore("f 0 z\n");
  return { cs, node: await cs.getNode(), messages };
}

// Start it, for an orchestra that sets the channel "ready" as it begins. The library's own start() waits for the first
// block of sound, which a browser holds back until a tap, and complains after two seconds; Csound itself starts at once.
export async function start(cs) {
  const { setTimeout } = globalThis;
  let timer;
  globalThis.setTimeout = (...a) => (timer = setTimeout(...a));
  try { cs.start(); } finally { globalThis.setTimeout = setTimeout; }
  clearTimeout(timer);
  while (await cs.getControlChannel("ready") !== 1) await new Promise((r) => setTimeout(r, 5));
}

// Settles when Csound has computed something. A browser does not let an AudioContext run before a tap: until it first
// has, Csound is asked for a block here, which nobody hears.
export async function turn(context, cs) {
  while (context.state !== "running") {
    if (context.state === "closed") throw new Error("audio closed while loading a recording");
    if (context.currentTime === 0) { await cs.performKsmps(); return; }
    await new Promise((r) => context.addEventListener("statechange", r, { once: true }));
  }
  await new Promise((r) => setTimeout(r, 5));
}

// Put a recording in Csound's tables, [[table, samples], ...], one at a time so that what is playing never waits. A
// table is made by a score message, which Csound reads as it computes (`computed` settles when it has), and not by
// compiling a line for it: its memory does not survive that once it has started.
export async function fill(cs, tables, computed) {
  for (const [table, sound] of tables) {
    cs.inputMessage(`f ${table} 0 -${sound.length} -2 0`);
    do await computed(); while (await cs.tableLength(table) !== sound.length);
    await cs.tableCopyIn(table, sound);
  }
}

export async function fetchOk(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r;
}

// A recording's samples, as they were recorded, whatever rate the context runs at. They are whole numbers of 16 bits: Chrome
// divides those above zero by 32767, the other browsers all of them by 32768, and here they are the same in each
export async function decode(url) {
  const file = await (await fetchOk(url)).arrayBuffer();
  const sound = (await new OfflineAudioContext(1, 1, RATE).decodeAudioData(file)).getChannelData(0);
  return sound.map((x) => (Number.isInteger(x * 32768) && x < 1 ? x : Math.round(x * 32767) / 32768));
}
