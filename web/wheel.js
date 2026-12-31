// Keep the original controls and handlers together. On a small screen the
// column of controls becomes a bottom sheet, with shortcuts under the roll.
export function wheelDesk(player, shell, music) {
  const $ = id => document.getElementById(id);
  const { panels, options } = player;
  const root = document.documentElement, desk = $("wheelDesk");
  const compact = matchMedia("(max-width:999px), (max-height:619px)");
  const fields = [...$("parts").children];
  const names = new Map(fields.map(b => [b.dataset.part,b.firstChild.textContent]));
  const layer = document.querySelector(".tabcol");
  desk.append(layer, $("mix"), $("placard"));
  layer.querySelector("[data-tab=flow] span").textContent = names.get("flow");
  // Only a compact Wheel or the art view needs a drawer. Reuse the actual
  // controls so their locks, values, handlers and the active tab travel too.
  let active = "", wide;
  function panel(id = "") {
    const full = root.classList.contains("wheel-open") && !compact.matches;
    if (wide !== full) {
      wide = full;
      if (wide) {
        $("app").prepend($("bar"));
        panels.stage.prepend($("keys"), $("credit"));
      } else {
        desk.append($("bar"));
        panels.harmony.querySelector(".parthead").after($("keys"));
        $("pickTuneAbout").before($("credit"));
      }
    }
    const tab = panels[id] && layer.querySelector('[data-tab="' + id + '"]');
    if (wide) id = "";
    active = id;
    const detail = !!id && id !== "overview";
    root.dataset.panel = id;
    root.classList.toggle("show-detail", detail);
    root.classList.toggle("show-tabs", wide || !!tab);
    $("mix").hidden = id !== "voices";
    $("placard").hidden = id !== "story";
    if (id && !detail) $("overview").scrollTop = 0;
    $("drawerTitle").querySelector("span").textContent = names.get(id) || ({ voices:"Artwork controls", story:"About the art" })[id] || "Music";
    if (tab) tab.click();
    shell.classList.toggle("art-tools", !root.classList.contains("wheel-open") && !!id);
    shell.classList.toggle("inspecting", !!id);
    if (id) $("collapsePanel").focus({preventScroll:true});
  }
  function closePanel() {
    const previous = active;
    panel();
    const region = compact.matches ? $("partBar") : $("parts");
    const b = region.querySelector('[data-part="' + previous + '"]') || region.lastElementChild;
    if (root.classList.contains("wheel-open")) b.focus({preventScroll:true});
    else shell.querySelector("#artView").focus({preventScroll:true});
  }
  $("collapsePanel").onclick = closePanel;
  for (const b of document.querySelectorAll("[data-part]")) b.onclick = () => panel(b.dataset.part);
  $("stepOnce").onclick = () => $("nudge").click();
  $("stepBack").onclick = () => $("undo").click();
  $("tuneTitle").onclick = music;
  $("scoreFlow").textContent = "Evolution ›";
  function update(s) {
    const st = s.state, ev = st.evolve, line = st.melody.line;
    const [tune, genre] = player.picked();
    const text = (el, v) => { if (el.textContent !== v) el.textContent = v; };
    text($("tuneTitle"), tune || s.link?.preset || "Custom music");
    text($("arrangement"), $("pickGenre").querySelector(".sel")?.textContent || "Custom");
    text($("overview").firstElementChild, s.playing ? "Now playing" : "Music");
    const values = {
      flow: ev.rate ? "On · " + s.explain.evolve.rate.split(",")[0].replace("a change about ", "") : "Off",
      melody: line ? (line.generation ? "Version " + line.generation : "Original") : st.melody.style,
      harmony: $("cTR").querySelector(".scalename")?.textContent.replace("Natural minor (Aeolian)","natural minor").replace("Major (Ionian)","major") || st.key,
      beat: Math.round(50 + 100 * st.shape.tempo) + " bpm · " + options.metres.find(m => m.id === st.harmony.metre)?.name,
      sound: st.layers.melody.voice,
      tune: genre || (tune ? "As written" : "")
    };
    for (const b of fields) if (b.dataset.part in values) text(b.lastChild, values[b.dataset.part]);
    text($("recent"), s.evolving.history[0]?.what || "No changes yet.");
    $("stepBack").disabled = $("undo").disabled;
  }
  compact.addEventListener("change", () => {
    panel(active === "overview" ? "" : active);
    player.reshaped();
  });
  panel();
  return {
    update, panel, closePanel,
    get active() { return active; },
    get selected() { return wide ? layer.querySelector("[data-tab].sel")?.dataset.tab : active; }
  };
}
