// Unravel is optional. The catalogue still and the live print share the
// same written edition, even when a band moves pickups or repeats a part.
const href = "https://github.com/ragesoss/stray-signals/blob/v0.20.0/covers/README.md";
export const INFO = {
  name: "Unravel", inputs: [], controls: [],
  choices: [{ key: "prints", label: "New prints", options: {
    usual: "Every 6 seconds", slow: "Every 12 seconds", still: "Written cover only",
  } }],
  credit: { work: "Unravel", relation: "original", artist: "Sage Ross", href, implementation: "Stray Signals" },
  placard: {
    title: "Unravel", artist: "Sage Ross", href,
    description: "A melody picks a starting point between sixteen prints. The interval between two notes matters, but the key does not. Listen to the same tune with a different band and you’ll recognise the cover.",
    response: "The Spindle model learned from prints of Harmonium after Jeff Palmer and Kaleidoblot after Akshay Nair. A changed note can bend the shape of the print or scatter its ink.",
    sources: [{ role: "Model", name: "Spindle v1", href: "https://github.com/ragesoss/stray-signals-collection/releases/tag/spindle-v1-8000" }],
  },
};

export function mount(root, { prefix }) {
  const still = document.createElement("canvas");
  still.className = "coverStill";
  still.width = still.height = 256;
  still.setAttribute("aria-label", "Written cover");
  const ctx = still.getContext("2d");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const note = document.createElement("span");
  note.hidden = true;
  note.className = "coverNote";
  root.append(still, note);
  let tune, print, live, opening, loading, failed, closed, lastTime;
  let catchUp = true;

  function message(text) {
    if (note.textContent === text) return;
    note.textContent = text;
    note.hidden = !text;
  }
  async function thumbnail(name) {
    still.hidden = false;
    ctx.clearRect(0, 0, 256, 256);
    delete still.dataset.ready;
    print = undefined;
    const { prints } = await import("./prints.js");
    if (closed || name !== tune) return;
    print = prints[name] ?? null;
    if (!print?.image) return;
    const image = new Image();
    image.src = print.image;
    await image.decode();
    if (closed || name !== tune) return;
    ctx.drawImage(image, 0, 0);
    still.dataset.ready = "true";
  }
  function release() {
    loading = null;
    live?.cover.dispose();
    live = opening = null;
    still.hidden = false;
    lastTime = null;
    catchUp = true;
  }
  function fallback(error) {
    if (closed) return;
    release();
    failed = true;
    still.dataset.failed = "true";
    message("Live cover unavailable. Choose Unravel again to retry.");
    console.warn("Unravel", error);
  }
  async function start(values) {
    const token = loading = {};
    try {
      const [{ coverHost }, { editions }] = await Promise.all([
        import("../unravel-0.20.0/mode-collapse.js"), import("./editions.js"),
      ]);
      if (loading !== token) return;
      const cover = coverHost({
        isPlaying: () => true,
        values: { get interval() { return values.prints === "slow" ? 12 : 6; } },
        onError: fallback,
        onPaint(canvas) {
          canvas.dataset.ready = "true";
          if (!still.hidden) {
            still.hidden = true;
            root.append(still);
          }
          message("");
        },
      });
      live = { cover, editions };
      loading = null;
    } catch (e) { if (loading === token) fallback(e); }
  }

  function frame(now, events, { score, name, wheel }, values) {
    if (tune !== name) {
      tune = name;
      failed = false;
      delete still.dataset.failed;
      release();
      message("");
      thumbnail(name).catch(() => {
        if (!closed && name === tune && !still.hidden) message("Cover unavailable.");
      });
    }
    if (failed) return;
    if (now == null || !score || wheel || motion.matches || values.prints === "still") {
      if (live || loading) release();
      if (print === undefined) return;
      if (!score && !print?.image) message("Choose a tune with a written melody in Music.");
      else if (score && !print?.image) message("Play to draw this tune’s cover.");
      else if (!note.hidden) message("");
      return;
    }
    if (!live) {
      if (!loading) start(values);
      return;
    }
    try {
      const { cover, editions } = live;
      if (opening !== score) {
        const first = !opening;
        const changedForm = opening && (opening.metre !== score.metre || opening.written.beats !== score.written.beats);
        opening = score;
        const canonical = Object.hasOwn(editions, name) ? editions[name] : score.written;
        cover.setScore({ ...score, canonical }, { newTune: changedForm });
        if (first) { cover.play(); cover.restore(root); }
        if (first || changedForm) catchUp = true;
      }
      // A small correction to the audio clock is not a backward seek.
      const seek = catchUp && lastTime != null;
      lastTime = Math.max(lastTime ?? now, now);
      cover.frame(lastTime, catchUp ? prefix().concat(events) : events, { seek });
      catchUp = false;
    } catch (e) { fallback(e); }
  }
  return {
    frame,
    skipped() { catchUp = true; },
    get melody() { return live?.cover.melody ?? null; },
    dispose() { closed = true; release(); still.remove(); note.remove(); },
  };
}
