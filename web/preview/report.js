// Test builds only. Sample independently of both the status poll and animation.
// Keep a few counters, never samples, URLs, settings or user-supplied names.
export function playbackReport(revision, synth, page) {
  const key = "mode-collapse.preview.stall";
  const byId = id => document.getElementById(id);
  const dialog = document.createElement("dialog");
  dialog.id = "playbackReport";
  dialog.setAttribute("aria-label", "Playback report");
  dialog.innerHTML = `
    <style>
      #playbackReport { box-sizing:border-box; width:min(460px,96vw); max-width:none; border:1px solid var(--line);
        padding:18px; border-radius:16px; background:var(--bg); color:var(--text) }
      #playbackReport::backdrop { background:#040609ad }
      #playbackReport pre { font:13px/1.5 ui-monospace,monospace; white-space:pre-wrap; user-select:text; -webkit-user-select:text }
      .reportButton { padding:9px 14px; min-height:44px; border:none; border-radius:20px; background:var(--bg2);
        font:600 14px system-ui; cursor:pointer; color:var(--home) }
      #reportAlert { position:fixed; top:calc(68px + env(safe-area-inset-top)); left:50%; transform:translateX(-50%);
        white-space:nowrap; z-index:12; background:var(--home); color:var(--bg) }
    </style>
    <strong>Playback report</strong>
    <pre></pre>
    <p>Only in this tab. No sound is recorded or sent.</p>
    <button class="reportButton" id="copyReport">Copy report</button>
    <button class="reportButton" id="closeReport">Close</button>`;
  document.body.append(dialog);
  const button = document.createElement("button");
  button.className = "reportButton";
  button.id = "openReport";
  button.textContent = "Report";
  button.style.marginLeft = "8px";
  byId("aboutReset").before(button);
  const alert = button.cloneNode();
  alert.id = "reportAlert";
  alert.hidden = true;
  alert.textContent = "Playback report";
  document.body.append(alert);

  let previous = "", active = null, rows = [], caught = false;
  try { previous = sessionStorage.getItem(key) || ""; } catch {}
  const seconds = n => n == null ? "–" : n.toFixed(1);
  function describe(reason) {
    const row = rows.at(-1);
    if (!row) return "";
    const lines = [["Clock", "Audio", "Score", "Next", "Event"],
      ...rows.map(r => [seconds(r.clock), seconds(r.audio), seconds(r.score?.now), seconds(r.score?.next), r.score?.seq ?? "–"])];
    return [`Preview ${revision} · ${row.picture || "Wheel"}`, reason,
      `Audio ${row.state} · last signal ${seconds(row.signal)} s`,
      `Page ${seconds(row.t)} s · frame age ${seconds(row.frame)} s`,
      `Reply ${row.reply} · pending ${row.pending} · read ${row.event}`,
      `Bar ${row.score?.bar ?? "–"} · step ${row.score?.step ?? "–"} · sent ${seconds(row.sent)} s`,
      `Rejected clock readings ${row.score?.rejected ?? 0}`,
      ...lines.map(line => line.map(n => String(n).padStart(6)).join(" "))].join("\n");
  }
  function capture(reason) {
    if (caught || !rows.length) return;
    caught = true;
    previous = describe(reason);
    try { sessionStorage.setItem(key, previous); } catch {}
    alert.hidden = false;
  }
  function sample() {
    const engine = synth.engine;
    if (!synth.playing || !engine || document.hidden) { active = null; return; }
    if (active !== engine) { active = engine; rows = []; caught = false; }
    const now = performance.now(), p = page(), c = engine.context;
    const row = { t: now / 1000, picture: p.picture, state: c.state, clock: c.currentTime,
      audio: engine.rendered, signal: engine.lastSignal, reply: synth.lastReply, pending: synth.calls.size,
      score: synth.score, sent: synth.lastSent, event: p.evSeq, frame: p.resting ? null : (now - p.lastFrame) / 1000 };
    rows.push(row);
    if (rows.length > 6) rows.shift();
    if (engine.failed) capture(engine.failed);
    else if (p.error) capture("Player error");
    else if (rows.length >= 3 && rows.at(-3).clock === row.clock && rows.at(-3).audio === row.audio)
      capture("Audio clock stopped advancing");
    else if (rows.length >= 5) {
      const before = rows.at(-5);
      if (row.reply === before.reply) capture("No reply from the conductor");
      else if (row.event === before.event) capture(row.score?.seq === before.score?.seq
        ? "No new score events" : "Picture stopped receiving events");
      else if (row.audio === before.audio) capture("No audio thread updates");
      else if (row.frame > 4) capture("Animation paused");
    }
  }
  setInterval(sample, 1000);
  synth.onStall = reason => { sample(); capture(reason); };
  window.addEventListener("error", e => {
    if (synth.playing && e.lineno) capture(`Page error on line ${e.lineno}`);
  });
  document.addEventListener("visibilitychange", () => { active = null; });
  const text = dialog.querySelector("pre"), copy = byId("copyReport");
  button.onclick = alert.onclick = () => {
    const recent = !caught && describe(active ? "Playing" : "Last playback");
    text.textContent = [previous, recent].filter(Boolean).join("\n\n") || `Preview ${revision} · No playback yet`;
    copy.textContent = "Copy report";
    alert.hidden = true;
    dialog.showModal();
  };
  copy.onclick = async () => {
    try { await navigator.clipboard.writeText(text.textContent); copy.textContent = "Copied"; }
    catch { copy.textContent = "Select the text above to copy"; }
  };
  byId("closeReport").onclick = () => dialog.close();
}
