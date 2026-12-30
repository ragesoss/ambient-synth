// Local design study. The iframe runs the current build on this separate preview origin.
// Use its own Play, Evolve, settings and artwork. No extra player, persistence or history.
import { jacket } from "./sleeves.js";
import { notes } from "./tune-notes.js";

const $ = (id) => document.getElementById(id);
const player = $("player"), body = document.body;
const doc = () => player.contentDocument;
const control = (id) => doc().getElementById(id);
const icon = (name) => '<svg aria-hidden="true" viewBox="0 0 24 24"><use href="#' + name + '"/></svg>';
for (const i of document.querySelectorAll("[data-icon]")) i.outerHTML = icon(i.dataset.icon);
const data = await (await fetch("study.json")).json();
const gallery = await import("../" + data.app + "/art.js");
const pictures = [...gallery.studies, "Wheel"];
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
const path = (name) => "../share/" + slug(name) + ".jpg";
const query = new URLSearchParams(location.search);
let picture = gallery.studies.find((name) => slug(name) === query.get("art")) ||
  gallery.studies[Math.floor(Math.random() * gallery.studies.length)];
let song = data.songs["Mode Collapse"], evolving = true, ready = false, queued = false;
let draft, genre, lastScale, transition, timer, waiting, fileToOpen;
let external = "", recording = false, started = false;
const small = matchMedia("(max-width:999px), (max-height:619px)");
const inSettings = () => body.classList.contains("settings");
const playing = () => body.classList.contains("playing");
const playingNow = () => control("playBtn")?.classList.contains("on");
const album = (name) => data.views[name];
const genreName = (s) => s ? s[0].toUpperCase() + s.slice(1) : "As written";
const shortBy = (s) => s.startsWith("Composed by ") ? s.slice(12).split(";")[0] : s.split(";")[0];
function credits(credit) {
  const [first, ...details] = credit.text.split("; ");
  const attribution = /^Traditional\b/i.test(first) ? "Traditional · Composer unknown" : first;
  return [attribution, ...details.map(text => text[0].toUpperCase() + text.slice(1))];
}
const outside = (url, label) => '<a href="' + url + '" target="_blank" rel="noopener">' + label + '</a>';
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
  const genre = take.genre ? " · " + genreName(take.genre) : "";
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
  if (!ready || external) return;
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
  for (const el of document.querySelectorAll(".mode")) if (el.textContent !== now) el.textContent = now;
}
const genres = [{ id:"" }, ...data.genres];
function screen() {
  // The mask belongs to this study only. The existing controls remain in place
  // and opening them leaves this exact player, its clock and Undo history intact.
  doc().documentElement.classList.toggle("listen", !inSettings());
  doc().documentElement.dataset.picture = slug(picture);
  player.inert = !inSettings();
  $("back").hidden = !inSettings();
  $("live").hidden = $("notes").hidden = !playing();
  $("play").setAttribute("aria-busy", queued);
  $("play").setAttribute("aria-label", queued ? "Starting…" : "Play");
  $("notesToggle").innerHTML = icon(small.matches || body.classList.contains("immersive") ? "info" : "expand");
  $("notesToggle").setAttribute("aria-label", small.matches ? "Read about this performance" :
    body.classList.contains("immersive") ? "Show placards" : "Hide placards");
}
function refresh() {
  const art = album(picture);
  $("poster").style.backgroundImage = 'url("' + path(picture) + '")';
  $("art").textContent = picture;
  $("song").textContent = external || song.tune + (song.genre ? " · " + genreName(song.genre) : "");
  for (const el of document.querySelectorAll(".evolve")) el.setAttribute("aria-checked", evolving);
  const original = song.id === "Mode Collapse";
  for (const el of document.querySelectorAll(".transport")) el.hidden = recording;
  $("silence").setAttribute("aria-label", recording ? "Pause" : "Stop");
  $("silence").innerHTML = icon(recording ? "pause" : "stop");
  $("pictures").lastChild.disabled = recording;
  const first = started ? "The current version is ready." : original ? "A fiddle starts a waltz in A minor." :
    song.genre ? song.tune + " in the style of " + song.genre + "." : song.about + ".";
  $("intro").textContent = recording ? "Your recording moves the artwork as it plays." :
    external ? "The music follows your settings in Full controls." :
    first + (evolving ? " Little by little, the notes, the chords, even the mode change until the tune falls apart." :
      " The players improvise around the same tune.");
  $("hint").textContent = evolving ? "Switching off keeps this version." : "The tune stays as it is.";
  const credit = song.credit;
  const description = recording ? gallery.HEARD(picture) : gallery.OURS[picture]?.[0];
  const note = description?.replace(/<[^>]+>/g,"").split(/(?<=\.) /).slice(0,2).join(" ") || art.seen + ".";
  const info = gallery.studyInfo(picture).credit;
  const origin = '<a href="' + info.href + '" target="_blank" rel="noopener">' + art.by + '</a>';
  const rights = info.implementation === "Stray Signals" ?
    ' · <a href="../licences/stray-signals.txt" target="_blank" rel="noopener">Credits and licences</a>' : "";
  const button = (what,label) => '<button data-action="' + what + '">' + label + icon("more") + '</button>';
  // Text below is from the built-in catalogue. File and microphone input stay outside these placards.
  const pair = (external ? "" : tunePlacard(song, true)) +
    '<article class="placard"><span class="eyebrow">' + icon("grid") + 'Artwork</span><h3>' + picture +
    '</h3><p class="credit">' + origin + rights + '</p><p>' + note + '</p>' + button("gallery","Open gallery") + '</article>';
  $("notes").innerHTML = $("pair").innerHTML = pair;
  const author = credit.terms ? shortBy(credit.text).replace(/^Traditional,.*/, "Traditional") :
    "AI melody · Marcel Ardans · No licence was given.";
  $("pocket").innerHTML = (external ? "" : '<button data-action="about"><b>' + song.tune + '</b><span>' + author +
    '</span></button>') + '<button data-action="about"><b>' + picture + '</b><span>' + art.by + '</span></button>';
  showScale();
  for (const el of $("pictures").children) el.setAttribute("aria-pressed", el.dataset.picture === picture);
  screen();
}
function mount() {
  ready = queued = started = false;
  clearInterval(waiting);
  external = "";
  recording = false;
  lastScale = transition = null;
  const args = new URLSearchParams({ ...song.settings, study:picture });
  // Start with the line attached even when the visitor has switched off Evolve.
  player.src = "../?" + args + "#" + slug(song.id);
  refresh();
}
player.onload = () => {
  const style = doc().createElement("style");
  style.textContent = `
   .listen #art { position:fixed !important; inset:0 !important; z-index:50; border-radius:0; }
   .listen[data-picture="aestus-lagoon"] #art canvas { width:100% !important; height:100% !important; object-fit:cover !important; }
   .listen :is(#phone,#art .artmix,#art #fillBtn,#bar,.views,#artCredit) { visibility:hidden !important }
   #micBtn, #playMic { display:none !important }`;
  doc().head.append(style);
  screen();
  clearInterval(waiting);
  waiting = setInterval(() => {
    if (!control("status") || control("status").textContent !== "stopped" || !control("wall").children.length) return;
    clearInterval(waiting);
    ready = true;
    showPicture();
    if (!evolving && control("evolveBtn").classList.contains("on")) control("evolveBtn").click();
    if (queued) play();
    if (inSettings()) controls(fileToOpen);
  }, 90);
};
function showPicture() {
  if (!ready) return;
  const tile = [...doc().querySelectorAll("#wall [data-value]")].find((el) => el.dataset.value === picture);
  if (tile && !tile.classList.contains("sel")) tile.click();
}
function play() {
  queued = true; screen();
  if (ready && !playingNow() && !control("playBtn").disabled) control("playBtn").click();
}
function wake() {
  clearTimeout(timer);
  body.classList.remove("quiet");
  if (playing() && !inSettings() && !document.querySelector("dialog[open]")) timer = setTimeout(() => body.classList.add("quiet"), 5500);
}
function sync() {
  if (!ready) return;
  const on = playingNow();
  if (playing() !== on) {
    queued = false;
    body.classList.toggle("playing", on);
    if (on) started = true;
    refresh();
    wake();
  }
  const rate = control("evolveBtn").classList.contains("on");
  if (rate !== evolving) { evolving = rate; refresh(); }
  showScale();
}
function controls(file) {
  body.classList.add("settings");
  screen();
  if (!ready) { fileToOpen = file; return; }
  fileToOpen = null;
  if (control("app").classList.contains("phone")) {
    if (control("musicSheet").hidden) control("musicBtn").click();
  } else if (control("controlsBtn")?.offsetParent) control("controlsBtn").click();
  if (file) {
    doc().querySelector('[data-tab="tune"]')?.click();
    if (control(file).getAttribute("aria-expanded") !== "true") control(file).click();
    control(file).scrollIntoView({block:"center"});
  }
}
$("return").onclick = () => {
  if (ready) {
    recording = control("app").classList.contains("recorded");
    if (!control("sheet").hidden) control("sheetClose").click();
    const selected = (id) => control(id)?.querySelector(".sel")?.dataset.value;
    const chosen = data.tunes.find(t => t.id === selected("pickTune"));
    external = recording ? "Your recording" : chosen ? "" : selected("pickTune") || "Custom music";
    if (chosen) song = data.songs[chosen.in[selected("pickGenre") || ""]] || song;
    if (selected("wall")) picture = selected("wall");
    // The wheel belongs to the full player. Return to the last picture on leaving it.
    else showPicture();
  }
  body.classList.remove("settings");
  refresh(); wake();
};
$("play").onclick = play;
$("silence").onclick = () => { if (playingNow()) control("playBtn").click(); };
$("tap").onclick = () => {
  $("tap").blur();
  if (body.classList.contains("quiet")) wake();
  else body.classList.add("quiet");
};
$("notesToggle").onclick = () => {
  if (small.matches) $("about").showModal();
  else { body.classList.toggle("immersive"); screen(); }
};
document.addEventListener("pointermove", e => { if (e.pointerType === "mouse" && playing()) wake(); });
document.addEventListener("keydown", e => {
  wake();
  if (e.key === "Escape" && inSettings()) $("return").click();
});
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
  $("genre").querySelector("b").textContent = genreName(genre);
  $("genre").setAttribute("aria-label", "Genre, " + genreName(genre));
  $("apply").textContent = playing() && (next !== song || external) ? "Stop & switch" : "Done";
  $("terms").textContent = credits(next.credit).join(" · ") + " · " + (next.credit.terms || "No licence was given.");
  for (const b of $("tunes").children) {
    b.setAttribute("aria-pressed", b.dataset.tune === draft);
    const tune = data.songs[b.dataset.tune];
    const author = tune.credit.terms ? shortBy(tune.credit.text) : "AI melody · Marcel Ardans";
    b.querySelector("small").textContent = genre ? author : (notes[tune.tune]?.short || tune.about);
  }
}
for (const tune of data.tunes) {
  const b = document.createElement("button");
  b.dataset.tune = tune.id;
  b.setAttribute("aria-label", tune.id);
  b.innerHTML = jacket(tune.sleeve) + '<span class="caption"><b>' + tune.id + '</b><small></small></span>' +
    '<span class="chosen">' + icon("check") + '</span>';
  b.onclick = () => { draft = tune.id; confirmSelection(); };
  $("tunes").append(b);
}
$("readTune").onclick = () => {
  const print = data.tunes.find(t => t.id === draft).sleeve;
  $("liner").innerHTML = '<figure>' + jacket(print) +
    '<figcaption><b>' + print.count + ' notes · ' + print.lobes + ' note lengths</b>' +
    'The tune goes around once. Each note draws a ring. Higher notes make bigger rings. Longer notes fill more of the center.</figcaption></figure>' +
    tunePlacard(selection(), false);
  $("tuneInfo").showModal();
  $("tuneInfo").scrollTop = 0;
};
$("genre").onclick = () => {
  $("genreTitle").textContent = draft;
  $("genres").replaceChildren(...genres.map(g => {
    const b = document.createElement("button");
    const band = g.about || data.songs[draft].about;
    b.innerHTML = '<span><b>' + genreName(g.id) + '</b><small>' +
      band[0].toUpperCase() + band.slice(1) + '</small></span>' + icon("check");
    b.setAttribute("aria-label", genreName(g.id));
    b.setAttribute("aria-pressed", g.id === genre);
    b.onclick = () => { genre = g.id; confirmSelection(); $("genrePanel").close(); };
    return b;
  }));
  $("genrePanel").showModal();
  $("genres").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
};
$("apply").onclick = () => {
  const next = selection();
  $("pick").close();
  if (next === song && !external) return;
  body.classList.remove("playing","quiet");
  song = next;
  mount();
};
document.addEventListener("click", e => {
  const b = e.target.closest("button");
  if (!b) return;
  const dialog = b.closest("dialog");
  if (b.classList.contains("close")) dialog.close();
  if (b.dataset.input) input(b.dataset.input);
  if (b.dataset.art) {
    if (dialog) dialog.close();
    picture = b.dataset.art;
    showPicture(); refresh(); wake();
  }
  if (b.dataset.file) { dialog.close(); controls(b.dataset.file); }
  const action = b.dataset.action;
  if (!action) return;
  if (dialog) dialog.close();
  if (action === "controls") controls();
  if (action === "music") {
    draft = song.tune; genre = song.genre || ""; input("songs"); confirmSelection();
    $("pick").showModal();
    $("tunes").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
  }
  if (action === "gallery" || action === "about") $(action).showModal();
  if (action === "evolve") {
    evolving = !evolving;
    if (ready) control("evolveBtn").click();
    refresh();
  }
  wake();
});
for (const d of document.querySelectorAll("dialog")) {
  d.onclose = wake;
  d.onclick = e => {
    if (e.target !== d) return;
    const r = d.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) d.close();
  };
}
for (const name of pictures) {
  const tile = document.createElement("button"), view = album(name);
  tile.className = "picture";
  tile.dataset.picture = name;
  tile.innerHTML = '<img src="' + path(name) + '" alt="' + view.seen + '" loading="lazy"><span class="tick">' +
    icon("check") + '</span><b>' + name + '</b><small>' + view.by + '</small>';
  tile.onclick = () => {
    $("gallery").close();
    if (name === "Wheel") {
      controls();
      doc().querySelector('#wall [data-value=""]')?.click();
      return;
    }
    picture = name;
    showPicture(); refresh(); wake();
  };
  $("pictures").append(tile);
}
small.onchange = screen;
setInterval(sync, 250);
mount();
