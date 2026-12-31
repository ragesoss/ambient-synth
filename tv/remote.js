// Every displayed value comes from the one player in the room. The remote
// can close, sleep or reconnect without stopping or starting the performance.
const $ = id => document.getElementById(id);
const ranges = ["tempo", "volume", "amount", "speed"];
const lists = { tune: "tunes", genre: "genres", key: "keys", picture: "pictures" };
const label = (id, name) => id === "genre" ? (name ? name[0].toUpperCase() + name.slice(1) : "As written") : name;
let state, menu, revision = 0, pending = false, dragging = null, error = "";

function output(id, speeds = state?.speeds) {
  const n = +$(id).value;
  let text = id === "tempo" ? n + " bpm" : n + "%";
  if (id === "speed") {
    text = n ? "~" + Math.round(200 * .025 ** (n / 100)) + " s" : "Off";
    if (n && speeds) text = speeds.slice(1).reduce((a, b) => Math.abs(a[0] * 100 - n) <= Math.abs(b[0] * 100 - n) ? a : b)[1];
  }
  document.querySelector('output[for="' + id + '"]').textContent = text;
  $(id).setAttribute("aria-valuetext", text);
}

function render(s) {
  document.body.classList.toggle("online", !!s.ready);
  $("connection").textContent = !s.ready ? "TV offline" : s.playing ? "Playing" : "TV ready";
  $("notice").textContent = s.error || error;
  $("notice").hidden = !$("notice").textContent;
  $("controls").disabled = !s.ready || s.busy;
  if (!s.ready) return;
  $("controls").hidden = false;
  const signature = JSON.stringify(s.menu);
  for (const [id, list] of Object.entries(lists)) {
    if (signature !== menu) $(id).replaceChildren(...s.menu[list].map(v => new Option(label(id, v), v)));
    if ($(id).value !== s[id]) $(id).value = s[id] ?? "";
    if ($(id + "Text")) $(id + "Text").textContent = label(id, s[id]) || "Choose " + (id === "picture" ? "artwork" : id);
  }
  $("genre").disabled = !s.tune;
  menu = signature;
  const slug = (s.picture || "Wheel").toLowerCase().replace(/[^a-z0-9]+/g, "-");
  $("hero").style.setProperty("--print", "url(share/" + slug + ".jpg)");
  $("transport").classList.toggle("stop", s.playing);
  $("transport").setAttribute("aria-label", s.playing ? "Stop" : "Play");
  $("evolve").setAttribute("aria-checked", s.speed > 0);
  $("undo").disabled = !s.undo;
  for (const button of $("views").children) {
    button.hidden = !s.menu.displays.includes(button.id);
    button.setAttribute("aria-pressed", button.id === s.display);
  }
  for (const id of ranges) {
    if (dragging === id) continue;
    $(id).value = id === "tempo" ? s[id] : Math.round(s[id] * 100);
    output(id, s.speeds);
  }
  state = s;
}
async function request(path, options) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), options ? 13000 : 3500);
  try {
    const response = await fetch(path, { ...options, cache: "no-store", signal: controller.signal });
    const reply = await response.json();
    if (!response.ok) throw Error(reply.error || "The change wasn't confirmed.");
    return reply;
  } finally { clearTimeout(timer); }
}
async function poll() {
  if (pending || document.hidden) return;
  const at = ++revision;
  let s;
  try { s = await request("status"); }
  catch { s = { error: "Lost contact with the TV. Reconnecting…" }; }
  if (at === revision) render(s);
}
async function send(action, value) {
  if (pending || !state) return;
  pending = true;
  revision++;
  error = "";
  $("controls").disabled = true;
  $("connection").textContent = action === "play" ? "Starting…" : "Updating…";
  try {
    render(await request("command", {
      method: "POST", headers: { "Content-Type": "application/json", "X-MC": "1" },
      body: JSON.stringify({ screen: state.screen, action, value })
    }));
  } catch (e) {
    error = e.message;
    pending = false;
    return poll();
  }
  pending = false;
}

for (const id of ranges) {
  $(id).oninput = () => { dragging = id; output(id); };
  $(id).onchange = () => { dragging = null; send(id, +$(id).value / (id === "tempo" ? 1 : 100)); };
  $(id).onblur = () => { dragging = null; };
}
for (const id of Object.keys(lists)) $(id).onchange = () => send(id, $(id).value);
for (const button of $("views").children) button.onclick = () => send("display", button.id);
for (const id of ["once", "undo"]) $(id).onclick = () => send(id);
$("transport").onclick = () => send(state.playing ? "stop" : "play");
$("evolve").onclick = () => send("evolve", !state.speed);
for (const [id, by] of [["next", 1], ["back", -1]]) $(id).onclick = () => {
  const all = state.menu.pictures;
  send("picture", all[(all.indexOf(state.picture) + by + all.length) % all.length]);
};
document.addEventListener("visibilitychange", poll);
setInterval(poll, 1500);
poll();
