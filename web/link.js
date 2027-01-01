// The page's address: always a link to what is set and what is seen, as /red-wing-dub/glider/?key=D&tempo=96. Each tune or preset with each picture has a page of its
// own there (tools/build.py), for a preview where the link is shared, and it leads here: /?study=Glider&key=D&tempo=96#red-wing-dub. That is the only form that is read.
// What is set is in the conductor's words (ambient/link.py); what is seen is in these: `without`, the voices that do not move the picture; `pattern` and `tonic`, for the
// pictures that have patterns; and the picture's own controls, in percent, and its choices, such as `color=loudness`

export const HOME = new URL(".", location.href).href;
document.head.prepend(Object.assign(document.createElement("base"), { href: HOME }));  // so that all that the page asks for is where it was, whatever its address

export const slug = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
export const opened = new URLSearchParams(location.search);  // as it was opened
const SETTINGS = ["metre", "chart", "tuning", "key", "tempo", "evolve", "set"];
export const settings = Object.fromEntries(SETTINGS.filter((k) => opened.has(k)).map((k) => [k, opened.get(k)]));

// The address of a preset, or null, with what is different from it, and of a picture, or null for the wheel
export function address(preset, its, picture, seen = {}) {
  const path = [preset, picture].filter(Boolean).map((name) => `${slug(name)}/`).join(""), more = `${new URLSearchParams({ ...its, ...seen })}`;
  return HOME + path + (more && `?${more}`);
}

// What a picture was set to by hand, in words, and back. `key`: the key that it is in, from C, as each has a pattern of its own for its tonic
export function seenAs(art, info, key) {
  const { controls, patterns, choices = [] } = info, its = art.values, out = {}, without = [...art.muted].filter((v) => info.inputs.includes(v));
  if (without.length) out.without = without.join(" ");
  if (patterns && !its.pattern && its.tonics?.[key]) out.tonic = its.tonics[key];
  else if (patterns && its.pattern) out.pattern = its.pattern;
  for (const { key: name, initial } of controls) if (Math.round(100 * (its[name] ?? initial)) !== Math.round(100 * initial)) out[name] = `${Math.round(100 * its[name])}`;
  for (const { key: name, initial } of info.switches ?? []) if ((its[name] ?? initial) !== initial) out[name] = its[name] ? "1" : "0";
  for (const { key: name, options } of choices) if (its[name] && its[name] !== Object.keys(options)[0]) out[name] = its[name];
  if (info.link) Object.assign(out, info.link.write(its));
  return out;
}
export function setAsOpened(art, info, ways) {
  const { controls, patterns, inputs, choices = [] } = info, its = art.settings[info.name] ??= {};
  for (const v of (opened.get("without") ?? "").split(" ")) if (inputs.includes(v)) art.muted.add(v);
  if ([...(patterns ?? []), ...ways].includes(opened.get("pattern"))) its.pattern = opened.get("pattern");
  for (const { key, min, max } of controls) { const percent = opened.has(key) ? +opened.get(key) / 100 : NaN; if (percent >= min && percent <= max) its[key] = percent; }
  for (const { key } of info.switches ?? []) if (["0", "1"].includes(opened.get(key))) its[key] = opened.get(key) === "1";
  for (const { key, options } of choices) if (Object.hasOwn(options, opened.get(key) ?? "")) its[key] = opened.get(key);
  if (info.link) Object.assign(its, info.link.read(opened));
}
// and this once the key is known
export const setTonic = (art, { name, patterns }, key) => { if (patterns?.includes(opened.get("tonic"))) (art.settings[name] ??= {}).tonics = { [key]: opened.get("tonic") }; };
