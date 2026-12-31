// Far afield, after Akshay Nair's Kaleidoblot. Phrase measurements and
// mirror geometry from Stray Signals, walk/listen.js and walk/drawings.js
// https://github.com/ragesoss/stray-signals/tree/be0c828/walk
// The renderer, including its MIT notice, is in licences/stray-signals-source.zip.
/* BSD 2-Clause License
Copyright (c) 2026, Sage Ross and Stray Signals contributors
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
*/
import { mountSurface } from "./signals/canvas.js";
import { kaleidoblot } from "./signals/studies/kaleidoblot/index.js";

export const CHORDS = "chords";

const { PI, sin, cos, min, max, tanh, abs, sqrt } = Math
const tau = 2 * PI
const clamp = (x) => min(1, max(0, x))
const lerp = (a, b, u) => a + (b - a) * u
const empty = () => ({ x: 0, y: 0, tilt: 0, pitch: 0, reach: 0, curl: 0, weight: 0 })

// Successive phrases take turns rewriting four parts of a drawing.
// Keep the contour of the lead, the bass relative to it, and the spacing
// between its attacks. An unpitched passage can still write with rhythm.
function revise(old, notes) {
  const lead = notes.filter((p) => p.name === 'melody')
  const line = lead.length >= 2 ? lead : notes
  const pitches = line.filter((p) => Number.isFinite(p.pitch)).map((p) => p.pitch / 100)
  const last = pitches.at(-1) ?? 0
  const bass = notes.findLast((p) => p.name === 'bass' && Number.isFinite(p.pitch))
  const root = (bass?.pitch ?? notes.findLast((p) => p.name === 'chord')?.pitch ?? 0) / 100
  let gaps = 0,
    steps = 0,
    bend = 0
  for (let i = 1; i < line.length; i++) {
    const dt = line[i].t - line[i - 1].t
    gaps += dt * dt
  }
  for (let i = 1; i < pitches.length; i++) {
    const d = pitches[i] - pitches[i - 1]
    steps += abs(d)
    bend += (i % 2 ? 1 : -1) * d
  }
  const pace = Math.sqrt(gaps / max(1, line.length - 1))
  const leap = steps / max(1, pitches.length - 1)
  const power = notes.reduce((s, p) => s + (p.amount ?? 1), 0) / notes.length
  const offbeat = notes.filter((p) => p.name === 'drum' || p.name === 'pluck').length
  const turn = tanh((last - (pitches[0] ?? 0)) / 7 + 0.08 * bend)
  const angle = (tau * (last - root)) / 12 + 2 * pace + 0.09 * offbeat
  const reach = tanh(0.13 * leap + 0.5 * pace)
  const gain = (0.16 + 0.28 * power) * (0.8 + 0.2 * reach)
  return {
    x: lerp(old.x, cos(angle) * (0.45 + 0.55 * reach), 0.68),
    y: lerp(old.y, sin(angle) * (0.45 + 0.55 * reach), 0.68),
    tilt: old.tilt + 0.68 * turn + 0.18 * sin((root * tau) / 12) + 0.1 * offbeat,
    pitch: lerp(old.pitch, sin((last * tau) / 12), 0.65),
    reach: lerp(old.reach, reach, 0.72),
    curl: lerp(old.curl, tanh(bend * 0.13 + pace - 0.4), 0.56),
    weight: lerp(old.weight, 1, gain),
  }
}

// A hinge, the circle, the two nets in the ink, and the origin. A fractional
// order no longer closes up symmetrically on the opposite side of the page.
function mirrors([a, b, c, d]) {
  const colour = c.weight * d.weight
  return {
    angle: PI / (16 - a.weight * (10 + 2.7 * a.pitch)),
    centre: lerp(0.5 / sqrt(0.25 - sin(PI / 16) ** 2), 1.35 + 0.27 * b.x, b.weight),
    offset: 0.23 * b.weight * sin(b.tilt),
    zoom: 1 - 0.24 * b.weight * b.reach,
    tilt: 0.22 * a.tilt,
    twist: (2 + 2.5 * sin(d.tilt)) * d.weight ** 2,
    colour,
    balance: 0.5 + 0.5 * sin(c.tilt + d.pitch),
    dx: d.weight * 0.42 * d.x,
    dy: d.weight * 0.36 * d.y,
    harmonic: 3 + 2.6 * c.weight * sin(c.tilt),
    curl: 1.45 * c.weight * c.curl,
    weft: c.weight * (c.pitch + c.reach),
  }
}

// The extended performance of Mode Collapse uses Long phrases. Only the
// latest transition can still be moving, even after hours of playing.
export function phrases() {
  const span = 4, duration = 3 * span;
  let rules = Array.from({ length: 4 }, empty), turn = 0, from, start = -Infinity;
  let notes = [], strength = 0, target;
  return (t, pulses) => {
    for (const p of pulses) {
      if (p.name === "clock" || p.amount <= 0) continue;
      notes.push(p);
      strength += (p.amount ?? 1) * (p.name === "melody" ? 1.5 : 1);
      if (strength < (turn ? 14 : 28) * span || p.t - start < duration) continue;
      const i = turn++ % rules.length;
      from = rules[i];
      rules[i] = revise(from, notes);
      target = mirrors(rules);
      start = p.t;
      notes = [];
      strength = 0;
    }
    if (!turn || (turn === 1 && t === start)) return undefined;
    if (t - start >= duration) return target;
    const a = clamp((t - start) / duration), i = (turn - 1) % rules.length;
    const between = rules.slice();
    between[i] = {};
    for (const key in from) between[i][key] = lerp(from[key], rules[i][key], a * a * (3 - 2 * a));
    return mirrors(between);
  };
}

// The renderer accepts the mirrors on a paint frame. The public
// mountStudy API only forwards the ordinary study controls. Use its
// canvas host directly, with the same worker and on-page fallback.
export function mount(root, worker, reduced, fail, initial) {
  const work = mountSurface(root, "Kaleidoblot", reduced, fail,
    ctx => kaleidoblot(ctx, reduced), worker, 768, 576);
  work.canvas.style.cssText = "display:block;width:100%;height:100%;object-fit:contain";
  let last = null, listen, values = initial;
  function frame(now, pulses = [], next = values) {
    const reset = now == null || last == null || now < last;
    last = now;
    values = next;
    if (reset) listen = phrases();
    const t = now ?? 0, afield = !values.pattern;
    const pattern = afield || values.pattern === CHORDS || values.pattern === "shuffled" ? "p3" : values.pattern;
    const drift = (values.drift ?? 1) * (afield ? .36 : 1);
    // The short gestures and the phrase listener get the very same attacks.
    // A held recording supplies no attacks and keeps its time. Stop rewinds.
    const rule = afield && !reduced ? listen(t, pulses) : undefined;
    try { work.draw({ t, reset, pulses, values: { pattern, drift }, mirrors: rule }); }
    catch (error) { fail(error); }
  }
  frame(null);
  return { frame, get blend() { return work.display.blend; }, dispose: work.dispose };
}
