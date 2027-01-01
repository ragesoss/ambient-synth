// The menu and the painters share the palette tables from the Stray Signals source archive.
import { groups, palettes, presets } from "./redsky/palettes.js";

export const title = "The painted scroll";
const first = "2018", seedPattern = "[0-9]{1,9}";
const sets = { mixed: "Mixed", prints: "Ukiyo-e", modern: "Modern", pnw: "Pacific Northwest" };

// Use the same seed, inks and colour addresses as the Stray Signals player.
export const link = {
  read(query) {
    const seed = query.get("seed"), inks = query.get("inks")?.split(","), mode = query.get("colorBy");
    const values = {};
    if (new RegExp("^" + seedPattern + "$").test(seed)) values.seed = seed;
    if (inks?.length === 4 && inks.every(key => Object.hasOwn(palettes, key))) values.scrollPalettes = inks;
    if (mode === "chord" || /^[0-3]$/.test(mode)) values.colorBy = mode === "chord" ? mode : Number(mode);
    return values;
  },
  write({seed = first, scrollPalettes = presets.mixed, colorBy = "phrase"}) {
    const out = {};
    if (seed !== first) out.seed = seed;
    if (scrollPalettes.join() !== presets.mixed.join()) out.inks = scrollPalettes.join();
    if (colorBy !== "phrase") out.colorBy = String(colorBy);
    return out;
  },
};

export function controls(box, values, changed) {
  const panel = document.createElement("div");
  panel.className = "scrollTools";
  panel.innerHTML = `
    <div class="inkModes" role="group" aria-label="Change colours">
      <button type="button" data-by="phrase">By phrase</button>
      <button type="button" data-by="chord">By chord</button>
    </div>
    <div class="inkPots" role="group" aria-label="Hold a palette"></div>
    <details><summary>New scroll</summary>
      <form>
        <label>Seed <input required inputmode="numeric" maxlength="9" pattern="${seedPattern}" title="One to nine digits"></label>
        <label>Set <select name="set"></select></label>
        <div class="inkChoices"></div>
        <button type="submit">Start scroll</button>
      </form>
    </details>`;
  box.append(panel);
  const pots = panel.querySelector(".inkPots"), details = panel.querySelector("details");
  const form = panel.querySelector("form"), seed = form.querySelector("input"), set = form.querySelector("select");
  const by = [...panel.querySelectorAll("[data-by]")];
  const keys = () => values.scrollPalettes ?? presets.mixed;
  const selected = () => values.colorBy ?? "phrase";
  const swatches = keys().map((_, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.onclick = () => choose(i);
    pots.append(b);
    return b;
  });
  for (const b of by) b.onclick = () => choose(b.dataset.by);
  function press() {
    for (const b of by) b.setAttribute("aria-pressed", selected() === b.dataset.by);
    swatches.forEach((b, i) => b.setAttribute("aria-pressed", selected() === i));
  }
  function choose(mode) {
    values.colorBy = mode;
    press();
    changed();
  }
  function show() {
    panel.querySelector("summary").textContent = "New scroll · Seed " + (values.seed ?? first);
    keys().forEach((key, i) => {
      const {name, collection, hex} = palettes[key], button = swatches[i];
      button.title = "Hold " + name + " · " + collection;
      button.setAttribute("aria-label", "Hold " + name);
      const strip = document.createElement("span");
      for (const colour of hex) {
        const sample = document.createElement("i");
        sample.style.backgroundColor = colour;
        strip.append(sample);
      }
      button.replaceChildren(strip, name);
    });
    press();
  }

  // Stage the changes together so browsing colours doesn't start the drawing over.
  for (const [key, name] of Object.entries(sets)) set.add(new Option(name, key));
  set.add(new Option("Custom", ""));
  const choices = keys().map((_, i) => {
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Palette " + (i + 1));
    for (const [label, names] of Object.entries(groups)) {
      const group = document.createElement("optgroup");
      group.label = label;
      for (const key of names) group.append(new Option(palettes[key].name, key));
      select.append(group);
    }
    select.onchange = () => { set.value = ""; };
    panel.querySelector(".inkChoices").append(select);
    return select;
  });
  const fill = names => choices.forEach((s, i) => { s.value = names[i]; });
  set.onchange = () => { if (set.value) fill(presets[set.value]); };
  details.ontoggle = () => {
    if (!details.open) return;
    seed.value = values.seed ?? first;
    set.value = Object.keys(sets).find(k => presets[k].join() === keys().join()) ?? "";
    fill(keys());
  };
  form.onsubmit = event => {
    event.preventDefault();
    values.seed = seed.value;
    values.scrollPalettes = choices.map(s => s.value);
    details.open = false;
    show();
    changed();
  };
  show();

  // Workers may still be drawing the last section. Mark the colour actually on screen.
  let last;
  return ink => {
    if (ink === last) return;
    last = ink;
    swatches.forEach((b, i) => b.setAttribute("aria-current", String(i) === ink));
  };
}
