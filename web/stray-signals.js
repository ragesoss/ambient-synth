/*!
Stray Signals 0.1.0-rc.1
Original project code · BSD-2-Clause
Host patch · Mode Collapse (GPL-3.0-or-later)
https://github.com/ragesoss/mode-collapse/tree/acfe7bf0f9795465ee7cb68f090021366aad0f55
2026-12-28 · Added optional study controls and a clock hook to web/page.js and credits and source links to web/about.html.

SF12 · Igor Spasić · Gȧrt
Stray Signals code · BSD-2-Clause
Upstream · BSD-2-Clause
https://github.com/igr/gart/blob/b1d72bb12787bf58975272a1e7d43d32d7f31dc3/arts/sf/src/sf/SF12.kt
Adaptation · Stray Signals
Canvas port with a continuous beam, collisions timed to notes, red families and fading tracks. Neutral pair decays are omitted.

Tidal · Stray Signals
Stray Signals code · BSD-2-Clause

Epicycle · Stray Signals
Stray Signals code · BSD-2-Clause

LICENSE
BSD 2-Clause License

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

upstream/gart/LICENSE
BSD 2-Clause License

Copyright (c) 2022, Igor Spasić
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

// package.json
var version = "0.1.0-rc.1";

// signals.js
function synth(events) {
  return events.filter((e) => e.kind === "bass" || e.kind === "melody").map(({ seq, kind, t, v }) => ({
    kind: "attack",
    id: String(seq),
    part: kind,
    t,
    ...v == null ? {} : { strength: v }
  }));
}
function twoLights(replyPart) {
  return {
    id: "two-lights-v1",
    required: ["attack:bass", "attack:" + replyPart],
    map({ t, reset, state, cues }) {
      const pulses = [];
      for (const cue of cues) {
        if (cue.kind !== "attack") continue;
        const name = cue.part === "bass" ? "flare" : cue.part === replyPart ? "reply" : null;
        if (name) pulses.push({ name, t: cue.t, amount: cue.strength ?? 0.5 });
      }
      return { t, reset, state, pulses, values: {} };
    }
  };
}
function envelope() {
  let last = 0, light = 0;
  return (picture, name) => {
    const decay = (dt) => Math.exp(-dt / 0.4);
    light = picture.reset ? 0 : light * decay(picture.t - last);
    for (const pulse of picture.pulses) {
      if (pulse.name === name) {
        light = Math.max(light, pulse.amount * decay(picture.t - pulse.t));
      }
    }
    last = picture.t;
    return light;
  };
}

// art.js
var { sin, cos, PI } = Math;
var colors = ["110,236,211", "255,152,96"];
function ribbon(x, q, t, side) {
  const a = x * 7 + t * 0.25 + side * 0.8;
  const wave = sin(a + q * 1.35 + 0.45 * sin(2 * a - t * 0.33));
  return [x, 0.5 + (side ? -1 : 1) * (0.21 * wave + q * 0.072 + 0.043 * cos(11 * x - t * 0.4))];
}
function orbit(x, q, t, side) {
  const a = x * 2 * PI + q * 0.55 + t * 0.12;
  const r = 1 + 0.17 * sin(a * 3 + q * 2 + t * 0.3);
  return [
    0.5 + 0.3 * r * cos(a) + 0.04 * q,
    0.5 + (side ? -1 : 1) * (0.24 * r * sin(a + q * 0.86) + 0.12 * cos(a))
  ];
}
function drawVoice(ctx, curve, w, h, time, side, power) {
  const color = colors[side];
  const scale = Math.min(w, h * 2);
  ctx.lineWidth = 0.8;
  for (let i = -30; i <= 30; i++) {
    const q = i / 30;
    ctx.strokeStyle = "rgba(" + color + "," + (0.08 + 0.36 * (1 - Math.abs(q)) ** 2 + power * 0.13) + ")";
    ctx.beginPath();
    for (let j = 0; j <= 260; j++) {
      const [x2, y2] = curve(j / 260, q, time, side);
      ctx.lineTo(x2 * w, y2 * h);
    }
    ctx.stroke();
  }
  const pos = (side ? 0.69 : 0.31) + 0.14 * sin(time * 0.45 + side);
  const [u, v] = curve(pos, 0, time, side);
  const x = u * w, y = v * h;
  const radius = scale * (0.075 + power * 0.1);
  const glow = ctx.createRadialGradient(x, y, 0, x, y, radius);
  for (const [p, alpha] of [
    [0, 1],
    [0.09, 0.65],
    [0.3, 0.17],
    [1, 0]
  ]) {
    glow.addColorStop(p, "rgba(" + color + "," + alpha + ")");
  }
  ctx.fillStyle = glow;
  ctx.fillRect(x - radius, y - radius, 2 * radius, 2 * radius);
  ctx.fillStyle = "white";
  ctx.beginPath();
  ctx.arc(x, y, 3 + scale * (3e-3 + power * 8e-3), 0, 2 * PI);
  ctx.fill();
}
function study(id) {
  const curve = id === "Tidal" ? ribbon : orbit;
  return {
    api: 0,
    id,
    controls: ["flare", "reply"].map((name) => ({ name, type: "pulse" })),
    mount(root, { reducedMotion = false } = {}) {
      const canvas = document.createElement("canvas");
      const ctx = canvas.getContext("2d");
      if (!ctx) throw Error("Canvas unavailable");
      root.append(canvas);
      const levels = [envelope(), envelope()];
      let w, h;
      return {
        resize(width, height, ratio) {
          w = width;
          h = height;
          const d = Math.min(2, ratio);
          canvas.width = w * d;
          canvas.height = h * d;
          ctx.scale(d, d);
        },
        draw(picture) {
          ctx.clearRect(0, 0, w, h);
          ctx.globalCompositeOperation = "lighter";
          levels.forEach(
            (level, i) => drawVoice(
              ctx,
              curve,
              w,
              h,
              reducedMotion ? 0 : picture.t,
              i,
              level(picture, i ? "reply" : "flare")
            )
          );
        },
        dispose() {
          canvas.remove();
        }
      };
    }
  };
}

// chamber.js
var { sin: sin2, cos: cos2, PI: PI2, max, min, abs, floor, hypot } = Math;
var STEP = 1.5;
var RADIUS = 22;
var LOSS = 45e-4;
var GAP = 3.4;
var margin = 60;
function randomSource(seed) {
  return () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296;
}
var clamp = (x, a, b) => min(b, max(a, x));
var gaussian = (rnd) => (rnd() + rnd() + rnd() + rnd() + rnd() + rnd() - 3) * Math.SQRT2;
function flight(rnd, kind, t, start, h, p, q, speed, red, life) {
  const light = kind === "light" || kind === "delta";
  const loss = LOSS * (light ? 1 : 0.12);
  const weight = (1 + 0.4 * min(1, 8 / p)) * (kind === "delta" ? 0.7 : 1);
  let { x, y } = start;
  let acc = 0, turned = 0, distance = 0;
  const points = [{ x, y, h }];
  const dots = [];
  while (p > 0.08 && x > -margin && x < 1024 + margin && y > -margin && y < 1024 + margin) {
    const bend = q * STEP / (p * RADIUS);
    turned += abs(bend);
    const fade = light ? 1 : clamp((1.2 * PI2 - turned) / (0.4 * PI2), 0, 1);
    if (fade <= 0) break;
    h += bend + gaussian(rnd) * 0.02 * Math.sqrt(STEP) / max(0.3, p);
    const dx = cos2(h), dy = sin2(h);
    x += STEP * dx;
    y += STEP * dy;
    points.push({ x, y, h });
    const ion = 1 + 1.6 / p;
    p -= STEP * loss * (1 + 0.5 * (ion - 1));
    const spacing = max(0.9, GAP / ion);
    const thin = 0.6 + 0.4 * spacing / GAP;
    acc += STEP;
    distance += STEP;
    while (acc >= spacing) {
      acc -= spacing;
      dots.push({
        x: x - dx * acc + gaussian(rnd) * 0.4,
        y: y - dy * acc + gaussian(rnd) * 0.4,
        r: 1.15 * weight * (0.25 + 0.75 * fade) * thin * (0.75 + 0.5 * rnd()),
        s: distance - acc
      });
    }
  }
  return { kind, start: t, end: t + distance / speed, speed, points, dots, red, life, light };
}
function distanceAt(track, t) {
  return max(0, min(track.end, t) - track.start) * track.speed;
}
function positionAt(track, t) {
  const f = distanceAt(track, t) / STEP;
  const i = min(floor(f), track.points.length - 1);
  const a = track.points[i], b = track.points[i + 1] || a;
  return {
    x: a.x + (b.x - a.x) * (f - i),
    y: a.y + (b.y - a.y) * (f - i),
    h: a.h + (b.h - a.h) * (f - i)
  };
}
function chamber(seed = 71) {
  const rnd = randomSource(seed);
  const between = (a, b) => a + (b - a) * rnd();
  const sign = () => rnd() < 0.5 ? -1 : 1;
  let tracks = [], vertices = [];
  let nextBeam = -16, nextStray = -15.8;
  let lastAccent = -Infinity, lastHit = -Infinity, load = 0, follow;
  function launch(...args) {
    const track = flight(rnd, ...args);
    tracks.push(track);
    return track;
  }
  function feed(t) {
    while (min(nextBeam, nextStray) <= t) {
      if (nextStray < nextBeam) {
        const a = floor(rnd() * 4) * PI2 / 2;
        const across = between(-460, 460);
        const source = {
          x: 512 - 534 * cos2(a) - across * sin2(a),
          y: 512 - 534 * sin2(a) + across * cos2(a)
        };
        launch(
          "stray",
          nextStray,
          source,
          a + between(-0.73, 0.73),
          between(12, 45),
          sign(),
          between(185, 320),
          false,
          11
        );
        nextStray += between(1.25, 2.4);
      } else {
        const y = clamp(556 + 90 * sin2(nextBeam * 0.27) + gaussian(rnd) * 150, 150, 914);
        launch(
          "beam",
          nextBeam,
          { x: -20, y },
          0.12 * sin2(nextBeam * 0.4) + gaussian(rnd) * 0.045,
          between(48, 90),
          -1,
          between(244, 322),
          false,
          9
        );
        nextBeam += between(0.77, 1.13);
      }
    }
    tracks = tracks.filter((track) => track.end + track.life > t);
    vertices = vertices.filter((vertex) => vertex.t + 1 > t);
  }
  function target(t, bass, knock) {
    let best, high = -Infinity;
    const recent = vertices.at(-1);
    for (const track of tracks) {
      if (track.light || t <= track.start || t >= track.end) continue;
      const at = positionAt(track, t);
      const edge = min(at.x, at.y, 1024 - at.x, 1024 - at.y);
      if (edge < 18) continue;
      const fresh = min(1, distanceAt(track, t) / 118);
      const room = min(1, edge / 245);
      const spacing = recent ? min(1, hypot(recent.x - at.x, recent.y - at.y) / 180) : 1;
      const preferred = track.kind === (bass ? "beam" : "heavy");
      const entry = clamp((at.x - 145) / 265, 0, 1);
      const answer = track === follow && !bass && !knock && edge > 145 && t - track.start > 0.14 && t - track.start < 1.35;
      const score = (answer ? 3.4 : 0) + 2.6 * room + 1.5 * fresh + spacing + entry * 2.15 + (preferred ? 0.93 : 0) - (track.kind === "stray" ? 0.6 : 0) + rnd() * 0.71;
      if (score > high) {
        high = score;
        best = { track, at };
      }
    }
    return best;
  }
  function hit(t, bass, melody, knock) {
    const main = bass || melody;
    const source = target(t, !!bass, !main);
    if (!source) return;
    const { track, at } = source;
    const energy = clamp((main || knock).amount, 0, 1);
    const pitch = (melody || bass || knock).pitch;
    const pitchFraction = Number.isFinite(pitch) ? (pitch % 1200 + 1200) % 1200 / 1200 : rnd();
    const cross = (512 - at.y) * cos2(at.h) - (512 - at.x) * sin2(at.h);
    const hand = abs(cross) > 185 && rnd() < 0.78 ? Math.sign(cross) : sign();
    const busy = load * Math.exp(-(t - lastHit) / 1.35);
    const space = 1 / (1 + 0.22 * busy);
    const accent = !!main && (t - lastAccent > 9 || t - lastAccent > 5.6 && !!bass && (!!melody || energy > 0.78));
    if (accent) lastAccent = t;
    const red = accent || track.red && t - lastAccent < 1.1 && !!main;
    const life = red ? 7.3 : 2.8 + 9 * space;
    if (!main) {
      launch("delta", t, at, at.h + hand * 0.15, 1 + pitchFraction * 1.3, hand, 380, false, 4);
      vertices.push({ ...at, t, energy: 0.23, red: false });
      return;
    }
    load = busy + 1;
    lastHit = t;
    track.end = t;
    if (accent) track.red = true;
    if (track.kind === "stray") track.kind = "heavy";
    track.life = life;
    const joint = bass && melody;
    const spread = bass ? between(0.38, 1.04) : between(0.15, 0.57);
    const angle = at.h + hand * spread;
    const vertex = {
      ...at,
      t,
      red,
      energy: joint ? 1 : bass ? 0.6 + 0.4 * energy : 0.38 + 0.4 * energy
    };
    vertices.push(vertex);
    const heavy = (heading, q) => launch(
      "heavy",
      t,
      at,
      heading,
      between(9, 23) + energy * 9,
      q,
      between(245, 355) + energy * 94,
      red,
      life
    );
    const curl = (heading, p, q) => launch("light", t, at, heading, p, q, between(320, 435) + 65 * energy, red, life);
    follow = heavy(angle, hand);
    if (bass && (accent || rnd() < 0.8 * space)) heavy(at.h - hand * between(0.35, 1.55), -hand);
    const momentum = 1.1 + (1 + pitchFraction * 3.7 + energy) * space;
    if (melody || accent || rnd() < 0.5 * space) {
      const p = accent ? between(4.5, 6.45) : melody ? momentum : between(0.95, 2.1);
      curl(at.h - hand * between(0.08, 0.48), p, -hand);
    }
    if (accent || joint && rnd() < space * 0.65)
      curl(at.h + hand * 0.12, between(1.1, 2.85), hand);
    if (accent) heavy(at.h + hand * between(1.7, 2.7), -hand);
  }
  for (const t of [
    -11,
    -9.8,
    -8.6,
    -7.3,
    -6.1,
    -5.4,
    -4.2,
    -3.9,
    -3.45,
    -3.1,
    -2.65,
    -2.1,
    -1.94,
    -1.6,
    -1.24
  ]) {
    feed(t);
    const pulse = { amount: t === -3.1 ? 1 : 0.68 };
    hit(t, t === -2.1 ? null : pulse, t >= -3.1 ? pulse : null);
  }
  feed(0);
  load = 0;
  return function advance(t, pulses = []) {
    for (let i = 0; i < pulses.length; ) {
      const when = pulses[i].t;
      let bass, melody, knock;
      do {
        const p = pulses[i++];
        if (!(p.amount > 0)) continue;
        if (p.name === "flare" && (!bass || p.amount > bass.amount)) bass = p;
        if (p.name === "reply" && (!melody || p.amount > melody.amount)) melody = p;
        if (p.name === "knock") knock = p;
      } while (i < pulses.length && pulses[i].t === when);
      if ((bass || melody || knock) && when <= t) {
        feed(when);
        hit(when, bass, melody, knock);
      }
    }
    feed(t);
    return { tracks, vertices };
  };
}

// sf12.js
var { PI: PI3, min: min2, max: max2, floor: floor2, ceil, cos: cos3, sin: sin3 } = Math;
var paper = "#ded5af";
var chalk = "#fff6cf";
var SIZE = 1024;
function layer(w, h) {
  const canvas = typeof OffscreenCanvas !== "undefined" ? new OffscreenCanvas(w, h) : document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  return canvas.getContext("2d");
}
function dot(c, x, y, r) {
  c.moveTo(x + r, y);
  c.arc(x, y, r, 0, 2 * PI3);
}
function background() {
  const c = layer(SIZE, SIZE);
  const rnd = randomSource(71);
  const grain = c.createImageData(SIZE, SIZE);
  for (let y = 0; y < SIZE; y++)
    for (let x = 0; x < SIZE; x++) {
      const i = (x + SIZE * y) * 4;
      const r = ((x - 510) ** 2 + (y - 465) ** 2) / 512 ** 2;
      const noise = (rnd() + rnd() - 1) * 14;
      const tone = 53 - r * 7 + noise;
      grain.data[i] = tone;
      grain.data[i + 1] = tone + 0.5;
      grain.data[i + 2] = tone - 5;
      grain.data[i + 3] = 255;
    }
  c.putImageData(grain, 0, 0);
  c.fillStyle = paper;
  for (let i = 0; i < 1400; i++) {
    c.globalAlpha = 0.12 + 0.3 * rnd();
    c.beginPath();
    dot(c, rnd() * SIZE, rnd() * SIZE, 0.44 + rnd() * 0.86);
    c.fill();
  }
  c.globalAlpha = 0.49;
  c.beginPath();
  for (let i = 0; i < 5; i++)
    for (let j = 0; j < 5; j++) {
      const x = SIZE * (0.1 + i * 0.2) + 6 * rnd() - 3, y = SIZE * (0.1 + j * 0.2) + 6 * rnd() - 3;
      c.moveTo(x - 7, y);
      c.lineTo(x + 7, y);
      c.moveTo(x, y - 7);
      c.lineTo(x, y + 7);
    }
  c.strokeStyle = paper;
  c.lineWidth = 1.25;
  c.stroke();
  return c.getImageData(0, 0, SIZE, SIZE);
}
function develop({ dots, red }) {
  const offsets = new Uint32Array(dots.length + 1);
  const pixels = [];
  const coverage = [];
  for (const [i, d] of dots.entries()) {
    const r = d.r * (red ? 1.42 : 1);
    const left = max2(0, ceil(d.x - r - 1)), right = min2(SIZE, floor2(d.x + r) + 1);
    const bottom = min2(SIZE, floor2(d.y + r) + 1);
    for (let y = max2(0, ceil(d.y - r - 1)); y < bottom; y++) {
      for (let x = left; x < right; x++) {
        const dx = x + 0.5 - d.x, dy = y + 0.5 - d.y;
        const alpha = r + 0.5 - Math.sqrt(dx * dx + dy * dy);
        if (alpha > 0) {
          pixels.push(4 * (y * SIZE + x));
          coverage.push(min2(alpha, 1));
        }
      }
    }
    offsets[i + 1] = pixels.length;
  }
  return { pixels: new Uint32Array(pixels), coverage: new Float32Array(coverage), offsets, red };
}
function expose(cache, data, track, t, levels) {
  const distance = distanceAt(track, t);
  let stamp = cache.get(track);
  if (!stamp || stamp.red !== track.red) {
    stamp = develop(track);
    cache.set(track, stamp);
  }
  const { pixels, coverage, offsets, red } = stamp;
  const old = max2(0, t - track.end) / track.life;
  const opacity = red ? 1 : track.kind === "stray" ? 0.37 : track.kind === "beam" ? 0.72 : track.light ? 0.98 : 0.88;
  const ink = (1 - old) ** 1.65 * opacity;
  const lift = levels ? 0.28 * levels[track.light ? 1 : 0] : 0;
  const r = (red ? 240 : 222) + lift * 70;
  const g = (red ? 96 : 213) + lift * 190;
  const b = (red ? 49 : 175) + lift * 160;
  const count = visibleDots(track.dots, distance);
  for (let j = 0; j < offsets[count]; j++) {
    const i = pixels[j], a = coverage[j] * ink;
    data[i] += (r - data[i]) * a;
    data[i + 1] += (g - data[i + 1]) * a;
    data[i + 2] += (b - data[i + 2]) * a;
  }
  return count;
}
function visibleDots(dots, s) {
  let lo = 0, hi = dots.length;
  while (lo < hi) {
    const i = lo + hi >> 1;
    if (dots[i].s <= s) lo = i + 1;
    else hi = i;
  }
  return lo;
}
function halo(c, x, y, r, red, amount) {
  const glow = c.createRadialGradient(x, y, 0, x, y, r);
  glow.addColorStop(0, red ? "#ff7842" : "#ffedb8");
  glow.addColorStop(0.23, red ? "#ff672d65" : "#ffdf9265");
  glow.addColorStop(1, red ? "#ff602600" : "#ffdc8800");
  c.globalAlpha = amount;
  c.fillStyle = glow;
  c.fillRect(x - r, y - r, 2 * r, 2 * r);
}
function leadingEdge(c, track, t, count) {
  if (t >= track.end || track.kind === "stray") return;
  const { x, y } = positionAt(track, t);
  const strength = track.kind === "beam" ? 0.54 : track.kind === "delta" ? 0.46 : 1;
  const s = distanceAt(track, t);
  const hot = track.red;
  halo(c, x, y, hot ? 26 : 17, hot, strength * 0.65);
  c.fillStyle = hot ? "#ffb066" : chalk;
  const dots = track.dots;
  c.globalAlpha = 0.86 * strength;
  c.beginPath();
  for (let i = count - 1; i >= 0 && dots[i].s > s - 48; i--) {
    const d = dots[i];
    dot(c, d.x, d.y, d.r * (hot ? 1.8 : 1.5) * (1 - (s - d.s) / 70));
  }
  c.fill();
  c.globalAlpha = strength;
  c.fillStyle = chalk;
  c.beginPath();
  dot(c, x, y, hot ? 3.1 : 2.35);
  c.fill();
}
function collision(c, { x, y, h, t, energy, red }, now) {
  const age = now - t;
  if (age < 0 || age >= 0.62) return;
  const flash = Math.exp(-age * 8);
  const heat = energy * (1 - age / 0.62) ** 2;
  halo(c, x, y, 26 + 62 * energy + 80 * age, red, heat);
  c.fillStyle = red ? "#ff9e58" : chalk;
  c.globalAlpha = heat;
  c.beginPath();
  for (let i = 0; i < 22; i++) {
    const a = h + i * 2.4;
    const r = (1 - flash * 0.91) * energy * (7 + i * 17 % 33);
    dot(c, x + cos3(a) * r, y + sin3(a) * r, 1 + i % 3 * 0.5);
  }
  c.fill();
  c.globalAlpha = min2(1, flash * 1.7);
  c.fillStyle = "#fffce1";
  c.beginPath();
  dot(c, x, y, 2.5 + flash * 6 * energy);
  c.fill();
}
function plate(c, reducedMotion = false) {
  const glass = background();
  const image = c.createImageData(SIZE, SIZE);
  const cache = /* @__PURE__ */ new WeakMap();
  const low = envelope(), high = envelope();
  let advance, origin, last, previousLevels;
  return (picture) => {
    const { t, pulses, reset } = picture;
    if (!advance || reset || t < last) {
      advance = chamber();
      origin = picture.resetAt ?? t;
    } else if (last === t && !pulses.length) return;
    last = t;
    let levels;
    if (reducedMotion) {
      levels = [low(picture, "flare"), high(picture, "reply")].map((v) => Math.round(v * 20) / 20);
      if (!reset && levels.every((v, i) => v === previousLevels?.[i])) return;
      previousLevels = levels;
    }
    const now = reducedMotion ? 0 : t - origin;
    const hits = reducedMotion ? [] : pulses.map((p) => ({ ...p, t: p.t - origin }));
    const { tracks, vertices } = advance(now, hits);
    image.data.set(glass.data);
    const counts = tracks.map((track) => expose(cache, image.data, track, now, levels));
    c.putImageData(image, 0, 0);
    if (!reducedMotion) {
      tracks.forEach((track, i) => leadingEdge(c, track, now, counts[i]));
      for (const v of vertices) collision(c, v, now);
    }
    c.globalAlpha = 1;
    c.fillStyle = "#cac4a2";
    c.beginPath();
    c.rect(0, 0, SIZE, SIZE);
    c.roundRect(10, 10, SIZE - 20, SIZE - 20, 32);
    c.fill("evenodd");
  };
}

// surface.js
function mountPlate(root, reducedMotion, fail) {
  return mountSurface(
    root,
    "SF12",
    reducedMotion,
    fail,
    (context) => plate(context, reducedMotion),
    new URL("./stray-signals-worker.js", import.meta.url)
  );
}
function combinePictures(pending, frame) {
  if (!pending || frame.reset) return frame;
  return {
    ...frame,
    reset: pending.reset,
    resetAt: pending.resetAt ?? (pending.reset ? pending.t : void 0),
    pulses: pending.pulses.concat(frame.pulses)
  };
}
function mountSurface(root, name, reducedMotion, fail, renderPrint, workerURL, width = 1024) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = 1024;
  let worker, render, pending, busy = false;
  if (canvas.transferControlToOffscreen && typeof Worker !== "undefined") {
    worker = new Worker(workerURL, { type: "module" });
    try {
      const surface = canvas.transferControlToOffscreen();
      worker.postMessage({ canvas: surface, name, reducedMotion }, [surface]);
    } catch (error) {
      worker.terminate();
      throw error;
    }
    worker.onmessageerror = worker.onerror = fail;
    render = (frame) => {
      if (busy) pending = name === "SF12" ? combinePictures(pending, frame) : frame;
      else {
        busy = true;
        worker.postMessage(frame);
      }
    };
    worker.onmessage = () => {
      busy = false;
      if (!canvas.dataset.ready) canvas.dataset.ready = "true";
      if (pending) {
        const next = pending;
        pending = null;
        try {
          render(next);
        } catch (error) {
          fail(error);
        }
      }
    };
  } else {
    render = renderPrint(canvas.getContext("2d"), name, reducedMotion);
    canvas.dataset.ready = "true";
  }
  root.append(canvas);
  return {
    resize() {
    },
    draw: render,
    dispose() {
      if (worker) {
        worker.onmessage = worker.onmessageerror = worker.onerror = null;
        worker.terminate();
      }
      canvas.remove();
    }
  };
}

// stray-signals.js
function chamberPulses(events) {
  const pulses = [];
  for (const { kind, t, v, at } of events) {
    const name = kind === "bass" || kind === "bassheld" ? "flare" : kind === "melody" ? "reply" : kind === "arp" || kind === "glint" ? "knock" : null;
    if (name) pulses.push({ name, t, amount: v ?? (name === "flare" ? 1 : 0.65), pitch: at });
  }
  return pulses;
}
function modeFrames(name) {
  const mapping = twoLights("melody");
  const seen = /* @__PURE__ */ new Map();
  let previous;
  return (now, queue = []) => {
    if (!Number.isFinite(now)) {
      previous = void 0;
      seen.clear();
      return mapping.map({ t: 0, reset: true, state: "stopped", cues: [] });
    }
    const reset = previous == null || now < previous || now - previous > 0.25;
    previous = now;
    if (reset) seen.clear();
    for (const [seq, t] of seen) if (now - t >= 0.25) seen.delete(seq);
    const due = [];
    for (const e of queue) {
      if (e.t > now) break;
      if (e.ghost || !Number.isFinite(e.t) || now - e.t >= (reset ? 0.05 : 0.25)) continue;
      if (e.seq != null) {
        if (seen.has(e.seq)) continue;
        seen.set(e.seq, e.t);
      }
      due.push(e);
    }
    return name === "SF12" ? { t: now, reset, state: "running", pulses: chamberPulses(due), values: {} } : mapping.map({ t: now, reset, state: "running", cues: synth(due) });
  };
}
var studies = Object.freeze(["SF12", "Tidal", "Epicycle"]);
var sf12 = "https://github.com/igr/gart/blob/b1d72bb12787bf58975272a1e7d43d32d7f31dc3/arts/sf/sf12.png";
var installed = /* @__PURE__ */ new WeakMap();
function installModeCollapse(stage, { initialStudy } = {}) {
  return installSwitcher(
    stage,
    initialStudy,
    studies,
    (name) => name === "SF12" ? sf12 : null,
    (root, name, reduced, fail) => mountPlate(root, reduced, fail)
  );
}
function installSwitcher(stage, initialStudy, names, original, mountPrint) {
  if (installed.has(stage)) return installed.get(stage);
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const observer = new ResizeObserver(resize);
  const toolbar = document.createElement("div");
  toolbar.id = "signals-bar";
  toolbar.innerHTML = `
    <button type="button" class="chip sel" aria-pressed="true">Wheel</button>
    <button type="button" class="chip" aria-pressed="false">Art</button>
    <select aria-label="Stray Signals study"></select>
    <a target="_blank" rel="noopener noreferrer" hidden>Igor Spasić ↗</a>
    <span role="status"></span>`;
  const [wheel, art] = toolbar.querySelectorAll("button");
  const picker = toolbar.querySelector("select");
  const credit = toolbar.querySelector("a");
  const message = toolbar.querySelector("span");
  for (const name of names) {
    picker.add(new Option(name, name));
  }
  const surface = document.createElement("div");
  surface.id = "signals-stage";
  surface.hidden = true;
  stage.before(toolbar);
  stage.append(surface);
  const styles = document.createElement("style");
  styles.textContent = `
    #signals-bar {display:flex; gap:6px; align-items:center; flex-wrap:wrap; margin-top:8px}
    #signals-bar select {padding:6px 9px; min-width:0; max-width:45%; font-size:14px; background:var(--chip,#202634);border:1px solid #343b4b;border-radius:10px;color:inherit}
    #signals-bar a {font-size:12px; color:var(--muted); margin-left:auto}
    #signals-bar span:empty {display:none}
    #signals-stage {position:absolute; inset:0; overflow:hidden; border-radius:10px;
      background:radial-gradient(ellipse at center,#102024,#080d11 74%)}
    #signals-stage canvas {width:100%;height:100%;object-fit:contain;display:block}
    #signals-stage:has(canvas:not([data-ready])).print::after {
      content:"Drawing…";position:absolute;top:48%;left:44%;color:#eee}
    #stagebody.show-art > :not(#signals-stage) {visibility:hidden;pointer-events:none}
  `;
  document.head.append(styles);
  let work, next, picture, disposed = false;
  function showWheel() {
    work?.dispose();
    work = next = picture = void 0;
    stage.classList.remove("show-art");
    surface.hidden = credit.hidden = true;
    wheel.classList.add("sel");
    art.classList.remove("sel");
    wheel.setAttribute("aria-pressed", "true");
    art.setAttribute("aria-pressed", "false");
    message.textContent = "";
  }
  function failed() {
    showWheel();
    message.textContent = "Art unavailable";
  }
  function resize() {
    if (!work || !surface.clientWidth || !surface.clientHeight) return;
    try {
      work.resize(surface.clientWidth, surface.clientHeight, Math.min(devicePixelRatio, 1.5));
      work.draw({ ...picture, reset: picture.state === "stopped", pulses: [] });
    } catch {
      failed();
    }
  }
  function showArt() {
    if (disposed) return;
    showWheel();
    const name = picker.value;
    const print = original(name);
    surface.classList.toggle("print", Boolean(print));
    surface.hidden = false;
    stage.classList.add("show-art");
    wheel.classList.remove("sel");
    art.classList.add("sel");
    wheel.setAttribute("aria-pressed", "false");
    art.setAttribute("aria-pressed", "true");
    credit.hidden = !print;
    if (print) credit.href = print;
    try {
      work = print ? mountPrint(surface, name, motion.matches, failed) : study(name).mount(surface, { reducedMotion: motion.matches });
      next = modeFrames(name);
      picture = next(null);
      resize();
    } catch {
      failed();
    }
  }
  wheel.onclick = showWheel;
  art.onclick = () => {
    if (!work) showArt();
  };
  picker.onchange = showArt;
  const updateMotion = () => {
    if (work) showArt();
  };
  motion.addEventListener("change", updateMotion);
  observer.observe(surface);
  function frame(now, queue) {
    if (!work) return;
    try {
      if (!surface.clientWidth || !surface.clientHeight) {
        if (picture.state !== "stopped") picture = next(null);
        return;
      }
      if (now == null && picture.state === "stopped") return;
      picture = next(now, queue);
      work.draw(picture);
    } catch {
      failed();
    }
  }
  function select(name) {
    if (disposed) return;
    if (!names.includes(name)) return showWheel();
    if (work && picker.value === name) return;
    picker.value = name;
    showArt();
  }
  function dispose() {
    if (disposed) return;
    disposed = true;
    observer.disconnect();
    motion.removeEventListener("change", updateMotion);
    showWheel();
    toolbar.remove();
    surface.remove();
    styles.remove();
    installed.delete(stage);
  }
  const controls = {
    frame,
    select,
    dispose,
    get study() {
      return work ? picker.value : null;
    }
  };
  installed.set(stage, controls);
  select(initialStudy);
  return controls;
}
export {
  installModeCollapse,
  studies,
  version
};
