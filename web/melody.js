// The written score and the lead share a grid in the tune's own beats. The
// inspector compares editions. The wheel compares one edition with its player.

const inside = (p, beat) => p.beat <= beat && beat < p.beat + p.beats;
const crosses = (p, n) => n.beat < p.beat + p.beats && n.beat + n.beats > p.beat + 1e-6;
const phraseAt = (score, beat) => score.phrases.findIndex((p) => inside(p, beat));
// Give each phrase enough vertical space to read even a small step. Keep the
// original notes in range when the two lines differ.
function register(notes, minSpan) {
  const pitches = notes.map((n) => n.midi);
  const low = Math.min(...pitches), high = Math.max(...pitches);
  const span = Math.max(minSpan, high - low);
  return (midi) => .5 + (midi - (high + low) / 2) / span;
}
const shape = (n) => [n.beat, n.beats, n.midi, n.how, n.bend].join(" ");
function differences(a, b) {  // compare what is written, even after a run was split or joined
  const other = new Set(b.map(shape));
  return a.filter((n) => !other.has(shape(n)));
}

function beats(value) {
  const twelfths = Math.round(value * 12), whole = Math.floor(twelfths / 12);
  const fraction = ["", null, "⅙", "¼", "⅓", null, "½", null, "⅔", "¾", "⅚", null][twelfths % 12];
  return fraction != null && Math.abs(twelfths - value * 12) < 0.001 ? (whole || "") + fraction : +value.toFixed(3);
}

function slider(svg, index, count, label) {
  svg.setAttribute("aria-valuemin", 1);
  svg.setAttribute("aria-valuemax", Math.max(1, count));
  svg.setAttribute("aria-valuenow", index + 1);
  svg.setAttribute("aria-valuetext", label);
}
function arrows(key, index, count) {
  if (key === "Home") return 0;
  if (key === "End") return count - 1;
  if (key === "ArrowLeft" || key === "ArrowDown") return Math.max(0, index - 1);
  if (key === "ArrowRight" || key === "ArrowUp") return Math.min(count - 1, index + 1);
}

const writtenBars = (score, event) => (event.in_two ?? score.in_two) ? 2 : 1;
export const noteLength = (score, line) => line.length * writtenBars(score, line) / 4;
export const position = (score, step, fraction = 0) =>
  (step.bar * score.metre + (step.k + fraction) / 4) * writtenBars(score, step);
const axis = (width, p) => (beat) => 30 + (width - 34) * (beat - p.beat) / p.beats;

function drawing(sv) {
  function label(parent, text, x, y, anchor = "middle", cls = "") {
    const l = sv("text", { x, y, "text-anchor": anchor, class: cls }, parent);
    l.textContent = text;
    return l;
  }
  function playhead(parent, y, height) {
    return sv("rect", { y, height, width: 1.5, class: "playhead", fill: "white", visibility: "hidden", "pointer-events": "none" }, parent);
  }
  function grid(roll, score, p, x, notes, pitch, colour) {
    const width = roll.clientWidth, h = roll.clientHeight;
    // Bar lines and beats, in the tune's own time even when the band plays it in two.
    for (let j = 0; j < p.beats; j++) {
      const bar = j % score.metre === 0, left = x(p.beat + j);
      sv("line", { x1: left, x2: left, y1: 21, y2: bar ? h - 3 : h - 20, class: bar ? "bar" : "guide" }, roll);
      if (bar) label(roll, 1 + p.bar + j / score.metre, left + 4, h - 6, "start");
    }
    label(roll, "bar", 14, h - 6);
    for (const chord of score.chords.filter((c) => crosses(p, c))) {
      const left = x(Math.max(p.beat, chord.beat)), span = Math.min(width - 4, x(chord.beat + chord.beats)) - left;
      const ink = colour(chord.pitches[0]);
      sv("rect", { x: left, y: 19, width: Math.max(1, span - 2), height: 2, fill: ink }, roll);
      if (span > 4 + chord.name.length * 8) label(roll, chord.name, left + 2, 15, "start", "chord").style.fill = ink;
    }
    // Name a few actual pitches, with enough room for their octave numbers.
    const levels = [];
    const height = register(notes, 6), y = (midi) => h - 29 - (h - 60) * height(midi);
    for (const n of [...notes].sort((a, b) => b.beats - a.beats)) {
      const row = y(n.midi);
      if (levels.some((l) => Math.abs(l - row) < 13)) continue;
      levels.push(row);
      sv("line", { x1: 30, x2: width - 4, y1: row, y2: row, class: "guide" }, roll);
      label(roll, pitch(n.midi), 26, row + 4, "end").style.fill = colour(n.midi);
    }
    return y;
  }
  return { label, playhead, grid };
}

export function melodyView($, sv) {
  const form = $("scoreForm"), roll = $("scoreRoll"), follow = $("scoreFollow");
  let score, pitch, colour, mapWidth, width, selection, mapHead, head, places;
  let index = 0, marked = -1, changed, former, changes, following = true;
  const at = (beat) => mapWidth * beat / score.beats;
  const { label, playhead, grid } = drawing(sv);
  let x;

  function overview() {
    mapWidth = form.clientWidth; width = roll.clientWidth;
    if (!width || !score) return;
    const height = register(score.notes, 12);
    form.replaceChildren();
    for (const p of score.parts) {
      const w = at(p.beats);
      sv("rect", { x: at(p.beat), y: 0, width: Math.max(0, w - 1), height: 48, fill: "var(--card2)" }, form);
      if (w >= 17) label(form, p.name, at(p.beat) + w / 2, 12);
    }
    for (const n of score.notes) sv("rect", {
      x: at(n.beat), width: Math.max(1, at(n.beats) - .4), y: 41 - 23 * height(n.midi),
      height: 2.4, rx: 1, fill: colour(n.midi),
    }, form);
    for (const n of changes) sv("rect", { x: at(n.beat), width: Math.max(3, at(n.beats)), y: 45, height: 3, fill: "white" }, form);
    selection = sv("rect", { y: 15, height: 32, rx: 5, fill: "var(--home)", "fill-opacity": .09, stroke: "var(--home)", "stroke-width": 1.5 }, form);
    mapHead = playhead(form, 0, 48);
    phrase(index);
  }

  function phrase(i) {
    index = i;
    const p = score.phrases[i], name = `Part ${score.parts[p.part].name} · Phrase ${i + 1} of ${score.phrases.length}`;
    $("phraseName").textContent = name;
    slider(form, i, score.phrases.length, name);
    selection.setAttribute("x", at(p.beat) + 1);
    selection.setAttribute("width", Math.max(2, at(p.beats) - 2));
    $("prevPhrase").disabled = $("nextPhrase").disabled = score.phrases.length < 2;
    $("nextChange").hidden = !changes.some((n) => !inside(p, n.beat));

    roll.replaceChildren();
    const visible = score.notes.filter((n) => crosses(p, n)), old = former.filter((n) => crosses(p, n));
    x = axis(width, p);
    const y = grid(roll, score, p, x, [...visible, ...old], pitch, colour);
    function note(n, old) {
      const left = x(Math.max(p.beat, n.beat)), right = x(Math.min(p.beat + p.beats, n.beat + n.beats)), row = y(n.midi);
      const bounds = { x: left + .6, y: row - (old ? 9 : 6), width: Math.max(1, right - left - 1.5),
        height: old ? 18 : 12, rx: 2.5 };
      // A dark hairline inside the white rim keeps even a bright pitch distinct.
      if (changed.has(n)) sv("rect", { ...bounds, fill: "none", stroke: "white", "stroke-width": 3.5 }, roll);
      const box = sv("rect", { ...bounds, fill: colour(n.midi), class: old ? "former" : changed.has(n) ? "written changed" : "written" }, roll);
      const letter = pitch(n.midi).replace(/-?\d+$/, "");
      if (!old && right - left >= 10 + 6 * letter.length) label(roll, letter, (left + right) / 2, row + 3.5, "middle", "pitch");
      return { n, left, right, row, box };
    }
    for (const n of old) note(n, true);
    places = visible.map((n) => note(n, false));
    head = playhead(roll, 19, 101);
    marked = -1;
    inspect(-1);
  }

  function inspect(i) {
    if (marked >= 0) places[marked].box.classList.remove("marked");
    marked = i;
    if (marked >= 0) places[marked].box.classList.add("marked");
    const n = places[Math.max(0, i)]?.n;
    let text = "Rest";
    if (n) {
      const chord = score.chords.find((c) => inside(c, n.beat));
      text = `${pitch(n.midi)} · bar ${1 + Math.floor(n.beat / score.metre)}, beat ${beats(1 + n.beat % score.metre)} · ${beats(n.beats)} beat${n.beats <= 1 ? "" : "s"}`;
      if (chord) text += ` · ${chord.name}`;
      if (n.how && n.how !== "pick") text += ` · ${n.how}`;
      if (changed.has(n)) text += " · changed";
    }
    slider(roll, Math.max(0, i), places.length, text);
    $("scoreNote").textContent = n && i < 0 ? "Tap a note for its pitch and timing." : text;
  }

  function setFollow(on) {
    following = on;
    follow.setAttribute("aria-pressed", on);
  }
  function browse(i) {
    if (!follow.hidden) setFollow(false);
    // A Wheel shortcut can open a phrase before the newly visible panel
    // gets its first ResizeObserver callback. Draw the map and its cursor too.
    index = (i + score.phrases.length) % score.phrases.length;
    if (!width || roll.clientWidth !== width) overview();
    else phrase(index);
  }
  follow.onclick = () => setFollow(!following);
  $("prevPhrase").onclick = () => browse(index - 1);
  $("nextPhrase").onclick = () => browse(index + 1);
  $("nextChange").onclick = () => {
    const p = score.phrases[index], next = changes.find((n) => n.beat >= p.beat + p.beats) || changes[0];
    browse(phraseAt(score, next.beat));
  };
  form.onclick = (e) => {
    const i = phraseAt(score, (e.clientX - form.getBoundingClientRect().left) / mapWidth * score.beats);
    if (i >= 0) browse(i);
  };
  roll.onclick = (e) => {
    const r = roll.getBoundingClientRect(), u = e.clientX - r.left, v = e.clientY - r.top;
    // A short note is a small target on a phone. A tap anywhere near it also counts.
    const distance = ({ left, right, row }) => 3 * Math.max(0, left - u, u - right) + Math.abs(row - v);
    const nearest = places.reduce((best, p) => !best || distance(p) < distance(best) ? p : best, null);
    if (!follow.hidden) setFollow(false);
    inspect(places.indexOf(nearest));
  };
  roll.onfocus = () => { if (marked < 0 && places?.length) inspect(0); };
  form.onkeydown = (e) => {
    const i = arrows(e.key, index, score.phrases.length);
    if (i != null) { e.preventDefault(); browse(i); }
  };
  roll.onkeydown = (e) => {
    const i = arrows(e.key, Math.max(0, marked), places.length);
    if (places.length && i != null) { e.preventDefault(); if (!follow.hidden) setFollow(false); inspect(i); }
  };
  const resize = new ResizeObserver(() => {
    if (roll.clientWidth && (roll.clientWidth !== width || form.clientWidth !== mapWidth)) overview();
  });
  resize.observe(form); resize.observe(roll);

  function show({ current, original, generation }, names, ink) {
    const source = score?.name !== current.name;
    pitch = (midi) => names[midi % 12] + (Math.floor(midi / 12) - 1);
    colour = ink;
    const start = original?.notes || current.notes;
    changed = new Set(differences(current.notes, start));
    former = differences(start, current.notes);
    changes = [...changed, ...former].sort((a, b) => a.beat - b.beat);
    if (source) { index = 0; setFollow(true); }
    if (changes.length && (source || score.generation !== generation) && follow.hidden) {
      const latest = !source && (differences(current.notes, score.notes)[0] || differences(score.notes, current.notes)[0]);
      index = phraseAt(current, (latest || changes[0]).beat);
    }
    index = Math.min(index, current.phrases.length - 1);
    score = { ...current, generation };
    $("scoreVersion").textContent = generation ? `Score · ${generation} edit${generation === 1 ? "" : "s"}` : "Original score";
    $("scoreLength").textContent = `${score.bars} bars in ${score.key}`;
    $("scoreChanges").hidden = !changes.length;
    overview();
  }
  function playing(on) {
    follow.hidden = !on;
    if (!on && head) {
      setFollow(true);
      for (const marker of [head, mapHead]) marker.setAttribute("visibility", "hidden");
    }
  }
  function move(step, fraction) {
    if (!score || !width || step.bar == null || step.bar < 0) return;
    const beat = position(score, step, fraction) % score.beats;
    if (!inside(score.phrases[index], beat) && following) phrase(phraseAt(score, beat));
    mapHead.setAttribute("visibility", "visible");
    mapHead.setAttribute("x", at(beat));
    head.setAttribute("visibility", inside(score.phrases[index], beat) ? "visible" : "hidden");
    head.setAttribute("x", x(beat));
  }
  return { show, playing, move, browse };
}

// Keep only this pass of the lead, including a band's own line. The wheel
// also draws echoes, which have no place in the score.
export function performanceView($, sv, wheelVisible) {
  const box = $("wheelMelody"), roll = $("takeRoll"), follow = $("takeFollow");
  const { label, playhead, grid } = drawing(sv);
  let score, pending, head, x, width, height, running = false, following = true;
  let index = 0, pass = 0, played = [], dirty = false;
  const detail = $("takeDetail");
  const visible = () => !box.hidden && wheelVisible();
  let timer;
  roll.onclick = (event) => {
    const note = event.target.closest("g")?.querySelector("title");
    clearTimeout(timer);
    detail.hidden = !note;
    if (note) {
      detail.textContent = note.textContent;
      timer = setTimeout(() => { detail.hidden = true; }, 4000);
    }
  };
  const same = (a, b) => Math.abs(a - b) < 1e-5;

  function draw() {
    if (!score || !visible()) return;
    width = roll.clientWidth; height = roll.clientHeight;
    if (!width || !height) return;
    dirty = false;
    const p = score.phrases[index], { pitch, colour, generation } = score;
    const part = score.parts[p.part].name;
    $("takeVersion").textContent = generation ? ` v${generation}` : "";
    $("takePlace").textContent = `${part} · ${index + 1}/${score.phrases.length}`;
    $("takePlace").hidden = running && !following;
    follow.hidden = !$("takePlace").hidden;
    $("takePrev").disabled = $("takeNext").disabled = score.phrases.length < 2;
    const written = score.notes.filter((n) => crosses(p, n));
    const heard = played.filter((n) => n.edition === score.edition && crosses(p, n));
    roll.replaceChildren();
    x = axis(width, p);
    const y = grid(roll, score, p, x, [...written, ...heard], pitch, colour);
    const summary = [`Part ${part}, phrase ${index + 1}`];
    function mark(n, kind) {
      const left = x(Math.max(p.beat, n.beat)) + 1, row = y(n.midi);
      const w = Math.max(1.5, x(Math.min(p.beat + p.beats, n.beat + n.beats)) - left - 1.5);
      const line = kind === "score", h = line ? 15 : 10;
      const g = sv("g", { class: kind }, roll);
      const word = line ? "Score" : kind === "kept" ? "As written" : "Variation";
      const why = kind === "varied" && n.by && n.by !== "tune" ? ` (${n.by})` : "";
      const bar = 1 + Math.floor(n.beat / score.metre), beat = beats(1 + n.beat % score.metre);
      const title = `${word}${why} · ${pitch(n.midi)} · bar ${bar}, beat ${beat} · ${beats(n.beats)} beat${n.beats <= 1 ? "" : "s"}`;
      sv("title", {}, g).textContent = title;
      summary.push(title);
      // The score's rim stays visible even under a shorter or longer played note.
      // The pointed attack distinguishes variations without relying on colour.
      if (kind === "varied") {
        const tip = Math.min(5, w / 2);
        sv("path", { d: `M${left} ${row}l${tip} -5H${left + w}v10H${left + tip}Z` }, g);
      } else {
        sv("rect", { x: left, y: row - h / 2, width: w, height: h, rx: line ? 3 : 2 }, g);
      }
      const letter = pitch(n.midi).replace(/-?\d+$/, "");
      if (w < 11 + 6 * letter.length) return;
      // A fill can cross the middle of a held note. Leave the score's outline
      // intact without printing two pitch names on top of each other.
      if (line && heard.some((m) => Math.abs(y(m.midi) - row) < 11 &&
          x(m.beat) < left + w / 2 + 7 && x(m.beat + m.beats) > left + w / 2 - 7)) return;
      label(g, letter, left + w / 2, row + 3.5, "middle", "pitch");
    }
    for (const n of written) mark(n, "score");
    for (const n of heard) {
      // Breaks identify each move. Genre players give only the resulting notes.
      const kept = (!n.by || n.by === "tune") && written.some((m) =>
        m.midi === n.midi && same(m.beat, n.beat) && same(m.beats, n.beats));
      mark(n, kept ? "kept" : "varied");
    }
    roll.setAttribute("aria-label", summary.join(". "));
    head = playhead(roll, 19, height - 39);
  }

  function use(next) {
    pending = null;
    if (score?.name !== next.name) { index = 0; following = true; }
    if (score?.edition !== next.edition) { played = []; detail.hidden = true; }
    score = next;
    index = Math.min(index, score.phrases.length - 1);
    dirty = true;
  }
  function show({ current, generation }, edition, names, colour) {
    box.hidden = false;
    const pitch = (midi) => names[midi % 12] + (Math.floor(midi / 12) - 1);
    const next = { ...current, generation, edition, pitch, colour };
    // A change requested mid-bar belongs to the next downbeat. Let the audible
    // step switch copies, even if the scheduler is already planning the next bar.
    if (running && score?.name === next.name && score.edition !== edition) pending = next;
    else { use(next); draw(); }
  }
  function clear() {
    box.hidden = detail.hidden = true;
    score = pending = head = null;
    played = [];
    roll.replaceChildren();
  }
  function playing(on) {
    if (running === on) return;
    running = on;
    following = true;
    if (on) { index = pass = 0; played = []; }
    else if (pending) use(pending);
    dirty = true;
    draw();
  }
  function move(step, fraction, events) {
    if (!running || !score || step.bar == null) return;
    if (pending && step.edition === pending.edition) use(pending);
    if (step.bar < 0 || step.edition !== score.edition) return;
    const at = position(score, step, fraction), cycle = Math.floor(at / score.beats), beat = at % score.beats;
    if (cycle !== pass) { played = []; pass = cycle; dirty = true; }
    if (following && !inside(score.phrases[index], beat)) { index = phraseAt(score, beat); dirty = true; }
    for (const { line, ghost } of events) {
      if (!line || ghost || line.edition !== score.edition) continue;
      const onset = position(score, line) - pass * score.beats;
      if (onset < -1e-5 || onset >= score.beats) continue;
      const n = { ...line, beat: onset, beats: noteLength(score, line) };
      played.push(n);
      if (crosses(score.phrases[index], n)) dirty = true;
    }
    // Keep the current phrase while Art is up, without rebuilding its SVG
    // for every note or moving a hidden playhead on every frame.
    if (!visible()) return;
    if (dirty) draw();
    if (!head || dirty) return;
    head.setAttribute("visibility", inside(score.phrases[index], beat) ? "visible" : "hidden");
    head.setAttribute("x", x(beat));
  }
  function browse(by) {
    following = !running;
    detail.hidden = true;
    index = (index + by + score.phrases.length) % score.phrases.length;
    draw();
  }
  $("takePrev").onclick = () => browse(-1);
  $("takeNext").onclick = () => browse(1);
  follow.onclick = () => { following = true; dirty = true; };
  new ResizeObserver(() => {
    if (roll.clientWidth && (width !== roll.clientWidth || height !== roll.clientHeight || dirty)) draw();
  }).observe(roll);
  // Opening the Wheel needn't resize it, and the music may already be stopped.
  function refresh() { if (dirty) draw(); }
  return { show, clear, playing, move, refresh, get index() { return index; } };
}
