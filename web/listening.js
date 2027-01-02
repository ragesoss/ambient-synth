// Art and Wheel share one performance. The listening controls have their own
// type and spacing. The original panels keep their native styles.
import { jacket } from "./sleeves.js";
import { notes } from "./tune-notes.js";
import { wheelDesk } from "./wheel.js";
import { slug } from "./link.js";

export function startListening(player) {
  const control = id => document.getElementById(id);
  const host = document.createElement("div");
  host.id = "listening";
  control("toast").before(host);
  const ui = host.attachShadow({mode:"open"});
  ui.append(control("listeningTemplate").content);
  const $ = id => ui.getElementById(id);
  const body = $("shell"), canvas = control("art");
  const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24"><use href="#' + name + '"/></svg>';
  for (const i of ui.querySelectorAll("[data-icon]")) i.outerHTML = icon(i.dataset.icon);
  const data = { ...player.options, views:player.views, songs:Object.fromEntries(player.options.presets.map(p => [p.id,p])) };
  const gallery = player.gallery || { studies:[] };
  const path = name => "share/" + slug(name) + ".jpg";
  const desk = wheelDesk(player, body, () => $("dock").querySelector('[data-action="music"]').click());
  let picture = player.picture, song = data.songs["Mode Collapse"];
  let evolving = true, wheel = false, recording = null, external = "";
  let draft, genre, currentGenre, lastScale, transition, timer, prints;
  const small = matchMedia("(max-width:999px), (max-height:619px)");
  const playing = () => body.classList.contains("playing");
  const album = name => data.views[name];
  const genreName = (s) => s ? s[0].toUpperCase() + s.slice(1) : "As written";
  const shortBy = (s) => s.startsWith("Composed by ") ? s.slice(12).split(";")[0] : s.split(";")[0];
  function credits(credit) {
    const [first, ...details] = credit.text.split("; ");
    const attribution = /^Traditional\b/i.test(first) ? "Traditional · Composer unknown" : first;
    return [attribution, ...details.map(text => text[0].toUpperCase() + text.slice(1))];
  }
  const outside = (url, label) => '<a href="' + url + '" target="_blank" rel="noopener">' + label + '</a>';
  function genreButton(style) {
    return '<button data-action="genre" aria-haspopup="dialog" aria-controls="genrePanel" aria-label="Genre, ' +
      genreName(style) + '">' + genreName(style) + icon("more") + '</button>';
  }
  function tunePlacard(take, live) {
    const title = take.tune, entry = notes[title], credit = data.songs[title].credit;
    const [attribution, ...rest] = credits(take.credit);
    const terms = credit.terms?.replace(/^tune traditional, transcription /, "Transcription ");
    if (terms) rest.push(credit.url ? outside(credit.url, terms) : terms);
    else {
      if (credit.url) rest.push(outside(credit.url, "Source"));
      rest.push("No licence was given.");
    }
    const article = entry?.agpedia ? " " + outside(entry.agpedia, "Agpedia ↗") : "";
    const genre = live ? genreButton(take.genre) : take.genre ? " · " + genreName(take.genre) : "";
    let extra = "";
    if (!take.genre && entry?.pairing) {
      const [name, line] = entry.pairing;
      if (gallery.studies.includes(name)) {
        const link = live && name !== picture ? '<button class="pairing" data-art="' + name +
          '" aria-label="Show ' + name + '">' + name + '</button>' : "<em>" + name + "</em>";
        extra = '<p class="listening">' + line.replace(name, link) + '</p>';
      }
    }
    if (!take.genre && entry?.evolution && (!live || evolving)) {
      extra += '<p class="listening">' + entry.evolution + '</p>';
    }
    return '<article class="placard tune"><span class="eyebrow">' + icon("music") + 'Music' + genre +
      '</span><h3>' + title + '</h3><p class="attribution">' + attribution + '</p>' +
      '<p class="credit">' + rest.join(" · ") + '</p><p>' +
      (take.genre ? '<span class="setting">As written</span>' : "") + (entry?.story || data.songs[title].about + ".") +
      article + '</p>' + extra + (live ? '<p class="mode"></p><button data-action="music">Choose music' +
        icon("more") + '</button>' : "") + '</article>';
  }
  const modal = /^(natural minor|major|Dorian|Locrian|Lydian|Mixolydian|Phrygian)$/;
  function showScale() {
    if (external) return;
    const box = control("cTR");
    const name = box?.querySelector(".scalename")?.textContent;
    if (!name) return;
    const label = name.replace("Natural minor (Aeolian)", "natural minor").replace("Major (Ionian)", "major")
      .replace(/ Custom$/i, " · custom scale");
    if (lastScale?.label !== label) {
      const [key, ...rest] = label.split(" "), notes = [...box.querySelectorAll("b")].map(b => b.textContent);
      const before = lastScale;
      lastScale = { label, key, notes, known:modal.test(rest.join(" ")) };
      transition = null;
      // Name only a change between two named modes on the same tonic.
      if (before?.known && lastScale.known && before.key === key && notes.length === 7 && before.notes.length === 7) {
        const diff = notes.map((n,i) => n === before.notes[i] ? "" : before.notes[i] + " becomes " + n).filter(Boolean);
        const detail = diff.length === 1 ? diff[0] + " in the scale." : key + " is still home.";
        transition = { until:performance.now() + 20000, text:before.label + " → " + label + "\n" + detail };
      }
    }
    const now = transition?.until > performance.now() ? transition.text : label;
    for (const el of ui.querySelectorAll(".mode")) if (el.textContent !== now) el.textContent = now;
  }
  const fixed = new Set(data.techno);
  const genres = [{ id:"" }, ...data.genres.filter(g => !fixed.has(g.id))];
  const variants = data.genres.filter(g => fixed.has(g.id));
  $("cueStyle").add(new Option("Automatic", ""));
  $("cueStyle").options[0].disabled = true;
  for (const g of variants) $("cueStyle").add(new Option(genreName(g.id), g.id));
  $("cueStyle").onchange = () => player.arrange({next:$("cueStyle").value});
  $("holdStyle").onclick = () => player.arrange({held:!player.current().arrangement.held});
  function showArrangement(s) {
    const f = s.arrangement;
    const name = f && (f.start === f.end ? genreName(f.style) : genreName(f.start) + " → " + genreName(f.end));
    for (const el of ui.querySelectorAll(".tune .blend")) {
      el.hidden = !f;
      if (f) el.textContent = name + " · " + f.speed + "× chart" + (f.held ? " · held" : "");
    }
    if (!f || $("techno").hidden) return;
    if ($("blend").textContent !== name) $("blend").textContent = name;
    $("formPosition").textContent = f.speed + "× chart · Pass " + f.turn + " · Bar " + f.bar + " / " + f.bars;
    $("holdStyle").textContent = f.held ? "Resume" : "Hold here";
    $("holdStyle").setAttribute("aria-pressed", f.held);
    $("cueLabel").textContent = f.pickup ? "After " + genreName(f.end) : "Next section";
    $("cueStyle").options[0].hidden = !f.pickup;
    if ($("cueStyle").value !== f.next) $("cueStyle").value = f.next;
  }
  // Keep the same buttons when the placards move into the phone dialog.
  const log = $("changes");
  function placeChanges() {
    const music = $(small.matches || $("about").open ? "pair" : "notes").querySelector(".tune");
    if (music && log.parentElement !== music) music.querySelector(".mode").after(log);
  }
  function showAbout() {
    $("about").showModal();
    placeChanges();
  }
  function screen() {
    const on = playing();
    body.classList.toggle("wheel", wheel);
    $("notesToggle").hidden = !on || wheel;
    $("viewSwitch").hidden = !!recording || !gallery.studies.length;
    $("artView").setAttribute("aria-pressed", !wheel);
    $("wheelView").setAttribute("aria-pressed", wheel);
    const [tune, style] = player.picked();
    $("liveGenre").hidden = !!recording || !tune;
    $("liveGenre").title = "Genre · " + genreName(style);
    $("audioOptions").hidden = !recording;
    $("audioOptions").textContent = recording?.live ? (on ? "Mic on · Level" : "Mic off") : "Playback";
    $("artView").disabled = !picture;
    $("opening").inert = $("choices").inert = on || wheel;
    $("live").inert = !on && !wheel;
    $("notes").inert = !on || wheel || small.matches || body.classList.contains("immersive");
    body.classList.toggle("framed", canvas.matches(".framed:not(.licium),.ink"));
    body.classList.toggle("ink", canvas.classList.contains("ink"));
    canvas.dataset.layout = !on ? "opening" : $("notes").inert ? "playing" : "placards";
    for (const el of ui.querySelectorAll(".transport")) el.hidden = !!recording;
    for (const el of ui.querySelectorAll(".evolve")) el.setAttribute("aria-checked", evolving);
    const action = !on ? "Play" : recording && !recording.live ? "Pause" : "Stop";
    $("silence").setAttribute("aria-label", action);
    control("panelPlay").textContent = action;
    $("silence").innerHTML = icon(!on ? "start" : recording && !recording.live ? "pause" : "stop");
    for (const el of ui.querySelectorAll("[data-action=gallery]")) el.hidden = !gallery.studies.length;
    $("notesToggle").innerHTML = icon(small.matches || body.classList.contains("immersive") ? "info" : "expand");
    $("notesToggle").setAttribute("aria-label", small.matches ? "Read about this performance" :
      body.classList.contains("immersive") ? "Show placards" : "Hide placards");
  }
  function refresh() {
    const art = album(picture);
    $("art").textContent = picture;
    const title = song.tune + (song.genre ? " · " + genreName(song.genre) : "");
    $("song").textContent = external || title;
    screen();
    if (!picture) return;
    const credit = song.credit;
    const description = recording ? gallery.HEARD(picture, recording.live) : gallery.OURS[picture]?.[0];
    const note = description?.replace(/<[^>]+>/g,"").split(/(?<=\.) /).slice(0,2).join(" ") || art.seen + ".";
    const info = gallery.studyInfo(picture).credit;
    const origin = '<a href="' + info.href + '" target="_blank" rel="noopener">' + art.by + '</a>';
    const rights = info.implementation === "Stray Signals" ?
      ' · <a href="licences/stray-signals.txt" target="_blank" rel="noopener">Credits and licences</a>' : "";
    const button = (what,label) => '<button data-action="' + what + '">' + label + icon("more") + '</button>';
    // Only trusted catalogue text goes into HTML. Fill custom titles as text below.
    const music = recording ? "" : !external ? tunePlacard(song, true) :
      '<article class="placard tune"><span class="eyebrow">' + icon("music") + 'Music' +
      (currentGenre == null ? "" : genreButton(currentGenre)) + '</span><h3></h3><p class="mode"></p></article>';
    const pair = music +
      '<article class="placard"><span class="eyebrow">' + icon("grid") + 'Artwork</span><h3>' + picture +
      '</h3><p class="credit">' + origin + rights + '</p><p>' + note + '</p>' + button("story","Read more") + button("voices","Art controls") + '</article>';
    $("notes").innerHTML = $("pair").innerHTML = pair;
    if (currentGenre === "techno") for (const mode of ui.querySelectorAll(".tune .mode")) {
      const p = document.createElement("p");
      p.className = "blend";
      mode.before(p);
    }
    showArrangement(player.current());
    if (external) for (const heading of ui.querySelectorAll(":is(#notes,#pair) .tune h3")) heading.textContent = external;
    placeChanges();
    const author = credit.terms ? shortBy(credit.text).replace(/^Traditional,.*/, "Traditional") :
      "AI melody · Marcel Ardans · No licence was given.";
    $("pocket").innerHTML = (external ? "" : '<button data-action="about"><b>' + title + '</b><span>' + author +
      '</span></button>') + '<button data-action="about"><b>' + picture + '</b><span>' + art.by + '</span></button>';
    showScale();
    for (const el of $("pictures").children) el.setAttribute("aria-pressed", el.dataset.picture === picture);
  }
  function quiet(on) {
    body.classList.toggle("quiet", on);
    canvas.classList.toggle("uncovered", on && !body.matches(":has(:focus-visible)"));
  }
  function wake() {
    clearTimeout(timer);
    if (player.presenting && playing() && !wheel) { quiet(true); return; }
    quiet(false);
    if (playing() && !wheel && !recording?.live && !ui.querySelector("dialog[open]")) {
      timer = setTimeout(() => quiet(true), 5500);
    }
  }
  function view(on) {
    wheel = on;
    document.documentElement.classList.toggle("wheel-open", on);
    desk.panel();
    control("app").inert = !on;
    if (on) { desk.update(player.current()); player.reshaped(); }
    screen(); wake(); player.address();
  }
  // Mirror new steps from this performance. Keep each button in place while
  // it fades, so polling neither steals focus nor repeats announcements.
  let beforePlay = 0;
  function changes(history, active) {
    if (!active) {
      beforePlay = history[0]?.id ?? 0;
      log.replaceChildren();
      return;
    }
    // Two typical intervals. The older change dims as soon as another arrives.
    const steps = history.filter(h => h.id > beforePlay && h.by === "evolution" && h.ago < 76).slice(0, 2);
    for (const b of [...log.children]) if (!steps.some(h => h.id === Number(b.dataset.step))) b.remove();
    steps.forEach((h, i) => {
      let b = log.children[i];
      if (Number(b?.dataset.step) !== h.id) {
        const path = h.items[0].path;
        b = document.createElement("button");
        b.dataset.step = h.id;
        b.textContent = h.items.map(item => item.text).join(" · ");
        b.style.setProperty("--cat", player.changeColor(path));
        b.onclick = () => { b.closest("dialog")?.close(); view(true); player.openChange(path); };
        log.insertBefore(b, log.children[i] ?? null);
      }
      b.style.opacity = Math.min(i ? .75 : 1, (76 - h.ago) / 30);
    });
  }
  // The two shortcuts read the real settings, including a custom combination
  // from a shared link. Moving one leaves the other and the melody rules alone.
  const quick = $("quickEvolve"), amount = $("evAmount"), speed = $("evSpeed");
  const wheelAdjust = document.createElement("button");
  wheelAdjust.id = "wheelAdjust";
  wheelAdjust.title = "Adjust evolution";
  wheelAdjust.setAttribute("aria-label", wheelAdjust.title);
  wheelAdjust.setAttribute("aria-haspopup", "dialog");
  wheelAdjust.textContent = "⌄";
  control("evolveBtn").after(wheelAdjust);
  wheelAdjust.onclick = () => adjust(wheelAdjust);
  let anchor, dragging, atOpen;
  function placeQuick() {
    if (!quick.open || !anchor) return;
    const r = anchor.getBoundingClientRect();
    const x = Math.max(10, Math.min(innerWidth - quick.offsetWidth - 10, r.left + (r.width - quick.offsetWidth) / 2));
    const y = r.top > quick.offsetHeight + 24 ? r.top - quick.offsetHeight - 14 : r.bottom + 14;
    quick.style.left = x + "px";
    quick.style.top = Math.max(8, Math.min(innerHeight - quick.offsetHeight - 8, y)) + "px";
  }
  function adjust(button) {
    anchor = button;
    atOpen = player.current().state.evolve;
    renderQuick(player.current());
    quick.showModal();
    placeQuick();
    wake();
  }
  window.addEventListener("resize", placeQuick);
  // Up to the usual 30% step, move just one setting. Each additional
  // ten percentage points adds one more, up to the existing limit of eight.
  function countAt(value, from = atOpen) {
    const usual = size => Math.max(0, (size - .3) / .7);
    const {size, count} = from;
    if (Math.abs(usual(size) - count) < .005) return usual(value);
    // A custom step size and count can come from the full panel or a link.
    // Interpolate through that pair so moving right never reduces the count.
    if (value === size) return count;
    return value < size ? count * value / size : count + (1 - count) * (value - size) / (1 - size);
  }
  function readout(input, value, text) {
    input.value = value;
    input.setAttribute("aria-valuetext", text);
    input.style.setProperty("--fill", 100 * value / input.max + "%");
    $(input === amount ? "amountText" : "speedText").textContent = text;
  }
  function renderQuick(s) {
    const ev = s.state.evolve;
    const size = dragging === amount ? +amount.value / 100 : ev.size;
    const count = dragging === amount ? countAt(size) : ev.count;
    const n = ev.melody === 1 && s.state.melody.line ? 1 : 1 + Math.round(7 * count);
    const {speeds, speed:index} = s.evolving;
    speed.max = speeds ? speeds.length - 1 : 100;
    const at = dragging === speed ? +speed.value : index ?? Math.round(100 * ev.rate);
    const percent = Math.round(100 * size);
    readout(amount, percent, (percent ? percent + "%" : "Minimum") + " · " + (n === 1 ? "1 change" : "up to " + n + " changes"));
    readout(speed, at, speeds ? speeds[at] : at ? "About every " + Math.round(200 * .025 ** (at / 100)) + " s" : "Off");
    $("quickUndo").disabled = !s.evolving.history.length;
  }
  for (const input of [amount, speed]) {
    input.oninput = () => { dragging = input; renderQuick(player.current()); };
    input.onchange = () => {
      dragging = null;
      const value = +input.value / 100;
      if (input === speed) player.setEvolveRate(player.current().evolving.speeds ? data.evolveRates[+input.value] : value);
      else player.setEvolveAmount(value, countAt(value));
    };
  }
  $("quickStep").onclick = () => control("nudge").click();
  $("quickUndo").onclick = () => control("undo").click();

  function update(s, source, starting) {
    const on = source ? source.playing : s.playing;
    const [title, style] = player.picked();
    const tune = data.tunes.find(t => t.id === title);
    const next = tune && data.songs[tune.in[style]];
    const other = source ? source.name : next ? "" : title || s.link?.preset || "Custom music";
    const changed = source !== recording || other !== external || (next && next !== song) || currentGenre !== style;
    const rate = s.state.evolve.rate > 0;
    const refreshNeeded = changed || on !== playing() || rate !== evolving;
    if (changed) {
      if (next) song = next;
      recording = source; external = other; currentGenre = style;
      lastScale = transition = null;
      if (source) view(false);
    }
    evolving = rate;
    $("play").setAttribute("aria-busy", starting);
    $("play").setAttribute("aria-label", starting ? "Starting…" : "Play");
    control("panelPlay").disabled = $("silence").disabled = $("play").disabled = starting;
    changes(s.evolving.history, on && !source && playing() && !changed);
    body.classList.toggle("playing", on);
    if (refreshNeeded) { refresh(); wake(); }
    if (quick.open) renderQuick(s);
    if (s.arrangement) showArrangement(s);
    if ($("genrePanel").open && !$("chartSpeed").hidden) showSpeed(s);
    if (wheel) desk.update(s);
    showScale();
  }
  $("artView").onclick = () => view(false);
  $("wheelView").onclick = () => view(true);
  control("panelPlay").onclick = $("play").onclick = $("silence").onclick = () => {
    if (recording?.live && playing()) player.leaveRecord();
    else player.playOrStop();
  };
  $("useMic").onclick = async () => {
    $("pick").close();
    $("useMic").disabled = true;
    await player.bringMicrophone();
    $("useMic").disabled = false;
  };
  let origin, swiped, revealed = -Infinity;
  canvas.addEventListener("pointerdown", e => {
    origin = e.isPrimary && !desk.active ? [e.clientX, e.clientY] : null;
    swiped = false;
  });
  canvas.addEventListener("pointercancel", () => { origin = null; });
  canvas.addEventListener("pointerup", e => {
    if (!origin) return;
    const dx = e.clientX - origin[0], dy = e.clientY - origin[1];
    origin = null;
    swiped = Math.hypot(dx,dy) > 14;
    if (e.pointerType === "mouse") return;
    if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 1.5) {
      player.step(dx < 0 ? 1 : -1);
      wake();
    } else if (playing() && dy < -70 && -dy > 1.5 * Math.abs(dx)) {
      showAbout();
    }
  });
  canvas.addEventListener("click", () => {
    if (swiped) return;
    if (!playing() || wheel || recording?.live) return;
    if (desk.active) { desk.closePanel(); return; }
    if (body.classList.contains("quiet")) wake();
    else if (performance.now() - revealed > 450) quiet(true);
  });
  $("notesToggle").onclick = () => {
    if (small.matches) showAbout();
    else { body.classList.toggle("immersive"); screen(); }
    wake();
  };
  document.addEventListener("pointermove", e => {
    if (e.pointerType !== "mouse" || !playing()) return;
    // A click can arrive in the same gesture that just revealed the controls.
    if (body.classList.contains("quiet")) revealed = performance.now();
    wake();
  });
  document.addEventListener("keydown", e => {
    if (e.key === "Shift" || player.resting) return;
    wake();
    if (ui.querySelector("dialog[open]") || document.querySelector("dialog[open]")) return;
    if (control("moodsPop").classList.contains("show")) {
      if (e.key === "Escape") control("moodsClose").click();
      return;
    }
    if (!wheel && !desk.active && !e.altKey && ["ArrowLeft","ArrowRight"].includes(e.key)) player.step(e.key === "ArrowLeft" ? -1 : 1);
    if (e.key !== "Escape" || document.fullscreenElement) return;
    if (desk.active) desk.closePanel();
    else if (wheel && picture) view(false);
  });
  function openFile(id) {
    if (!recording) view(true);
    desk.panel("tune");
    const button = control(id);
    if (button.getAttribute("aria-expanded") !== "true") button.click();
    button.scrollIntoView({block:"center"});
  }
  function input(id) {
    for (const b of $("inputs").children) {
      $(b.dataset.input).hidden = b.dataset.input !== id;
      b.setAttribute("aria-pressed", b.dataset.input === id);
    }
    $("selection").hidden = id !== "songs";
    $("pick").scrollTop = 0;
  }
  function selection() {
    return data.songs[data.tunes.find(t => t.id === draft).in[genre]];
  }
  function confirmSelection() {
    const next = selection();
    $("selectedTune").textContent = draft;
    for (const b of $("styles").children) {
      b.setAttribute("aria-pressed", b.dataset.genre === (fixed.has(genre) ? "techno" : genre));
      if (b.dataset.genre === "techno") b.textContent = fixed.has(genre) ? "Techno · " + genreName(genre) : "Techno";
    }
    $("apply").textContent = playing() && (next !== song || external) ? "Switch" : "Done";
    $("terms").textContent = credits(next.credit).join(" · ") + " · " + (next.credit.terms || "No licence was given.");
    for (const b of $("tunes").children) {
      b.setAttribute("aria-pressed", b.dataset.tune === draft);
      const tune = data.songs[b.dataset.tune];
      const author = tune.credit.terms ? shortBy(tune.credit.text) : "AI melody · Marcel Ardans";
      b.querySelector("small").textContent = genre ? author : (notes[tune.tune]?.short || tune.about);
    }
  }
  async function loadSleeves() {
    if (prints) return;
    const module = await import("./prints.js");
    if (prints) return;
    prints = module.prints;
    for (const tune of data.tunes) {
      const b = document.createElement("button");
      b.dataset.tune = tune.id;
      b.setAttribute("aria-label", tune.id);
      b.innerHTML = jacket(prints[tune.id]) + '<span class="caption"><b>' + tune.id + '</b><small></small></span>' +
        '<span class="chosen">' + icon("check") + '</span>';
      b.onclick = () => { draft = tune.id; confirmSelection(); };
      $("tunes").append(b);
    }
  }
  $("readTune").onclick = () => {
    const print = prints[draft];
    const caption = print.image ?
      '<b>Unravel · Stray Signals</b>The rhythm and contour of the tune’s ' + print.count + ' written notes shape this cover.' :
      '<b>' + print.count + ' notes · ' + print.lobes + ' note lengths</b>Each note draws a ring. Higher notes make bigger rings. Longer notes fill more of the center.';
    $("liner").innerHTML = '<figure>' + jacket(print) + '<figcaption>' + caption + '</figcaption></figure>' +
      tunePlacard(selection(), false);
    $("tuneInfo").showModal();
    $("tuneInfo").scrollTop = 0;
  };
  function revealGenre() {
    const row = $("styles"), active = row.querySelector('[aria-pressed="true"]');
    const end = active.offsetLeft + active.offsetWidth, room = row.clientWidth - parseFloat(getComputedStyle(row).paddingRight);
    if (active.offsetLeft < row.scrollLeft || end > row.scrollLeft + room) {
      const previous = active.previousElementSibling;
      row.scrollLeft = previous && end - previous.offsetLeft <= room ? previous.offsetLeft : active.offsetLeft;
    }
  }
  new ResizeObserver(() => {
    if ($("pick").open && !$("selection").hidden) revealGenre();
  }).observe($("styles"));
  for (const g of genres) {
    const b = document.createElement("button");
    b.dataset.genre = g.id;
    b.textContent = genreName(g.id);
    b.title = g.about || "The tune in its original arrangement";
    b.onclick = () => { genre = g.id; confirmSelection(); revealGenre(); };
    $("styles").append(b);
  }
  // The music chooser edits a draft. The transport changes the band immediately.
  function showSpeed(s) {
    const speed = s.explain.harmony.chart_speed;
    $("chartSpeed").hidden = !speed;
    $("chartTempo").textContent = "Beat " + Math.round(50 + s.state.shape.tempo * 100) + " BPM";
    for (const b of $("chartSpeed").querySelectorAll("button")) {
      b.setAttribute("aria-pressed", +b.dataset.speed === speed);
      b.onclick = () => player.chartSpeed(+b.dataset.speed);
    }
  }
  function showGenres(live) {
    const [title, style] = live ? player.picked() : [draft, genre];
    if (!title) return;
    $("genreTitle").textContent = title;
    const s = player.current();
    $("techno").hidden = !live || !s.arrangement;
    if (!$("techno").hidden) showArrangement(s);
    if (live && !s.arrangement) showSpeed(s);
    else $("chartSpeed").hidden = true;
    const option = g => {
      const b = document.createElement("button");
      const band = g.about || data.songs[title]?.about || "The score as written";
      b.innerHTML = '<span><b>' + genreName(g.id) + '</b><small>' +
        band[0].toUpperCase() + band.slice(1) + '</small></span>' + icon("check");
      b.setAttribute("aria-label", genreName(g.id));
      b.setAttribute("aria-pressed", g.id === style);
      b.onclick = () => {
        $("genrePanel").close();
        if (live) {
          if (g.id !== style) player.choose(title, g.id);
        } else {
          genre = g.id; confirmSelection(); revealGenre();
        }
      };
      return b;
    };
    const more = document.createElement("details");
    more.id = "fixedStyles";
    more.open = fixed.has(style);
    more.innerHTML = "<summary>Fixed electronic styles</summary><div></div>";
    more.lastChild.append(...variants.map(option));
    $("genres").replaceChildren(...genres.map(option), more);
    $("genrePanel").showModal();
    if (!$("techno").hidden) $("genrePanel").scrollTop = 0;
    else $("genres").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
  }
  $("genre").onclick = () => showGenres(false);
  $("apply").onclick = () => {
    const next = selection();
    $("pick").close();
    if (next === song && !external) return;
    desk.panel();
    player.choose(draft, genre);
  };
  ui.addEventListener("click", async e => {
    const b = e.target.closest("button");
    if (!b) return;
    const dialog = b.closest("dialog");
    if (b.classList.contains("close")) dialog.close();
    if (b.dataset.input) input(b.dataset.input);
    if (b.dataset.art) {
      if (dialog) dialog.close();
      player.see(b.dataset.art); wake();
    }
    if (b.dataset.file) { dialog.close(); openFile(b.dataset.file); }
    const action = b.dataset.action;
    if (!action) return;
    if (action === "evolve") { control("evolveBtn").click(); wake(); return; }
    if (dialog) dialog.close();
    if (["options","voices","story"].includes(action)) desk.panel(action);
    if (action === "fullscreen") {
      const request = document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
      request.catch(() => player.toast("This browser could not change the screen size."));
    }
    if (action === "genre") showGenres(true);
    if (action === "music") {
      try { await loadSleeves(); }
      catch {
        player.toast("The covers could not be loaded. Choose music in Tune & genre.");
        if (!recording) view(true);
        desk.panel("tune");
        return;
      }
      draft = song.tune; genre = song.genre || ""; input("songs"); confirmSelection();
      $("pick").showModal();
      revealGenre();
      $("tunes").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
    }
    if (action === "about") showAbout();
    if (action === "gallery") {
      const cover = $("pictures").querySelector('[data-picture="Unravel"] img');
      if (cover && external) cover.src = path(gallery.UNRAVEL);
      else if (cover) {
        const tune = song.tune;
        import("./prints.js").then(({ prints }) => {
          if (!external && song.tune === tune) cover.src = prints[tune]?.image || path(gallery.UNRAVEL);
        }).catch(() => {});
      }
      $("gallery").showModal();
      $("pictures").querySelector('[aria-pressed=true]')?.scrollIntoView({block:"center"});
    }
    if (action === "adjust") adjust(b);
    if (action === "evolution") desk.panel("flow");
    wake();
  });
  for (const d of ui.querySelectorAll("dialog")) {
    d.onclose = () => {
      if (d === quick) anchor = dragging = atOpen = null;
      placeChanges(); wake();
    };
    d.onclick = e => {
      if (e.target !== d) return;
      const r = d.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close();
    };
  }
  for (const name of gallery.studies) {
    const tile = document.createElement("button"), info = album(name);
    tile.className = "picture";
    tile.dataset.picture = name;
    tile.innerHTML = '<img src="' + path(name) + '" alt="' + info.seen + '" loading="lazy"><span class="tick">' +
      icon("check") + '</span><b>' + name + '</b><small>' + info.by + '</small>';
    if (name === gallery.UNRAVEL) tile.querySelector("small").textContent += " · Live cover, 2.6 MB";
    tile.onclick = () => {
      $("gallery").close();
      if (name !== picture || (name === gallery.UNRAVEL && canvas.querySelector(".coverStill[data-failed]"))) player.see(name);
      view(false);
    };
    $("pictures").append(tile);
  }
  const full = $("fullScreen");
  full.hidden = !document.fullscreenEnabled;
  const fullLabel = () => { full.textContent = document.fullscreenElement ? "Exit full screen" : "Full screen"; };
  fullLabel();
  let beforeFullScreen = false;
  document.addEventListener("fullscreenchange", () => {
    if (document.fullscreenElement) beforeFullScreen = body.classList.contains("immersive");
    body.classList.toggle("immersive", !!document.fullscreenElement || beforeFullScreen);
    fullLabel(); screen(); wake();
  });
  $("resetHome").onclick = player.resetHome;
  ui.querySelector(".brand").onclick = e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    document.querySelector("a.about").click();
  };
  small.onchange = () => { screen(); placeChanges(); };
  const firstPanel = player.tab !== "stage" && Object.hasOwn(player.panels, player.tab) ? player.tab : "";
  const wanted = player.opened.get("study");
  const unavailable = wanted && gallery.studies.length && !gallery.studies.includes(gallery.studyInfo(gallery.INSTEAD[wanted] ?? wanted)?.name);
  view(!!firstPanel || !picture || player.opened.get("wheel") === "1" || !!unavailable);
  if (firstPanel) desk.panel(firstPanel);
  refresh();
  return {
    update, panel:desk.panel, mark:$("mark"),
    setAmount: value => player.setEvolveAmount(value, countAt(value, player.current().state.evolve)),
    get display() { return wheel ? "wheel" : body.classList.contains("immersive") ? "art" : "notes"; },
    show(display) {
      if (display !== "wheel") body.classList.toggle("immersive", display === "art");
      view(display === "wheel");
    },
    get panelName() { return desk.selected; },
    get wheel() { return wheel; },
    picture(name) {
      picture = name;
      if (!name) view(true);
      refresh();
    }
  };
}
