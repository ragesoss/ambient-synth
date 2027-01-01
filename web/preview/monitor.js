// Preview only. Count the player's own frames. Keep enough points for the
// entire run, even overnight, without adding a second animation loop.
import { opened } from "./link.js";

// The art and preview modules load independently. The same controls move
// from the template into the listening view when the artwork is ready.
function statsButton() {
  const ui = document.getElementById("listening")?.shadowRoot ?? document.getElementById("listeningTemplate")?.content;
  const button = document.createElement("button");
  button.id = "stats";
  button.type = "button";
  button.className = "glass";
  button.setAttribute("aria-label", "Performance stats");
  button.innerHTML = `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="M2 13h5l3-9 4 16 3-10 2 3h3"/></svg>Stats`;
  if (!ui) return button;
  const style = document.createElement("style");
  style.textContent = `
    #stats { gap:7px; padding:0 14px; min-height:44px }
    #stats[aria-pressed=true] { background:var(--sun); border-color:var(--sun); color:var(--ink) }
    @media (max-width:519px) {
      .brand span + span { width:min-content; font-size:13px; line-height:1.2 }
      #mast { top:calc(20px + env(safe-area-inset-top)) }
    }
    @media (max-width:519px), (min-width:1000px) and (min-height:620px) {
      :is(.wheel,.playing) #views { gap:6px }
      :is(.wheel,.playing) #stats { padding:0 8px; font-size:13px }
      :is(.wheel,.playing) #viewSwitch button { padding:0 9px; font-size:13px }
      :is(.wheel,.playing) #views :is(#stats,#viewSwitch) svg { display:none }
    }
    @media (max-width:519px) {
      #views { gap:6px }
      #stats { padding:0 8px; font-size:13px }
      #viewSwitch button { padding:0 9px }
      #views :is(#stats,#viewSwitch) svg { display:none }
    }`;
  ui.getElementById("views").prepend(style, button);
  return button;
}

export function performanceMonitor(revision, synth, watch, dialog, showReport) {
  const stats = statsButton();
  const panel = document.createElement("button");
  panel.id = "performanceOverlay";
  panel.type = "button";
  panel.title = "Open performance report";
  panel.innerHTML = `
    <style>
      #performanceOverlay {
        position:fixed; z-index:11; left:calc(12px + env(safe-area-inset-left));
        top:calc(76px + env(safe-area-inset-top)); width:228px; padding:10px 13px;
        text-align:left; background:#0c1018ed; color:#f6f6f7; border:1px solid #ffffff29;
        border-radius:14px; cursor:pointer; box-shadow:0 2px 12px #0003;
        font:500 12px/1.6 system-ui; font-variant-numeric:tabular-nums;
      }
      #performanceOverlay[hidden] { display:none }
      #performanceOverlay span { display:flex; align-items:center; gap:6px; white-space:nowrap }
      #performanceOverlay b { margin-left:auto; font-weight:600 }
      #performanceOverlay .run { font-size:15px; font-weight:600; margin-bottom:4px }
      #performanceOverlay .run b { color:#ffd076 }
      #performanceOverlay svg { width:48px; height:18px }
      #performanceOverlay .issues { color:#94e4c4; margin-top:5px; white-space:normal; overflow-wrap:anywhere }
      #performanceOverlay .issues::before { content:""; width:6px; height:6px; flex:none; background:currentColor; border-radius:50% }
      #performanceOverlay .issues::after { content:"›"; margin-left:auto; font-size:17px; line-height:1 }
      #performanceOverlay .warn { color:#ffc676 }
      @media (max-height:460px) {
        #performanceOverlay { top:60px; padding-block:4px; line-height:1.35 }
      }
    </style>
    <span class="run"><strong></strong><b></b></span>
    <span class="audio"><span></span><b></b></span>
    <span>Music heap <b></b><svg viewBox="0 0 48 18" aria-hidden="true"><path fill="none" stroke="#ffd076" stroke-width="1.6"/></svg></span>
    <span>JS heap <b></b><svg viewBox="0 0 48 18" aria-hidden="true"><path fill="none" stroke="#a8c8ff" stroke-width="1.6"/></svg></span>
    <span class="issues"></span>`;
  document.body.append(panel);
  panel.onclick = showReport;
  const time = panel.querySelector("strong"), [rate, signal, heap, js] = panel.querySelectorAll("b");
  const volume = panel.querySelector(".audio span");
  const [heapLine, jsLine] = panel.querySelectorAll("path"), issues = panel.querySelector(".issues");
  const toggle = dialog.querySelector("#togglePerformance"), reset = dialog.querySelector("#resetPerformance");
  const key = "mode-collapse.preview.performance";
  let lastReport = "", enabled = false;
  try {
    lastReport = sessionStorage.getItem(key) || "";
    enabled = sessionStorage.getItem(key + ".enabled") === "1";
  } catch {}
  const clock = ms => {
    const s = Math.floor(ms / 1000);
    return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2,"0")).join(":");
  };
  const mib = n => n == null ? "–" : (n / 1048576).toFixed(1);
  function plot(path, field) {
    const values = points.map(p => p[field]).concat(current[field]).filter(Number.isFinite);
    if (!values.length) return path.removeAttribute("d");
    const lo = Math.min(...values), span = Math.max(1048576, Math.max(...values) - lo);
    path.setAttribute("d", values.map((v,i) =>
      `${i ? "L" : "M"}${(47*i/(values.length-1 || 1)).toFixed(1)},${(16-(v-lo)*14/span).toFixed(1)}`).join(""));
  }

  let elapsed, frames, last, gap, longest, since, ticks, drawn, total, events, memory, pending = false;
  let points, period, current, peakHeap, peakJS, drops, rejected, drawing, savedAt, audio;
  function clear() {
    elapsed = frames = last = gap = longest = since = ticks = drawn = total = 0;
    peakHeap = peakJS = drops = rejected = drawing = current = audio = null;
    events = []; points = []; period = 10000;
    savedAt = -Infinity;
    memory = {};
  }
  function frame(t) {
    if (last) gap = Math.max(gap, t - last);
    last = t;
    frames++;
  }
  function issue(message) {
    if (!enabled) return;
    total++;
    events.push(`${clock(elapsed)}  ${message}`);
    if (events.length > 12) events.shift();
    if (current) current = { ...current, at:elapsed, issues:total };
    paint();
    save();
  }
  function report() {
    if (!current && !total) return lastReport ? `Last measurement\n${lastReport}` : "";
    const row = p => [clock(p.at), p.fps ?? "–", mib(p.heap), mib(p.js), p.issues]
      .map((x,i) => i ? String(x).padStart(5) : x).join(" ");
    return [
      `Preview ${revision} · Performance`,
      `${clock(elapsed)} in view · ${drawn ? (ticks * 1000 / drawn).toFixed(1) : "–"} FPS avg`,
      `Longest frame gap ${Math.round(longest)} ms`,
      `Music heap peak ${mib(peakHeap)} MiB`,
      `Music Wasm capacity ${mib(memory.wasm)} MiB`,
      `JS heap ${peakJS == null ? "unavailable" : `peak ~${mib(peakJS)} MiB`}`,
      `Audio dropouts in tab ${drops ?? "unavailable"}`,
      `${total} issue${total === 1 ? "" : "s"}${total > events.length ? " · latest 12" : ""}`, ...events,
      "", "Time       FPS Music    JS Flags", ...points.map(row),
      ...(current && points.at(-1) !== current ? [row(current)] : []),
      "Heap sizes in MiB. Music is memory reserved by the score worker’s allocator. JS is an estimate where available. Neither covers the whole tab."
    ].join("\n");
  }
  function save() {
    if (!total && !current) return;
    savedAt = elapsed;
    try { sessionStorage.setItem(key, report()); } catch {}
  }
  function paint() {
    time.textContent = clock(elapsed);
    rate.textContent = !since ? (elapsed ? "Stopped" : "Ready") : `${current?.fps ?? "–"} FPS`;
    signal.parentNode.style.display = audio ? "" : "none";
    if (audio) {
      volume.textContent = `Volume ${audio.volume}%`;
      signal.textContent = audio.signal;
      signal.classList.toggle("warn", audio.warn);
    }
    heap.textContent = `${mib(current?.heap)} MiB`;
    js.parentNode.style.display = current?.js == null ? "none" : "";
    js.textContent = `~${mib(current?.js)} MiB`;
    if (current) { plot(heapLine,"heap"); plot(jsLine,"js"); }
    else { heapLine.removeAttribute("d"); jsLine.removeAttribute("d"); }
    issues.classList.toggle("warn", !!total);
    issues.textContent = total ? `${total} · ${events.at(-1)}`
      : !current && lastReport ? "Last run saved" : audio?.warn ? "Playback report" : "No issues";
  }
  function pause() {
    if (since) {
      watch(null);
      drawing = audio = null;
      since = last = frames = gap = 0;
      paint();
      save();
    }
  }
  function receive({data}) {
    if (!data.memory) return;
    pending = false;
    memory = data.memory;
  }
  function sample(row, output) {
    if (!enabled) return;
    if (!row) return pause();
    audio = output;
    const now = performance.now();
    // Never queue more probes behind a worker that stopped answering.
    if (!pending) {
      pending = true;
      synth.worker.postMessage({ name: "memory" });
    }
    const dt = since ? now - since : 0, live = row.frame != null;
    since = now;
    elapsed += dt;
    const measured = live && drawing && dt > 0;
    if (live !== drawing) watch(live ? frame : null);
    drawing = live;
    if (measured) {
      ticks += frames;
      drawn += dt;
      longest = Math.max(longest, gap);
    }
    const fps = measured ? Math.round(frames * 1000 / dt) : null;
    const bytes = performance.memory?.usedJSHeapSize ?? null;
    const size = memory.heap ?? null;
    if (size != null) peakHeap = Math.max(peakHeap, size);
    if (bytes != null) peakJS = Math.max(peakJS, bytes);
    current = { at:elapsed, fps, heap:size, js:bytes, issues:total };
    const priorDrops = drops, priorRejected = rejected;
    drops = synth.dropouts;
    rejected = row.score?.rejected ?? rejected;
    if (measured && gap >= 500) issue(`Frame gap ${Math.round(gap)} ms`);
    if (dt && priorDrops != null && drops > priorDrops) issue(`Audio dropouts +${drops - priorDrops}`);
    if (dt && priorRejected != null && rejected > priorRejected) issue(`Clock readings rejected +${rejected - priorRejected}`);
    frames = gap = 0;
    if (!live) last = 0;
    if (dt && (!points.length || elapsed - points.at(-1).at >= period)) {
      if (points.length === 60) {
        points = points.filter((_,i) => !(i % 2));
        period *= 2;
      }
      points.push(current);
    }
    if (dt && elapsed - savedAt >= 15000) save();
    paint();
  }

  function set(on) {
    enabled = on;
    stats.setAttribute("aria-pressed", String(on));
    stats.title = on ? "Hide performance overlay" : "Show performance overlay";
    toggle.textContent = on ? "Hide performance" : "Show performance";
    toggle.setAttribute("aria-pressed", String(on));
    panel.hidden = !on;
    if (on) {
      synth.worker.addEventListener("message", receive);
      paint();
    } else {
      pause();
      synth.worker.removeEventListener("message", receive);
      pending = false;
    }
    try { sessionStorage.setItem(key + ".enabled", on ? "1" : "0"); } catch {}
  }
  clear();
  set(opened.has("perf") ? opened.get("perf") === "1" : enabled);
  stats.onclick = () => set(!enabled);
  toggle.onclick = () => {
    set(!enabled);
    dialog.close();
    document.getElementById("aboutBox").close();
  };
  reset.onclick = () => {
    pause();
    clear();
    lastReport = "";
    try { sessionStorage.removeItem(key); } catch {}
    paint();
    showReport();
  };
  document.addEventListener("visibilitychange", pause);
  window.addEventListener("pagehide", pause);
  return { sample, issue, report };
}
