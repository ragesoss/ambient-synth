// The tune the players know. Only the two white playheads use the conductor's clock.
// A phrase can be read and compared with its original even with the sound stopped.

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

export function melodyView($, sv) {
  const form = $("scoreForm"), roll = $("scoreRoll"), follow = $("scoreFollow");
  let score, pitch, colour, mapWidth, width, selection, mapHead, head, places;
  let index = 0, marked = -1, changed, former, changes, following = true;
  const at = (beat) => mapWidth * beat / score.beats;
  const x = (beat) => 30 + (width - 34) * (beat - score.phrases[index].beat) / score.phrases[index].beats;

  function label(parent, text, x, y, anchor = "middle", cls = "") {
    const l = sv("text", { x, y, "text-anchor": anchor, class: cls }, parent);
    l.textContent = text;
    return l;
  }
  function playhead(parent, y, height) {
    return sv("rect", { y, height, width: 1.5, class: "playhead", fill: "white", visibility: "hidden", "pointer-events": "none" }, parent);
  }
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
    // Bar lines and beats, in the tune's own time even when the band plays it in two.
    for (let j = 0; j < p.beats; j++) {
      const bar = j % score.metre === 0, left = x(p.beat + j);
      sv("line", { x1: left, x2: left, y1: 21, y2: bar ? 137 : 120, class: bar ? "bar" : "guide" }, roll);
      if (bar) label(roll, 1 + p.bar + j / score.metre, left + 4, 134, "start");
    }
    label(roll, "bar", 14, 134);
    for (const chord of score.chords.filter((c) => crosses(p, c))) {
      const left = x(Math.max(p.beat, chord.beat)), span = Math.min(width - 4, x(chord.beat + chord.beats)) - left;
      const ink = colour(chord.pitches[0]);
      sv("rect", { x: left, y: 19, width: Math.max(1, span - 2), height: 2, fill: ink }, roll);
      if (span > 4 + chord.name.length * 8) label(roll, chord.name, left + 2, 15, "start", "chord").style.fill = ink;
    }
    // Name a few actual pitches, with enough room for their octave numbers.
    const visible = score.notes.filter((n) => crosses(p, n)), old = former.filter((n) => crosses(p, n)), levels = [];
    const height = register([...visible, ...old], 6), y = (midi) => 111 - 80 * height(midi);
    for (const n of [...visible].sort((a, b) => b.beats - a.beats)) {
      const row = y(n.midi);
      if (levels.some((l) => Math.abs(l - row) < 13)) continue;
      levels.push(row);
      sv("line", { x1: 30, x2: width - 4, y1: row, y2: row, class: "guide" }, roll);
      label(roll, pitch(n.midi), 26, row + 4, "end").style.fill = colour(n.midi);
    }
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
    phrase((i + score.phrases.length) % score.phrases.length);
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
    const beat = ((step.bar * score.metre + (step.k + fraction) / 4) * (score.in_two ? 2 : 1)) % score.beats;
    if (!inside(score.phrases[index], beat) && following) phrase(phraseAt(score, beat));
    mapHead.setAttribute("visibility", "visible");
    mapHead.setAttribute("x", at(beat));
    head.setAttribute("visibility", inside(score.phrases[index], beat) ? "visible" : "hidden");
    head.setAttribute("x", x(beat));
  }
  return { show, playing, move };
}
