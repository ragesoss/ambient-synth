// The page: its controls, and the picture of what sounds. Its requests go to synth.js, which answers in the browser.

import { HOME, address as addressOf, opened, seenAs, setAsOpened, setTonic, settings as openedWith, slug } from "./link.js";  // first: it keeps where the page was opened
import { startListening } from "./listening.js";
import { playerAPI } from "./player.js";
import { Synth } from "./synth.js";
import { melodyView, performanceView } from "./melody.js";

// from the build: where everything is, and the controls and first settings, to show before the conductor has loaded
const baked = JSON.parse(document.getElementById("baked").textContent);
const $ = (id) => document.getElementById(id);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
// Only when the words differ: Safari drops a click if what was pressed is replaced before it is let go, and the page is
// rendered every second.
const write = (e, text) => { if (e.textContent !== text) e.textContent = text; };
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const KEY_PC = { C: 0, "C#": 1, D: 2, Eb: 3, E: 4, F: 5, "F#": 6, G: 7, Ab: 8, A: 9, Bb: 10, B: 11 };

// Preserve the original layout for the rest of this tab when explicitly requested.
const CLASSIC_KEY = "ambient.classic";
function useClassic() {
  const choice = opened.get("classic");
  try {
    if (choice != null) sessionStorage.setItem(CLASSIC_KEY, choice);
    return sessionStorage.getItem(CLASSIC_KEY) === "1";
  } catch { return choice === "1"; }
}
// A host can start on a static image or black, even on a browser that
// previously chose the classic layout. Avoid mounting an animation at all.
const staticMode = mode => mode === "still" || mode === "sound";
const opening = opened.get("display");
const presenting = staticMode(opening);
const listening = presenting || !useClassic();
let resting = presenting ? opening : null;
// A modal keeps the controls underneath out of the tab order. It also
// covers an open chooser if the host blanks the screen mid-selection.
const cover = el("dialog", "resting");
cover.addEventListener("cancel", event => event.preventDefault());
function showCover() {
  cover.setAttribute("aria-label", resting === "still" ? picture || "Wheel" : "Sound only");
  cover.style.backgroundImage = resting === "still" ? "url(share/" + slug(picture || "Wheel") + ".jpg)" : "none";
  if (!cover.open) cover.showModal();
}
document.body.append(cover);
if (resting) cover.showModal();  // stay black until the gallery has resolved the requested picture
let listener;
const options = baked.options;
let status = null;
const touched = {};
const busy = (id) => touched[id] && performance.now() - touched[id] < 1500;
const memo = {};  // render signatures, to skip rebuilding what has not changed
const changed = (name, sig) => { const s = JSON.stringify(sig); if (memo[name] === s) return false; memo[name] = s; return true; };

/* ---------- colour: a pitch's colour is its place on the wheel ---------- */
const HOME_HUE = 38;  // amber, at the top
const hue = (cents) => (HOME_HUE + cents / 1200 * 360) % 360;
const pcol = (cents, l = 64, s = 82) => `hsl(${hue(cents).toFixed(1)} ${s}% ${l}%)`;
const centsOf = (slot, pitch) => {
  const p = options.palette[slot].find((q) => q.pitch === pitch);
  return p ? p.at : 100 * slot;
};

let record = null;  // a recording of your own, in place of our music (bringRecord), or the microphone (record.live)

/* ---------- layout: columns of panels or tab groups, by screen size ---------- */
const LAYOUTS = {
  wide: { cols: "1fr minmax(330px, 390px)", items: [{ stack: ["stage"] }, { tabs: ["tune", "harmony", "melody", "beat", "sound", "flow"] }] },
  tall: { cols: "1fr", items: [{ stack: ["stage", { tabs: ["tune", "harmony", "melody", "beat", "sound", "flow"] }], grow: [1.25, 1] }] },
  narrow: { cols: "1fr", items: [{ stack: ["stage"] }], sheet: ["tune", "harmony", "melody", "beat", "sound", "flow"] },
};
const panels = {};
for (const p of document.querySelectorAll("#panels .panel[data-id]")) panels[p.dataset.id] = p;
const activeTab = {};
const firstTab = location.hash.slice(1);
const linked = opened.get("study");  // art to see in the wheel's place: a link like ?study=Tidal#disco opens on it
let mode = null;
const SIDEWAYS = matchMedia("(orientation: landscape) and (max-height: 500px) and (pointer: coarse)"), UPRIGHT = matchMedia("(orientation: portrait)");
const BAR = [...$("bar").children], over = document.querySelector(".fillbar"), onPhone = () => mode === "narrow";  // over: what is over a picture that fills the screen

function currentMode() {
  const w = window.innerWidth, h = window.innerHeight;
  if (w < 680 || SIDEWAYS.matches) return "narrow";  // a phone, held either way
  return w >= 1000 || w > h * 1.15 ? "wide" : "tall";
}

function tabGroup(ids, key) {
  const col = el("div", "tabcol"), head = el("div", "tabhead"), row = el("div", "tabrow");
  const wanted = location.hash.slice(1);  // a link like #evolve opens that tab (one like #dawn, a preset: follow())
  if (!ids.includes(activeTab[key])) activeTab[key] = ids.includes(wanted) ? wanted : ids[0];
  for (const id of ids) {
    const b = el("button", "", `<span>${esc(panels[id].dataset.title)}</span>` + (id === "tune" ? `<span class="picknow"></span>` : ""));
    b.onclick = () => { activeTab[key] = id; clearTab(id); if (!onPhone()) openSide("controls"); showTabs(); };
    b.dataset.tab = id; b.dataset.group = key;
    (id === "tune" ? head : row).append(b);  // the tune and the genre have a row of their own
    panels[id].style.flex = "";
    col.append(panels[id]);
  }
  head.append(row); col.prepend(head);
  return col;
}

function layout() {
  const m = listening ? "wide" : currentMode();  // the listening view moves the same panels into its drawer at every size
  if (m === mode) return;
  if (filled) fill(false);
  mode = m; const main = $("layout"), phone = onPhone();
  $("app").classList.toggle("phone", phone); $("phone").hidden = !phone;
  $("panels").append(...Object.values(panels), $("wallBox"), $("placardBox"), $("controlsBtn"));
  main.innerHTML = ""; $("musicSheet").querySelector(".tabcol")?.remove();
  main.style.gridTemplateColumns = LAYOUTS[m].cols;
  LAYOUTS[m].items.forEach((c, i) => {
    if (c.tabs) { main.append(tabGroup(c.tabs, `${m}-${i}`)); return; }
    const col = el("div", "col");
    c.stack.forEach((item, j) => {
      const node = typeof item === "string" ? panels[item] : tabGroup(item.tabs, `${m}-${i}-${j}`);
      node.style.flex = `${(c.grow || [])[j] || 1} 1 0`;
      if (typeof item === "string") node.hidden = false;
      col.append(node);
    });
    main.append(col);
  });
  // On a phone what is seen has all of the page. What a computer has in the bar, beside it and over it is in two sheets there, one for the music and one for the pictures
  if (phone) {
    $("musicSheet").append(tabGroup(LAYOUTS[m].sheet, m)); $("sheetRow").append($("evoStrip"), $("moodsBtn"), $("sleep"), $("whereBox"), $("levelBox"), $("volume").parentElement); $("phoneTop").append($("shareBtn"), document.querySelector("a.about"));
    panels.harmony.querySelector(".parthead").after($("keys")); $("pickTuneAbout").before($("credit"));
  } else { $("bar").append(...BAR); panels.stage.prepend($("keys"), $("credit")); }
  if (phone) $("phone").append(over); else if ($("art")) { $("art").append(over); $("art").style.background = ""; }
  if (art) placeMix();
  openSheet(phone && LAYOUTS[m].sheet.includes(location.hash.slice(1)) ? "music" : null);
  placeSide();
  showTabs();
  if (status) renderPick(status);
}
let filled = false, quietAt = 0, sheet = null;  // filled: fill(). sheet: "music" or "art", if one is open over what is seen
function openSheet(which) {
  sheet = which; $("sheet").hidden = !which; $("app").classList.toggle("sheeted", !!which);
  for (const id of ["music", "art"]) { $(`${id}Sheet`).hidden = id !== which; const b = over.querySelector(`#${id}Btn`); b.classList.toggle("sel", id === which); b.setAttribute("aria-expanded", id === which); }
  if (which === "music") showTabs(); else markPicture(true);
  stir();
}
function openArt(its) { pane = its; placeSide(); $("artPane").scrollTop = 0; openSheet("art"); }
function placeMix() {  // what moves the picture: on a phone it is in the sheet, beside the placard
  if (listening) return;
  if (onPhone()) $("artPane").prepend($("mix")); else $("mixBtn").after($("mix"));
  $("mix").hidden = !onPhone() || pane !== "mix"; press($("mixBtn"), false);
}

function showTabs() {
  for (const b of document.querySelectorAll("[data-group]")) {
    const on = activeTab[b.dataset.group] === b.dataset.tab;
    b.classList.toggle("sel", on); b.disabled = !!record && b.dataset.tab !== "tune";
    panels[b.dataset.tab].hidden = !on;
  }
  memo.wheel = memo.stage = null;
  if (status) { renderStage(status); renderScore(status); }
}
function markPicture(open) {  // the one that is seen is in sight in the gallery; as that is opened, in the middle
  const wall = $("wall"), its = wall.querySelector(".sel"); if (!its?.offsetParent) return;
  const w = wall.getBoundingClientRect(), r = its.getBoundingClientRect();
  if (open || r.top < w.top || r.bottom > w.bottom) wall.scrollTop += r.top + r.height / 2 - w.top - w.height / 2;
}
const reshaped = () => { layout(); memo.wheel = memo.stage = null; if (status) renderStage(status); };
window.addEventListener("resize", reshaped); SIDEWAYS.addEventListener("change", reshaped);  // Safari tells of the new size before it knows which way up the phone is

/* ---------- about.html, over the page: to open it in the page's place would stop the music ---------- */
let goingBack = false;  // a step back takes a moment, and it can be opened again in that
let stopAboutMark;
document.querySelector("a.about").onclick = async (e) => {
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;  // to have it in a tab or a window of its own
  e.preventDefault(); const to = e.currentTarget.href, box = $("aboutBox"), text = $("aboutText"); if (box.open) return;
  if (!text.shadowRoot) try {
    const [page, look] = await Promise.all([to, new URL("text.css", to)].map(async (x) => { const r = await fetch(x); if (!r.ok) throw r; return r.text(); })), its = new DOMParser().parseFromString(page, "text/html").querySelector("main"), style = el("style"); style.textContent = look;
    if (text.shadowRoot) return; text.attachShadow({ mode: "open" }).append(style, its);  // (the look of that page is its own, and not this one's)
    for (const a of its.querySelectorAll("a")) { const [music, study] = here(a) ?? []; if (music) a.onclick = (e) => { e.preventDefault(); box.close(); see(study); history.replaceState(null, "", music); follow(); }; else if (a.matches(".play")) a.onclick = (e) => { e.preventDefault(); box.close(); if (!sounds()) $("playBtn").click(); }; else { a.target = "_blank"; a.rel = "noopener"; } }
  } catch { toast("That page could not be loaded. See whether you are online."); return; }
  box.showModal(); text.scrollTop = 0; if (!goingBack && !history.state?.about) history.pushState({ about: true }, "");  // so that a phone's way back closes it, and does not leave the page
  const mark = text.shadowRoot.getElementById("aboutMark");
  if (mark) try {
    const { aboutMark } = await import("./about.js");
    if (box.open && !stopAboutMark) stopAboutMark = aboutMark(mark, () => sounds() && art?.liveMark);
  } catch { /* The static M still works without the artwork. */ }
};
function here(a) {  // a link to a tune and a picture, if both are known here: they are set without opening the page again
  const at = new URL(a.getAttribute("href"), document.baseURI), root = new URL("./", document.baseURI).href; if (!at.href.startsWith(root)) return null;
  const [music, picture, more] = at.href.slice(root.length).split("/"), study = gallery?.studies.find((name) => slug(name) === picture); return music && study && more === "" && [...options.presets.map((p) => p.id), ...Object.keys(PICKED)].some((name) => slug(name) === music) ? [`#${music}`, study] : null;
}
$("aboutClose").onclick = () => $("aboutBox").close(); $("aboutBox").onclick = (e) => { if (e.target === $("aboutBox")) { const r = $("aboutBox").getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) $("aboutBox").close(); } };  // or a tap beside it
$("aboutBox").onclose = () => {
  if ($("aboutBox").open) return;
  stopAboutMark?.(); stopAboutMark = null;
  stir();
  if (history.state?.about && !goingBack) { goingBack = true; history.back(); }
};
window.addEventListener("popstate", () => { if (goingBack) { goingBack = false; if ($("aboutBox").open) history.pushState({ about: true }, ""); } else if ($("aboutBox").open) $("aboutBox").close(); if (status) renderAddress(status); });  // (it may be another by now)

/* ---------- the synth ---------- */
let loading = true, starting = false, audioFault = null, artFault = null;
// Seed the worker and the first paint from the very same state. A saved session
// wins, and an explicit music link still starts from its own musical defaults.
const initial = listening && !Object.keys(openedWith).length && (!location.hash || Object.hasOwn(panels, firstTab)) ? baked.first : baked.status;
const synth = new Synth(baked.paths, problem => toast(audioFault = problem), initial === baked.first ? initial.state : undefined, {
  deferAudio: presenting, onAudio(engine) { if (!record) art?.replaceEngine(engine); }
});
const api = (method, path, body) => { if (method === "POST" && /^\/api\/(preset|tunes|link|surprise|saved\/)/.test(path)) leaveRecord(); return synth.request(method, path, body); };  // (our own music again)
async function send(method, path, body) {
  const before = toasts;  // what is said while this is waited for is about something else, and stays to be read
  try { render(await api(method, path, body)); if (toasts === before) toast(null); }
  catch (e) { toast(e.message); return e; }
}
const sounds = () => (record ? record.playing : !!status?.playing);
async function playOrStop() {
  if (record) { if (record.playing) record.pause(); else record.play().catch((e) => { if (e.name !== "AbortError") toast(record?.live ? e.message : "This browser did not play that file."); }); return; }
  if (status.playing) return send("POST", "/api/stop");
  starting = true; audioFault = null; render(status);
  const error = await send("POST", "/api/play");
  if (error) audioFault = error.message;
  starting = false; render(status);
  return error;
}
const patch = (change) => send("PATCH", "/api/state", change);

/* ---------- the address: a link to what is set, always, and to the picture that is seen (link.js) ---------- */
const TITLE = document.title;
const hashOf = (name) => `#${slug(name)}`;
// A phone opens on a picture: on the one that was seen last, or on this one. And with this tune, if nothing was played there before
const FIRST = "Licium Waves", FIRST_TUNE = "Perplexity Waltz";
let following = null;  // what a link asks for, until it is set
let address = null;  // the one that was followed or written last. Another is a link that has just been opened: follow() hears of it in a moment
let picture = linked, looked = false, late = null;
const wrote = [];  // when the address was written, in the last 30 s  // picture: what is seen, or what was asked for while that is not known (looked)
async function follow(first) {
  address = location.hash;
  const its = first === true ? openedWith : {}, more = Object.keys(its).length > 0;
  following = [...options.presets.map((p) => p.id), ...Object.keys(PICKED)].find((name) => hashOf(name) === location.hash) ?? (more ? "" : null);
  if (first === true && following == null && !address && !linked && synth.fresh && onPhone()) following = FIRST_TUNE;
  if (following != null) {
    renderPick(status);
    seenHistory = null;  // what the link sets is no news to mark on the tabs
    const asIs = `/api/preset/${encodeURIComponent(following)}`;
    try {
      const s = more ? await api("POST", "/api/link", { preset: following || null, settings: its }) : await api("POST", asIs);
      seenHistory = null; render(s); if (s.lost) toast("Some of what this link sets is not known here, and was left out.");
    } catch (e) { toast(e.message); }
  }
  following = null; renderPick(status);
}
function linkTo(s) {  // null: there is none to a score of your own, or to a recording
  if (record) return null;
  const info = looked && picture && gallery?.studyInfo(picture);
  const view = info ? seenAs(art, info, KEY_PC[s.state.key]) : {};
  if (listening && !s.state.evolve.rate) view.evolve = "0"; // explicit even if the recipient had Evolve on
  if (listener?.wheel) view.wheel = "1";
  return s.link && addressOf(s.link.preset, s.link.settings, picture, view);
}
function renderAddress(s) {
  if (synth.resetting || presenting || resting || loading || following != null || !looked || location.hash !== address) return;
  const to = linkTo(s) ?? addressOf(null, {}, picture), t = performance.now();
  while (wrote[0] < t - 30000) wrote.shift();
  const wait = wrote.length < 60 ? 0 : wrote.at(-1) + 1000 - t;  // at once, as the page may be opened again the next moment; but Safari refuses more than 100 in 30 s, and a slider has as many
  if (location.href !== to && wait > 0) late ??= setTimeout(() => { late = null; renderAddress(status); }, wait);
  else if (location.href !== to) { history.replaceState(history.state, "", to); wrote.push(t); address = ""; }
  const name = s.explain.tune?.all ? s.link && s.explain.tune.name : s.link?.preset;
  document.title = record ? `${record.name} · ${TITLE}` : !name ? TITLE : name.startsWith(TITLE) ? name : `${name} · ${TITLE}`;  // (some presets have the name that it has)
}
document.addEventListener("click", (e) => {  // a link in the page to a tune, as #red-wing-dub: that is set here, without opening the page again
  const to = e.target.closest?.('a[href^="#"]')?.getAttribute("href");
  if (to && !e.ctrlKey && !e.metaKey && !e.shiftKey) { e.preventDefault(); location.hash = to; }
});
async function share() {
  const to = linkTo(status), title = document.title;
  if (!to && !record && status.state.melody.line && $("pickOwn").hidden) {
    toast("This melody is too large for a link. Save it as a preset in this browser."); return;
  }
  if (!to) { toast(record?.live ? "What the microphone hears is only here, so there is no link to it. A tune with this picture has one." : record ? "Your own recording is only on this computer, so there is no link to it. A tune with this picture has one." : "Your own score is only on this computer, so there is no link to it. Any other tune has one."); return; }
  if (navigator.share && matchMedia("(pointer: coarse)").matches) { navigator.share({ title, url: to }).catch(() => {}); return; }
  try { await navigator.clipboard.writeText(to); toast("The link is copied. It opens on just what is set and seen now."); }
  catch (e) { prompt("The link to what is set and seen now:", to); }
}
window.addEventListener("hashchange", follow);
let toastTimer = null, toasts = 0;  // toasts: how many there have been
function toast(msg) {
  if (msg) toasts++;
  $("toast").textContent = msg || ""; $("toast").classList.toggle("show", !!msg);
  clearTimeout(toastTimer);
  if (msg) toastTimer = setTimeout(() => toast(null), 6000);
}

/* ---------- controls ---------- */
function chip(id, label, small, onClick, cls = "") {
  const b = el("button", "chip " + cls, esc(label) + (small ? `<small>${esc(small)}</small>` : ""));
  b.dataset.value = id; b.onclick = onClick; return b;
}
function bindRange(input, id, onInput) {
  let timer = null;
  input.addEventListener("input", () => {
    touched[id] = performance.now();
    clearTimeout(timer);
    timer = setTimeout(() => onInput(parseFloat(input.value)), 120);
  });
}
function slider(id, name, what, lo, hi, onInput) {
  const box = el("div", "slider");
  box.innerHTML = `<h3>${esc(name)}</h3>` + (what ? `<p class="what" style="margin:0">${esc(what)}</p>` : "") +
    `<input type="range" id="${id}" min="0" max="1" step="0.01">` +
    (lo || hi ? `<div class="ends"><span>${esc(lo)}</span><span>${esc(hi)}</span></div>` : "") +
    `<p class="value" id="${id}-value"></p>`;
  bindRange(box.querySelector("input"), id, onInput);
  return box;
}
function select(container, value) {
  for (const b of container.querySelectorAll("[data-value]")) b.classList.toggle("sel", b.dataset.value === value);
}
function setRange(id, value, text) {
  if (!busy(id)) $(id).value = value;
  const v = $(`${id}-value`); if (v && text != null) write(v, text);
}

const LOCK_ON = `<svg viewBox="0 0 24 24"><path fill="currentColor" d="M7 10V7a5 5 0 0 1 10 0v3h1a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1zm2 0h6V7a3 3 0 0 0-6 0z"/></svg>`;
const LOCK_OFF = `<svg viewBox="0 0 24 24"><path fill="currentColor" d="M9 10h9a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1h1V7a5 5 0 0 1 9.6-1.9l-1.8.8A3 3 0 0 0 9 7z"/></svg>`;
function lockBtn(path) {
  const b = el("button", "lock", LOCK_OFF);
  b.dataset.lock = path;
  b.onclick = (ev) => { ev.stopPropagation(); patch({ locks: { [path]: !status.state.locks.includes(path) } }); };
  return b;
}
function renderLocks(s) {
  const locks = new Set(s.state.locks);
  for (const b of document.querySelectorAll("[data-lock]")) {
    const on = locks.has(b.dataset.lock);
    if (b.classList.contains("on") !== on) { b.classList.toggle("on", on); b.innerHTML = on ? LOCK_ON : LOCK_OFF; }
    b.title = `${options.lockable[b.dataset.lock]}: ${on ? "locked: only you change it" : "free to evolve"}`;
  }
}

function buildMelodyShape() {
  const box = el("div", "sect"); box.id = "melodyShape";
  box.innerHTML = `<div class="hrow"><h3>The line</h3></div>
    <p class="what" style="margin-bottom:6px">Scattered notes, or a line with a shape: a motif that develops, or phrases that ask and answer.</p>`;
  box.querySelector(".hrow").append(lockBtn("melody.style"));
  const styles = el("div", "chips"); styles.id = "melodyStyles";
  for (const s of options.melody.styles) {
    const b = chip(s.id, s.id, "", () => patch({ melody: { style: s.id } }));
    b.title = s.about; styles.append(b);
  }
  const about = el("p", "value", ""); about.id = "melodyStyleAbout";
  box.append(styles, about);
  const params = el("div"); params.id = "melodyParams";
  for (const q of options.melody.params) {
    const sl = slider(`mel-${q.id}`, q.name, q.what, q.lo, q.hi, (x) => patch({ melody: { [q.id]: x } }));
    const h = sl.querySelector("h3"), row = el("div", "hrow");
    h.replaceWith(row); row.append(h, lockBtn(`melody.${q.id}`));
    sl.style.marginTop = "8px";
    if (listening && (q.id === "pull" || q.id === "density")) box.append(sl);
    else (["phrase", "variation", "syncopation", "pickups"].includes(q.id) ? params : $("slot-melody-more")).append(sl);
  }
  box.append(params);
  $("slot-line").append(box);
}
function renderMelodyShape(s) {
  const m = s.state.melody, ex = s.explain.melody;
  select($("melodyStyles"), m.style);
  write($("melodyStyleAbout"), ex.style);
  $("melodyParams").style.opacity = m.style === "Scattered" ? 0.4 : 1;
  for (const q of options.melody.params) setRange(`mel-${q.id}`, m[q.id], ex[q.id]);
  renderScore(s);
}

// The Wheel and pictures with melody memory share this score. Settings such as
// how closely a player follows the melody do not change a single written note.
// Art leaves the Wheel laid out behind it in the listening view. Its size
// alone can't tell us when there's a reason to paint it.
const wheelVisible = () => !resting && (listening ? !$("app").inert : !$("stagebody").classList.contains("show-art"));
const written = melodyView($, sv), take = performanceView($, sv, wheelVisible);
const reading = () => !panels.melody.hidden && !record && (listening ? listener?.panelName === "melody" : onPhone() ? sheet === "music" : !art?.study || side === "controls");
let scoreRequest = 0, scoreSource = null;
async function renderScore(s) {
  if (loading) return;
  const st = s.state, source = !record && st.melody.style === "Tune" && s.explain.harmony.tune;
  take.playing(s.playing);
  const box = $("writtenMelody"), intro = $("melodyIntro");
  if (!source) {
    scoreRequest++; memo.score = scoreSource = null;
    art?.setScore(null);
    if (!$("wheelMelody").hidden) take.clear();
    box.hidden = true; intro.hidden = false;
    write(intro, s.explain.harmony.tune ? "The player makes up the line. Choose Tune below to follow the written melody."
      : "The player makes up the line. Choose a tune to see its written melody.");
    return;
  }
  written.playing(s.playing);
  $("scorePending").hidden = !s.evolving.next_bar;
  const locked = st.locks.includes("melody.line");
  $("scoreEdit").disabled = locked;
  write($("scoreEdit"), locked ? "Line locked" : "Change one thing");
  write($("scoreMeaning"), st.melody.pull === 0 ? "Playing freely over the chords. The score stays here."
    : "Players can vary the written line.");
  if (!changed("score", [source, s.edition, st.tones, st.harmony.size, st.harmony.plain, s.own])) return;
  const request = ++scoreRequest;
  if (scoreSource !== source) {
    take.clear();
    // Keep the cover's worker while a different band takes the same tune.
    if (!scoreSource || !PICKED[source] || PICKED[scoreSource]?.[0] !== PICKED[source][0]) art?.setScore(null);
    scoreSource = source; panels.melody.scrollTop = 0;
    box.hidden = true; intro.hidden = false;
  }
  if (box.hidden) write(intro, "Reading the score…");
  try {
    const data = await api("GET", "/api/melody");
    if (request !== scoreRequest) return;
    art?.setScore(data, KEY_PC[st.key]);
    if (!data) { take.clear(); box.hidden = true; intro.hidden = false; write(intro, "There is no written melody for this line."); return; }
    box.hidden = false; intro.hidden = true;
    const colour = (midi) => slotColor(s, (midi + 12 - KEY_PC[st.key]) % 12);
    written.show(data, s.explain.scale.names, colour);
    take.show(data, s.edition, s.explain.scale.names, colour);
  } catch (e) {
    if (request !== scoreRequest) return;
    box.hidden = true; intro.hidden = false;
    take.clear(); art?.setScore(null);
    write(intro, `Could not read the score. ${e.message}`);
  }
}
$("scoreEdit").onclick = () => send("POST", "/api/evolve/melody");
$("scoreFlow").onclick = () => {
  if (listener) listener.panel("flow"); else document.querySelector('[data-tab="flow"]').click();
  $("melodyEvolution")?.scrollIntoView({ block: "start" });
};

/* ---------- the tune and the genre ---------- */
const GENRES = [{ id: "", name: "As written", about: "the tune as it was written, with a string band", metres: options.metres.map((m) => m.id) }, ...options.genres.map((g) => ({ ...g, name: g.id[0].toUpperCase() + g.id.slice(1) }))];
const PICKED = {};  // a tune's name, or its name in a genre or in another metre or in both -> [the tune, its genre, the metre if it is not the one it goes in by itself]
// What a tune is called in a genre and in a metre (0: the one that it goes in by itself: its own, or what the band takes for it). A band that has not got the metre plays it as it plays everything
const nameOf = (t, genre, metre) => {
  const m = metre !== t.beats[genre] && GENRES.find((g) => g.id === genre).metres.includes(metre) && options.metres.find((x) => x.id === metre);
  return m ? `${t.id} in ${m.word}${genre && `, ${genre}`}` : t.in[genre];
};
const known = (t) => { for (const g of GENRES) for (const m of [...g.metres, 0]) { const name = nameOf(t, g.id, m); if (name) PICKED[name] = [t.id, g.id, name === t.in[g.id] ? 0 : m]; } };
options.tunes.forEach(known);
const tuneOf = (id) => [...options.tunes, ...status.own].find((t) => t.id === id);
let picked = null;  // what was tapped last, until it is set: the other row can be tapped at once
const pickedNow = () => picked || PICKED[status.explain.harmony.tune] || [];
// The tune in that genre and that metre. The same tune in another genre stays in the key that it is in, and in another metre it is played as it was, too
async function pick(tune, genre, metre = 0) {
  const [was, had, before] = pickedNow(), stays = tune === was && genre !== had, name = nameOf(tuneOf(tune), genre, metre);
  const only = tune === was && genre === had && PICKED[name][2] !== before;
  const aspects = options.aspects.map((a) => a.id).filter((a) => (only ? a === "harmony" || a === "beat" : !(stays && a === "key")));
  const its = picked = PICKED[name];
  const error = await send("POST", `/api/preset/${encodeURIComponent(name)}`, { aspects, keepLine: listening });
  if (picked === its) picked = null;
  return error;
}
// in the genre that is chosen, and in the metre if that is not the last tune's own; the one that is lit begins again as it was
const tuneChip = (t, cls) => chip(t.id, t.id, "", () => pick(t.id, pickedNow()[1] || "", pickedNow()[2]), cls);
const chartSpeed = speed => patch({ harmony: { chart_speed: speed } });
// who plays: a genre's band; as it was written, whoever each tune has
const whoPlays = (tune, g) => { const a = (!g.id && options.presets.find((p) => p.id === tune)?.about) || g.about; return `${a[0].toUpperCase()}${a.slice(1)}.`; };
function buildPick() {
  for (const speed of [1, 2]) $("pickSpeed").append(chip(String(speed), speed + "×", "", () => chartSpeed(speed)));
  for (const t of options.tunes) $("pickTune").append(tuneChip(t));
  for (const g of GENRES) {  // with no tune chosen, the first
    const b = chip(g.id, g.name, "", () => pick(pickedNow()[0] || options.tunes[0].id, g.id, pickedNow()[2]));
    b.title = g.about; $("pickGenre").append(b);
  }
  for (const m of options.metres) {  // with no tune chosen, the music that is made up is in it
    const b = chip(String(m.id), m.name, "", () => { const [tune, genre] = pickedNow(); if (tune) pick(tune, genre, m.id); else patch({ harmony: { metre: m.id } }); });
    b.title = m.about; $("pickMetre").append(b);
  }
  $("bringBtn").onclick = () => showBring($("bringBox").hidden);
  $("playBoxBtn").onclick = () => showPlayBox($("playBox").hidden); $("playChoose").onclick = () => $("playFile").click(); $("playMic").onclick = bringMicrophone;
  window.addEventListener("pagehide", () => { if (record?.live) record.pause(); });  // (a page that is left can be kept, to come back to)
  $("playFile").onchange = () => { const [f] = $("playFile").files; if (f) bringRecord(f); $("playFile").value = ""; };
  $("where").oninput = () => { touched.where = performance.now(); if (record) record.at = +$("where").value; };
  $("bringChoose").onclick = () => $("bringFile").click();
  $("bringFile").onchange = () => { const [f] = $("bringFile").files; if (f) bringFile(f); $("bringFile").value = ""; };
  // or let go of anywhere on the page: while it is held there, the place for it is in sight
  const withFile = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  const over = (on, sound) => { $("bringDrop").classList.toggle("over", on && !sound); $("playDrop").classList.toggle("over", on && sound); };
  document.addEventListener("dragover", (e) => { if (!withFile(e)) return; e.preventDefault(); if (document.querySelector(".drop.over")) return; const sound = [...e.dataTransfer.items].some((i) => /^(audio|video)\//.test(i.type)); openTune(); (sound ? showPlayBox : showBring)(true); over(true, sound); });
  document.addEventListener("dragleave", (e) => { if (!e.relatedTarget) over(false); });
  document.addEventListener("drop", (e) => { over(false); if (withFile(e)) { e.preventDefault(); const [f] = e.dataTransfer.files; if (f) (isSound(f) ? bringRecord : bringFile)(f); } });
}

/* a recording of your own, that is played as it is and moves the pictures (recording.js), or what the microphone hears (microphone.js) */
const isSound = (f) => /^(audio|video)\//.test(f.type) || /\.(mp3|m4a|aac|flac|wav|ogg|oga|opus|aiff?|weba|webm|mp4)$/i.test(f.name);
const minutes = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
async function bringRecord(f) {
  await followed; if (noPictures()) return;
  try {
    const { Recording } = await import("./recording.js");
    leaveRecord(true); if (status.playing) send("POST", "/api/stop");
    const its = record = new Recording(f, guard(), { onChange: () => { if (record === its) render(status); }, onFault: (what) => { if (record === its) { leaveRecord(); toast(what); } } });
  } catch (e) { toast(e.message); return; }
  art.sound = record; showPlayBox(false); openTune(); showSource();
}
const guard = () => new URL("./guard.js", import.meta.url).href, noPictures = () => !art && (toast("The pictures could not be loaded, and your own audio is only for them."), true);
async function bringMicrophone() {
  const b = $("playMic"), says = b.textContent; let its = null; b.disabled = $("micBtn").disabled = true; write(b, "Starting…"); toast(null);
  try {
    await followed; if (noPictures()) return;
    const was = record;
    const { Microphone } = await import("./microphone.js");
    its = new Microphone(guard(), { onChange: () => { if (record === its) render(status); }, onFault: toast });
    await its.play();  // the browser asks first, and until then everything goes on
    if (record !== was) { its.dispose(); return; }
  } catch (e) { its?.dispose(); toast(e.message); return; } finally { b.disabled = $("micBtn").disabled = false; write(b, says); }
  leaveRecord(true); if (status.playing) send("POST", "/api/stop");
  record = its; quietFor = 0; art.sound = record; showPlayBox(false); openTune(); showSource(); stir();
}
function leaveRecord(another = false) { if (!record) return; const its = record; record = null; if (!another) { art.sound = synth.engine; showSource(); } its.dispose(); }
function showSource() {  // there is a recording now, or none any more
  $("app").classList.toggle("recorded", !!record); $("app").classList.toggle("live", !!record?.live); $("pickRecord").hidden = !record; $("whereBox").hidden = !record || !!record.live; $("levelBox").hidden = !record?.live;
  if (record) { $("pickRecord").innerHTML = record.live ? "<b>Your microphone</b> moves the pictures. What it hears is not kept, not sent anywhere, and not played. Choose a tune to have our own music again, or <button>turn it off</button>."
    : `Your recording: <b>${esc(record.name)}</b>. It is played as it is, and moves the pictures. Choose a tune to have our own music again, or <button>take it away</button>.`; $("pickRecord").querySelector("button").onclick = () => leaveRecord(); }
  for (const b of [$("viewChips").firstChild, $("wall").querySelector('[data-value=""]')]) { b.disabled = !!record; b.title = record ? "The wheel is made of notes, and those of your own audio are not known" : "The notes, by what they are to the home note"; }
  if (record && !art.study) see(last); else if (art.study) { buildPlacard(art.study); buildMix(art.study); }
  memo.pick = null; showTabs(); render(status);
}
let quietFor = 0;  // since when nothing at all has come from the microphone, s; -1: it was said
function tendWhere() {  // each frame
  if (!record) return;
  if (record.live) {
    const { level, playing } = record, t = performance.now() / 1000; for (const id of ["level", "micBtn"]) $(id).style.setProperty("--level", level.toFixed(2));
    if (!playing || level) quietFor = 0; else if (!quietFor) quietFor = t; else if (quietFor > 0 && t - quietFor > 4) { quietFor = -1; toast("No sound comes from the microphone. See whether it is on, and which one your browser uses."); }
    return;
  }
  const its = $("where"), { at, long } = record; its.disabled = !long; if (+its.max !== long) its.max = long;
  if (!busy("where") && Math.abs(its.value - at) >= 0.1) its.value = at;
  write($("whereTime"), `${minutes(at)} / ${long ? minutes(long) : "–"}`);
}

/* a score of your own, read by ambient/musicxml.py here in the browser */
const openTune = () => { for (const b of document.querySelectorAll('[data-tab="tune"]')) if (!b.classList.contains("sel")) b.click(); };
function showBring(on) { $("bringBox").hidden = !on; $("bringBtn").setAttribute("aria-expanded", on); if (on) { showPlayBox(false); inSight($("bringBox")); } }
function showPlayBox(on) { $("playBox").hidden = !on; $("playBoxBtn").setAttribute("aria-expanded", on); if (on) { showBring(false); inSight($("playBox")); } }
const inSight = (box) => { if (onPhone()) box.scrollIntoView({ block: "nearest" }); };  // (the sheet is low, and it would open under its edge)
const scores = {};  // tune -> its file, for as long as the page is open: then another part can have the melody
async function bringFile(f) {
  if (f.size > 12e6) { toast("That file is too large: 12 MB is the most."); return; }
  try {
    const data = await new Promise((yes, no) => { const r = new FileReader(); r.onload = () => yes(r.result.split(",")[1] || ""); r.onerror = () => no(new Error("That file could not be read.")); r.readAsDataURL(f); });
    await bring({ file: f.name, data });
  } catch (e) { toast(e.message); }
}
async function bring(score, more = {}) {
  const [, genre = "", metre] = pickedNow();
  try {
    const s = await api("POST", "/api/tunes", { ...score, ...more });
    scores[s.brought] = score;
    render(s);
    openTune(); showBring(false);  // where it says what was read
    pick(s.brought, genre, metre);
  } catch (e) { toast(e.message); }
}
function renderOwn(s) {
  if (changed("own", s.own.map((t) => t.id))) {
    for (const b of $("pickTune").querySelectorAll(".own")) b.remove();
    for (const [name, [tune]] of Object.entries(PICKED)) if (!tuneOf(tune)) delete PICKED[name];
    for (const t of s.own) { known(t); $("pickTune").append(tuneChip(t, "own")); }
    memo.pick = null;
  }
  const t = s.own.find((x) => x.id === (PICKED[s.explain.harmony.tune] || [])[0]);
  if (!changed("pickOwn", t || null)) return;
  $("pickOwn").hidden = !t;
  if (!t) return;
  const who = t.parts.length > 1 && scores[t.id]
    ? `<select aria-label="Who has the melody">${t.parts.map((p, i) => `<option value="${i}"${i === t.part ? " selected" : ""}>${esc(p)}</option>`).join("")}</select>` : esc(t.parts[t.part]);
  $("pickOwn").innerHTML = `Your score: ${t.bars} bars in ${esc(t.metre)}${t.parts.length > 1 ? `, the melody from ${who}` : ""}, `
    + (t.chords === "found" ? "with chords that were found for it, since it has no symbols" : "with its own chords")
    + (t.left_out.length ? `, without ${esc(t.left_out.join(" and "))}` : "") + `. It stays in this browser. <button>Remove it</button>`;
  $("pickOwn").querySelector("button").onclick = () => send("DELETE", `/api/tunes/${encodeURIComponent(t.id)}`);
  const parts = $("pickOwn").querySelector("select");
  if (parts) parts.onchange = () => bring(scores[t.id], { part: parseInt(parts.value), instead: t.id });
}
let named = null;  // what plays, by name: the tune, in whichever genre, or else the preset
function sayNow(s, metre) {  // on a phone, over the picture: what plays, or will when it is loaded
  const [tune, genre, put] = PICKED[following || s.explain.harmony.tune] || [];
  const now = over.querySelector("#nowBtn"); if (record) { named = record.name; write(now.firstChild, named); write(now.lastChild, record.live ? record.playing ? "Not kept, not sent, not played" : "Off" : "Your recording"); return; }
  named = (PICKED[s.explain.harmony.tune] ?? PICKED[s.link?.preset])?.[0] || s.link?.preset || null;
  write(now.firstChild, tune || following || s.link?.preset || "Made up as it goes");
  write(now.lastChild, !tune ? "Choose a tune" : [(genre || !put) && GENRES.find((g) => g.id === genre).name, !following && (put || !genre) && metre.name].filter(Boolean).join(" · "));
}
function renderPick(s) {
  renderOwn(s);
  const [tune, genre, put] = (!record && PICKED[s.explain.harmony.tune]) || [], its = GENRES.find((g) => g.id === genre);
  const now = options.metres.find((m) => m.id === s.state.harmony.metre), named = (id) => options.metres.find((m) => m.id === id).name;
  for (const e of document.querySelectorAll(".picknow")) write(e, record ? record.name : tune ? [tune, put && now.name, (genre || !put) && its.name].filter(Boolean).join(" · ") : "");
  sayNow(s, now);
  const speed = s.explain.harmony.chart_speed;
  $("chartSpeedBox").hidden = !tune || !speed || !!s.arrangement;
  if (speed) select($("pickSpeed"), String(speed));
  if (!changed("pick", [tune, genre, now.id])) return;
  select($("pickMetre"), String(now.id));
  for (const b of $("pickMetre").children) b.disabled = !!tune && !its.metres.includes(+b.dataset.value) && +b.dataset.value !== now.id;
  const own = tune && tuneOf(tune).beats[""], few = tune && its.metres.length < options.metres.length;
  const about = tune && now.id === 7 && tuneOf(tune).eighths.includes(its.id) ? "each bar is 7/8, and two of them make seven beats" : now.about;
  write($("pickMetreAbout"), `${about[0].toUpperCase()}${about.slice(1)}.${tune && own !== now.id ? ` It was written in ${named(own)}.` : ""}`
    + (few ? ` So far, ${its.id} goes in ${its.metres.map(named).join(" or ") || now.name} only.` : ""));
  select($("pickTune"), tune); select($("pickGenre"), genre);
  $("pickTuneAbout").hidden = !!tune;
  write($("pickGenreAbout"), tune ? (put && !genre ? "The players that it has as it was written." : whoPlays(tune, its)) : "A tune can be played in any of these, each with a band of its own.");
}

/* ---------- the presets window: what a preset brings ---------- */
const ASPECT_KEY = "ambient.aspects";
function aspectsOn() {
  let on = null;
  try { on = JSON.parse(localStorage.getItem(ASPECT_KEY)); } catch (e) {}
  const ids = options.aspects.map((a) => a.id);
  on = Array.isArray(on) ? on.filter((a) => ids.includes(a)) : ids;
  return on.length ? on : ids;
}
function setAspects(on) {
  try { localStorage.setItem(ASPECT_KEY, JSON.stringify(on)); } catch (e) {}
  renderAspects();
}
function renderAspects() {
  const on = aspectsOn(), all = on.length === options.aspects.length;
  for (const b of $("aspects").querySelectorAll("[data-value]")) b.classList.toggle("sel", on.includes(b.dataset.value));
  const names = options.aspects.filter((a) => on.includes(a.id)).map((a) => a.name.toLowerCase());
  $("aspectsAbout").textContent = all
    ? "All of it: a preset replaces the whole sound (your volume, tuning and anything locked stay)."
    : `Only its ${names.join(", ")}: the rest of the sound stays as it is.`;
  $("surprise").querySelector("small").textContent = all ? "everything, at random" : `${names.join(", ")}, at random`;
  for (const b of $("moodsPop").querySelectorAll("#tunes .chip, #genres .chip, #moods .chip")) b.classList.toggle("part", !all);
  memo.presetMatch = null;
  if (status) renderPresetMatch(status);
}
// a preset lights up when the sound now matches it in everything the toggles bring
function renderPresetMatch(s) {
  const on = aspectsOn(), match = s.explain.preset_match || {}, now = tuneNow(s);
  if (!changed("presetMatch", [on, match, now?.id])) return;
  const lit = (p) => !!p && on.every((a) => (match[p.id] || []).includes(a));
  for (const b of $("moods").children) b.classList.toggle("sel", lit({ id: b.dataset.value }));
  if (now) tuneLast = now.tune;
  for (const b of $("tunes").children) b.classList.toggle("sel", lit(version(b.dataset.value, now?.genre)));
  for (const b of $("genres").children) {
    const p = version(tuneLast, b.dataset.value);
    b.classList.toggle("sel", !!now && lit(p)); b.disabled = !p;
  }
  const only = !options.presets.some((p) => p.tune === tuneLast && p.genre);
  write($("genreAbout"), only ? `${tuneLast} is here only as written: nobody has said that it may be changed.` : now ? now.about + "." : "");
}

/* ---------- a tune, and the genre it is played in: two rows, one preset ---------- */
const AS_WRITTEN = "as written";  // the chip for a tune in no other genre
let tuneLast = "Mode Collapse";  // the last one that played: the one a genre is for while something else plays
const version = (tune, genre) => options.presets.find((p) => p.tune === tune && (p.genre || AS_WRITTEN) === (genre || AS_WRITTEN));
// the preset of the tune that plays, whatever has been changed since
const tuneNow = (s) => (s.state.melody.style === "Tune" && options.presets.find((p) => p.id === s.explain.harmony.tune)) || null;
let asked = null;  // the preset that was tapped last, until it is set: a genre can be tapped at once
const play = async (p) => {
  asked = p;
  await send("POST", `/api/preset/${encodeURIComponent(p.id)}`, { aspects: aspectsOn() });
  if (asked === p) asked = null;
};
// (the window stays open: a tune, and then a genre)
function buildTunes() {
  const on = () => asked || tuneNow(status);
  for (const p of options.presets.filter((x) => x.tune && !x.genre)) {
    const b = chip(p.tune, p.tune, p.about, () => play(version(p.tune, on()?.genre) || p));
    b.title = p.summary; $("tunes").append(b);
  }
  for (const g of [{ id: AS_WRITTEN, name: "As written", about: "with its own band" }, ...options.genres]) {
    const b = chip(g.id, g.name, "", () => { const p = version(on()?.tune || tuneLast, g.id); if (p) play(p); });
    b.title = g.about; $("genres").append(b);
  }
  // the tunes by who made them
  const by = {};
  for (const p of options.presets) if (p.tune && !p.genre) (by[p.credit.text] ||= { ...p.credit, names: [] }).names.push(p.id);
  $("tuneCredits").innerHTML = Object.values(by).map((c) => `${esc(c.names.join(", "))}: ${creditHtml(c)}`).join("<br>") +
    "<br>In another genre, they are arranged here.";
}

/* ---------- the four parts: a lock for each, the Beat tab's patterns ---------- */
const PART_OF = {};
function buildParts() {
  for (const [part, info] of Object.entries(options.parts)) {
    for (const p of info.paths) PART_OF[p] = part;
    const lock = el("button", "partlock", `${LOCK_OFF}<span>all of ${esc(info.name.toLowerCase())}</span>`);
    lock.id = `plk-${part}`;
    lock.onclick = () => {
      const all = info.paths.every((p) => status.state.locks.includes(p));
      patch({ locks: Object.fromEntries(info.paths.map((p) => [p, !all])) });
    };
    $(`partlock-${part}`).append(lock);
  }
  // what the parts in time play
  const TITLES = { drums: "Drum pattern", bass: "Bass line", chords: "Chord rhythm", pulse: "Rhythm part" };
  for (const [part, list] of Object.entries(options.patterns)) {
    const box = el("div", "sect");
    box.innerHTML = `<div class="hrow"><h3>${TITLES[part]}</h3></div>`;
    box.querySelector(".hrow").append(lockBtn(`beat.${part}`));
    const pick = (id) => { const b = chip(id, id, "", () => patch({ beat: { [part]: id } }));
      b.title = (list.find((x) => x.id === id) || {}).about || ""; return b; };
    if (part === "bass") {
      for (const [group, names] of Object.entries(options.bass_groups)) {
        box.append(el("div", "subhead", esc(group)));
        const row = el("div", "chips"); names.forEach((n) => row.append(pick(n))); box.append(row);
      }
    } else {
      const row = el("div", "chips"); list.forEach((x) => row.append(pick(x.id))); box.append(row);
    }
    const about = el("p", "value"); about.id = `patabout-${part}`; box.append(about);
    $(`pat-${part}`).append(box);
  }
}
function renderParts(s) {
  const locks = new Set(s.state.locks);
  for (const [part, info] of Object.entries(options.parts)) {
    const n = info.paths.filter((p) => locks.has(p)).length, all = n === info.paths.length;
    const b = $(`plk-${part}`);
    if (all !== b.classList.contains("on")) b.firstElementChild.outerHTML = all ? LOCK_ON : LOCK_OFF;
    b.classList.toggle("on", all); b.classList.toggle("some", n > 0 && !all);
    b.title = all ? `All of ${info.name.toLowerCase()} is locked: presets, Surprise me and evolution leave it alone` :
      n ? `${n} of ${info.paths.length} settings locked; tap to lock all` : "Tap to lock all of it";
    write(b.lastElementChild, all ? `${info.name} locked` : n ? `${n} locked: lock all` : `lock all of ${info.name.toLowerCase()}`);
    for (const t of document.querySelectorAll(`[data-tab="${part}"]`)) t.classList.toggle("partlocked", all);
  }
  for (const [part, v] of Object.entries(s.state.beat)) {
    select($(`pat-${part}`), v);
    write($(`patabout-${part}`), s.explain.beat[part]);
  }
  const mv = s.state.layers.melody.voice;
  $("melodyVoiceNote").innerHTML = `Played by <b>${esc(mv === "Off" ? "nobody (off)" : mv)}</b> · change it under Sound`;
  if (changed("yours", s.saved)) {
    $("yours").innerHTML = "";
    if (!s.saved.length) $("yours").append(el("p", "what", "None yet: name the sound now and save it. The toggles above choose what to take from it."));
    for (const y of s.saved) {
      const b = chip(y.name, y.name, "", () => {
        send("POST", `/api/saved/${encodeURIComponent(y.name)}`, { aspects: aspectsOn() }); $("moodsPop").classList.remove("show"); });
      const x = el("span", "x", "×"); x.title = "Delete";
      x.onclick = (ev) => { ev.stopPropagation(); if (confirm(`Delete “${y.name}”?`)) send("DELETE", `/api/saved/${encodeURIComponent(y.name)}`); };
      b.append(x); $("yours").append(b);
    }
  }
}

/* ---------- the progression: style, the loop editor, the strip ---------- */
let loopSel = null;  // the loop chord being changed
let anyRoot = null;  // the root picked under "Any chord"
function buildProgression() {
  const H = options.harmony;
  $("progStyleLock").append(lockBtn("harmony.style"));
  for (const st of H.styles) {
    const b = chip(st.id, st.id, "", () => patch({ harmony: { style: st.id } }));
    b.title = st.about; $("progStyles").append(b);
  }
  for (const q of H.params) {
    const sl = slider(`harm-${q.id}`, q.name, q.what, q.lo, q.hi, (x) => patch({ harmony: { [q.id]: x } }));
    const h = sl.querySelector("h3"), row = el("div", "hrow");
    h.replaceWith(row); row.append(h, lockBtn(`harmony.${q.id}`));
    sl.style.marginTop = "8px";
    if (q.step) sl.querySelector("input").step = q.step;
    (["length", "resolve"].includes(q.id) ? $("progFunctional") : $("progAlways")).append(sl);
  }
  $("metreLock").append(lockBtn("harmony.metre"));
  for (const m of H.metres) $("metre").append(Object.assign(chip(m.id, String(m.id), "", () => patch({ harmony: { metre: m.id } })), { title: m.about }));
  $("loopLock").append(lockBtn("harmony.loop"));
  for (const p of H.presets) $("loopPresets").append(chip(p.id, p.id, p.about, () => {
    loopSel = null; patch({ harmony: { style: "Loop", loop: p.id } }); }));
  $("keepChords").onclick = keepChords;
  $("chartUse").onclick = () => { loopSel = null; patch({ harmony: { chart: $("chartText").value } }); };
  $("plain").onclick = () => patch({ harmony: { plain: !status.state.harmony.plain } });
  $("plainLock").append(lockBtn("harmony.plain"));
}
// a chord's colour: its root's place on the wheel
function slotColor(s, slot, l = 68) {
  const t = s.state.tones[slot];
  return pcol(t ? centsOf(slot, t[0]) : 100 * slot, l, 85);
}
function renderProgression(s) {
  const h = s.state.harmony, ex = s.explain.harmony;
  select($("progStyles"), h.style);
  write($("progStyleAbout"), ex.style);
  select($("metre"), String(h.metre));
  $("progFunctional").style.display = h.style === "Functional" ? "" : "none";
  $("progLoop").style.display = h.style === "Loop" ? "" : "none";
  $("keepRow").style.display = h.style === "Loop" ? "none" : "";
  for (const q of options.harmony.params) setRange(`harm-${q.id}`, h[q.id], ex[q.id]);
  $("plain").classList.toggle("sel", !!h.plain);
  write($("plainAbout"), ex.plain);
  for (const b of $("loopPresets").querySelectorAll("[data-value]")) write(b.firstChild, ex.presets[b.dataset.value]);
  select($("loopPresets"), ex.loop_preset || "");
  const preset = options.harmony.presets.find((p) => p.id === ex.loop_preset);
  if (changed("loopEdit", [h.loop, h.metre, ex.loop, ex.degrees, ex.borrowed, loopSel, s.state.tones])) drawLoopEdit(s);
  write($("loopName"), (preset ? `· ${preset.about}` : ex.tune ? `· ${ex.tune}` : "· your own") + ` · ${ex.loop_bars} bars`);
  renderProgStrips();
}
function drawLoopEdit(s) {
  const h = s.state.harmony, ex = s.explain.harmony, box = $("loopEdit");
  box.innerHTML = "";
  if (loopSel != null && loopSel >= h.loop.length) loopSel = null;
  const B = h.metre;
  const LEN = (b) => b == null || b === B ? "" : b === B / 2 ? " · ½ bar" : b % B === 0 ? ` · ${b / B} bars` : ` · ${b} beat${b === 1 ? "" : "s"}`;
  h.loop.forEach((d, i) => {
    const c = el("button", "c" + (i === loopSel ? " sel" : ""),
      `<b style="color:${slotColor(s, ex.loop[i].slot)}">${esc(ex.loop[i].numeral)}</b><small>${esc(ex.loop[i].chord)}${LEN(ex.loop[i].beats)}</small>`);
    c.dataset.i = i; c.title = "Tap to change this chord";
    c.onclick = () => { loopSel = loopSel === i ? null : i; renderProgression(status); };
    box.append(c);
  });
  if (h.loop.length < options.harmony.max_loop) {
    const add = el("button", "c add", `<b>+</b><small>a chord</small>`);
    add.onclick = () => { loopSel = h.loop.length; patch({ harmony: { loop: [...h.loop, h.loop[h.loop.length - 1] === 1 ? 5 : 1] } }); };
    box.append(add);
  }
  const pick = $("degPick");
  pick.innerHTML = "";
  if (loopSel == null) { pick.append(el("span", "what", "Tap a chord to change it.")); progSig = null; return; }
  // a chart's chord keeps its length when it changes
  const setChord = (d) => { const loop = [...h.loop], e = loop[loopSel];
    if (e && typeof e === "object") {
      loop[loopSel] = { ...e, chord: d };
      delete loop[loopSel].bass;
    } else loop[loopSel] = d;
    patch({ harmony: { loop } }); };
  const chordAt = (i) => { const e = h.loop[i]; return e && typeof e === "object" ? e.chord : e; };
  for (const g of ex.degrees) {
    const b = chip(String(g.d), g.numeral, g.chord, () => setChord(g.d), g.sub ? "sub" : "");
    b.title = g.sub ? `This scale has no ${g.d}: ${g.numeral} stands in` : `degree ${g.d}`;
    b.classList.toggle("sel", chordAt(loopSel) === g.d);
    pick.append(b);
  }
  if (ex.borrowed.length) {
    pick.append(el("div", "subhead", "Borrowed: from outside the scale"));
    for (const g of ex.borrowed) {
      const b = chip(String(g.d), g.numeral, g.chord, () => setChord(g.d), "borrowed");
      b.title = g.about;
      b.classList.toggle("sel", chordAt(loopSel) === g.d);
      pick.append(b);
    }
  }
  // any chord on any root: pick a root, then a kind
  pick.append(el("div", "subhead", "Any chord: a root, then a kind"));
  const any = options.harmony.any, names = s.explain.scale.names, keyPc = KEY_PC[s.state.key];
  for (let r = 0; r < 12; r++) {
    const b = chip(`r${r}`, names[(keyPc + r) % 12], any.chords[r].maj, () => { anyRoot = anyRoot === r ? null : r; drawLoopEdit(status); });
    b.classList.toggle("sel", anyRoot === r);
    pick.append(b);
  }
  if (anyRoot != null) {
    const row = el("div", "chips"); row.style.marginTop = "4px";
    for (const k of any.kinds) {
      const roman = any.chords[anyRoot][k.id];
      const b = chip(roman, `${names[(keyPc + anyRoot) % 12]} ${k.name}`, roman, () => { anyRoot = null; setChord(roman); }, "borrowed");
      b.classList.toggle("sel", chordAt(loopSel) === roman);
      row.append(b);
    }
    pick.append(row);
  }
  // how long this chord lasts: its own length, or the harmonic rhythm's
  pick.append(el("div", "subhead", "Length"));
  const cur = h.loop[loopSel], curBeats = cur && typeof cur === "object" ? cur.beats : null;
  for (const [label, beats] of [["harmonic rhythm", null], ["½ beat", 0.5], ["1 beat", 1], [B === 4 ? "½ bar" : "2 beats", 2], ["1 bar", B], ["2 bars", 2 * B], ["4 bars", 4 * B]]) {
    const b = chip(String(beats), label, "", () => {
      const loop = [...h.loop], c = chordAt(loopSel);
      const entry = typeof cur === "object" ? { ...cur } : { chord: c };
      if (beats == null) delete entry.beats; else entry.beats = beats;
      loop[loopSel] = Object.keys(entry).length === 1 ? c : entry;
      patch({ harmony: { loop } }); });
    b.classList.add("duration");
    b.classList.toggle("sel", (curBeats ?? null) === beats);
    pick.append(b);
  }
  if (h.loop.length > 1) pick.append(chip("remove", "Remove", "this chord", () => {
    const loop = h.loop.filter((_, j) => j !== loopSel); loopSel = null; patch({ harmony: { loop } }); }));
  progSig = null;  // the editor was redrawn: mark the sounding chord again
}
// The strips (in this section, and under the chord on the stage): the loop,
// the cycle, or the chords so far, as heard, with the sounding one lit.
let progSig = null;
function renderProgStrips() {
  const s = status, hc = heardChord;
  if (!s) return;
  const ok = !!(s.playing && hc && hc.degs && hc.degs.length);
  const cp = wheelVisible() && $("cornerProg");
  const sig = JSON.stringify([ok, ok && [hc.degs, hc.pos, hc.style, hc.prog], s.state.tones, !!cp]);
  if (sig === progSig) return;
  progSig = sig;
  const label = !ok ? "" : hc.style === "Loop" ? "Loop" : hc.style === "Functional" ? "Cycle" : "So far";
  const html = !ok ? "" : `<span class="lbl">${label}</span>` + hc.degs.map((d, i) => {
    const col = slotColor(s, (hc.roots || [])[i] ?? 0), now = i === hc.pos;
    return `<span data-chord="${i}" class="c${now ? " now" : ""}" style="${now ? `background:${col}` : `color:${col}`}">${esc(hc.prog[i])}</span>`;
  }).join("");
  $("progPanelStrip").innerHTML = ok && hc.style === "Loop" ? "" : html;
  if (cp) {
    cp.innerHTML = html;
    const now = cp.querySelector(".c.now");
    if (now && cp.scrollWidth > cp.clientWidth) cp.scrollLeft = now.offsetLeft - cp.offsetLeft - cp.clientWidth / 2 + now.offsetWidth / 2;
    if (now && cp.scrollHeight > cp.clientHeight) cp.scrollTop = now.offsetTop - cp.offsetTop - now.offsetHeight - 4;
  }
  for (const c of $("loopEdit").querySelectorAll(".c[data-i]")) c.classList.toggle("now", ok && hc.style === "Loop" && +c.dataset.i === hc.pos);
  $("keepChords").disabled = !ok;
}
// Keep what the strip shows as a loop, lined up so the music goes straight on:
// a loop's chord for chord slot q is loop[q % length]
function keepChords() {
  const hc = heardChord;
  if (!hc || !hc.degs || !hc.degs.length) return;
  const L = hc.degs.length, loop = new Array(L);
  hc.degs.forEach((d, j) => { loop[(((hc.slot - hc.pos + j) % L) + L) % L] = d; });
  loopSel = null;
  patch({ harmony: { style: "Loop", loop } });
}

// Who made a tune, and the terms it is under or where it was published
const creditHtml = (c) => esc(c.text) + (c.url ? `, <a href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.terms || "published here")}</a>` : "") + ".";
function renderCredit(s) {
  const tune = s.explain.tune, chords = !tune && s.state.harmony.style === "Loop" && options.presets.find((p) => p.credit && s.explain.preset_match[p.id].includes("harmony"));
  const credit = tune?.credit || chords?.credit;
  const noLicence = credit && (tune?.name || chords?.id)?.startsWith("Cedar Point Reel") && !credit.text.includes("No licence");
  if (!changed("credit", [tune?.name || chords?.id || null, credit])) return;
  $("credit").hidden = !credit;
  if (credit) $("credit").innerHTML = (tune ? `<b>${esc(tune.name)}</b> ` : "") + creditHtml(credit) + (noLicence ? " No licence was given." : "");
  if (tune) wheelLink($("credit").querySelector("b"), "pickTune", "Choose a tune");
}

function build() {
  bindRange($("volume"), "volume", (x) => patch({ volume: x }));
  $("playBtn").onclick = playOrStop; $("fillPlay").onclick = () => $("playBtn").click();
  $("musicBtn").onclick = () => openSheet(sheet === "music" ? null : "music"); $("artBtn").onclick = () => { if (sheet === "art") openSheet(null); else openArt(tabbed); }; $("workBtn").onclick = () => openArt("about");
  $("micBtn").onclick = () => { if (!record?.live) bringMicrophone(); else if (record.playing) leaveRecord(); else $("playBtn").click(); };
  $("nowBtn").onclick = () => { openSheet("music"); $("musicSheet").querySelector('[data-tab="tune"]').click(); };
  { let from = null; const shut = $("sheetClose"); shut.onclick = () => openSheet(null); shut.onpointerdown = (e) => { from = e.clientY; }; shut.onpointerup = (e) => { if (e.clientY - from > 24) openSheet(null); }; }  // a tap on it, or it is drawn down
  over.addEventListener("click", stir);
  $("sleep").onchange = () => send("POST", "/api/sleep", { minutes: parseFloat($("sleep").value) });

  for (const a of options.aspects) {
    const b = chip(a.id, a.name, "", () => {
      const on = aspectsOn(), i = on.indexOf(a.id);
      if (i >= 0 && on.length === 1) { toast("At least one: a preset has to bring something."); return; }
      setAspects(i >= 0 ? on.filter((x) => x !== a.id) : [...on, a.id]);
    });
    $("aspects").append(b);
  }
  for (const p of options.presets.filter((x) => !x.tune)) {
    const b = chip(p.id, p.id, p.about, () => { play(p); $("moodsPop").classList.remove("show"); });
    b.title = p.summary; $("moods").append(b);
  }
  buildTunes();
  buildPick();
  renderAspects();
  $("saveBtn").onclick = () => {
    const name = $("saveName").value.trim();
    if (!name) { toast("A name first."); return; }
    send("POST", "/api/saved", { name }); $("saveName").value = "";
  };
  $("surprise").onclick = () => { send("POST", "/api/surprise", { aspects: aspectsOn() }); $("moodsPop").classList.remove("show"); };

  for (const k of options.keys) $("keys").append(chip(k.id, k.name, "", () => patch({ key: k.id })));
  $("keys").append(lockBtn("key"));
  $("volumeLock").append(lockBtn("volume"));
  $("tonesLock").append(lockBtn("tones"));
  $("cornerTonesLock").append(lockBtn("tones"));
  if (listening) linkWheel();
  $("adaptiveLock").append(lockBtn("adaptive"));
  for (const s of options.scales) {
    const b = chip(s.id, s.name, "", () => patch({ scale: s.id }), "sq");
    b.title = s.formula; $("presets").append(b);
  }
  for (const f of options.families) {
    const b = chip(f.id, f.name, "", () => patch({ family: f.id }));
    b.title = f.about; $("families").append(b);
  }
  $("adaptiveAbout").textContent = `When on, ${options.adaptive}`;
  $("adaptive").onclick = () => patch({ adaptive: !status.state.adaptive });

  buildParts();
  for (const [layer, info] of Object.entries(options.layers)) {
    const div = el("div", "sect layer"); div.id = `layer-${layer}`;
    const title = { pad: "Chords", bass: "Bass", melody: "Melody", pulse: "Rhythm part", drums: "Drum kit", texture: "Atmosphere" }[layer];
    div.innerHTML = `<div class="hrow"><h3>${esc(title)}</h3></div><p class="what" style="margin-bottom:6px">${esc(info.about)}</p>`;
    div.querySelector(".hrow").append(lockBtn(`layers.${layer}`));
    const pick = (v) => chip(v, v, "", () => patch({ layers: { [layer]: { voice: v } } }));
    if (layer === "melody") {  // many voices: in groups
      const off = el("div", "chips"); off.append(pick("Off")); div.append(off);
      for (const [group, names] of Object.entries(options.melody_groups)) {
        div.append(el("div", "what", `<span style="font-size:11px;text-transform:uppercase;letter-spacing:.08em">${esc(group)}</span>`));
        const row = el("div", "chips");
        for (const v of names) row.append(pick(v));
        div.append(row);
      }
    } else {
      const chips = el("div", "chips");
      for (const v of info.voices) chips.append(pick(v.id));
      div.append(chips);
    }
    const how = el("p", "value"); how.id = `voice-${layer}`; div.append(how);
    const lvl = el("div", "lvl", `<span>Level</span><input type="range" id="lvl-${layer}" min="0" max="1" step="0.01"><span class="v" id="lvl-${layer}-value"></span>`);
    bindRange(lvl.querySelector("input"), `lvl-${layer}`, (x) => patch({ layers: { [layer]: { level: x } } }));
    div.append(lvl);
    $(`slot-${layer}`).append(div);
  }
  buildMelodyShape();
  buildProgression();
  // each Shape slider where it belongs
  const SLOT = { tempo: "slot-tempo", swing: "slot-feel", pump: "slot-feel", drive: "slot-sound", notes: "slot-notes",
                 height: "slot-melody-more", bright: "slot-sound", space: "slot-sound",
                 echo: "slot-sound", motion: "slot-sound" };
  const ORDER = ["tempo", "swing", "pump", "notes", "height", "space", "echo", "bright", "motion", "drive"];
  for (const id of ORDER) {
    const s = options.shape.find((x) => x.id === id);
    const b = el("div", ["slot-feel", "slot-melody-more", "slot-sound"].includes(SLOT[id]) ? "" : "sect");
    const sl = slider(`shape-${s.id}`, s.name, s.what, s.lo, s.hi, (x) => patch({ shape: { [s.id]: x } }));
    const h = sl.querySelector("h3"), row = el("div", "hrow");
    h.replaceWith(row); row.append(h, lockBtn(`shape.${s.id}`));
    sl.style.marginTop = "6px";
    b.append(sl);
    $(SLOT[id]).append(b);
  }
  // the moods panel
  $("moodsBtn").onclick = (ev) => { ev.stopPropagation(); $("moodsPop").classList.toggle("show"); };
  $("moodsClose").onclick = () => $("moodsPop").classList.remove("show");
  document.addEventListener("click", (ev) => {
    if (!$("moodsPop").contains(ev.target) && ev.target !== $("moodsBtn")) $("moodsPop").classList.remove("show");
  });
  buildMelodyEvolution();
  $("ev-form").onchange = e => patch({ evolve: { form: e.target.checked } });
  $("evolveSliders").append(
    slider("ev-rate", "Speed", "", "off", "often", x => setEvolveRate(status.state.evolve.form ? options.evolveRates[x] : x)),
    slider("ev-size", "Step size", "how far each change goes", "nudges", "leaps", (x) => patch({ evolve: { size: x } })),
    slider("ev-count", "Changes at once", "how many settings each step changes", "one", "eight", (x) => patch({ evolve: { count: x } })));
  $("pullBox").append(slider("ev-pull", "Pull", "how strongly it heads that way", "wander", "straight", (x) => patch({ evolve: { pull: x } })));
  $("noDirection").onclick = () => patch({ evolve: { target: null } });
  bindCompass();
  $("nudge").onclick = () => send("POST", "/api/evolve/now");
  $("undo").onclick = () => send("POST", "/api/evolve/undo");
  $("lockAll").onclick = () => patch({ locks: Object.fromEntries(Object.keys(options.lockable).map((k) => [k, true])) });
  $("unlockAll").onclick = () => patch({ locks: Object.fromEntries(Object.keys(options.lockable).map((k) => [k, k === "volume"])) });
  $("evolveBtn").onclick = () => setEvolveRate(status.state.evolve.rate ? 0 : lastRate());
  new ResizeObserver(() => { memo.wheel = memo.stage = null; if (status) renderStage(status); }).observe($("stagebody"));
}

/* ---------- editing the scale ---------- */
function togglePitch(slot, pitch) {
  const tones = { ...status.state.tones };
  const cur = tones[slot] || [];
  if (cur.includes(pitch)) {
    const next = cur.filter((p) => p !== pitch);
    if (next.length) tones[slot] = next; else delete tones[slot];
  } else {
    tones[slot] = [...cur, pitch];
  }
  setTones(tones);
}
function toggleTone(slot) {
  const tones = { ...status.state.tones };
  if (tones[slot]) delete tones[slot];
  else tones[slot] = [status.explain.scale.family === "equal" ? "ET" : options.palette[slot][1].pitch];  // [0] is ET, [1] the usual ratio
  setTones(tones);
}
function setTones(tones) {
  status.state.tones = tones;  // shown at once, then sent
  memo.wheel = memo.pitches = memo.corners = null;
  renderStage(status); renderPitchList(status);
  patch({ tones });
}

/* ---------- the wheel ---------- */
const SVG = "http://www.w3.org/2000/svg";
function sv(tag, attrs, parent) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.append(e);
  return e;
}
function svText(parent, x, y, s, cls, fill) {
  const t = sv("text", { x, y, class: cls, "text-anchor": "middle", "dominant-baseline": "middle" }, parent);
  if (fill) t.setAttribute("style", `fill:${fill}`);
  t.textContent = s;
  return t;
}
// Tenney heights, log2(n x d): of 3/2 (the simplest) and of the most complex ratio offered
const H_MIN = 2.58, H_MAX = 12.3;
const simple = (h) => 1 - Math.min(1, Math.max(0, (h - H_MIN) / (H_MAX - H_MIN)));
let wheelGeo = null;
const barSteps = () => 4 * status.state.harmony.metre;  // the sixteenths in a bar

// A shortcut navigates without changing the music. The same controls
// can live in a tab, a drawer or (for keys) above the Wheel.
function wheelLink(source, destination, label) {
  if (!listening || !source) return;
  source.classList.add("wheel-link");
  source.setAttribute("role", "button");
  source.setAttribute("tabindex", "0");
  if (source instanceof SVGElement) {
    source.setAttribute("aria-label", label);
    sv("title", {}, source).textContent = label;
  } else {
    source.title = (source.title ? source.title + " " : "") + label;
  }
  const activate = (event) => {
    if (!listener?.wheel) return;
    if (source.closest("#legend")) $("legendBtn").click();
    const target = typeof destination === "function" ? destination(event) : $(destination);
    const tab = target.closest(".panel").dataset.id;
    if (tab !== "stage" && tab !== listener.panelName) listener.panel(tab);
    const region = target.closest(".slider") || target;
    if (source === $("takePlace")) written.browse(take.index);
    const focus = target.matches("input,button") ? target :
      target.querySelector("button.sel,[role=slider]") || target.querySelector("button.chip,input,button");
    if (!focus) target.tabIndex = -1;
    (focus || target).focus({ preventScroll:true });
    region.scrollIntoView({ block:"center", behavior:"instant" });
    flash(region);
  };
  source.addEventListener("click", activate);
  source.addEventListener("keydown", e => {
    if (e.key !== "Enter" && e.key !== " ") return;
    e.preventDefault();
    if (!e.repeat) activate(e);
  });
}

function progressionControl(event) {
  if (status.state.harmony.style !== "Loop") return $("progStyles");
  // Select the matching place in the loop editor, even for repeated chords.
  const index = event.target.closest("[data-chord]")?.dataset.chord ?? heardChord?.pos;
  if (index == null || status.state.harmony.loop[index] == null) return $("loopEdit");
  loopSel = Number(index);
  renderProgression(status);
  return $("loopEdit").querySelector(".sel");
}

function rhythmControl(event) {
  const h = status.state.harmony;
  if (h.style !== "Loop" || !h.loop.every(c => c.beats)) return $("harm-rhythm");
  const chord = progressionControl(event);
  return $("degPick").querySelector(".duration.sel") || $("degPick").querySelector(".duration") || chord;
}

function linkWheel() {
  wheelLink($("cTL"), progressionControl, "Edit the progression");
  wheelLink($("scaleName"), "presets", "Choose a scale");
  wheelLink($("tuningName"), "families", "Change tuning");
  wheelLink($("scaleNotes"), "presets", "Choose a scale");
  wheelLink($("scaleFormula"), "pitchList", "Inspect pitches and ratios");
  wheelLink($("chordNotes"), "families", "Change tuning");
  wheelLink($("sMel"), "layer-melody", "Choose the melody voice");
  wheelLink($("sBass"), "layer-bass", "Choose the bass voice");
  wheelLink($("sArp"), "layer-pulse", "Choose the rhythm voice");
  wheelLink($("tempoNow"), "shape-tempo", "Change tempo");
  wheelLink($("rhythmNow"), rhythmControl, "Change chord length");
  wheelLink($("timeLabel"), "metre", "Choose beats per bar");
  wheelLink($("recent"), "history", "Review changes");
  wheelLink($("evoRing"), "evolveSliders", "Adjust evolution");
  wheelLink($("melodyVoiceNote"), "layer-melody", "Choose the melody voice");
  for (const el of document.querySelectorAll(".takeHead strong, .takeKey .score, #takePlace, #takeDetail")) {
    wheelLink(el, "writtenMelody", "Open the written melody");
  }
  for (const el of document.querySelectorAll(".takeKey .kept, .takeKey .varied")) {
    wheelLink(el, "mel-pull", "Adjust how closely the player follows the score");
  }
}

function renderWheel(s, size) {
  const box = $("wheel");
  const st = s.state, sc = s.explain.scale, keyPc = KEY_PC[st.key];
  if (!changed("wheel", [size, st.tones, st.key, sc.names, st.harmony.metre])) return;
  const u = Math.min(1, Math.max(Math.min(0.68, size / 315), size / 440));  // a small wheel keeps smaller margins, and no ratios
  const c = size / 2, R = c - 84 * u;  // the equal-tempered ring; outside it the names, then the drum band
  const rad = (h) => R * (0.28 + 0.6 * (1 - simple(h)));
  const dot = (h) => (5 + 11 * simple(h)) * u;
  const at = (a, r) => [c + r * Math.sin(a), c - r * Math.cos(a)];
  const angle = (cents) => cents / 1200 * 2 * Math.PI;  // exact pitch, as a place around the circle
  box.innerHTML = "";
  const svg = sv("svg", { viewBox: `0 0 ${size} ${size}`, width: size, height: size }, box);
  wheelGeo = { c, R, u, rad, at, angle, beads: {} };
  // a faint ring of colour under everything: the colour of each place
  for (let i = 0; i < 72; i++) {
    const [x0, y0] = at((i - 0.5) / 72 * 2 * Math.PI, R + 6), [x1, y1] = at((i + 0.5) / 72 * 2 * Math.PI, R + 6);
    sv("path", { d: `M${x0},${y0} A${R + 6},${R + 6} 0 0 1 ${x1},${y1}`, stroke: pcol(i / 72 * 1200, 55, 70),
                 "stroke-width": 3, fill: "none", opacity: 0.35 }, svg);
  }
  for (const h of [2.58, 4.32, 6.17, 10.49]) sv("circle", { cx: c, cy: c, r: rad(h), class: "ring" }, svg);
  sv("circle", { cx: c, cy: c, r: R, class: "ring et" }, svg);
  for (let slot = 0; slot < 12; slot++) {
    const [x2, y2] = at(slot * Math.PI / 6, R);
    sv("line", { x1: c, y1: c, x2, y2, class: "spoke" }, svg);
  }
  const links = sv("g", {}, svg);
  for (let slot = 1; slot < 12; slot++) {
    const chosen = st.tones[slot] || [];
    const placed = options.palette[slot].map((p) => p.family === "equal"
      ? { p, rr: R, d: 7, a: slot * Math.PI / 6 }
      : { p, rr: rad(p.height), d: dot(p.height), a: angle(p.at) });
    // keep a tone's just beads apart when two ratios are close (9/8, 10/9)
    const ji = placed.filter((q) => q.p.family === "just").sort((x, y) => x.rr - y.rr);
    ji.forEach((q, i) => { if (i && q.rr - ji[i - 1].rr < q.d + ji[i - 1].d + 4) q.rr = ji[i - 1].rr + q.d + ji[i - 1].d + 4; });
    for (const { p, rr, d, a } of placed) {
      const on = chosen.includes(p.pitch);
      const col = pcol(p.at), dim = pcol(p.at, 46, 35);
      const [x, y] = at(a, rr);
      wheelGeo.beads[`${slot}|${p.pitch}`] = { x, y, d };
      if (on) sv("line", { x1: c, y1: c, x2: x, y2: y, class: "link" + (p.family === "equal" ? " et" : ""),
                           stroke: col, "stroke-width": 1 + d / 2.5 }, links);
      const b = sv("g", { class: "node" + (on ? " on" : "") + (p.family === "equal" ? " et" : "") }, svg);
      sv("circle", { cx: x, cy: y, r: Math.max(d + 5, 13), class: "hit" }, b);
      sv("circle", { cx: x, cy: y, r: d, class: "dot", fill: on ? col : "#11141b", stroke: on ? col : dim }, b);
      if (p.family === "just" && u === 1) {  // the ratio, beside the bead, clockwise of it
        svText(b, x + (d + 15) * Math.cos(a), y + (d + 15) * Math.sin(a), p.pitch, "rat", on ? col : null);
      }
      const cents = p.cents === 0 ? "" : `, ${p.cents > 0 ? "+" : ""}${p.cents} cents from equal temperament`;
      sv("title", {}, b).textContent = `${sc.degrees[slot]} ${sc.names[(keyPc + slot) % 12]}: ${p.pitch === "ET" ? "equal-tempered" : p.pitch + ", " + p.name}${cents}`;
      b.addEventListener("click", () => togglePitch(String(slot), p.pitch));
    }
    const [nx, ny] = at(slot * Math.PI / 6, R + 24 * u);
    const n = sv("g", { class: "node" + (chosen.length ? " on" : "") }, svg);
    sv("circle", { cx: nx, cy: ny, r: 17, class: "hit" }, n);
    const ncol = chosen.length ? pcol(100 * slot, 70) : null;
    svText(n, nx, ny - 6, sc.degrees[slot], "lab", ncol);
    svText(n, nx, ny + 7, sc.names[(keyPc + slot) % 12], "lab", ncol);
    n.addEventListener("click", () => toggleTone(String(slot)));
  }
  // the drum band: the bar, its sixteenths clockwise from the top, a lane per drum
  wheelGeo.lanes = LANES.map(([part, r0, r1, col]) => ({ part, r0: R + r0 * u, r1: R + r1 * u, col }));
  const band = sv("g", {}, svg);
  wheelLink(band, "pat-drums", "Choose a drum pattern");
  for (const l of wheelGeo.lanes) sv("circle", { cx: c, cy: c, r: (l.r0 + l.r1) / 2, class: "band", "stroke-width": l.r1 - l.r0 }, band);
  for (let k = 0, n = barSteps(); k < n; k++) {
    const a = k / n * 2 * Math.PI, [x0, y0] = at(a, R + 42 * u), [x1, y1] = at(a, R + 78 * u);
    sv("line", { x1: x0, y1: y0, x2: x1, y2: y1, class: "tick" + (k % 4 === 0 ? " beat" : "") }, band);
  }
  const [bx, by] = at(0.3, R + 82 * u);
  wheelLink(svText(svg, bx, by, "the bar ↻", "bandlab"), "metre", "Choose beats per bar");
  // two drawing layers over the wheel: steady (the band, the chord; redrawn
  // each frame) and trail (notes and sparks; fading at the pace Space sets)
  const dpr = window.devicePixelRatio || 1;
  const layer = () => {
    const cv = el("canvas", "fx");
    cv.width = cv.height = size * dpr; cv.style.width = cv.style.height = `${size}px`;
    box.append(cv);
    const ctx = cv.getContext("2d");
    ctx.scale(dpr, dpr);
    return ctx;
  };
  wheelGeo.steady = layer();
  wheelGeo.trail = layer();
  wheelGeo.size = size;
  const home = sv("g", {}, svg);
  wheelLink(home, "keys", "Change key");
  sv("circle", { cx: c, cy: c, r: 26 * u, class: "tonic" }, home);
  svText(home, c, c - 5, sc.names[keyPc], "tname");
  svText(home, c, c + 11, "1", "tdeg");
  const [tx, ty] = at(0, R + 24 * u);
  wheelLink(svText(svg, tx, ty, "1 · home", "lab", pcol(0, 70)), "keys", "Change key");
}

// The chord that is sounding is drawn on the steady layer, as it is heard (drawChord); the
// status only fills in when the page has not heard a chord change yet.
function renderChord(s) {
  if (!heardChord && s.playing && s.explain.now) heardChord = { notes: s.explain.now.notes, root: s.explain.now.root, t: 0, ...s.explain.now.prog };
}

/* ---------- what sounds, drawn as it is heard ---------- */
// The conductor gives each drum hit, note and chord with its score time, and the
// score time being heard now; the page keeps an offset to its own clock.
let evSeq = 0, clockOffset = null;
const queue = [];    // events not yet heard
const fx = [];       // transient effects (on the trail layer)
const sparks = [];   // drum sparks
const laneHits = {}; // "lane|step" -> {t, v}: the drum band
const lastNote = {}; // kind -> the last note heard, for the Sounding corner
let lastStep = { k: 0, t: 0 };
let heardChord = null;  // the chord as heard: {notes, root, t, dur}
let heldBass = null;    // a held bass note: {slot, pitch, at, t, dur, voice}
let kickAt = -9, heartAt = -9;
let prevArp = null, prevLead = null;
const heardNow = () => performance.now() / 1000 + (clockOffset ?? 0);

// The drum band's lanes, inside to outside: part, inner and outer radius
// beyond the wheel's ring, colour.
const LANES = [["kick", 44, 54, "hsl(38 92% 58%)"], ["snare", 56, 63, "#eef1ff"],
               ["hat", 65, 71, "#7fe3f0"], ["rim", 73, 78, "#b9a8ff"]];
const LANE_OF = { kick: "kick", heart: "kick", snare: "snare", clap: "snare", hat: "hat", ohat: "hat", rim: "rim" };
const SPARKS = { kick: 16, snare: 22, clap: 26, hat: 7, ohat: 14, rim: 6 };

async function pollEvents() {
  if (status && status.playing && !document.hidden) {
    try {
      const r = await api("GET", `/api/events?since=${evSeq}`);
      if (r.audible != null) {
        const est = r.audible - performance.now() / 1000;
        clockOffset = clockOffset == null || Math.abs(est - clockOffset) > 0.25 ? est : clockOffset + 0.1 * (est - clockOffset);
      }
      evSeq = r.seq;
      for (const e of r.events) queue.push(e);
      queue.sort((a, b) => a.t - b.t);
    } catch (e) {}
  }
  setTimeout(pollEvents, 250);
}

/* ---------- what the settings do to the picture ---------- */
function look() {
  const st = status.state, sh = st.shape, L = st.layers, B = st.beat;
  const raw = (k) => (L[k].voice === "Off" ? null : L[k].voice);
  // the visuals know the first patterns and voices; the newer ones borrow their looks
  const DRUM_LOOK = { "Math rock": "Breaks", Rock: "Breaks", Funk: "Breaks", "One drop": "Half-time", Disco: "House", Trap: "Half-time", Swing: "Downtempo",
                      Train: "Downtempo", "New Orleans": "Downtempo" };
  const PULSE_LOOK = { Roll: "Arp 16ths", "Alternating roll": "Arp 16ths" };
  const MEL_LOOK = { "Electric guitar": "Guitar", Fiddle: "Strings", Mandolin: "Guitar", Banjo: "Pluck", "Acoustic guitar": "Guitar", Dobro: "Harp",
                     Harmonica: "Flute", Clarinet: "Flute", Trumpet: "Brass", Trombone: "Brass" };
  const PAD_LOOK = { Strings: "Choir", Keys: "Glass", Piano: "Warm", Guitar: "Stabs", "Electric guitar": "Stabs", Brass: "Organ", "Synth stab": "Stabs",
                     "Acoustic guitar": "Stabs", Mandolin: "Stabs", Banjo: "Stabs" };
  const voice = (k) => {
    if (k === "drums") return B.drums === "Off" ? null : DRUM_LOOK[B.drums] || B.drums;
    if (k === "pulse") return B.pulse === "Off" ? null : PULSE_LOOK[B.pulse] || B.pulse;
    if (k === "pad") return raw("pad") && (B.chords !== "Held" ? "Stabs" : PAD_LOOK[raw("pad")] || raw("pad"));
    if (k === "bass") return raw("bass") && (raw("bass") === "Acid" ? "Acid" : B.bass === "Held" ? raw("bass") :
      ["Rolling", "Eighths", "Octaves", "Arpeggio", "Walking"].includes(B.bass) ? "Rolling" : "Offbeat");
    if (k === "melody") return raw(k) && (MEL_LOOK[raw(k)] || raw(k));
    return raw(k);
  };
  const bpmNow = 50 + 100 * sh.tempo;
  return {
    bright: sh.bright, space: sh.space, echo: sh.echo, motion: sh.motion, drive: sh.drive, pump: sh.pump,
    notes: sh.notes, beat: 60 / bpmNow, echoS: 0.75 * 60 / bpmNow,
    pad: voice("pad"), bass: voice("bass"), melody: voice("melody"), texture: voice("texture"),
    pulse: voice("pulse"), drums: voice("drums"),
    level: Object.fromEntries(Object.entries(L).map(([k, v]) => [k, voice(k) == null ? 0 : v.level])),
  };
}
// a pitch's colour, more vivid and glowing with Brightness
const vcol = (cents, a = 1) => {
  const b = status ? status.state.shape.bright : 0.5;
  return `hsl(${hue(cents).toFixed(1)} ${55 + 40 * b}% ${48 + 22 * b}% / ${a})`;
};

function posOf(e) {
  const g = wheelGeo;
  if (!g) return null;
  if (e.slot === 0) return { x: g.c, y: g.c, d: 26 * g.u, a: 0 };
  const b = g.beads[`${e.slot}|${e.pitch}`];
  const a = g.angle(e.at);
  if (b) return { ...b, a };
  const [num, den] = String(e.pitch).split("/").map(Number);
  const [x, y] = g.at(a, den ? g.rad(Math.log2(num * den)) : g.R);
  return { x, y, d: 6, a };
}

function voiceOf(layer) { return status ? status.state.layers[layer].voice : ""; }
function renderLines() {
  if (!wheelVisible()) return;
  const line = (id, label, layer, e) => {
    const box = $(id);
    if (!box) return;
    if (!e || heardNow() - e.t > 8) { box.innerHTML = ""; return; }
    const col = pcol(e.at, 70, 90);
    box.innerHTML = `<span class="k">${label} · ${esc(voiceOf(layer))}:</span> <b style="color:${col}">${esc(e.name || "")}</b> ${esc(e.pitch)}`;
  };
  line("sMel", "Melody", "melody", lastNote.melody);
  line("sBass", "Bass line", "bass", lastNote.bass);
  line("sArp", "Arpeggio", "pulse", lastNote.arp);
}
function noteName(e) {
  const sc = status && status.explain.scale;
  return sc ? sc.names[(KEY_PC[status.state.key] + e.slot) % 12] : "";
}

/* ---------- events become effects ---------- */
function spawn(e, ghost = 0) {
  const t0 = e.t, L = look();
  if (e.kind === "step") { lastStep = e; return; }
  if (e.kind === "chord") { heardChord = { ...e }; renderProgStrips(); if (status && wheelVisible()) renderCorners(status); return; }
  if (e.kind === "bassheld") { heldBass = { ...e }; return; }
  if (e.kind === "drum") { drumHit(e, L); return; }
  if (e.kind === "stab") { fx.push({ type: "stab", t0, dur: 0.35, v: e.v }); return; }
  const p = posOf(e);
  if (!p) return;
  const a = ghost ? Math.pow(L.echo, ghost) * 0.9 : 1;  // echoes fade
  const base = { t0, ...p, cents: e.at, alpha: a, ghost };
  if (e.kind === "melody") {
    const voice = L.melody || "Bell";
    fx.push({ type: "mel", voice, dur: Math.min(4, Math.max(0.6, e.dur)) * (ghost ? 0.6 : 1), name: noteName(e), ...base,
              from: (voice === "Lead" || voice === "Acid") && prevLead && !ghost ? prevLead : null });
    if (!ghost) {
      if (voice === "Lead" || voice === "Acid") prevLead = { x: p.x, y: p.y };
      lastNote.melody = { ...e, name: noteName(e) };
    }
  } else if (e.kind === "arp") {
    fx.push({ type: "arp", dur: 0.45, from: !ghost ? prevArp : null, ...base });
    if (!ghost) { prevArp = { x: p.x, y: p.y }; lastNote.arp = { ...e, name: noteName(e) }; }
  } else if (e.kind === "bass") {
    fx.push({ type: "bass", voice: L.bass, dur: Math.max(0.3, e.dur * 1.6), v: e.v, ...base });
    if (!ghost) lastNote.bass = { ...e, name: noteName(e) };
  } else if (e.kind === "glint") {
    const g = wheelGeo, [x, y] = g.at(g.angle(e.at), g.R * (0.86 + 0.1 * Math.random()));
    fx.push({ type: "glint", dur: 0.8, ...base, x, y, spin: Math.random() * 6 });
  }
  // echoes: the same note again at the echo's delay, fainter each time
  if (!ghost && L.echo > 0.05 && ["melody", "arp", "glint"].includes(e.kind)) {
    for (let n = 1; n <= 3; n++) queue.push({ ...e, t: e.t + n * L.echoS, ghost: n });
    queue.sort((x, y) => x.t - y.t);
  }
  if (!ghost) renderLines();
}

function drumHit(e, L) {
  const lane = LANE_OF[e.part] || "rim";
  laneHits[`${lane}|${e.k}`] = { t: e.t, v: e.v };
  if (e.part === "kick") kickAt = e.t;
  if (e.part === "heart") heartAt = e.t;
  const g = wheelGeo;
  if (!g || !g.lanes) return;
  const l = g.lanes.find((x) => x.part === lane);
  const a = e.k / barSteps() * 2 * Math.PI;
  const style = L.drums || "Pulse";
  const n = Math.round((SPARKS[e.part] || 6) * e.v * (style === "Pulse" ? 0.3 : style === "Half-time" ? 0.6 : 1));
  for (let i = 0; i < n; i++) {
    const out = Math.random() < (lane === "kick" ? 0.5 : 0.75) ? 1 : -1;  // mostly outward; kicks also inward
    const sp = (lane === "hat" ? 90 : 60) + Math.random() * 120;
    const da = (Math.random() - 0.5) * (lane === "snare" ? 0.5 : 0.25);
    sparks.push({ t0: e.t, life: (style === "Downtempo" ? 0.9 : style === "Half-time" ? 1.1 : 0.55) * (0.6 + 0.6 * Math.random()),
                  a: a + da, r: (l.r0 + l.r1) / 2, vr: out * sp, va: (Math.random() - 0.5) * 0.6, col: l.col, style,
                  size: (lane === "kick" ? 4.5 : lane === "hat" ? 2.4 : 3.3) * (0.7 + 0.6 * Math.random()) });
  }
  if (sparks.length > 900) sparks.splice(0, sparks.length - 900);
  if (lane === "kick" || lane === "snare") fx.push({ type: "inward", t0: e.t, dur: 0.55, lane, v: e.v });
}

/* ---------- drawing helpers ---------- */
function glyph(ctx, shape, x, y, s, rot = 0) {
  ctx.beginPath();
  const pt = (r, a) => [x + r * Math.sin(a + rot), y - r * Math.cos(a + rot)];
  if (shape === "diamond") { for (let i = 0; i < 4; i++) ctx[i ? "lineTo" : "moveTo"](...pt(s, i * Math.PI / 2)); }
  else if (shape === "square") { for (let i = 0; i < 4; i++) ctx[i ? "lineTo" : "moveTo"](...pt(s * 1.15, Math.PI / 4 + i * Math.PI / 2)); }
  else if (shape === "triangle") { for (let i = 0; i < 3; i++) ctx[i ? "lineTo" : "moveTo"](...pt(s, i * 2 * Math.PI / 3)); }
  else if (shape === "star") { for (let i = 0; i < 8; i++) ctx[i ? "lineTo" : "moveTo"](...pt(i % 2 ? s * 0.35 : s, i * Math.PI / 4)); }
  else if (shape === "round") { ctx.roundRect(x - s, y - s, 2 * s, 2 * s, s * 0.45); }
  ctx.closePath();
}
function polygonPath(ctx, pts, wobble = 0, t = 0) {
  ctx.beginPath();
  if (!wobble || pts.length < 2) { pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y))); ctx.closePath(); return; }
  // edges that ripple (Choir): points along each edge, pushed out and in
  pts.forEach((p, i) => {
    const q = pts[(i + 1) % pts.length], len = Math.hypot(q.x - p.x, q.y - p.y), nx = -(q.y - p.y) / len, ny = (q.x - p.x) / len;
    for (let s = 0; s <= 12; s++) {
      const f = s / 12, w = wobble * Math.sin(f * Math.PI) * Math.sin(f * 9 + t * 3 + i);
      const x = p.x + (q.x - p.x) * f + nx * w, y = p.y + (q.y - p.y) * f + ny * w;
      (i === 0 && s === 0) ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
  });
  ctx.closePath();
}
function chordPoints() {
  const g = wheelGeo;
  if (!heardChord || !g) return null;
  const seen = new Set(), pts = [];
  for (const n of heardChord.notes) {
    const key = `${n.slot}|${n.pitch}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const p = posOf(n);
    if (p) pts.push({ ...p, cents: n.at, root: n.slot === heardChord.root });
  }
  return pts.sort((p, q) => p.a - q.a);
}

/* ---------- the steady layer: the band, the chord, the held bass ---------- */
function drawSteady(now, L) {
  const g = wheelGeo, ctx = g.steady, c = g.c, R = g.R;
  ctx.clearRect(0, 0, g.size, g.size);
  const beat = L.beat, step = beat / 4, n = barSteps(), bar = step * n;
  const kickEnv = Math.exp(-(now - kickAt) / (beat * 0.3));
  // the band: a lane per drum, each hit lit at its step and fading over the bar
  for (const l of g.lanes) {
    for (let k = 0; k < n; k++) {
      const h = laneHits[`${l.part}|${k}`];
      if (!h) continue;
      const age = now - h.t;
      if (age < 0 || age > bar * 1.02) continue;
      const a0 = (k - 0.44) / n * 2 * Math.PI - Math.PI / 2, a1 = (k + 0.44) / n * 2 * Math.PI - Math.PI / 2;
      ctx.strokeStyle = l.col;
      ctx.globalAlpha = (0.3 + 0.7 * Math.max(0, 1 - age / (step * 3))) * (0.45 + 0.55 * h.v);
      ctx.lineWidth = l.r1 - l.r0;
      ctx.shadowColor = l.col; ctx.shadowBlur = age < step * 2 ? 12 * L.bright : 0;
      ctx.beginPath(); ctx.arc(c, c, (l.r0 + l.r1) / 2, a0, a1); ctx.stroke();
    }
  }
  ctx.shadowBlur = 0;
  if (L.drums && kickEnv > 0.02) {  // a kick lights the whole band
    ctx.globalAlpha = 0.6 * kickEnv; ctx.strokeStyle = "hsl(38 92% 58%)"; ctx.lineWidth = 36 * g.u;
    ctx.beginPath(); ctx.arc(c, c, R + 61 * g.u, 0, 2 * Math.PI); ctx.stroke();
  }
  if (status.playing && now - lastStep.t < 1) {  // the playhead
    const pos = lastStep.k + Math.min(1, (now - lastStep.t) / step);
    const a = pos / n * 2 * Math.PI, [x0, y0] = g.at(a, R + 40 * g.u), [x1, y1] = g.at(a, R + 80 * g.u);
    ctx.globalAlpha = 0.9; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  }
  ctx.globalAlpha = 1;
  // a held bass: a broad glow from the middle toward its root (and fifth)
  if (heldBass && now >= heldBass.t && now < heldBass.t + heldBass.dur + 1) {
    const fade = Math.min(1, (now - heldBass.t) / 1.5) * Math.min(1, (heldBass.t + heldBass.dur + 1 - now));
    const wedges = [heldBass.at].concat(heldBass.voice === "Fifths" ? [heldBass.at + 702] : []);
    for (const cents of wedges) {
      const a = g.angle(cents) - Math.PI / 2, w = 0.32;
      const grad = ctx.createRadialGradient(c, c, 20, c, c, R * 0.75);
      grad.addColorStop(0, vcol(cents, 0.32 * fade * (0.5 + L.level.bass)));
      grad.addColorStop(1, vcol(cents, 0));
      ctx.fillStyle = grad;
      ctx.beginPath(); ctx.moveTo(c, c); ctx.arc(c, c, R * 0.75, a - w, a + w); ctx.closePath(); ctx.fill();
    }
  }
  if (L.pulse === "Heartbeat" && status.playing) {
    const h = Math.exp(-(now - heartAt) / 0.18);
    if (h > 0.02) {
      const grad = ctx.createRadialGradient(c, c, 20, c, c, 90);
      grad.addColorStop(0, `hsl(350 85% 60% / ${0.45 * h})`); grad.addColorStop(1, "hsl(350 85% 60% / 0)");
      ctx.fillStyle = grad; ctx.beginPath(); ctx.arc(c, c, 90, 0, 2 * Math.PI); ctx.fill();
    }
  }
  drawChord(ctx, now, L);
}

function drawChord(ctx, now, L) {
  const pts = chordPoints();
  // A small chord size can leave the chord part silent for a bar.
  // A later stab must not light the polygon from an earlier chord.
  if (!pts?.length || !status.playing) { wheelGeo.chordPts = null; return; }
  const g = wheelGeo, c = g.c, t = now;
  const rootP = pts.find((p) => p.root) || pts[0];
  const rc = rootP.cents;
  const scaled = pts;  // exactly on the beads: the wheel's geometry never moves
  const pad = L.pad;
  ctx.save();
  if (pad === "Warm") {  // a soft glowing fill
    const grad = ctx.createRadialGradient(c, c, 10, c, c, g.R * 0.9);
    grad.addColorStop(0, "hsl(30 90% 60% / .28)"); grad.addColorStop(1, vcol(rc, 0.12));
    ctx.fillStyle = grad; ctx.shadowColor = vcol(rc, 0.6); ctx.shadowBlur = 30 * L.bright;
    polygonPath(ctx, scaled); ctx.fill();
  } else if (pad === "Glass") {  // thin outlines, split like light through glass
    ctx.globalCompositeOperation = "lighter"; ctx.lineWidth = 1.2;
    [[-2, "#7fe3f0"], [0, "#ffffff"], [2, "#ff9ad5"]].forEach(([o, col]) => {
      ctx.strokeStyle = col; ctx.globalAlpha = 0.55;
      polygonPath(ctx, scaled.map((p) => ({ x: p.x + o, y: p.y - o }))); ctx.stroke();
    });
    ctx.globalAlpha = 0.05; ctx.fillStyle = "#ffffff"; polygonPath(ctx, scaled); ctx.fill();
  } else if (pad === "Choir") {  // edges that ripple
    ctx.fillStyle = "hsl(270 70% 70% / .12)"; ctx.strokeStyle = "hsl(270 80% 80% / .7)"; ctx.lineWidth = 1.5;
    polygonPath(ctx, scaled, 4 + 8 * L.motion, t); ctx.fill(); ctx.stroke();
  } else if (pad === "Organ") {  // nested outlines, like drawbars
    const cx = scaled.reduce((s, p) => s + p.x, 0) / scaled.length, cy = scaled.reduce((s, p) => s + p.y, 0) / scaled.length;
    [0.7, 0.85, 1, 1.12].forEach((k, i) => {
      ctx.strokeStyle = vcol(rc, 0.25 + 0.15 * i); ctx.lineWidth = 1.5;
      polygonPath(ctx, scaled.map((p) => ({ x: cx + (p.x - cx) * k, y: cy + (p.y - cy) * k }))); ctx.stroke();
    });
  } else if (pad === "Air") {  // faint, dashed, with motes drifting along the edges
    ctx.setLineDash([3, 6]); ctx.strokeStyle = "rgba(255,255,255,.35)"; ctx.lineWidth = 1;
    polygonPath(ctx, scaled); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = "rgba(255,255,255,.6)";
    scaled.forEach((p, i) => {
      const q = scaled[(i + 1) % scaled.length];
      for (let m = 0; m < 3; m++) {
        const f = ((t * (0.08 + 0.2 * L.motion) + m / 3 + i * 0.37) % 1);
        ctx.beginPath(); ctx.arc(p.x + (q.x - p.x) * f, p.y + (q.y - p.y) * f, 1.6, 0, 2 * Math.PI); ctx.fill();
      }
    });
  } else if (pad === "Supersaw") {  // several slightly turned copies, glowing
    ctx.globalCompositeOperation = "lighter";
    const spread = 0.015 + 0.05 * L.motion;
    for (let i = -2; i <= 2; i++) {
      const rot = i * spread + 0.01 * Math.sin(t * 2 + i);
      const cs = Math.cos(rot), sn = Math.sin(rot);
      ctx.strokeStyle = vcol(rc + i * 40, 0.45); ctx.lineWidth = 1.6; ctx.shadowColor = vcol(rc, 0.8); ctx.shadowBlur = 10 * L.bright;
      polygonPath(ctx, scaled.map((p) => ({ x: c + (p.x - c) * cs - (p.y - c) * sn, y: c + (p.x - c) * sn + (p.y - c) * cs }))); ctx.stroke();
    }
    ctx.globalAlpha = 0.08; ctx.fillStyle = vcol(rc); polygonPath(ctx, scaled); ctx.fill();
  } else if (pad === "Stabs") {  // only an outline; each hit flashes it
    ctx.strokeStyle = "rgba(255,255,255,.25)"; ctx.lineWidth = 1; polygonPath(ctx, scaled); ctx.stroke();
  } else {
    ctx.setLineDash([6, 4]); ctx.strokeStyle = "rgba(255,255,255,.4)"; ctx.lineWidth = 1.5;
    polygonPath(ctx, scaled); ctx.stroke();
  }
  ctx.restore();
  // white halos on the chord's pitches; the root's is thickest
  ctx.save();
  for (const p of scaled) {
    ctx.strokeStyle = "#ffffff"; ctx.globalAlpha = 0.65 + 0.25 * Math.sin(t * 2.6); ctx.lineWidth = p.root ? 4 : 2.2;
    ctx.beginPath(); ctx.arc(p.x, p.y, (p.d || 8) + 6, 0, 2 * Math.PI); ctx.stroke();
    ctx.strokeStyle = vcol(p.cents, 0.8); ctx.globalAlpha = 1; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(p.x, p.y, (p.d || 8) + 10, 0, 2 * Math.PI); ctx.stroke();
  }
  ctx.restore();
  wheelGeo.chordPts = scaled;
}

/* ---------- the trail layer: notes, sparks, echoes; Space sets how long they linger ---------- */
function drawTrail(now, L, dt) {
  const g = wheelGeo, ctx = g.trail, c = g.c, R = g.R;
  // fade what is there: a long fade (smears) with much reverb, a quick one without
  const keep = Math.pow(0.35 + 0.6 * L.space, dt * 60);
  ctx.save(); ctx.globalCompositeOperation = "destination-out"; ctx.fillStyle = `rgba(0,0,0,${1 - keep})`;
  ctx.fillRect(0, 0, g.size, g.size); ctx.restore();
  const glow = 4 + 22 * L.bright;
  // drum sparks
  for (let i = sparks.length - 1; i >= 0; i--) {
    const s = sparks[i], age = now - s.t0;
    if (age < 0) continue;
    if (age > s.life) { sparks.splice(i, 1); continue; }
    const q = 1 - age / s.life, r = s.r + s.vr * age, a = s.a + s.va * age;
    const [x, y] = g.at(a, r);
    ctx.globalAlpha = q * (0.5 + 0.5 * L.level.drums);
    ctx.fillStyle = ctx.strokeStyle = s.col;
    if (s.style === "Techno") {  // sharp streaks
      const [x0, y0] = g.at(a, r - s.vr * 0.04);
      ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x, y); ctx.stroke();
    } else if (s.style === "Breaks") {  // jittery squares
      const j = 2.5 * Math.random();
      ctx.fillRect(x - s.size + j, y - s.size - j, s.size * 2, s.size * 2);
    } else if (s.style === "Half-time") {  // big slow rings
      ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(x, y, s.size * 2.5 * (2 - q), 0, 2 * Math.PI); ctx.stroke();
    } else if (s.style === "Downtempo") {  // soft blurs
      ctx.shadowColor = s.col; ctx.shadowBlur = 8; ctx.beginPath(); ctx.arc(x, y, s.size * 1.6, 0, 2 * Math.PI); ctx.fill(); ctx.shadowBlur = 0;
    } else {  // round dots
      ctx.beginPath(); ctx.arc(x, y, s.size, 0, 2 * Math.PI); ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
  for (let i = fx.length - 1; i >= 0; i--) {
    const f = fx[i], p = (now - f.t0) / f.dur;
    if (p >= 1) { fx.splice(i, 1); continue; }
    if (p < 0) continue;
    const q = 1 - p, al = f.alpha ?? 1, v = f.v ?? 1;
    ctx.save();
    const col = f.cents != null ? vcol(f.cents) : "#fff";
    ctx.shadowColor = col; ctx.shadowBlur = glow;
    switch (f.type) {
      case "inward": {  // a kick or snare sends a faint ring in from the band
        const l = g.lanes.find((x) => x.part === f.lane);
        ctx.strokeStyle = l.col; ctx.globalAlpha = 0.18 * q * v; ctx.lineWidth = 2; ctx.shadowBlur = 0;
        ctx.beginPath(); ctx.arc(c, c, Math.max(30, l.r0 - (l.r0 - R * 0.5) * p), 0, 2 * Math.PI); ctx.stroke();
        break;
      }
      case "mel": melodyFx(ctx, f, p, q, al, col, L); break;
      case "arp": {
        ctx.globalAlpha = al * q; ctx.fillStyle = col;
        if (f.from) {  // an arc hopping from the previous arpeggio note
          ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.globalAlpha = al * q * 0.6;
          const mx = (f.from.x + f.x) / 2 + (c - (f.from.x + f.x) / 2) * 0.25, my = (f.from.y + f.y) / 2 + (c - (f.from.y + f.y) / 2) * 0.25;
          ctx.beginPath(); ctx.moveTo(f.from.x, f.from.y); ctx.quadraticCurveTo(mx, my, f.x, f.y); ctx.stroke();
          ctx.globalAlpha = al * q;
        }
        glyph(ctx, "triangle", f.x, f.y, (L.pulse === "Arp 16ths" ? 5 : 7) + 3 * q, p * 2); ctx.fill();
        break;
      }
      case "bass": bassFx(ctx, f, p, q, al, col, L); break;
      case "glint":
        ctx.globalAlpha = al * q; ctx.fillStyle = "#ffffff"; ctx.shadowColor = col;
        glyph(ctx, "star", f.x, f.y, 3 + 7 * Math.sin(Math.PI * Math.min(1, p * 1.3)), f.spin + p * 2); ctx.fill();
        break;
      case "stab":
        if (g.chordPts && g.chordPts.length > 2) {
          ctx.fillStyle = "#ffffff"; ctx.globalAlpha = 0.3 * q * v; ctx.shadowBlur = 0;
          polygonPath(ctx, g.chordPts); ctx.fill();
          ctx.strokeStyle = "#ffffff"; ctx.globalAlpha = 0.8 * q * v; ctx.lineWidth = 2.5; ctx.stroke();
        }
        break;
    }
    ctx.restore();
  }
  // drive: grit and colour-split specks over the wheel
  if (L.drive > 0.15 && status.playing) {
    const n = Math.round(L.drive * 14);
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 2 * Math.PI, r = Math.random() * (R + 30), [x, y] = g.at(a, r);
      ctx.fillStyle = Math.random() < 0.5 ? "rgba(255,80,80,.5)" : "rgba(80,220,255,.5)";
      ctx.fillRect(x, y, 1 + 2 * L.drive, 1);
    }
  }
}

function melodyFx(ctx, f, p, q, al, col, L) {
  const { x, y } = f, d = Math.max(6, f.d);
  switch (f.voice) {
    case "Bell":  // rings expanding slowly, like a bell's partials
      ctx.strokeStyle = col; ctx.lineWidth = 2;
      for (let r = 0; r < 3; r++) {
        const pp = Math.max(0, p - r * 0.12);
        ctx.globalAlpha = al * (1 - pp) * 0.8;
        ctx.beginPath(); ctx.arc(x, y, d + 4 + 46 * pp, 0, 2 * Math.PI); ctx.stroke();
      }
      ctx.globalAlpha = al * q; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, d * 0.7, 0, 2 * Math.PI); ctx.fill();
      break;
    case "Pluck": {  // a burst of rays, and a short string vibrating through the note
      ctx.strokeStyle = col; ctx.lineWidth = 1.6; ctx.globalAlpha = al * q;
      const len = 8 + 22 * Math.sqrt(p);
      for (let i = 0; i < 6; i++) {
        const a = i * Math.PI / 3 + 0.3;
        ctx.beginPath(); ctx.moveTo(x + 4 * Math.cos(a), y + 4 * Math.sin(a)); ctx.lineTo(x + len * Math.cos(a), y + len * Math.sin(a)); ctx.stroke();
      }
      ctx.beginPath();
      for (let s = -20; s <= 20; s += 2) ctx[s === -20 ? "moveTo" : "lineTo"](x + s, y + 5 * q * Math.sin(s * 0.5 + p * 60) * Math.cos(s / 20 * Math.PI / 2));
      ctx.stroke();
      break;
    }
    case "Kalimba":  // a bright pop and a quick ring
      ctx.globalAlpha = al * Math.max(0, 1 - p * 3); ctx.fillStyle = "#ffffff";
      ctx.beginPath(); ctx.arc(x, y, d + 6, 0, 2 * Math.PI); ctx.fill();
      ctx.globalAlpha = al * q; ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, d, 0, 2 * Math.PI); ctx.fill();
      ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(x, y, d + 22 * Math.min(1, p * 2), 0, 2 * Math.PI); ctx.stroke();
      break;
    case "Flute": {  // a soft glow that breathes with the vibrato
      const r = d + 10 + 4 * Math.sin(p * f.dur * 2 * Math.PI * 5) * Math.min(1, p * 3);
      const grad = ctx.createRadialGradient(x, y, 0, x, y, r + 14);
      grad.addColorStop(0, col); grad.addColorStop(1, "transparent");
      ctx.globalAlpha = al * Math.min(1, q * 1.5) * 0.85; ctx.fillStyle = grad; ctx.shadowBlur = 0;
      ctx.beginPath(); ctx.arc(x, y, r + 14, 0, 2 * Math.PI); ctx.fill();
      break;
    }
    case "Felt":  // a soft square, slowly fading
      ctx.globalAlpha = al * q * 0.85; ctx.fillStyle = col; ctx.shadowBlur = 0;
      glyph(ctx, "round", x, y, d + 3); ctx.fill();
      break;
    case "Lead": {  // a diamond with a comet tail from the last note
      if (f.from) {
        const grad = ctx.createLinearGradient(f.from.x, f.from.y, x, y);
        grad.addColorStop(0, "transparent"); grad.addColorStop(1, col);
        ctx.strokeStyle = grad; ctx.globalAlpha = al * q; ctx.lineWidth = 5 * q + 1;
        ctx.beginPath(); ctx.moveTo(f.from.x, f.from.y); ctx.lineTo(x, y); ctx.stroke();
      }
      ctx.globalAlpha = al * Math.min(1, q * 2); ctx.fillStyle = col;
      glyph(ctx, "diamond", x, y, 12 + 2 * Math.sin(p * 40)); ctx.fill();
      break;
    }
    case "Synth pluck": {  // shards flying a little way out and shrinking
      ctx.globalAlpha = al * q; ctx.fillStyle = col;
      for (let i = 0; i < 3; i++) {
        const a = f.a + (i - 1) * 0.5, r = 6 + 26 * p;
        glyph(ctx, "triangle", x + r * Math.sin(a), y - r * Math.cos(a), 7 * q + 2, a + p * 3); ctx.fill();
      }
      break;
    }
    case "E. piano": {  // a soft glow with a shimmer
      const r = d + 8 + 3 * Math.sin(p * f.dur * 2 * Math.PI * 4.5);
      ctx.globalAlpha = al * q * 0.8; ctx.fillStyle = col;
      ctx.beginPath(); ctx.arc(x, y, r, 0, 2 * Math.PI); ctx.fill();
      ctx.globalAlpha = al * q; ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(x, y, r + 5, 0, 2 * Math.PI); ctx.stroke();
      break;
    }
    case "Vibes":  // rings pulsing with the motor's tremolo
      ctx.strokeStyle = col; ctx.lineWidth = 2.5;
      ctx.globalAlpha = al * q * (0.55 + 0.45 * Math.sin(p * f.dur * 2 * Math.PI * 5.5));
      for (let r = 0; r < 2; r++) { ctx.beginPath(); ctx.arc(x, y, d + 6 + 10 * r + 8 * p, 0, 2 * Math.PI); ctx.stroke(); }
      break;
    case "Strings": {  // a bowed arc along the circle, swelling
      const g = wheelGeo, r = Math.hypot(x - g.c, y - g.c), a = Math.atan2(y - g.c, x - g.c);
      ctx.strokeStyle = col; ctx.globalAlpha = al * Math.min(1, p * 5) * Math.min(1, q * 3); ctx.lineWidth = 4 + 6 * Math.sin(Math.PI * p);
      ctx.lineCap = "round"; ctx.beginPath(); ctx.arc(g.c, g.c, r, a - 0.16, a + 0.16); ctx.stroke();
      break;
    }
    case "Chip": {  // pixel blocks, no glow
      ctx.shadowBlur = 0; ctx.fillStyle = col; ctx.globalAlpha = al * (q > 0.15 ? 1 : q * 6);
      const s = 5, on = Math.floor(p * 8) % 2 === 0;
      for (const [dx, dy] of [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]]) if (on || dx === 0 || dy === 0) ctx.fillRect(x + dx * s * 1.2 - s / 2, y + dy * s * 1.2 - s / 2, s, s);
      break;
    }
    case "Brass": {  // a fan flaring outward
      ctx.fillStyle = col; ctx.globalAlpha = al * q * 0.85;
      const a = f.a, w = 0.25 + 0.4 * Math.min(1, p * 3), r = 10 + 26 * Math.min(1, p * 2);
      ctx.beginPath(); ctx.moveTo(x, y);
      ctx.lineTo(x + r * Math.sin(a - w), y - r * Math.cos(a - w)); ctx.lineTo(x + r * Math.sin(a + w), y - r * Math.cos(a + w));
      ctx.closePath(); ctx.fill();
      break;
    }
    case "Sync lead": {  // a jagged ring
      ctx.strokeStyle = col; ctx.globalAlpha = al * q; ctx.lineWidth = 2;
      ctx.beginPath();
      for (let i = 0; i <= 24; i++) {
        const a = i / 24 * 2 * Math.PI, r = d + 8 + 14 * p + (i % 2 ? 6 : -2) * q;
        ctx[i ? "lineTo" : "moveTo"](x + r * Math.cos(a), y + r * Math.sin(a));
      }
      ctx.stroke();
      break;
    }
    case "Saw stack":  // three diamonds stacked out from the note
      ctx.fillStyle = col;
      for (let i = 0; i < 3; i++) {
        const r = i * (8 + 6 * p);
        ctx.globalAlpha = al * q * (1 - i * 0.25);
        glyph(ctx, "diamond", x + r * Math.sin(f.a), y - r * Math.cos(f.a), 10 - i * 2); ctx.fill();
      }
      break;
    case "Acid": {  // a zigzag that comes from the last note, as the bass's comes from the middle
      const from = f.from || { x: x - 30, y }, len = Math.max(1, Math.hypot(x - from.x, y - from.y)), n = 12, amp = 9 * q;
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.globalAlpha = al * q;
      ctx.beginPath(); ctx.moveTo(from.x, from.y);
      for (let i = 1; i <= n; i++) {
        const fr = i / n, z = (i % 2 ? 1 : -1) * amp * Math.sin(fr * Math.PI);
        ctx.lineTo(from.x + (x - from.x) * fr - (y - from.y) / len * z, from.y + (y - from.y) * fr + (x - from.x) / len * z);
      }
      ctx.stroke();
      ctx.globalAlpha = al * Math.min(1, q * 2); ctx.fillStyle = col; glyph(ctx, "square", x, y, 7 + 6 * q); ctx.fill();
      break;
    }
    case "Marimba": {  // a wooden bar that bounces
      const b = 6 * Math.abs(Math.sin(p * Math.PI * 3)) * q;
      ctx.fillStyle = col; ctx.globalAlpha = al * q; ctx.shadowBlur = 0;
      ctx.beginPath(); ctx.roundRect(x - 14, y - 4 - b, 28, 8, 4); ctx.fill();
      break;
    }
    case "Steel drum":  // a shimmering oval
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.globalAlpha = al * q * (0.7 + 0.3 * Math.sin(p * 40));
      ctx.beginPath(); ctx.ellipse(x, y, d + 12 + 10 * p, (d + 12 + 10 * p) * 0.6, f.a, 0, 2 * Math.PI); ctx.stroke();
      break;
    case "Harp":  // strings vibrating
      ctx.strokeStyle = col; ctx.lineWidth = 1.5; ctx.globalAlpha = al * q;
      for (let i = -2; i <= 2; i++) {
        ctx.beginPath();
        for (let s = -16; s <= 16; s += 2) ctx[s === -16 ? "moveTo" : "lineTo"](x + i * 6 + 3 * q * Math.sin(s * 0.6 + p * 50 + i), y + s);
        ctx.stroke();
      }
      break;
    case "Voice": {  // an open mouth: an O that opens with the vowel
      const open = 0.4 + 0.6 * Math.min(1, p * 1.8);
      ctx.strokeStyle = col; ctx.lineWidth = 3; ctx.globalAlpha = al * Math.min(1, q * 2);
      ctx.beginPath(); ctx.ellipse(x, y, (d + 8) * (1 + 0.05 * Math.sin(p * 30)), (d + 8) * open, 0, 0, 2 * Math.PI); ctx.stroke();
      break;
    }
    case "Organ lead":  // drawbars
      ctx.fillStyle = col; ctx.globalAlpha = al * q; ctx.shadowBlur = 0;
      [0.9, 0.6, 1, 0.5, 0.75].forEach((h, i) => ctx.fillRect(x - 13 + i * 6, y + 10 - 22 * h * (0.8 + 0.2 * Math.sin(p * 40 + i)), 4, 22 * h));
      break;
    case "Guitar": {  // a plucked string across the note
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.globalAlpha = al * q;
      const ta = f.a + Math.PI / 2;
      ctx.beginPath();
      for (let s = -22; s <= 22; s += 2) {
        const w = 6 * q * Math.sin(s * 0.3 + p * 70) * Math.cos(s / 22 * Math.PI / 2);
        ctx[s === -22 ? "moveTo" : "lineTo"](x + s * Math.sin(ta) + w * Math.sin(f.a), y - s * Math.cos(ta) - w * Math.cos(f.a));
      }
      ctx.stroke();
      ctx.fillStyle = col; ctx.beginPath(); ctx.arc(x, y, 4, 0, 2 * Math.PI); ctx.fill();
      break;
    }
    default:
      ctx.globalAlpha = al * q; ctx.fillStyle = col; glyph(ctx, "diamond", x, y, 11); ctx.fill();
  }
  if (!f.ghost && f.name && p < 0.6) {  // the note's name, for the melody
    ctx.globalAlpha = al * Math.min(1, (0.6 - p) * 4); ctx.fillStyle = col; ctx.shadowBlur = 0;
    ctx.font = "600 12px system-ui, sans-serif"; ctx.textAlign = "center";
    ctx.fillText(f.name, x, y - d - 16);
  }
}

function bassFx(ctx, f, p, q, al, col, L) {
  const g = wheelGeo, c = g.c, { x, y } = f;
  if (f.voice === "Acid") {  // a squelching zigzag from the middle, bigger on accents
    const amp = (4 + 10 * f.v) * q, n = 14;
    ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.globalAlpha = al * q;
    ctx.beginPath(); ctx.moveTo(c, c);
    const len = Math.hypot(x - c, y - c), nx = -(y - c) / len, ny = (x - c) / len;
    for (let i = 1; i <= n; i++) {
      const fr = i / n, z = (i % 2 ? 1 : -1) * amp * Math.sin(fr * Math.PI);
      ctx.lineTo(c + (x - c) * fr + nx * z, c + (y - c) * fr + ny * z);
    }
    ctx.stroke();
    ctx.fillStyle = col; glyph(ctx, "square", x, y, 6 + 6 * f.v * q); ctx.fill();
    return;
  }
  // Offbeat and Rolling: a square that pops, and a short line toward the middle
  const s = (f.voice === "Rolling" ? 6 : 9) + 6 * Math.max(0, 1 - p * 5);
  ctx.globalAlpha = al * Math.min(1, q * 2); ctx.fillStyle = col;
  glyph(ctx, "square", x, y, s, f.voice === "Rolling" ? p * 2 : 0); ctx.fill();
  ctx.strokeStyle = col; ctx.lineWidth = 3 * q; ctx.globalAlpha = al * q * 0.4;
  ctx.beginPath(); ctx.moveTo(c + (x - c) * 0.35, c + (y - c) * 0.35); ctx.lineTo(x, y); ctx.stroke();
}

/* ---------- the field behind the wheel: the atmosphere, moving with Motion ---------- */
let fieldParts = [], fieldKind = null;
function drawField(now, L, dt) {
  const cv = $("field");
  if (!cv) return;
  const ctx = cv.getContext("2d"), W = cv.width / (window.devicePixelRatio || 1), H = cv.height / (window.devicePixelRatio || 1);
  ctx.setTransform(window.devicePixelRatio || 1, 0, 0, window.devicePixelRatio || 1, 0, 0);
  ctx.clearRect(0, 0, W, H);
  const kind = status.playing ? L.texture : null, lvl = L.level.texture, speed = 0.4 + 1.6 * L.motion;
  // the whole stage glows in the colour of the chord's root, brighter with Brightness
  if (status.playing && heardChord && wheelGeo) {
    const root = heardChord.notes.find((n) => n.slot === heardChord.root) || heardChord.notes[0];
    if (root) {
      const { ox, oy } = wheelGeo;
      const grad = ctx.createRadialGradient(ox, oy, wheelGeo.R * 0.2, ox, oy, Math.max(W, H) * 0.75);
      grad.addColorStop(0, vcol(root.at, 0.16 + 0.22 * L.bright));
      grad.addColorStop(1, vcol(root.at, 0));
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);
    }
  }
  if (kind !== fieldKind) { fieldParts = []; fieldKind = kind; }
  if (!kind) return;
  const want = { Wind: 70, Rain: 160, Waves: 0, Vinyl: 40, Stream: 50 }[kind] * (0.4 + lvl);
  const rnd = () => Math.random();
  while (fieldParts.length < want) {
    fieldParts.push({ x: rnd() * W, y: rnd() * H, v: 0.5 + rnd(), s: rnd(), born: now });
  }
  fieldParts.length = Math.min(fieldParts.length, Math.ceil(want));
  const a = Math.min(1, 2.5 * (0.25 + 0.5 * L.bright) * (0.4 + lvl));
  ctx.lineCap = "round";
  if (kind === "Wind") {
    const dir = Math.sin(now * 0.05) * 0.6;
    ctx.strokeStyle = `rgba(200,220,255,${0.22 * a})`; ctx.lineWidth = 1.2;
    for (const p of fieldParts) {
      p.x += Math.cos(dir) * 60 * speed * p.v * dt; p.y += Math.sin(dir) * 30 * speed * p.v * dt + Math.sin(now + p.s * 9) * 0.3;
      if (p.x > W + 40) p.x = -40; if (p.x < -40) p.x = W + 40; if (p.y > H) p.y = 0; if (p.y < 0) p.y = H;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x - 30 * p.v * Math.cos(dir), p.y - 30 * p.v * Math.sin(dir)); ctx.stroke();
    }
  } else if (kind === "Rain") {
    ctx.strokeStyle = `rgba(150,200,255,${0.35 * a})`; ctx.lineWidth = 1;
    for (const p of fieldParts) {
      p.y += 260 * p.v * (0.6 + 0.6 * speed) * dt; p.x += 20 * dt;
      if (p.y > H) { p.y = -10; p.x = rnd() * W; }
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x - 2, p.y - 10 * p.v); ctx.stroke();
    }
  } else if (kind === "Waves") {
    for (let i = 0; i < 5; i++) {
      ctx.strokeStyle = `hsla(${195 + i * 8},70%,60%,${(0.1 + 0.05 * i) * a})`; ctx.lineWidth = 2 + i;
      ctx.beginPath();
      for (let x = 0; x <= W; x += 12) {
        const y = H * (0.55 + 0.09 * i) + 18 * Math.sin(x / (140 + 30 * i) + now * 0.5 * speed + i) * (0.6 + Math.sin(now * 0.13 * speed + i));
        x ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
      ctx.stroke();
    }
  } else if (kind === "Vinyl") {  // grooves around the wheel, slowly turning, and crackle
    const g = wheelGeo;
    if (g) {
      const { ox, oy } = g;
      ctx.strokeStyle = `rgba(255,255,255,${0.05 * a})`; ctx.lineWidth = 1;
      for (let r = g.R * 0.3; r < g.R * 1.5; r += 7) {
        const rot = now * 0.3 * speed;
        ctx.beginPath(); ctx.arc(ox, oy, r, rot, rot + Math.PI * 1.7); ctx.stroke();
      }
    }
    ctx.fillStyle = `rgba(255,255,255,${0.7 * a})`;
    for (const p of fieldParts) {
      if (rnd() < 0.08) { p.x = rnd() * W; p.y = rnd() * H; }
      if (rnd() < 0.5) ctx.fillRect(p.x, p.y, 1.5, 1.5);
    }
  } else if (kind === "Stream") {  // bubbles rising
    ctx.strokeStyle = `rgba(160,230,255,${0.3 * a})`; ctx.lineWidth = 1;
    for (const p of fieldParts) {
      p.y -= 40 * p.v * speed * dt; p.x += Math.sin(now * 2 + p.s * 10) * 0.4;
      if (p.y < -10) { p.y = H + 10; p.x = rnd() * W; }
      ctx.beginPath(); ctx.arc(p.x, p.y, 2 + 4 * p.s, 0, 2 * Math.PI); ctx.stroke();
    }
  }
}

/* ---------- art in the wheel's place ---------- */
// art.js has the pictures, and gives them the notes. The wheel goes on behind them. If they cannot be loaded there is no way to them, and if one cannot be drawn
// the wheel comes back
let art = null, gallery, last;  // gallery: art.js; last: the picture seen last
const LAST_KEY = "ambient.picture";
function kept() { try { const name = localStorage.getItem(LAST_KEY); return name !== gallery.UNRAVEL && gallery.studies.includes(name) ? name : null; } catch (e) { return null; } }
async function buildArt() {
  try { gallery = await import("./art.js"); }
  catch (e) {  // Leave a known picture in the address so a reload can try again.
    looked = true; picture = Object.hasOwn(baked.views, linked) ? linked : null;
    $("look").remove(); $("app").classList.remove("waiting");
    if (linked || listening) toast(artFault = "The art could not be loaded, so here is the wheel.");
    if (resting) showCover();
    return;
  }
  memo.score = null;  // the score may have arrived before the gallery
  last = onPhone() ? kept() ?? FIRST : gallery.studies[0];
  art = new gallery.Art($("art"), (name) => { see(null); toast(artFault = `${name} could not be drawn here, so this is the wheel again.`); }, synth.engine);
  for (const [id, label, title] of [["", "Wheel", "The notes, by what they are to the home note"], ["art", "Art", "Pictures that the music draws"]]) {
    const b = chip(id, label, "", () => { if (!id !== !art.study) see(id ? last : null); });
    b.title = title; $("viewChips").append(b);
  }
  const tile = (id, name, by) => {  // (its picture is loaded when it is in sight)
    const b = el("button", "tile", `<img src="${esc(new URL(`share/small/${slug(name)}.jpg`, document.baseURI).href)}" alt="" loading="lazy" width="240" height="210"><b>${esc(name)}</b><span>${esc(by)}</span>`);
    b.dataset.value = id; b.onclick = () => { if ((art.study ?? "") !== id) see(id || null); }; return b;
  };
  $("wall").prepend(tile("", "Wheel", "The notes")); $("artChips").append(...gallery.studies.map((name) => tile(name, name, gallery.artistOf(name)))); $("wallBtn").firstElementChild.textContent = `${gallery.studies.length} pictures`;
  $("app").classList.add("arts");
  $("mixBtn").onclick = () => { $("mix").hidden = !$("mix").hidden; press($("mixBtn"), !$("mix").hidden); };
  if (!listening) buildFill();
  placeMix(); for (const b of $("stepper").querySelectorAll("[data-step]")) b.onclick = () => step(+b.dataset.step);
  $("wallBtn").onclick = $("wallOpen").onclick = () => openSide(side === "wall" ? before : "wall"); $("placardBtn").onclick = () => openSide(side === "about" ? "controls" : "about");
  $("controlsBtn").onclick = () => { openSide("controls"); $("placardBtn").focus({ preventScroll: true }); };
  for (const b of $("artTabs").children) b.onclick = () => { openArt(tabbed = b.value); };
  const info = gallery.studyInfo(gallery.INSTEAD[linked] ?? linked), its = gallery.studies.includes(info?.name) ? info.name : null;  // one that has another name now is still found by its old one
  if (info && gallery.missing(info.name)) toast(`${info.name} needs a graphics card, and this browser has none to use. So this is the wheel.`);
  if (its) { setAsOpened(art, info, gallery.waysOf(its).map(([way]) => way)); followed.then(() => { setTonic(art, info, KEY_PC[status.state.key]); sayTonic(); }); }
  const random = () => gallery.openings[Math.floor(Math.random() * gallery.openings.length)];
  looked = true;
  const choice = its ?? (listening ? random() : onPhone() && !linked ? last : null);
  see(choice);
  $("app").classList.remove("waiting");
}
const press = (b, on) => { b.classList.toggle("sel", on); b.setAttribute("aria-pressed", on); };
function see(name) {
  if (name) artFault = null;
  if (resting) { picture = name; showCover(); return; }
  // The wheel keeps its beat while hidden. Don't leave the old trail frozen on it.
  if (name && !art.study && wheelGeo?.trail) wheelGeo.trail.clearRect(0, 0, wheelGeo.size, wheelGeo.size);
  if (!name) { fill(false); stir(); }
  const frame = gallery.FRAMES.get(name), box = $("art");
  box.classList.toggle("framed", !!frame);
  box.classList.toggle("licium", name === "Licium Waves");
  box.classList.toggle("ink", name === gallery.INK);
  box.style.setProperty("--surround", frame || "");
  if (frame) box.classList.remove("spread", "turned");
  art.tune = named; art.beside = onPhone() && !frame; art.show(name); last = name || last; groundAt = 0;
  if (name && onPhone()) try { localStorage.setItem(LAST_KEY, name); } catch (e) {}
  $("stagebody").classList.toggle("show-art", !!name && !listening);
  for (const b of [...$("viewChips").children, ...$("wall").querySelectorAll("button")]) press(b, [name || "", name && "art"].includes(b.dataset.value));
  write($("workBtn").firstChild, name ?? ""); $("workBtn").setAttribute("aria-label", `About ${name}`);
  $("fillCredit").innerHTML = "";
  if (name) { $("artCredit").innerHTML = $("fillCredit").innerHTML = artCredit(name); buildPlacard(name); buildMix(name); }
  $("phone").classList.toggle("plain", !name); placeSide(); markPicture();
  picture = name; renderAddress(status); renderScore(status);
  listener?.picture(name);
}
// Whose it is, as the collection says: a picture that is adapted from the artist's own code, or made anew after the artist's
// A picture over the whole screen. On a phone that is how it is seen, always (whole()); on a tablet with a tap on it, and a swipe down goes back. A tap shows and hides what there is
// to press, and a swipe goes to the next picture. The screen stays lit while it plays
let barless = false, lit = false, lamp;  // barless: without the browser's own bars too
const whole = () => filled || onPhone() && !!art?.study;
function fill(yes) {
  if (yes === filled || yes && (!art?.study || onPhone())) return;
  const box = $("art");
  filled = yes;
  if (yes) document.body.append(box); else $("artCredit").before(box);  // out of all that would cut it off
  $("app").inert = yes; box.classList.toggle("filled", yes); box.classList.remove("turned"); hush(false);
  if (yes) { box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "The picture, over the whole screen"); } else { box.removeAttribute("role"); box.removeAttribute("aria-label"); }
  if (!$("mix").hidden) $("mixBtn").click();
  $(yes ? "fillOut" : "fillBtn").focus({ preventScroll: true }); stir();
  if (yes && document.fullscreenEnabled) document.documentElement.requestFullscreen({ navigationUI: "hide" }).then(() => { if (!filled) document.exitFullscreen(); }, () => {});  // the browser's own bars, where it lets them go (not on an iPhone)
  if (!yes) { barless = false; if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); }
}
function hush(yes) { for (const e of [$("art"), $("phone")]) e?.classList.toggle("quiet", yes); }
function stir() { hush(false); quietAt = performance.now() + 3500; }
function step(by) {
  // The cover renderer is an explicit choice, never an incidental swipe.
  const all = gallery.studies, at = all.indexOf(art.study);
  let i = at < 0 ? (by > 0 ? 0 : all.length - 1) : (at + by + all.length) % all.length;
  if (all[i] === gallery.UNRAVEL) i = (i + by + all.length) % all.length;
  see(all[i]);
  stir();
}
let groundAt = 0;
function tendGround(t) {  // each frame: what is beside a picture that is not as wide as a phone on its side has the picture's own colour, at its edge
  const box = $("art"); if (t < groundAt || !onPhone() || box.classList.contains("framed") || !whole() || !box.querySelector("canvas") || box.classList.contains("spread")) return;
  const its = art.edge; groundAt = t + (its ? 2000 : 100); if (its) box.style.background = `rgb(${its})`;
}
function tendFill(t) {  // each frame
  const on = (listening || whole()) && sounds(), box = $("art"), c = whole() && box.querySelector("canvas"), phone = onPhone();
  if (c && !box.classList.contains("framed")) {
    box.classList.toggle("turned", !phone && UPRIGHT.matches && c.width > 1.15 * c.height);
    box.classList.toggle("spread", phone && (UPRIGHT.matches || art.even || Math.abs(Math.log(c.width / c.height * innerHeight / innerWidth)) < 0.36));
  }
  if (!listening && on && t > quietAt && !$("aboutBox").open && (phone ? !sheet : $("mix").hidden) && !(phone ? $("phone") : box).querySelector("button:focus-visible")) hush(true);
  if (on !== lit) { lit = on; lamp?.then((l) => l?.release()); lamp = on ? navigator.wakeLock?.request("screen").catch(() => null) : null; }
}
document.addEventListener("visibilitychange", () => { lit = false; });  // it goes out with the page
document.addEventListener("fullscreenchange", () => {
  if (document.fullscreenElement) barless = filled; else if (barless) fill(false);  // the phone's own way back; ours is told of late, when the picture may be there again
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Shift" || resting) return;
  if ($("aboutBox").open || e.defaultPrevented) return;  // (what is under it stays as it is)
  if (sheet && e.key === "Escape") { const b = $(`${sheet}Btn`); openSheet(null); b.focus({ preventScroll: true }); return; }
  if (!whole()) return;
  if (e.key === "Escape") fill(false); else if (/^Arrow(Left|Right)$/.test(e.key) && !e.target.closest("input, select")) step(e.key === "ArrowLeft" ? -1 : 1); else stir();
});
function buildFill() {
  const box = $("art"), pressed = (e) => e.target.closest("button, a, #mix"); let from = null, swiped = false;
  box.addEventListener("pointerdown", (e) => { swiped = false; from = whole() && e.isPrimary && !pressed(e) ? [e.clientX, e.clientY] : null; });
  box.addEventListener("pointercancel", () => { from = null; });
  box.addEventListener("pointerup", (e) => {
    if (!from) return;
    const dx = e.clientX - from[0], dy = e.clientY - from[1]; from = null; swiped = Math.hypot(dx, dy) > 14;
    if (Math.abs(dx) > 50 && Math.abs(dx) > 1.5 * Math.abs(dy)) step(dx < 0 ? 1 : -1); else if (dy > 90 && dy > 1.5 * Math.abs(dx)) { if (sheet) openSheet(null); else fill(false); }
    else if (onPhone() && !sheet && dy < -70 && -dy > 1.5 * Math.abs(dx)) openArt("about");
  });
  box.addEventListener("click", (e) => {
    if (pressed(e)) { if (filled) stir(); return; }
    if (swiped) return;
    if (onPhone()) { if (sheet) openSheet(null); else if (sounds() && !$("phone").classList.contains("quiet")) hush(true); else stir(); return; }
    if (!filled) { if ($("fillBtn").offsetParent) fill(true); } else if (!$("mix").hidden) $("mixBtn").click(); else if (box.classList.contains("quiet")) stir(); else box.classList.add("quiet");
  });
  $("fillBtn").onclick = () => fill(true); $("fillOut").onclick = () => fill(false);
  for (const b of over.querySelectorAll("[data-step]")) b.onclick = () => step(+b.dataset.step);
}

function artCredit(name) {
  const link = (to, text) => `<a href="${esc(to)}" target="_blank" rel="noopener">${esc(text)}</a>`, ours = link("https://github.com/ragesoss/stray-signals", "Stray Signals"), { credit } = gallery.studyInfo(name);
  if (credit.relation === "original") return `<b>${link(credit.href, name)}</b> by ${esc(credit.artist)} · ${ours} · ${link("licences/stray-signals.txt", "BSD 2-Clause")}`;
  if (credit.implementation !== "Stray Signals") return `<b>${esc(name)}</b> ${link(credit.href, credit.text)}, by ${esc(credit.by)}; made anew here, and drawn from the sound itself.`;  // one of our own
  const theirs = credit.sourceLicense?.spdx, said = theirs && credit.text.includes(theirs.replace(/^CC-/, "CC ").replace(/-(?=\d)/, " ")), terms = ["BSD 2-Clause", ...(theirs && theirs !== "BSD-2-Clause" && !said ? [theirs] : [])];  // (that of the photographs is named with them)
  return `<b>${esc(name)}</b> ${link(credit.href, credit.text)}; ${credit.relation === "interpretation" ? "made anew and " : ""}set in motion by ${ours}, ${link("licences/stray-signals.txt", terms.join(" and "))}.`;
}
// Beside a picture there is one of three: the gallery, to choose from while it is seen; its placard; and the controls. The others are folded, and a tap opens them. On a phone the
// first two are in the sheet, each with a tab, and what moves the picture has the third; the placard is also a tap on the picture's name away, or a swipe up
let side = "about", before = "about", pane = "wall", tabbed = "wall";  // before: what there was before the gallery, for when that is folded. tabbed: what was chosen last with a tab, which "Art" opens
function openSide(which) { side = which; if (which !== "wall") before = which; placeSide(); if (which === "wall") markPicture(true); }
function placeSide() {
  const on = !!art?.study, phone = onPhone(), col = phone ? null : document.querySelector(".tabhead").parentElement, bar = $("controlsBtn"), its = on ? pane : "wall";
  if (col) { if (col.firstChild !== $("wallBox")) col.prepend($("wallBox"), $("placardBox")); if (col.lastChild !== bar) col.append(bar); } else { $("artTabs").after($("wallBox")); $("artPane").append($("placardBox")); }
  $("wallBox").hidden = phone ? its !== "wall" : !on; $("placardBox").hidden = phone ? its !== "about" : !on; if (phone) $("mix").hidden = its !== "mix"; bar.hidden = !on || phone || side === "controls"; col?.classList.toggle("folded", on && side !== "controls");
  for (const [box, open, buttons] of [["wall", phone ? its === "wall" : side === "wall", ["wallBtn", "wallOpen"]], ["placard", phone ? its === "about" : side === "about", ["placardBtn"]]]) { $(box).hidden = !open; for (const b of buttons) $(b)?.setAttribute("aria-expanded", open); }
  if (listener) $("placard").hidden = listener.panelName !== "story";
  $("artPane").hidden = its === "wall"; for (const b of $("artTabs").children) { press(b, b.value === its); b.hidden = b.value !== "wall" && !on; }
}
// It says how it is made, as Stray Signals does, and how our music draws it (placards.js)
function buildPlacard(name) {
  const p = gallery.placardFor(name), { credit } = gallery.studyInfo(name), of = p.collection && gallery.collectionInfo(p.collection)?.placard, link = (to, text) => `<a href="${esc(to)}" target="_blank" rel="noopener">${esc(text)}</a>`;
  const size = ({ byLanguage }) => Object.entries(byLanguage).map(([language, lines], i) => `${lines} ${i ? "" : "lines "}of ${esc(language)}`).join(" and "), { original, adaptation, shared } = p.code ?? {};
  const made = adaptation ? `${credit.relation === "interpretation" ? "Made anew" : "Adapted"} by Stray Signals: ${size(adaptation)}${shared ? ", for this and others" : ""} (${link("licences/stray-signals-source.zip", "source")})` : `Made anew here, with none of that code (${link(credit.source, "source")})`;
  const code = name === gallery.UNRAVEL
    ? `Original work by ${link(p.href, p.artist)} for Stray Signals. ${link("unravel-0.20.0/spindle/NOTICES.md", "Spindle credits and terms")}.`
    : credit.relation === "original"
    ? `Original work by ${link(p.href, p.artist)} for Stray Signals. ${size(adaptation)} (${link("licences/stray-signals-source.zip", "source")}).`
    : `${esc(p.artist)}: ${original.files.length ? `${size(original)} (${original.files.map((f) => link(f.href, f.name)).join(", ")})` : `none published, but ${link(p.href, "how it is made")}`}. ${made}.`;
  $("placardBtn").textContent = `About ${p.title}`;
  $("placard").innerHTML = `<h3>${esc(p.title)}</h3><p class="small">${esc(credit.by ?? p.artist)}${p.date ? `, ${link(p.date.href, p.date.kind === "source" ? `revision of ${p.date.value}` : p.date.value)}` : ""}</p>
    <h4>How it is made</h4><p>${esc(p.description)}</p><p class="pattern" hidden></p><p>${esc(p.response)}</p>
    <h4>How the music draws it here</h4>${record ? `<p>${gallery.HEARD(name, record.live)}</p>` : ""}${gallery.OURS[name].map((x) => `<p>${x}</p>`).join("")}
    ${of ? `<h4>${esc(p.collection)}</h4><p>${esc(of.description)}</p>` : ""}
    ${p.sources?.length ? `<h4>Sources</h4>${p.sources.map(s => `<p class="small">${esc(s.role)} · ${link(s.href, s.name)}</p>`).join("")}` : ""}
    <h4>Code</h4><p class="small">${code}</p>`;
  $("placard").scrollTop = $("artPane").scrollTop = 0; patternSaid = null;
}
let patternSaid = null;  // the pattern that is seen, of a picture that has them: by its name, as they come and go; and all that there is to say of it, if it is chosen
function sayPattern() {
  const isle = !$("placard").hidden && art.island;
  if (isle) { const says = `${isle.name}: ${isle.phase}`; if (says !== patternSaid) { const p = $("placard").querySelector(".pattern"); patternSaid = says; p.hidden = false; p.innerHTML = `The island now: <b>${esc(isle.name)}</b> · ${esc(isle.phase)}`; } return; }
  const now = art.pattern, chosen = now && art.values.pattern === now; if ($("placard").hidden || !now) return;
  const all = art.blend.map(({ pattern, weight }) => [pattern, 5 * Math.round(20 * weight)]).filter(([, some]) => some).sort((a, b) => b[1] - a[1]), says = `${all.join()} ${now} ${chosen}`;  // how much there is of each, to the nearest 5%
  if (says === patternSaid) return;
  const its = gallery.placardFor(art.study, now), p = $("placard").querySelector(".pattern"); patternSaid = says;
  if (its) { p.hidden = false; p.innerHTML = chosen ? `<b>${esc(now)}:</b> ${esc(its.description)}` : all.length > 1 ? `The patterns now: ${all.map(([name, some]) => `<b>${esc(name)}</b> ${some}%`).join(", ")}` : `The pattern now: <b>${esc(now)}</b>`; }
}
// Which parts of the music move it, and its own settings. The sound stays as it is
let showInk = null;
function buildMix(name) {
  const { inputs, controls, patterns, choices = [], switches = [] } = gallery.studyInfo(name), voices = el("div", "chips"), heard = !inputs.length;  // heard: it is drawn from the sound, all of it, and no part can be kept from it
  $("artTabs").lastElementChild.textContent = heard ? "View" : "Voices"; Object.assign($("mixBtn"), { textContent: heard ? "View" : "Voices", title: `${heard ? "How the sound is drawn" : "Which parts of the music move the picture"}; the sound stays as it is` });
  $("mix").setAttribute("aria-label", heard ? "How the sound is drawn" : "What moves the picture"); $("mix").dataset.says = heard ? "How it is drawn" : "Voices: what moves it";
  for (const v of Object.keys(gallery.VOICES).filter((v) => inputs.includes(v) && (gallery.LEADS[name] ?? [v]).includes(v))) {
    const b = chip(v, record && v === "pluck" ? "Plucks" : gallery.VOICES[v], "", () => { if (!art.muted.delete(v)) art.muted.add(v); press(b, !art.muted.has(v)); });
    press(b, !art.muted.has(v)); voices.append(b);
  }
  $("mix").replaceChildren(...(heard ? [] : [voices]));
  if (patterns) {  // it goes from one to the next with the music, unless one is chosen
    const row = el("label", "", "Pattern <select></select>"), all = row.lastChild;
    all.append(...gallery.waysOf(name).map(([its, says]) => new Option(says, its)), ...patterns.filter((p) => !gallery.waysOf(name).some(([, says]) => says === p)).map((p) => new Option(p, p)));
    const home = el("label", "", "<span></span> <select></select>"), its = home.lastChild; home.id = "tonicMix"; its.append(new Option("Random each time", ""), ...patterns.map((p) => new Option(p, p)));  // with a pattern for each chord, that of the tonic can be chosen
    its.onchange = () => { (art.values.tonics ??= {})[KEY_PC[status.state.key]] = its.value || undefined; };
    all.value = art.values.pattern ?? ""; if (all.selectedIndex < 0) { delete art.values.pattern; all.value = ""; }  // (a link may name the one that is there by itself)
    all.onchange = () => { if (all.value) art.values.pattern = all.value; else delete art.values.pattern; home.hidden = !!record || !gallery.LED.has(name) || !!all.value; };
    all.onchange(); $("mix").append(row, home); sayTonic();
  }
  for (const { key, label, options, legend, colors } of choices) {
    if (record && legend) continue;  // a recording cannot identify the individual players
    const row = el("label", "", `${esc(label)} <select></select>`), all = row.lastChild, names = Object.keys(options);
    const whose = legend && el("div", "whose", Object.entries(legend).map(([its, name]) => `<span style="color:rgb(${colors[its].map((x) => Math.round(255 * x))})">${esc(name)}</span>`).join(" "));
    all.append(...names.map((x) => new Option(options[x], x)));
    all.value = art.values[key] ?? names[0];
    all.onchange = () => {
      if (all.value === names[0]) delete art.values[key]; else art.values[key] = all.value;
      if (whose) whose.hidden = all.value === names.at(-1);
    };
    all.onchange(); $("mix").append(row);
    if (whose) $("mix").append(whose);
  }
  for (const { key, label, min, max, initial } of controls.filter((c) => c.label)) {  // (one without is set on the picture itself)
    const row = el("label", "", `${esc(label)} <input type="range" min="${100 * min}" max="${100 * max}"> <output></output>`), [range, says] = row.children;
    range.value = 100 * (art.values[key] ?? initial);
    range.oninput = () => { art.values[key] = range.value / 100; says.textContent = `${range.value}%`; };
    range.oninput(); $("mix").append(row);
  }
  showInk = name === gallery.scroll.title ? gallery.scroll.controls($("mix"), art.values, () => {
    art.previewScroll();
    renderAddress(status);
  }) : null;
  if (switches.length) {
    const row = el("div", "chips");
    for (const { key, label, initial } of switches) {
      const b = chip(key, label, "", () => {
        art.values[key] = !(art.values[key] ?? initial);
        press(b, art.values[key]);
      });
      press(b, art.values[key] ?? initial);
      row.append(b);
    }
    $("mix").append(row);
  }
}
let tonicKey = null;
function sayTonic() {  // the pattern belongs to the chord, as it sounds: so each key has another for its tonic, and its own choice
  const home = $("tonicMix"); tonicKey = status?.state.key; if (!home || !tonicKey) return;
  home.firstChild.textContent = `Tonic, ${tonicKey.replace("b", "♭").replace("#", "♯")}`; home.lastChild.value = art.values.tonics?.[KEY_PC[tonicKey]] ?? "";
}
function lightMix(given) {  // a part's chip lights when it moves the picture
  if (showInk && $("mix").offsetParent) showInk($("art").querySelector("canvas")?.dataset.scrollInk);
  if ($("mix").offsetParent) for (const v of new Set(given.map((s) => s.name))) $("mix").querySelector(`[data-value="${v}"]`)?.animate([{ boxShadow: "0 0 0 3px var(--home)" }, { boxShadow: "0 0 0 3px transparent" }], 350);
}

/* ---------- each frame ---------- */
// Sample the same M the player draws. Only the small square is read back,
// and the installed app always uses the static SVG in the manifest.
const tabIcon = document.querySelector('link[rel="icon"]');
const stillIcon = tabIcon.getAttribute("href");
let iconBrush, nextIcon = 0;
function favicon(time) {
  const mark = time != null && sounds() && art?.liveMark;
  if (!mark) {
    if (nextIcon) { tabIcon.href = stillIcon; nextIcon = 0; }
    return;
  }
  if (time < nextIcon || mark.width <= 1 || document.hidden) return;
  nextIcon = time + 200;
  try {
    if (!iconBrush) {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 32;
      iconBrush = canvas.getContext("2d", { willReadFrequently:true });
      iconBrush.fillStyle = "#101617";
      iconBrush.roundRect(0, 0, 32, 32, 6);
      iconBrush.fill();
      iconBrush.imageSmoothingQuality = "high";
    }
    iconBrush.fillRect(0, 5, 32, 22);
    iconBrush.drawImage(mark, 0, 5, 32, 22);
    const url = iconBrush.canvas.toDataURL();
    if (tabIcon.href !== url) tabIcon.href = url;
  } catch {
    // A browser can block canvas readback. Leave the SVG in place until Stop.
    tabIcon.href = stillIcon;
    nextIcon = Infinity;
  }
}
let lastFrame = performance.now(), monitorFrame;
function frame() {
  if (resting) {
    // No animation or Wheel painting. Keep the point in the score for when
    // the listener goes back to the live picture.
    setTimeout(frame, 250);
    const now = heardNow();
    while (queue.length && queue[0].t <= now) {
      const e = queue.shift();
      if (e.kind === "step") lastStep = e;
      if (e.kind === "chord") heardChord = e;
      art?.skipped(e);
    }
    return;
  }
  // Art and Wheel share this clock. A missed paint must not end the loop.
  requestAnimationFrame(frame);
  const tnow = performance.now(), dt = Math.min(0.1, (tnow - lastFrame) / 1000);
  lastFrame = tnow;
  monitorFrame?.(tnow);
  const now = heardNow();
  if (status && options) {
    const heard = [];
    while (queue.length && queue[0].t <= now) {
      const e = queue.shift();
      if (now - e.t < 1.5) { spawn(e, e.ghost || 0); heard.push(e); }
      else art?.skipped(e);
    }
    if (status.playing && clockOffset != null && !$("writtenMelody").hidden) {
      const step = 15 / (50 + 100 * status.state.shape.tempo);
      const fraction = Math.min(.999, Math.max(0, (now - lastStep.t) / step));
      take.move(lastStep, fraction, heard);
      if (reading()) written.move(lastStep, fraction);
    }
    if (art) art.tune = named;
    if (art?.study) sayPattern();
    tendWhere(); const its = art?.study && record?.frame();
    if (art?.study && tonicKey !== status.state.key) sayTonic();
    if (art?.study) lightMix(its ? art.frame(its.now, its.events, its.how) : art.frame(status.playing && clockOffset != null ? now : null, heard, { scale: Object.entries(status.state.tones).map(([slot, its]) => centsOf(+slot, its[0])), beat: 60 / (50 + 100 * status.state.shape.tempo), metre: status.state.harmony.metre, key: KEY_PC[status.state.key], root: heardChord?.root }));
    else if (art) art.frame(status.playing && clockOffset != null ? now : null, heard, { key: KEY_PC[status.state.key] });
    // Spectrogram sizes its canvas in frame(). Before that first draw the
    // browser's 300 × 150 default would turn it sideways on a portrait tablet.
    if (art) { tendFill(tnow); tendGround(tnow); }
    favicon(tnow);
    if (art?.study && !listener?.wheel) {
      // Keep only live wheel effects, so a switch back can pick them up.
      for (let i = sparks.length - 1; i >= 0; i--) if (now - sparks[i].t0 > sparks[i].life) sparks.splice(i, 1);
      for (let i = fx.length - 1; i >= 0; i--) if (now - fx[i].t0 >= fx[i].dur) fx.splice(i, 1);
    } else {
      const L = look();
      const g = wheelGeo;
      if (g && g.steady && g.lanes) {
        drawSteady(now, L);
        drawTrail(now, L, dt);
      }
      // pump: the field behind the wheel dims on each kick and swells back (the wheel itself never moves)
      const duck = status.playing && L.drums ? 0.75 * L.pump * Math.exp(-(now - kickAt) / (L.beat * 0.3)) : 0;
      $("field").style.opacity = (1 - duck).toFixed(3);
      drawField(now, L, dt);
    }
  }
}

/* ---------- the legend ---------- */
const LEGEND_KEY = "ambient.legend";
function legendGlyph(kind) {
  const s = `<svg width="30" height="22" viewBox="0 0 30 22">`;
  const amber = "hsl(38 92% 58%)", green = "hsl(140 80% 60%)";
  switch (kind) {
    case "bead": return s + `<circle cx="9" cy="11" r="6" fill="${green}"/><circle cx="23" cy="11" r="5" fill="#11141b" stroke="${pcol(300, 46, 35)}" stroke-width="1.5"/></svg>`;
    case "chord": return s + `<polygon points="4,18 15,3 26,18" fill="#fff" fill-opacity=".08" stroke="#fff" stroke-opacity=".6" stroke-dasharray="4 3"/><circle cx="15" cy="3" r="3" fill="none" stroke="#fff" stroke-width="2"/></svg>`;
    case "melody": return s + `<path d="M15 3 L23 11 L15 19 L7 11 Z" fill="${amber}" stroke="#0b0d12"/></svg>`;
    case "trail": return s + `<path d="M3 17 L13 7 L27 13" stroke="${green}" stroke-width="2" stroke-dasharray="2 4" fill="none"/></svg>`;
    case "bass": return s + `<rect x="9" y="5" width="12" height="12" fill="${green}" stroke="#0b0d12"/></svg>`;
    case "arp": return s + `<path d="M15 4 L22 16 L8 16 Z" fill="${amber}"/></svg>`;
    case "glint": return s + `<path d="M15 3 L17 9 L23 11 L17 13 L15 19 L13 13 L7 11 L13 9 Z" fill="#7fe3f0"/></svg>`;
    case "band": return s + LANES.map(([, r0], i) => `<rect x="2" y="${2 + i * 5}" width="26" height="4" fill="${LANES[i][3]}" opacity=".85"/>`).join("") + `</svg>`;
    case "colour": {  // each copy needs its own gradient id
      let stops = "";
      for (let i = 0; i <= 6; i++) stops += `<stop offset="${i / 6}" stop-color="${pcol(i * 200)}"/>`;
      const id = `lg${++legendGlyph.n}`;
      return s + `<defs><linearGradient id="${id}">${stops}</linearGradient></defs><rect x="1" y="7" width="28" height="8" rx="4" fill="url(#${id})"/></svg>`;
    }
  }
  return s + "</svg>";
}
const LOOKS = {
  Warm: "soft fill", Glass: "split outline", Choir: "rippling edges", Organ: "nested outlines", Air: "dashed, motes",
  Supersaw: "turned copies", Stabs: "flashes on hits",
  Sub: "glow to the root", Soft: "glow to the root", Fifths: "glow to root and fifth", Offbeat: "popping squares",
  Rolling: "small squares", Acid: "zigzag squelch",
  Bell: "rings", Pluck: "burst and string", Kalimba: "pop", Flute: "breathing glow", Felt: "soft square",
  Lead: "diamond with a tail", "Synth pluck": "shards", "E. piano": "shimmering glow", Vibes: "pulsing rings",
  Strings: "bowed arc", Chip: "pixel blocks", Brass: "flaring fan", "Sync lead": "jagged ring", "Saw stack": "stacked diamonds",
  Marimba: "bouncing bar", "Steel drum": "shimmering oval", Harp: "vibrating strings", Voice: "open mouth", "Organ lead": "drawbars",
  Guitar: "plucked string", Fiddle: "bowed arc", Mandolin: "plucked string", Banjo: "burst and string",
  "Acoustic guitar": "plucked string", "Electric guitar": "plucked string", Dobro: "vibrating strings", Harmonica: "breathing glow",
  Trumpet: "flaring fan", Trombone: "flaring fan", Clarinet: "breathing glow",
  Wind: "streaks behind", Rain: "drops behind", Waves: "bands behind", Vinyl: "grooves, crackle", Stream: "bubbles behind",
  Heartbeat: "the wheel throbs", Arp: "hopping triangles", "Arp 16ths": "quick triangles", Glints: "twinkles",
  Pulse: "faint sparks", Downtempo: "soft sparks", Breaks: "jittery sparks", "Half-time": "slow rings",
  House: "round sparks", Techno: "sharp streaks",
};
const SIDE_ROWS = [
  ["What is playing", null], ["chord", "Chords", "pad"], ["bass", "Bass", "bass"], ["melody", "Melody", "melody"],
  ["arp", "Rhythm", "pulse"], ["glint", "Atmosphere", "texture"], ["band", "Drums", "drums"],
];
function renderLegendSide(s) {
  const lay = s.state.layers, B = s.state.beat;
  const sig = [Object.fromEntries(Object.entries(lay).map(([k, v]) => [k, v.voice])), B];
  if (!changed("legendSide", sig)) return;
  const PAT = { pad: "chords", bass: "bass", pulse: "pulse", drums: "drums" };
  const L = look();
  $("legendSide").innerHTML = SIDE_ROWS.map(([k, text, layer]) => {
    if (text == null) return `<h3>${esc(k)}</h3>`;
    const v = lay[layer].voice, pat = PAT[layer] && B[PAT[layer]];
    const on = v !== "Off" && pat !== "Off";
    const label = layer === "drums" ? `${pat} · ${v}` : layer === "pulse" ? `${pat} · ${v}` :
      pat && pat !== "Held" ? `${v} · ${pat}` : v;
    return `<div data-layer="${layer}" class="row${on ? "" : " off"}">${legendGlyph(k)}<div><b>${esc(text)}</b> ${esc(on ? label : "off")}` +
      (on ? `<br><small style="color:var(--muted)">${esc(LOOKS[L[layer]] || "")}</small>` : "") + `</div></div>`;
  }).join("");
  for (const row of $("legendSide").querySelectorAll("[data-layer]")) {
    const layer = row.dataset.layer, part = PAT[layer];
    if (lay[layer].voice !== "Off" && B[part] === "Off") wheelLink(row, "pat-" + part, "Choose a pattern");
    else wheelLink(row, "layer-" + layer, "Choose the instrument and level");
  }
}
legendGlyph.n = 0;
function buildLegend() {
  const rows = [
    ["Harmony, on the wheel", null],
    ["colour", "Colour: a pitch's place around the wheel, amber at the home note."],
    ["bead", "A bead: a pitch. Filled: in the scale; hollow: on offer. Nearer the middle: a simpler ratio to the home note."],
    ["chord", "White halos and dashed shape: the chord sounding now (thickest halo on its root)."],
    ["Notes as they sound", null],
    ["melody", "◆ Melody note, with its name."],
    ["trail", "The melody's path through its last few notes."],
    ["bass", "■ Bass line note (Offbeat, Rolling, Acid)."],
    ["arp", "▲ Arpeggio note."],
    ["glint", "✦ Glints."],
    ["Rhythm, around the wheel", null],
    ["band", "The bar: its sixteenths clockwise from the top, a lane each for kick, snare and clap, hats, rim (inside to outside). The white line is now."],
  ];
  $("legend").innerHTML = rows.map(([k, text]) => text == null ? `<h3>${esc(k)}</h3>`
    : `<div class="row">${legendGlyph(k)}<div>${esc(text)}</div></div>`).join("");
  const controls = { colour:"keys", bead:"presets", chord:progressionControl, melody:"layer-melody",
    trail:"shape-space", bass:"layer-bass", arp:"layer-pulse", glint:"layer-texture", band:"pat-drums" };
  const items = rows.filter(([, text]) => text);
  $("legend").querySelectorAll(".row").forEach((row, i) => wheelLink(row, controls[items[i][0]], "Open controls"));
  let open = false;
  try { open = localStorage.getItem(LEGEND_KEY) === "open"; } catch (e) {}
  const show = (on) => {
    $("legend").classList.toggle("show", on);
    $("legendBtn").textContent = on ? "Hide legend" : "Legend";
    try { localStorage.setItem(LEGEND_KEY, on ? "open" : "closed"); } catch (e) {}
  };
  $("legendBtn").onclick = () => show(!$("legend").classList.contains("show"));
  show(open);
}

/* ---------- the stage: the wheel and its corners ---------- */
function colouredNotes(st, sc) {
  const keyPc = KEY_PC[st.key];
  return Object.keys(st.tones).map(Number).sort((a, b) => a - b).map((slot) => {
    const c = centsOf(slot, st.tones[slot][0]);
    return `<b style="color:${pcol(c, 70)}">${esc(sc.names[(keyPc + slot) % 12])}</b>`;
  }).join(" ");
}

// The timed events carry even the short chords between status reports.
function heardNowChord(s) {
  if (!s.playing) return null;
  if (!heardChord?.chord) return s.explain.now;
  const { t, dur, chord, numeral, root, notes, bass } = heardChord;
  return { t, chord, numeral, root, notes, bass, next_s: Math.max(0, Math.round(t + dur - heardNow())) };
}
function renderCorners(s) {
  const st = s.state, ex = s.explain, sc = ex.scale, n = heardNowChord(s);
  if (!changed("corners", [n, sc, st.tones, st.adaptive, st.harmony.metre, ex.shape.tempo, ex.harmony.rhythm, s.playing, s.fading])) return;
  // top left: the chord
  if (n) {
    const rootNote = n.notes.find((x) => x.slot === n.root) || n.notes[0];
    const rc = pcol(rootNote ? rootNote.at : 0, 70, 90);
    $("cTL").innerHTML = `<div class="cap">Chord</div>` +
      `<div class="chordname"><span class="num" style="color:${rc}">${esc(n.numeral)}</span>${esc(n.chord)}</div>` +
      `<div class="prog" id="cornerProg"></div>` +
      `<div class="what" style="margin:0">${n.bass ? "bass " + esc(n.bass) + " · " : ""}${n.next_s != null ? "next in ~" + n.next_s + " s" : ""}</div>`;
  } else {
    $("cTL").innerHTML = `<div class="cap">Chord</div><div class="chordname" style="color:var(--muted)">${s.fading ? "fading…" : "—"}</div>` +
      `<div class="what" style="margin:0">${s.fading ? "" : "Press Play; the music fades in."}</div>`;
  }
  progSig = null; renderProgStrips();
  // bottom left: the chord's notes; the melody and bass lines below are filled as they play
  $("cBL").hidden = !n;
  if (n) {
    $("chordNotes").innerHTML = n.notes.map((x) => {
      const col = pcol(x.at, 70, 90);
      const cents = x.cents === 0 ? "0 ¢" : `${x.cents > 0 ? "+" : "−"}${Math.abs(x.cents).toFixed(1)} ¢`;
      return `<div class="note" style="border-color:#ffffffaa"><b style="color:${col}">${esc(x.name)}</b>${esc(x.pitch)}<br>${cents}</div>`;
    }).join("");
    renderLines();
  }
  if (listening) write($("timeLabel"), "Time · " + st.harmony.metre + "/4");
  write($("tempoNow"), ex.shape.tempo.split(":")[0]);
  write($("rhythmNow"), ex.harmony.rhythm);
}

function renderStage(s) {
  if (listening && !wheelVisible()) { renderChord(s); return; }
  take.refresh();
  const body = $("stagebody");
  const W = body.clientWidth, H = body.clientHeight;
  if (!W || !H) return;
  // in the corners around the wheel if the stage is a little wider than tall (a circle
  // leaves its square's corners free); else in rows above and below it
  const comparing = (listening || !art?.study) && !$("wheelMelody").hidden;
  const phoneScore = comparing && (listening ? innerWidth < 680 || innerHeight <= 530 : onPhone());
  // Leave space for a long chart above the wheel when the roll has taken
  // enough height that its corners would overlap the progression.
  const side = phoneScore ? !UPRIGHT.matches : W - H >= (comparing && H >= 480 ? 240 : 120);
  if (changed("stage", [W, H, side, comparing, phoneScore])) {
    body.classList.toggle("compact", phoneScore && (side || H < 428));
    body.classList.toggle("short", phoneScore && H < 320);
    body.classList.toggle("stacked", !side);
    body.classList.toggle("tight", !side && W < 480);
    body.classList.toggle("narrow", W < 480);
    if (side) {
      for (const id of ["cTL", "cTR", "cBL", "cBR", "legendSide"]) body.append($(id));
      body.append($("wheel"));
      for (const r of body.querySelectorAll(".toprow, .botrow, .wheelslot")) r.remove();
    } else if (!body.querySelector(".toprow")) {
      const top = el("div", "toprow"), slot = el("div", "wheelslot"), bot = el("div", "botrow");
      top.append($("cTL"), $("cTR")); slot.append($("wheel")); bot.append($("cBL"), $("cBR"));
      body.append(top, slot, bot);
    }
    memo.wheel = memo.corners = null;
  }
  renderCorners(s);
  renderLegendSide(s);
  let size, left, top;
  if (side) {
    const margin = phoneScore ? 0 : comparing ? Math.max(120, Math.min(240, W - 320)) : 120;
    size = Math.min(H, W - margin); left = (W - size) / 2; top = (H - size) / 2;
  } else {
    const slot = body.querySelector(".wheelslot");
    size = Math.min(slot.clientWidth, slot.clientHeight); left = (slot.clientWidth - size) / 2; top = (slot.clientHeight - size) / 2;
  }
  size = Math.max(phoneScore ? 172 : 220, Math.floor(size));
  const gutter = side ? (W - size) / 2 : 0;
  const roomy = gutter >= 140 && H >= 400;
  $("legendSide").classList.toggle("show", roomy);
  $("legendSide").classList.toggle("brief", listening && H < 565);
  $("legendSide").style.maxWidth = `${gutter - 8}px`;
  $("legendBtn").style.display = roomy ? "none" : "";
  if (roomy) $("legend").classList.remove("show");
  const w = $("wheel");
  w.style.left = `${left}px`; w.style.top = `${top}px`;
  renderWheel(s, size);
  // The field fills the listening pane, or just the stage in classic.
  // Anchor both the chord glow and the vinyl grooves to the actual hub.
  const field = $("field"), dpr = window.devicePixelRatio || 1;
  const area = field.getBoundingClientRect(), wheel = w.getBoundingClientRect();
  const width = Math.round(area.width * dpr), height = Math.round(area.height * dpr);
  if (field.width !== width || field.height !== height) {
    field.width = width; field.height = height;
  }
  wheelGeo.ox = wheel.left - area.left + wheelGeo.c;
  wheelGeo.oy = wheel.top - area.top + wheelGeo.c;
  renderChord(s);
}

function renderPitchList(s) {
  const st = s.state, sc = s.explain.scale, keyPc = KEY_PC[st.key];
  if (!changed("pitches", [st.tones, st.key, sc.names])) return;
  const box = $("pitchList");
  box.innerHTML = "";
  for (const slot of Object.keys(st.tones).map(Number).sort((a, b) => a - b)) {
    const row = el("div", "row");
    const lc = pcol(centsOf(slot, st.tones[slot][0]), 70);
    row.append(el("div", "lab", `<span style="color:${lc}">${esc(sc.degrees[slot])} · ${esc(sc.names[(keyPc + slot) % 12])}</span>`));
    const ps = el("div");
    for (const pitch of st.tones[slot]) {
      const p = options.palette[slot].find((q) => q.pitch === pitch) || { pitch, cents: 0, name: "" };
      const c = p.cents === 0 ? "0 ¢" : `${p.cents > 0 ? "+" : "−"}${Math.abs(p.cents).toFixed(1)} ¢`;
      const label = pitch === "ET" ? "equal-tempered" : pitch;
      ps.append(el("span", "p", `${esc(label)} <small>${c}${p.name && pitch !== "ET" ? " · " + esc(p.name) : ""}</small>`));
    }
    row.append(ps);
    box.append(row);
  }
}

/* ---------- render ---------- */
function render(s) {
  if (s.playing && !(status && status.playing)) { queue.length = fx.length = sparks.length = 0; clockOffset = null; heardChord = null; lastStep = { k: 0, t: 0 }; }  // its time is from 0 again
  if (!status || s.version !== status.version) remember(s);
  if (status?.state.melody.line?.generation && !s.state.melody.line && s.evolving.history[0]?.id > (status.evolving.history[0]?.id || 0)) {
    toast("The previous melody was set aside. Undo brings it back.");
  }
  status = s;
  const st = s.state, ex = s.explain;
  const on = sounds(); write($("playBtn"), on ? (record && !record.live ? "Pause" : "Stop") : starting ? "Starting…" : record?.live ? "Listen" : "Play");
  $("playBtn").classList.toggle("on", on);
  $("playBtn").disabled = starting;
  const play = over.querySelector("#fillPlay"); play.disabled = starting; play.classList.toggle("on", on); write(play, $("playBtn").textContent);
  const hears = on && !!record?.live, mic = $("micBtn"); if (changed("mic", hears)) { press(mic, hears); mic.title = hears ? "Turn the microphone off" : "Use the microphone"; mic.setAttribute("aria-label", mic.title); }
  let text = record?.live ? (on ? "listening" : "microphone off") : record ? (on ? "playing" : record.held ? "paused" : "stopped") : s.playing ? "playing" : loading ? "loading…" : s.fading ? "fading out" : "stopped";
  if (s.sleep_s != null) text += ` · sleep in ${Math.ceil(s.sleep_s / 60)} min`;
  write($("status"), text);
  if (s.error) toast(s.error);
  if (s.sleep_s == null && $("sleep").value !== "0" && document.activeElement !== $("sleep")) $("sleep").value = "0";

  setRange("volume", st.volume, ex.volume.split(" · ")[0]); if (record && !record.live) record.volume = parseFloat(ex.volume);  // ("off" is no number)
  select($("keys"), st.key);
  select($("presets"), ex.scale.preset || "");
  write($("scaleTuning"), `· ${ex.scale.name} · ${ex.scale.tuning}`);
  select($("families"), ex.scale.family || "");
  $("adaptive").classList.toggle("sel", !!st.adaptive);
  if (changed("scaleInfo", [ex.scale, st.tones])) {
    // The Music placard reads the current mode even when the Wheel is hidden.
    const sc = ex.scale;
    write($("scaleName"), sc.notes.split(" ")[0] + " " + sc.name);
    write($("tuningName"), sc.tuning);
    $("scaleNotes").innerHTML = colouredNotes(st, sc);
    write($("scaleFormula"), sc.formula);
    $("scaleInfo").innerHTML =
      `<span class="k">Notes</span><span class="mono">${esc(ex.scale.notes)}</span>` +
      `<span class="k">Degrees</span><span class="mono">${esc(ex.scale.formula)}</span>` +
      `<span class="k">Steps</span><span class="mono">${esc(ex.scale.steps)}</span>` +
      `<span class="k">Sound</span><span>${esc(ex.scale.about)}</span>`;
  }
  renderAddress(s);
  renderPick(s);
  renderStage(s);
  renderCredit(s);
  renderPitchList(s);
  for (const [layer, lc] of Object.entries(st.layers)) {
    const box = $(`layer-${layer}`);
    select(box, lc.voice);
    box.classList.toggle("off", lc.voice === "Off" || ((layer === "drums" || layer === "pulse") && st.beat[layer] === "Off"));
    write($(`voice-${layer}`), ex.layers[layer].voice);
    setRange(`lvl-${layer}`, lc.level, ex.layers[layer].level);
  }
  for (const [k, v] of Object.entries(st.shape)) setRange(`shape-${k}`, v, ex.shape[k]);
  renderMelodyShape(s);
  renderProgression(s);
  renderParts(s);
  renderPresetMatch(s);
  renderLocks(s);
  renderEvolve(s);
  listener?.update(s, record, starting);
}

/* ---------- the compass: calm to energetic, dark to bright ---------- */
let compassDrag = null;
function renderCompass(s) {
  const box = $("compass");
  const st = s.state, ev = s.evolving, ex = s.explain.evolve;
  const target = compassDrag || st.evolve.target;
  if (!changed("compass", [target, ex.position, ev.trail])) return;
  const S = 300, pad = 18, X = (e) => pad + e * (S - 2 * pad), Y = (b) => S - pad - b * (S - 2 * pad);
  let h = `<svg viewBox="0 0 ${S} ${S}"><defs>
    <linearGradient id="cx" x1="0" x2="1"><stop offset="0" stop-color="hsl(220 60% 30%)"/><stop offset="1" stop-color="hsl(5 75% 42%)"/></linearGradient>
    <linearGradient id="cy" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".28"/><stop offset="1" stop-color="#000" stop-opacity=".55"/></linearGradient></defs>
    <rect width="${S}" height="${S}" fill="url(#cx)"/><rect width="${S}" height="${S}" fill="url(#cy)"/>
    <line x1="${S / 2}" y1="0" x2="${S / 2}" y2="${S}" stroke="#ffffff22"/><line x1="0" y1="${S / 2}" x2="${S}" y2="${S / 2}" stroke="#ffffff22"/>
    <text class="ax" x="6" y="${S / 2 - 6}">calm</text><text class="ax" x="${S - 6}" y="${S / 2 - 6}" text-anchor="end">energetic</text>
    <text class="ax" x="${S / 2 + 6}" y="14">bright</text><text class="ax" x="${S / 2 + 6}" y="${S - 6}">dark</text>`;
  for (const m of options.presets) if (!m.genre) h += `<text class="lm" x="${X(m.pos[0])}" y="${Y(m.pos[1])}" text-anchor="middle">${esc(m.id)}</text>`;
  const trail = (ev.trail || []).concat([ex.position]);
  if (trail.length > 1) {
    h += `<polyline points="${trail.map((p) => `${X(p[0])},${Y(p[1])}`).join(" ")}" fill="none" stroke="#ffffff" stroke-opacity=".45" stroke-width="1.5" stroke-dasharray="3 3"/>`;
  }
  if (target) {
    const [tx, ty] = [X(target[0]), Y(target[1])];
    h += `<circle cx="${tx}" cy="${ty}" r="11" fill="none" stroke="hsl(38 92% 58%)" stroke-width="2.5"/>
      <line x1="${tx - 17}" y1="${ty}" x2="${tx + 17}" y2="${ty}" stroke="hsl(38 92% 58%)" stroke-width="2"/>
      <line x1="${tx}" y1="${ty - 17}" x2="${tx}" y2="${ty + 17}" stroke="hsl(38 92% 58%)" stroke-width="2"/>
      <line x1="${X(ex.position[0])}" y1="${Y(ex.position[1])}" x2="${tx}" y2="${ty}" stroke="hsl(38 92% 58%)" stroke-opacity=".5" stroke-dasharray="2 4"/>`;
  }
  h += `<circle cx="${X(ex.position[0])}" cy="${Y(ex.position[1])}" r="7" fill="#fff" stroke="#0b0d12" stroke-width="2"/></svg>`;
  box.innerHTML = h;
}
function bindCompass() {
  const box = $("compass");
  const at = (ev) => {
    const r = box.getBoundingClientRect(), pad = 18 / 300 * r.width;
    const e = Math.min(1, Math.max(0, (ev.clientX - r.left - pad) / (r.width - 2 * pad)));
    const b = Math.min(1, Math.max(0, 1 - (ev.clientY - r.top - pad) / (r.height - 2 * pad)));
    return [Math.round(e * 100) / 100, Math.round(b * 100) / 100];
  };
  let timer = null;
  const set = (ev) => {
    compassDrag = at(ev);
    if (status) renderCompass(status);
    clearTimeout(timer);
    timer = setTimeout(() => patch({ evolve: { target: compassDrag } }), 120);
  };
  box.addEventListener("pointerdown", (ev) => { box.setPointerCapture(ev.pointerId); set(ev); });
  box.addEventListener("pointermove", (ev) => { if (compassDrag && ev.buttons) set(ev); });
  box.addEventListener("pointerup", () => { setTimeout(() => { compassDrag = null; }, 400); });
}

const RATE_KEY = "ambient.rate";
function lastRate() {
  try { return parseFloat(localStorage.getItem(RATE_KEY)) || baked.first.state.evolve.rate; }
  catch { return baked.first.state.evolve.rate; }
}
function setEvolveRate(rate) {
  const { evolve, melody, locks } = status.state;
  if (!rate && evolve.rate) {
    try { localStorage.setItem(RATE_KEY, evolve.rate); } catch (e) {}
  }
  const attach = listening && rate && !evolve.rate && status.explain.harmony.tune &&
    melody.style === "Tune" && !melody.line && !locks.includes("melody.line");
  return patch(attach ? { melody:{line:true}, evolve:{rate, melody:baked.first.state.evolve.melody} } : { evolve:{rate} });
}

let lastMelodyChance = baked.first.state.evolve.melody;
function buildMelodyEvolution() {
  const lock = lockBtn("melody.line");
  lock.setAttribute("aria-label", "Lock written melody");
  $("ev-line-head").append(lock);
  const setChance = (melody) => patch({ ...(!status.state.melody.line && melody ? { melody: { line: true } } : {}), evolve: { melody } });
  $("ev-line-on").onchange = (e) => setChance(e.target.checked ? lastMelodyChance : 0);
  $("ev-line-view").onclick = () => openChange("melody.line");
  $("ev-line-now").onclick = () => send("POST", "/api/evolve/melody");
  $("ev-line-undo").onclick = () => send("POST", "/api/evolve/undo");
  $("ev-line-reset").onclick = () => send("POST", "/api/evolve/reset");
  for (const mix of ["gentle", "full"]) {
    $("ev-mixes").append(chip(mix, mix === "gentle" ? "Gentle" : "Full", "", () => patch({ evolve: { mix } })));
  }
  $("ev-line-sliders").append(
    slider("ev-melody", "How often", "", "pause", "melody only", setChance),
    slider("ev-attachment", "Keep close to the original", "", "wander", "stay close", (attachment) => patch({ evolve: { attachment } })));
  $("ev-melody").setAttribute("aria-label", "Chance of editing the melody");
  $("ev-attachment").setAttribute("aria-label", "Keep close to the original");
  for (const setting of ["arrivals", "linked"]) {
    $(`ev-${setting}`).onchange = (e) => patch({ evolve: { [setting]: e.target.checked } });
  }
}

function renderMelodyEvolution(s) {
  const { melody, locks, evolve: ev } = s.state, line = melody.line;
  const tune = s.explain.harmony.tune, locked = locks.includes("melody.line"), chance = line ? ev.melody : 0;
  const why = !tune ? "Choose a tune to work on its melody." : locked ? "Unlock the written melody to change it."
    : melody.style !== "Tune" ? "Choose Tune in Melody to use the written line." : "";
  if (chance) lastMelodyChance = chance;
  $("ev-line-on").checked = chance > 0;
  $("ev-line-on").disabled = $("ev-line-now").disabled = !!why;
  $("ev-line-head").querySelector(".lock").setAttribute("aria-pressed", locked);
  $("ev-line-view").hidden = !tune || melody.style !== "Tune";
  write($("ev-line-view"), `${tune} · ${line?.generation ? `Version ${line.generation}` : "Original"} ›`);
  const latest = s.evolving.history[0];
  const lastEdit = latest?.items.find((x) => x.path === "melody.line");
  $("ev-line-undo").hidden = !lastEdit;
  write($("ev-line-why"), why || (s.evolving.next_bar ? "New line from the next bar." : line?.generation && lastEdit ? lastEdit.text
    : chance ? "Each edit starts from the line you see in Melody." : line ? "Edits paused. The melody stays with the chords as long as the form fits."
    : "Try one edit, or include melody edits in Evolve."));
  $("ev-line-options").hidden = !tune;
  $("ev-line-reset").parentElement.hidden = !line?.generation;
  $("ev-line-reset").disabled = locked;
  $("ev-melody").disabled = !!why;
  setRange("ev-melody", chance, chance === 1 ? "Only the melody changes" : chance ? `${Math.round(100 * chance)}% of steps` : "No automatic edits");
  setRange("ev-attachment", ev.attachment, ev.attachment ? `${Math.round(100 * ev.attachment)}% · favour original details` : "No pull toward the original");
  for (const b of $("ev-mixes").children) press(b, b.dataset.value === ev.mix);
  write($("ev-mix-info"), ev.mix === "gentle" ? "Small changes to notes, rests and timing." : "Includes whole figures and changes to phrasing.");
  for (const setting of ["arrivals", "linked"]) $(`ev-${setting}`).checked = ev[setting];
}

function renderEvolve(s) {
  renderMelodyEvolution(s);
  const st = s.state, ex = s.explain, ev = s.evolving;
  $("ev-form").checked = st.evolve.form;
  write($("ev-timing"), ev.speeds ? "Key changes wait for the top. Mode and tempo can change at section starts. Tempo moves gradually over the section, or a full pass at slower speeds."
    : "When the timer runs out, the change lands on the next bar.");
  const rate = $("ev-rate");
  rate.max = ev.speeds ? ev.speeds.length - 1 : 1;
  rate.step = ev.speeds ? 1 : .01;
  rate.setAttribute("aria-valuetext", ex.evolve.rate);
  setRange("ev-rate", ev.speed ?? st.evolve.rate, ex.evolve.rate);
  setRange("ev-size", st.evolve.size, ex.evolve.size);
  setRange("ev-count", st.evolve.count ?? 0, ex.evolve.count);
  setRange("ev-pull", st.evolve.pull ?? 0.5, ex.evolve.pull || "used once a direction is set");
  write($("heading"), ex.evolve.heading);
  $("noDirection").disabled = !st.evolve.target;
  renderCompass(s);
  const on = st.evolve.rate > 0;
  $("evolveBtn").classList.toggle("on", on);
  write($("evolveBtn"), on ? "Evolving" : "Evolve");
  $("undo").disabled = !ev.history.length;
  const names = st.locks.map((k) => options.lockable[k]).filter(Boolean);
  write($("lockedList"), names.length ? names.join(" · ") : "nothing: everything may evolve");
  if (changed("history", ev.history.map((h) => [h.what, h.by]))) {
    $("history").innerHTML = ev.history.length ? ev.history.map((h) =>
      `<div class="row"><span><span class="who">${h.by === "you" ? "you" : "evolved"}</span>${esc(h.what)}</span><span class="ago" data-ago="${h.ago}"></span></div>`).join("")
      : `<p class="what">None yet.</p>`;
  }
  $("history").querySelectorAll(".ago").forEach((e, i) => { write(e, ago(ev.history[i].ago)); });
  renderEvoStrip(s);
}

/* ---------- evolution, made visible: the strip, and glowing controls ---------- */
// Which tab each setting lives in, and the element that shows it.
const CAT = {
  harmony: "hsl(38 92% 58%)", melody: "hsl(320 75% 65%)", beat: "hsl(190 80% 58%)", flow: "hsl(150 70% 55%)",
  sound: "hsl(260 75% 72%)", top: "#c9cedb",
};
function homeOf(path) {
  if (path === "volume") return "top";
  if (path === "key" || path === "adaptive") return "harmony";
  return PART_OF[path] || "sound";
}
function elementsFor(path) {
  const [g, k] = path.split(".");
  const els = [];
  if (path === "key") els.push($("keys"));
  else if (path === "tones") els.push($("presets"), $("pitchList"), $("cTR"));
  else if (path === "adaptive") els.push($("adaptive"));
  else if (path === "volume") els.push($("volume").closest(".vol"));
  else if (g === "layers") els.push($(`layer-${k}`));
  else if (g === "beat") els.push($(`pat-${k}`));
  else if (path === "harmony.plain") els.push($("plain"));
  else if (g === "shape") els.push($(`shape-${k}`) && $(`shape-${k}`).closest(".slider"));
  else if (path === "melody.style") els.push($("melodyStyles"));
  else if (path === "melody.line") els.push($("writtenMelody"));
  else if (path === "harmony.metre") els.push($("metre"));
  else if (path === "harmony.style") els.push($("progStyles"), $("cTL"));
  else if (path === "harmony.loop") els.push($("loopEdit"), $("cTL"));
  else if (g === "harmony") els.push($(`harm-${k}`) && $(`harm-${k}`).closest(".slider"));
  else if (g === "melody") els.push($(`mel-${k}`) && $(`mel-${k}`).closest(".slider"));
  return els.filter(Boolean);
}
function flash(el) {
  el.classList.remove("evo-flash");
  void el.offsetWidth;  // restart the animation
  el.classList.add("evo-flash");
}
const pending = {};  // tab -> changes not yet seen
function markTab(tab) {
  for (const b of document.querySelectorAll(`[data-tab="${tab}"]`)) {
    if (b.classList.contains("sel")) continue;  // on view: the control glows instead
    pending[tab] = (pending[tab] || 0) + 1;
    b.classList.add("evo-pending");
    b.dataset.badge = pending[tab];
  }
}
function clearTab(tab) {
  delete pending[tab];
  for (const b of document.querySelectorAll(`[data-tab="${tab}"]`)) { b.classList.remove("evo-pending"); delete b.dataset.badge; }
}
function showChange(path) {
  const els = elementsFor(path);
  els.forEach(flash);
  const tab = homeOf(path);
  if (tab !== "top") markTab(tab);
  if (path === "key" || path === "tones") markTab("stage");
}
function openChange(path) {
  const tab = homeOf(path);
  listener?.panel(tab === "top" ? "options" : tab);
  if (tab === "top") { flash($("volume").closest(".vol")); return; }
  if (!listener) for (const b of document.querySelectorAll(`[data-tab="${tab}"]`)) b.click();
  const el = elementsFor(path).find((e) => e.closest(".panel") && !e.closest(".panel").hidden);
  if (el) {
    const more = el.closest("details");
    if (more) more.open = true;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    flash(el);
  }
}
let seenHistory = null;
const ago = (n) => n < 60 ? `${n} s ago` : `${Math.round(n / 60)} min ago`;
function renderEvoStrip(s) {
  const ev = s.evolving, on = s.state.evolve.rate > 0;
  $("evoStrip").classList.toggle("on", on);
  // the countdown ring: how far to the next change
  const frac = on && s.playing && ev.next_s != null && ev.period ? Math.max(0, Math.min(1, 1 - ev.next_s / ev.period)) : 0;
  $("evoArc").setAttribute("stroke-dasharray", `${(frac * 56.5).toFixed(1)} 57`);
  $("evoRing").setAttribute("title", ev.next_s != null ? `next change in about ${ev.next_s} s` : "");
  // new changes: glow where they are
  const newest = ev.history.length ? ev.history[0].id : 0;
  const fresh = seenHistory == null ? [] : ev.history.filter((h) => h.id > seenHistory);
  seenHistory = Math.max(seenHistory ?? 0, newest);
  for (const h of fresh.slice().reverse()) for (const it of h.items) showChange(it.path);
  const freshIds = new Set(fresh.map((h) => h.id));
  const chips = [];
  for (const h of ev.history.slice(0, 6)) {
    // a preset or a surprise is one chip; other changes, a chip per setting
    if (h.items.length > 2 && h.by === "you") chips.push({ path: h.items[0].path, text: h.what, ago: h.ago, by: h.by, isNew: freshIds.has(h.id) });
    else for (const it of h.items) chips.push({ ...it, ago: h.ago, by: h.by, isNew: freshIds.has(h.id) });
  }
  chips.length = Math.min(chips.length, 10);
  if (changed("evoLog", chips.map((c) => [c.path, c.text, c.by]))) buildEvoLog(chips);
  chips.forEach((c, i) => { $("evoLog").children[i].title = `${c.by === "you" ? "You" : "Evolution"}: ${c.text} (${ago(c.ago)}): tap to show it`; });
}
function buildEvoLog(chips) {
  $("evoLog").innerHTML = "";
  chips.forEach((c, i) => {
    const b = el("button", "evochip" + (c.isNew ? " new" : "") + (c.by === "you" ? " mine" : ""),
      (c.by === "you" ? `<span class="who">you</span>` : "") + esc(c.text));
    b.style.setProperty("--cat", CAT[homeOf(c.path)]);
    b.style.opacity = Math.max(0.35, 1 - i * 0.12);
    b.onclick = () => openChange(c.path);
    $("evoLog").append(b);
  });
}

async function poll() {
  try { render(await synth.poll()); }
  catch (e) { $("status").textContent = "not working"; toast(e.message); }
  setTimeout(poll, document.hidden ? 5000 : 1000);
}

// What the page showed last, for the next visit to open on
const SEEN_KEY = "ambient.seen";
function remember(s) {
  if (synth.resetting) return;
  const quiet = { ...s, playing: false, fading: false, sleep_s: null, error: null, explain: { ...s.explain, now: null } };
  try { localStorage.setItem(SEEN_KEY, JSON.stringify({ app: baked.paths.app, status: quiet })); } catch (e) {}
}
function seen() {
  try {
    const last = JSON.parse(localStorage.getItem(SEEN_KEY));
    return last && last.app === baked.paths.app ? last.status : null;
  } catch (e) { return null; }
}

function resetHome() {
  synth.forgetSettings();
  try { sessionStorage.removeItem(CLASSIC_KEY); } catch {}
  try {
    for (const key of [SEEN_KEY, RATE_KEY, ASPECT_KEY, LEGEND_KEY, LAST_KEY]) localStorage.removeItem(key);
  } catch {}
  // Reload even when only a fragment separates this address from home.
  history.replaceState(null, "", HOME);
  location.reload();
}
$("aboutReset").onclick = resetHome;

if (listening) {
  $("wheelStyle").media = "all";
  document.body.prepend($("art"));
  $("app").prepend($("field"));
  $("toast").before($("wheelTemplate").content);
}
build();
buildLegend();
$("app").hidden = false;
status = (!synth.fresh && seen()) || initial;
layout();
render(status);
const followed = follow(true);
const uiLoaded = buildArt().then(() => {
  if (!listening) {
    if (!art) return;
    // The classic layout has no visible header mark.
    const mark = el("div");
    mark.style.cssText = "position:fixed;visibility:hidden;width:48px;height:32px";
    document.body.append(mark);
    art.badge(mark);
    return;
  }
  openSide("controls");
  listener = startListening({
    presenting, get resting() { return !!resting; }, options, gallery, views: baked.views, panels, picture: gallery ? picture : null, see, step, reshaped, opened, tab: firstTab,
    setEvolveRate, setEvolveAmount: (size, count) => patch({ evolve:{size, count} }),
    openChange, changeColor: path => CAT[homeOf(path)],
    current: () => status, picked: () => PICKED[status.explain.harmony.tune] || [],
    address: () => renderAddress(status), playOrStop, bringMicrophone, leaveRecord, resetHome,
    choose: (tune, genre) => pick(tune, genre, pickedNow()[2]), chartSpeed,
    arrange: change => send("POST", "/api/arrangement", change),
    toast
  });
  if (!presenting) art?.badge(listener.mark);
  listener.update(status, record, starting);
  renderAddress(status);
});
function showDisplay(mode) {
  if (staticMode(mode)) {
    if (!resting) { favicon(null); art?.badge(null); art?.show(null); }
    resting = mode;
    showCover();
    return;
  }
  if (mode !== "wheel" && (!art || !picture)) throw Error("No artwork available.");
  if (resting) {
    resting = null;
    cover.close();
    art?.badge(listener.mark);
    if (art && picture) { see(picture); renderProgStrips(); }
  }
  listener.show(mode);
}
requestAnimationFrame(frame);
if (baked.preview) import("./preview.js").then(({ playbackReport }) => playbackReport(baked.preview, synth,
  () => ({ picture: listener?.wheel ? null : picture, resting, evSeq, lastFrame, error: audioFault || artFault || status?.error }),
  callback => { monitorFrame = callback; }));
document.addEventListener("visibilitychange", () => { if (!document.hidden) synth.wake(); });
$("shareBtn").onclick = share;
const loaded = synth.loaded.then(async () => {
  loading = false;
  pollEvents();
  render(await api("GET", "/api/status"));
  setTimeout(poll, 1000);
});
loaded.catch(e => {
  $("status").textContent = "not working";
  toast(`It did not load: ${e.message}`);
});

if (listening) window.modeCollapse = playerAPI({
  api: baked.playerApi, options, synth, loaded: Promise.all([loaded, followed, uiLoaded]),
  current: () => status, picked: () => PICKED[status.explain.harmony.tune] || [],
  busy: () => starting || !!record || !!picked || following != null,
  get fault() { return synth.failure?.message || audioFault || artFault; },
  get gallery() { return gallery; },
  get picture() { return picture; },
  get display() { return resting || listener?.display || "notes"; },
  show: showDisplay,
  select(name) {
    see(name);
    if (!resting && listener.wheel) listener.show("art");
  },
  pick, patch, playOrStop, lastRate, setEvolveRate,
  setAmount: value => listener.setAmount(value),
  once: () => send("POST", "/api/evolve/now"), undo: () => send("POST", "/api/evolve/undo")
});
