// Pictures that the music moves. They are from Stray Signals (stray-signals.js; the README says which version, and how to take a newer one), which draws them and
// knows nothing of this music: a picture takes signals, by name, and the time. Here is which of our notes is which signal, and when one is given.
// The notes are the conductor's events (ambient/conductor.py), and the time is that of what is heard, in seconds, from its beginning.
import { mountStudy, studies, studyInfo } from "./stray-signals.js";
export { studies, studyInfo };

// The signals that are parts of the music, as listeners know them. There is one more, "clock": the beat goes on through a rest
export const VOICES = { bass: "Bass", chord: "Chords", melody: "Melody", pluck: "Arp", drum: "Drums" };

// Each kind of event: its signal, and how strong it is, 0 to 1, where the event does not say
const KINDS = {
  bass: ["bass", 0.8], bassheld: ["bass", 1], chord: ["chord", 0.8], stab: ["chord", 0.6],
  melody: ["melody", 0.8], arp: ["pluck", 0.65], glint: ["pluck", 0.5], drum: ["drum", 0.8],
};
export function signals(events) {
  const out = [];
  for (const { kind, t, v, at, root, dur, part, ghost } of events) {
    if (ghost) continue;  // an echo, for the wheel
    if (kind === "step") { out.push({ name: "clock", t, beats: 0.25 }); continue; }
    if (!Object.hasOwn(KINDS, kind)) continue;
    const [name, strong] = KINDS[kind];
    out.push({ name, t, amount: v ?? strong, pitch: kind === "chord" ? 100 * root : at, duration: dur, source: part ?? kind });  // pitch: in cents above the home note
  }
  return out;
}

// When the music stops a picture goes back to how it was, to rest; but one that is drawn a line at a time stays, to be looked at, until there is music again
const STAYS = new Set(["Substrate"]);
// Its lines fill the sheet, and then it begins another. So it is given only some of the notes: of each signal, no two closer than so many seconds. A line then
// answers a note every second or two, and a sheet lasts for some eight minutes; with all the notes of Trance it was full in sixteen seconds
const SPARSE = { Substrate: { chord: 5, bass: 7, melody: 4, pluck: 9, drum: 9 } };

export class Art {
  study = null;           // what is seen, one of `studies`, or null
  muted = new Set();      // the signals that are kept from it
  values = {};            // its own settings: studyInfo(name).control
  #root; #failed; #view = null; #last = null; #gave = {};  // #last: the time it was given last, or null at rest; #gave: when it was given each signal last, since the music began

  // root: the element that it fills. failed(name): it could not be drawn
  constructor(root, failed) {
    this.#root = root; this.#failed = failed;
    matchMedia("(prefers-reduced-motion: reduce)").addEventListener("change", () => this.show(this.study));
  }
  show(name) {
    this.#view?.dispose();
    this.#view = this.#last = null; this.study = name;
    if (!name) return;
    const onError = () => { if (this.study === name) this.#failed(name); };
    try { this.#view = mountStudy(this.#root, name, { onError }); } catch (e) { queueMicrotask(onError); }
  }
  // Once a frame: the time, or null if there is no music, and the events that have come due since the last. Returns the signals it was given
  frame(now, events) {
    if (!this.#view || !this.#root.clientWidth) return [];  // on a phone another tab may be in front
    if (now == null) {
      if (this.#last != null && !STAYS.has(this.study)) this.#view.frame(null);
      this.#last = null;
      return [];
    }
    if (this.#last == null) { this.#view.frame(null); this.#gave = {}; }
    else if (now < this.#last && this.#last - now < 1) now = this.#last;  // the page's clock is put right now and then, by a little; to a picture an earlier time is a new beginning
    this.#last = now;
    const apart = SPARSE[this.study], given = signals(events).filter(({ name, t }) => {
      if (this.muted.has(name) || (apart?.[name] && t - (this.#gave[name] ?? -Infinity) < apart[name])) return false;
      this.#gave[name] = t; return true;
    });
    this.#view.frame(now, given, this.values);
    return given;
  }
}
