/*!
Stray Signals 0.2.0
Original project code · BSD-2-Clause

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

Overtone · Igor Spasić · Gȧrt
Stray Signals code · BSD-2-Clause
Upstream · BSD-2-Clause
https://github.com/igr/gart/blob/b1d72bb12787bf58975272a1e7d43d32d7f31dc3/arts/retro/src/retro/overtone/Overtone.kt
Adaptation · Stray Signals
Canvas port with five visual voices, a sun that orbits every 24 beats and adjustable refraction. The 45 harmonic strings return to their resting positions on Stop.

Substrate · Jared S Tarbell · Substrate (2003)
Stray Signals code · BSD-2-Clause
https://www.jaredstarbell.com/algorithms/substrate/
Stray Signals independently implemented the published perpendicular growth rule with new brushes, palette, musical gestures and a renewing sheet. No Tarbell or XScreenSaver code or images are included.

Aestus Lagoon · Igor Spasić · Gȧrt
Stray Signals code · BSD-2-Clause
Upstream · BSD-2-Clause
https://github.com/igr/gart/blob/b1d72bb12787bf58975272a1e7d43d32d7f31dc3/arts/pixelmania/src/pixelmania/aestus/Aestus.kt
Adaptation · Stray Signals
Canvas port of the Lagoon palette and stippled bands with seeded grain spacing, a beat-driven current, travelling wakes and spray from five voices.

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
var version = "0.2.0";

// timing.js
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
function beatClock() {
  let last, beats = 0, period;
  const coast = (seconds) => Math.min(seconds, 2) / period;
  return (now, ticks) => {
    for (const tick of ticks) {
      if (tick.t > now || tick.t <= last) continue;
      if (last != null) {
        const dt = tick.t - last;
        const measured = dt / tick.beats;
        if (period && measured > 1.4) {
          beats += coast(dt);
        } else {
          beats += period && Math.abs(measured - period) > 0.02 ? coast(dt) : tick.beats;
          period = measured;
        }
      }
      last = tick.t;
    }
    return beats + (period ? coast(Math.max(0, now - last)) : 0);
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
  const radius2 = scale * (0.075 + power * 0.1);
  const glow = ctx.createRadialGradient(x, y, 0, x, y, radius2);
  for (const [p, alpha] of [
    [0, 1],
    [0.09, 0.65],
    [0.3, 0.17],
    [1, 0]
  ]) {
    glow.addColorStop(p, "rgba(" + color + "," + alpha + ")");
  }
  ctx.fillStyle = glow;
  ctx.fillRect(x - radius2, y - radius2, 2 * radius2, 2 * radius2);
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
        canvas,
        resize(width3, height3, ratio) {
          w = width3;
          h = height3;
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
    const dx2 = cos2(h), dy = sin2(h);
    x += STEP * dx2;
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
        x: x - dx2 * acc + gaussian(rnd) * 0.4,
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
      const at2 = positionAt(track, t);
      const edge = min(at2.x, at2.y, 1024 - at2.x, 1024 - at2.y);
      if (edge < 18) continue;
      const fresh = min(1, distanceAt(track, t) / 118);
      const room = min(1, edge / 245);
      const spacing = recent ? min(1, hypot(recent.x - at2.x, recent.y - at2.y) / 180) : 1;
      const preferred = track.kind === (bass ? "beam" : "heavy");
      const entry = clamp((at2.x - 145) / 265, 0, 1);
      const answer = track === follow && !bass && !knock && edge > 145 && t - track.start > 0.14 && t - track.start < 1.35;
      const score = (answer ? 3.4 : 0) + 2.6 * room + 1.5 * fresh + spacing + entry * 2.15 + (preferred ? 0.93 : 0) - (track.kind === "stray" ? 0.6 : 0) + rnd() * 0.71;
      if (score > high) {
        high = score;
        best = { track, at: at2 };
      }
    }
    return best;
  }
  function hit(t, bass, melody, knock) {
    const main = bass || melody;
    const source = target(t, !!bass, !main);
    if (!source) return;
    const { track, at: at2 } = source;
    const energy = clamp((main || knock).amount, 0, 1);
    const pitch = (melody || bass || knock).pitch;
    const pitchFraction = Number.isFinite(pitch) ? (pitch % 1200 + 1200) % 1200 / 1200 : rnd();
    const cross = (512 - at2.y) * cos2(at2.h) - (512 - at2.x) * sin2(at2.h);
    const hand = abs(cross) > 185 && rnd() < 0.78 ? Math.sign(cross) : sign();
    const busy = load * Math.exp(-(t - lastHit) / 1.35);
    const space = 1 / (1 + 0.22 * busy);
    const accent = !!main && (t - lastAccent > 9 || t - lastAccent > 5.6 && !!bass && (!!melody || energy > 0.78));
    if (accent) lastAccent = t;
    const red = accent || track.red && t - lastAccent < 1.1 && !!main;
    const life = red ? 7.3 : 2.8 + 9 * space;
    if (!main) {
      launch("delta", t, at2, at2.h + hand * 0.15, 1 + pitchFraction * 1.3, hand, 380, false, 4);
      vertices.push({ ...at2, t, energy: 0.23, red: false });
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
    const angle = at2.h + hand * spread;
    const vertex = {
      ...at2,
      t,
      red,
      energy: joint ? 1 : bass ? 0.6 + 0.4 * energy : 0.38 + 0.4 * energy
    };
    vertices.push(vertex);
    const heavy = (heading, q) => launch(
      "heavy",
      t,
      at2,
      heading,
      between(9, 23) + energy * 9,
      q,
      between(245, 355) + energy * 94,
      red,
      life
    );
    const curl = (heading, p, q) => launch("light", t, at2, heading, p, q, between(320, 435) + 65 * energy, red, life);
    follow = heavy(angle, hand);
    if (bass && (accent || rnd() < 0.8 * space)) heavy(at2.h - hand * between(0.35, 1.55), -hand);
    const momentum = 1.1 + (1 + pitchFraction * 3.7 + energy) * space;
    if (melody || accent || rnd() < 0.5 * space) {
      const p = accent ? between(4.5, 6.45) : melody ? momentum : between(0.95, 2.1);
      curl(at2.h - hand * between(0.08, 0.48), p, -hand);
    }
    if (accent || joint && rnd() < space * 0.65)
      curl(at2.h + hand * 0.12, between(1.1, 2.85), hand);
    if (accent) heavy(at2.h + hand * between(1.7, 2.7), -hand);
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
        const dx2 = x + 0.5 - d.x, dy = y + 0.5 - d.y;
        const alpha = r + 0.5 - Math.sqrt(dx2 * dx2 + dy * dy);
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
  const ink2 = (1 - old) ** 1.65 * opacity;
  const lift = levels ? 0.28 * levels[track.light ? 1 : 0] : 0;
  const r = (red ? 240 : 222) + lift * 70;
  const g = (red ? 96 : 213) + lift * 190;
  const b = (red ? 49 : 175) + lift * 160;
  const count2 = visibleDots(track.dots, distance);
  for (let j = 0; j < offsets[count2]; j++) {
    const i = pixels[j], a = coverage[j] * ink2;
    data[i] += (r - data[i]) * a;
    data[i + 1] += (g - data[i + 1]) * a;
    data[i + 2] += (b - data[i + 2]) * a;
  }
  return count2;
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
function leadingEdge(c, track, t, count2) {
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
  for (let i = count2 - 1; i >= 0 && dots[i].s > s - 48; i--) {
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

// overtone.js
var { sin: sin4, cos: cos4, exp, PI: PI4, abs: abs2, tanh, min: min3, max: max3 } = Math;
var count = 45;
var radius = 348.16;
var bell = (x) => exp(-x * x);
var clamp2 = (x) => min3(1, max3(0, x));
function note(pulse, index2) {
  const { name, t, source, pitch } = pulse;
  const degree = Number.isFinite(pitch) ? (pitch / 1200 % 1 + 1) % 1 : index2 * 0.382 % 1;
  const sustain = min3(6, max3(0, pulse.duration || 0));
  const low = source === "kick" || source === "heart" || source === "tom";
  const high = source === "hat" || source === "ohat";
  const hold = name === "chord" && source === "chord" ? sustain : name === "bass" || name === "melody" ? min3(1.5, sustain) * 0.55 : 0;
  const tail = { bass: 2.2, chord: 3.4, melody: 2.5, pluck: 1.4, drum: 0.72 }[name];
  return {
    name,
    t,
    degree,
    low,
    high,
    hold,
    tail,
    amount: clamp2(pulse.amount),
    end: t + hold + tail
  };
}
function resonator(reduced = false) {
  let clock, last, history, serial;
  return ({ t, pulses, reset, values }) => {
    if (!clock || reset || t < last) {
      clock = beatClock();
      history = [];
      serial = {};
    }
    last = t;
    const beat = clock(
      t,
      pulses.filter((p) => p.name === "clock")
    );
    for (const p of pulses) {
      if (p.name === "clock" || p.t > t || !(p.amount > 0)) continue;
      serial[p.name] = (serial[p.name] || 0) + 1;
      history.push(note(p, serial[p.name]));
    }
    history = history.filter((p) => t < p.end);
    const strings = Array.from({ length: count }, () => ({ mix: 0, shift: 0, pressure: 0 }));
    const strikes = [];
    let chord = 0, swell = 0;
    for (const hit of history) {
      const age = t - hit.t;
      const fade = clamp2((age - hit.hold) / hit.tail);
      const rise = 1 - (hit.name === "drum" ? 0.4 : 0.87) * exp(-age * 36);
      const power = hit.amount * rise * (1 - fade) ** 2;
      const { name, degree } = hit;
      if (name === "drum") {
        strikes.push({
          y: hit.low ? 0.84 - age * 1.6 : 0.13 + age * 1.52,
          width: hit.high ? 0.038 : 0.09,
          high: hit.high,
          power
        });
        continue;
      }
      if (name === "chord") {
        chord += power * (1 - exp(-3 * age)) * cos4(2 * PI4 * degree);
      }
      if (name === "bass") swell += power;
      for (let i = 0; i < count; i++) {
        const k = i + 1, s = strings[i];
        if (name === "bass") {
          if (k > 7) break;
          const pull = power * bell(i / 2.2);
          s.mix += 2.4 * pull * cos4(5.8 * age - 0.56 * i + degree * 1.5);
          s.pressure += pull;
        } else if (name === "melody") {
          const pull = power * bell((k - 3 - 7 * degree - 3 * age) / 2.6);
          s.shift += pull * 1.75 * cos4(4 * age - 0.48 * k);
          s.mix += pull * sin4(4 * age - 0.48 * k);
          s.pressure += pull;
        } else if (name === "pluck") {
          const pull = power * bell((k - 10 - 8 * degree - 36 * age) / 4.4);
          s.shift += pull * 2.5;
          s.pressure += pull * 2;
        } else if (name === "chord") {
          const pull = power * bell((k - 10) / 9);
          s.shift += 0.62 * pull * sin4(0.6 * k - 2 * PI4 * degree - 1.7 * age);
          s.pressure += pull * 0.5;
        }
      }
    }
    const theta = beat * 2 * PI4 / 24;
    const lens = reduced ? 0 : min3(1.5, max3(0, values?.lens ?? 1));
    const sun = {
      x: 512 + (reduced ? 0 : 110 * sin4(theta)),
      y: 573.44 - (reduced ? 0 : 78 * (1 - cos4(theta)) + 5 * sin4(2 * PI4 * beat)),
      strength: min3(
        0.96,
        max3(
          -0.68,
          lens * (clamp2(beat / 2) * (0.24 + 0.19 * sin4(2 * theta)) + 0.54 * tanh(chord) + 0.12 * tanh(swell))
        )
      )
    };
    const exponent = 1 + 0.14 * lens * tanh(chord);
    let room = 0;
    for (const [i, s] of strings.entries()) {
      s.width = (i + 1) ** -exponent;
      room += s.width;
      s.mix = reduced ? 0 : 0.89 * tanh(s.mix);
      s.shift = reduced ? 0 : 0.85 * tanh(s.shift);
      s.pressure = tanh(s.pressure);
    }
    let x = 40;
    for (const s of strings) {
      s.width *= 944 / room;
      s.x = x + s.width / 2;
      x += s.width;
    }
    return { strings, sun, strikes, reduced, active: history.length > 0, beat };
  };
}
function magnification(sun, dx2, dy) {
  const f = max3(0, 1 - (dx2 * dx2 + dy * dy) / (radius * radius));
  return 1 + sun.strength * f * f;
}
function overtone(ctx, reduced = false) {
  const advance = resonator(reduced);
  const back = new Float64Array((count * 12 + 1) * 2);
  let previous;
  return (frame) => {
    const scene = advance(frame);
    if (!frame.reset && !scene.active && previous && !previous.active && scene.beat === previous.beat && scene.sun.strength === previous.sun.strength)
      return;
    previous = scene;
    paint(ctx, scene, back);
  };
}
function paint(c, { strings, sun, strikes, reduced }, back) {
  c.fillStyle = "#cac4a2";
  c.fillRect(0, 0, 1024, 1024);
  const colour = c.createRadialGradient(sun.x, sun.y, 0, sun.x, sun.y, radius);
  colour.addColorStop(0, "#ca4d23");
  colour.addColorStop(0.999, "#ca4d23");
  colour.addColorStop(1, "#33332d");
  c.fillStyle = colour;
  c.beginPath();
  for (let i = 0; i < count; i++) {
    const { x, width: width3, mix: mix2, shift, pressure } = strings[i];
    const k = i + 1;
    const n = k * max3(12, Math.ceil(90 / k));
    if (reduced) {
      c.beginPath();
      c.globalAlpha = 1 - 0.16 * tanh(pressure + strikes.reduce((sum, s) => sum + s.power * (s.high ? k / count : 1), 0));
    }
    for (let j = 0; j <= n; j++) {
      const u = j / n, angle = PI4 * u;
      const y = 40 + 944 * u;
      const phase = k * angle + shift * PI4 * sin4(angle);
      const mode = (1 - abs2(mix2)) * sin4(phase) + mix2 * sin4(phase + angle);
      let cut = 0;
      if (!reduced)
        for (const strike of strikes) {
          const d = (u - strike.y) / strike.width;
          if (abs2(d) < 2.8) cut += strike.power * bell(d) * (strike.high ? k / count : 1);
        }
      const r = width3 * 0.46 * mode * (1 - (reduced ? 0 : 0.13 * pressure + 0.66 * tanh(cut)));
      const dx2 = x - sun.x, dy = y - sun.y;
      const right = magnification(sun, dx2 + r, dy);
      const left = magnification(sun, dx2 - r, dy);
      const px = sun.x + (dx2 + r) * right, py = sun.y + dy * right;
      if (j === 0) c.moveTo(px, py);
      else c.lineTo(px, py);
      back[2 * j] = sun.x + (dx2 - r) * left;
      back[2 * j + 1] = sun.y + dy * left;
    }
    for (let j = n - 1; j >= 0; j--) c.lineTo(back[2 * j], back[2 * j + 1]);
    c.closePath();
    if (reduced) c.fill();
  }
  if (!reduced) c.fill();
  c.globalAlpha = 1;
}

// ink.js
function packed(hex) {
  const rgb = parseInt(hex.slice(1), 16);
  return new Uint32Array(Uint8Array.of(rgb >> 16, rgb >> 8, rgb, 255).buffer)[0];
}
function mix(a, b, t) {
  const r = 256 - t;
  return ((a & 16711935) * r + (b & 16711935) * t & 4278255360) >>> 8 | (a >>> 8 & 16711935) * r + (b >>> 8 & 16711935) * t & 4278255360;
}

// lagoon.js
var { sin: sin5, cos: cos5, sqrt, PI: PI5, exp: exp2, tanh: tanh2, max: max4, min: min4, floor: floor3, abs: abs3 } = Math;
var width = 1656;
var height = 1024;
var step = 281.6;
var peak = 172;
var dx = 4;
var columns = width / dx + 1;
var tau = 2 * PI5;
var clamp3 = (x) => min4(1, max4(x, 0));
var bell2 = (x) => exp2(-x * x);
var wrap = (x, period) => x - period * floor3(x / period);
var lerp = (a, b, t) => a + (b - a) * t;
function random(seed) {
  return () => (seed = Math.imul(seed, 1664525) + 1013904223 >>> 0) / 4294967296;
}
function profile(i) {
  const rnd = random(638 + 181 * (i + 2));
  const count2 = 13;
  const length = 4800 + i % 4 * 227;
  let knots = [];
  for (let j = -1; j <= count2; j++) {
    const x = j * length / count2;
    knots.push(
      [x, -66 - 148 * rnd()],
      [x + (0.28 + 0.42 * rnd()) * length / count2, 65 + 151 * rnd()]
    );
  }
  for (let j = 0; j < 4; j++) {
    const [x, y] = knots[j];
    knots[count2 * 2 + j] = [x + length, y];
  }
  for (let j = 0; j < 6; j++) {
    const next = [];
    for (let k2 = 1; k2 < knots.length; k2++) {
      const [a, b] = knots[k2 - 1], [x, y] = knots[k2];
      for (const t of [0.25, 0.75]) next.push([lerp(a, x, t), lerp(b, y, t)]);
    }
    knots = next;
  }
  const samples = new Float32Array(length + 1);
  let k = 1;
  for (let x = 0; x <= length; x++) {
    while (knots[k][0] < x) k++;
    const [a, b] = knots[k - 1], [u, v] = knots[k];
    samples[x] = lerp(b, v, (x - a) / (u - a));
  }
  return (x) => {
    const u = wrap(x, length);
    const j = floor3(u);
    return lerp(samples[j], samples[j + 1], u - j);
  };
}
var duration = { bass: 3.35, melody: 2.4, chord: 3.4, pluck: 1.4, drum: 1.3 };
function event(p, id) {
  const phase = Number.isFinite(p.pitch) ? wrap(p.pitch / 1200, 1) : wrap(0.41 + id * 0.382, 1);
  return {
    name: p.name,
    start: p.t,
    power: clamp3(p.amount),
    phase,
    x: width * (0.12 + 0.72 * phase),
    row: 1 + (id + floor3(4 * phase)) % 3,
    high: p.source === "hat" || p.source === "ohat",
    seed: 137 * id + floor3(phase * 300)
  };
}
function wake(edge, x, spread, amount) {
  const a = max4(0, floor3((x - 3 * spread) / dx)), b = min4(columns, (x + 3 * spread) / dx);
  for (let j = a; j < b; j++) {
    const u = (j * dx - x) / spread;
    edge[j] -= amount * (1 - 2 * u * u) * bell2(u);
  }
}
function disturb(offset, row, hit, age, strength) {
  const distance = abs3(row - hit.row);
  if (hit.name === "bass") {
    const t = age - 0.13 * distance;
    if (t < 0) return;
    wake(
      offset,
      hit.x * 0.72 + 340 * t,
      172 + 32 * t,
      170 * strength * (1 - exp2(-15 * t)) * exp2(-0.67 * distance)
    );
  } else if (distance === 0) {
    if (hit.name === "melody") {
      wake(offset, hit.x + age * 110, 75 + age * 42, 76 * strength * (1 - exp2(-25 * age)));
    } else if (hit.name === "drum") {
      const radius2 = age * (hit.high ? 490 : 370);
      for (const sign of [-1, 1]) {
        wake(
          offset,
          hit.x + sign * radius2,
          hit.high ? 34 : 60,
          (hit.high ? 26 : 51) * strength * (1 - exp2(-55 * age))
        );
      }
    }
  }
}
function sea(reduced = false) {
  const layers = Array.from({ length: 8 }, (_, i) => profile(i - 2));
  let clock, history, serial, last;
  return ({ t, pulses, values, reset }) => {
    if (!clock || reset || t < last) {
      clock = beatClock();
      history = [];
      serial = {};
    }
    last = t;
    const beat = reduced ? 0 : clock(
      t,
      pulses.filter((p) => p.name === "clock")
    );
    for (const p of pulses) {
      if (!Object.hasOwn(duration, p.name) || p.t > t || !(p.amount > 0)) continue;
      const id = serial[p.name] || 0;
      serial[p.name] = id + 1;
      history.push(event(p, id));
    }
    history = history.filter((h) => t - h.start < duration[h.name]);
    const swell = reduced ? 1 : max4(0, min4(1.5, values?.swell ?? 1));
    const bands = layers.map(() => ({
      edge: new Float32Array(columns),
      spray: [],
      light: 0
    }));
    let tide = 0, tilt = 0;
    for (const hit of history) {
      const age = t - hit.start, life = age / duration[hit.name];
      const strength = hit.power * (1 - life) ** 1.4;
      const band = bands[hit.row + 2];
      if (reduced) {
        band.light += strength;
      } else if (hit.name === "chord") {
        const push = hit.power * sin5(PI5 * life);
        tilt += push * sin5(tau * hit.phase);
        tide += push * cos5(tau * hit.phase);
      } else {
        for (let i = 0; i < bands.length; i++) disturb(bands[i].edge, i - 2, hit, age, strength);
        if (hit.name === "pluck" || hit.name === "melody" || hit.name === "drum") {
          band.spray.push({ ...hit, age, life });
        }
      }
    }
    const lift = 79 * tanh2(tide), slope = 140 * tanh2(tilt);
    for (let i = 0; i < bands.length; i++) {
      const { edge } = bands[i];
      const row = i - 2;
      const travel = beat * (31 + 7 * i) + i * 137;
      for (let j = 0; j < columns; j++) {
        const x = j * dx, u = x / width;
        const arc = -127 * u * (0.7 - u) / 0.1225;
        const carrier = layers[i](x - travel + 58 * sin5(6e-3 * x + i + 0.26 * beat));
        const cross = 21 * sin5(0.013 * x + i * 3 + 0.43 * beat);
        const shift = 125 * tanh2(((carrier + cross) * swell + edge[j]) / 125);
        edge[j] = row * step + arc + shift - lift + slope * (u - 0.5);
      }
    }
    return { beat, bands };
  };
}
var water = "#0f3550";
var coral = "#e97c6a";
var ink = [
  water,
  "#175968",
  "#1f7a86",
  "#499a95",
  "#6db7a5",
  "#8fd0b4",
  "#b9dbb5",
  "#dce3b7",
  "#f2e6b8",
  "#f4d5a9",
  "#f5c49a",
  "#f5b490",
  "#f2a183"
];
function stipple() {
  const rnd = random(638);
  const dots = [];
  const cells = Array.from({ length: 138 * 30 }, () => []);
  const cell = (x, y) => cells[wrap(x, 138) + wrap(y, 30) * 138];
  let count2 = 0;
  outer: for (let i = 0; i < 4e4 && count2 < 4e3; i++) {
    const x = rnd() * width, depth = rnd() * 360;
    const u = floor3(x / 12), v = floor3(depth / 12);
    for (let a = u - 1; a <= u + 1; a++)
      for (let b = v - 1; b <= v + 1; b++) {
        for (const other of cell(a, b)) {
          const du = abs3(x - other.x), dv = abs3(depth - other.depth);
          if (min4(du, width - du) ** 2 + min4(dv, 360 - dv) ** 2 < 9.6 ** 2) continue outer;
        }
      }
    cell(u, v).push({ x, depth });
    count2++;
    const d = depth + 15 * (rnd() - 0.5);
    const share = clamp3(d < peak ? (d - 36) / (peak - 36) : (360 - d) / (360 - peak));
    const shade = clamp3((depth - 36 + 62 * (rnd() - 0.5)) / 324);
    if (share > 0)
      dots.push(
        x,
        depth,
        (6.5 + 2.8 * share ** 3) * sqrt(share),
        Math.round(12 * (0.05 + 0.91 * shade ** 1.3))
      );
  }
  return new Float32Array(dots);
}
function at(edge, x) {
  const j = min4(columns - 2, floor3(x / dx));
  return lerp(edge[j], edge[j + 1], x / dx - j);
}
var dark = packed(water);
var ground = packed(coral);
var colours = ink.map(packed);
var foam = ["#8fd0b4", "#f5c49a", "#fff4cb"].map(packed);
function fillBand(pixels, edge, next) {
  for (let x = 0; x < width; x++) {
    const top = at(edge, x);
    const start = max4(0, floor3(top));
    const bottom = next ? min4(height, Math.ceil(at(next, x))) : height;
    const change = min4(bottom, max4(start, floor3(top + peak)));
    if (top > 0 && top < height) {
      const i = start * width + x;
      pixels[i] = mix(dark, pixels[i], floor3(256 * (top - start)));
    }
    for (let y = start + (top > 0); y < change; y++) pixels[y * width + x] = dark;
    for (let y = change; y < bottom; y++) pixels[y * width + x] = ground;
  }
}
function brushes() {
  return Array.from({ length: 20 * 16 }, (_, i) => {
    const x = i % 4 * 0.25, y = floor3(i / 4) % 4 * 0.25, r = (floor3(i / 16) + 1) / 2;
    const centre = [], rim = [];
    for (let b = -10; b <= 11; b++)
      for (let a = -10; a <= 11; a++) {
        const k = clamp3(r + 0.5 - sqrt((x - a) ** 2 + (y - b) ** 2));
        const offset = a + b * width;
        if (k === 1) centre.push(offset);
        else if (k > 0) rim.push(offset, floor3(256 * k));
      }
    return { centre: new Int16Array(centre), rim: new Int16Array(rim) };
  });
}
function dab(pixels, brush, x, y, r, colour) {
  if (x < 11 || y < 11 || x >= width - 12 || y >= height - 12) return speck(pixels, x, y, r, colour);
  const u = floor3(x * 4 + 0.5), v = floor3(y * 4 + 0.5);
  const origin = (u >> 2) + (v >> 2) * width;
  const { centre, rim } = brush[max4(0, floor3(r * 2 - 0.5)) * 16 + v % 4 * 4 + u % 4];
  for (let j = 0; j < centre.length; j++) pixels[origin + centre[j]] = colour;
  for (let j = 0; j < rim.length; j += 2) {
    const index2 = origin + rim[j];
    pixels[index2] = mix(pixels[index2], colour, rim[j + 1]);
  }
}
function speck(pixels, x, y, r, colour) {
  const x0 = max4(0, Math.ceil(x - r - 0.5)), x1 = min4(width - 1, x + r + 0.5);
  const y0 = max4(0, Math.ceil(y - r - 0.5)), y1 = min4(height - 1, y + r + 0.5);
  const outer = (r + 0.5) ** 2, inner = max4(0, r - 0.5) ** 2;
  for (let b = y0; b <= y1; b++) {
    const row = b * width;
    const dy = (b - y) ** 2;
    for (let a = x0; a <= x1; a++) {
      const d = dy + (a - x) ** 2;
      if (d < inner) pixels[row + a] = colour;
      else if (d < outer)
        pixels[row + a] = mix(pixels[row + a], colour, floor3(256 * (r + 0.5 - sqrt(d))));
    }
  }
}
function scatter(pixels, edge, { name, x, age, power, high, seed, life }) {
  const rnd = random(seed);
  const skip = name === "pluck", drum = name === "drum";
  const count2 = skip ? 35 : drum ? 54 : 124;
  for (let colour = 0; colour < 3; colour++) {
    for (let i = colour; i < count2; i += 3) {
      const a = rnd(), b = rnd(), size = rnd(), drift = rnd() - 0.5;
      const u = life * (1 + 0.55 * size) - 0.17 * b;
      if (u <= 0 || u >= 1) continue;
      let px, lift;
      if (skip) {
        px = x + 370 * age - 88 * a;
        lift = 65 * abs3(sin5(tau * 1.5 * u)) * (1 - u) + 22 * drift;
      } else if (drum) {
        px = x + (i % 2 ? 1 : -1) * age * (high ? 490 : 370) + drift * 86;
        lift = (high ? 26 : 13) * a * sin5(PI5 * u) - 20 * b;
      } else {
        px = x + 135 * age + (80 + 300 * u) * drift;
        lift = (36 + 130 * a) * 4 * u * (1 - u) - 34 * b;
      }
      if (px < 0 || px > width) continue;
      const py = at(edge, px) + 1 - lift * sqrt(power);
      const radius2 = (2 + 6.5 * size) * sqrt(power) * min4(1, u * 14) * (1 - u * u);
      if (radius2 > 0.4) speck(pixels, px, py, radius2, foam[colour]);
    }
  }
}
function lagoon(c, reduced = false) {
  const advance = sea(reduced);
  const dots = stipple(), brush = brushes();
  const image = c.createImageData(width, height);
  const pixels = new Uint32Array(image.data.buffer);
  return (picture) => {
    const { beat, bands } = advance(picture);
    pixels.fill(ground);
    for (const [i, band] of bands.entries()) {
      const { edge, light, spray } = band;
      if (min4(...edge) > height + 175 || max4(...edge) < -370) continue;
      fillBand(pixels, edge, bands[i + 1]?.edge);
      const current = beat * (17 + i * 3), shear = 52 * sin5(beat * 0.39 + i);
      const next = bands[i + 1]?.edge;
      const tint = Math.round(2 * tanh2(light));
      for (let k = 0; k < dots.length; k += 4) {
        const depth = dots[k + 1];
        const x = wrap(dots[k] + 487 * i + current + (1 - depth / 540) * shear, width);
        const y = at(edge, x) + depth;
        if (y < -10 || y > height + 10 || next && y > at(next, x) + 25) continue;
        const colour = colours[min4(colours.length - 1, dots[k + 3] + tint)];
        dab(pixels, brush, x, y, dots[k + 2], colour);
      }
      for (const hit of spray) scatter(pixels, edge, hit);
    }
    c.putImageData(image, 0, 0);
  };
}

// substrate.js
var { PI: PI6, sin: sin6, cos: cos6, floor: floor4, min: min5, max: max5 } = Math;
var paperWidth = 1280;
var height2 = 1024;
var width2 = paperWidth;
var half = PI6 / 2;
var paper2 = packed("#f6f1e5");
var seam = packed("#38261b");
var earth = [
  "#764221",
  "#b27940",
  "#705340",
  "#b34825",
  "#856d51",
  "#5e3822",
  "#b08d51",
  "#456668",
  "#884221",
  "#514735"
].map(packed);
var step2 = 0.85;
var index = (x, y) => floor4(x) + width2 * floor4(y);
var inside = (x, y) => x >= 0 && x < width2 && y >= 0 && y < height2;
var fract = (v) => v - floor4(v);
function random2(seed) {
  return () => (seed = Math.imul(1664525, seed) + 1013904223 >>> 0) / 4294967296;
}
function city(paint2, reduced = false) {
  const grid = new Uint32Array(width2 * height2);
  let paths, tips, rnd, serial, hue, steps, now, origin, tick, tempo, page, washed;
  function clear() {
    grid.fill(0);
    paths = [null];
    tips = [];
    serial = {};
    rnd = random2(1723 + page * 3917);
    hue = steps = 0;
    washed = 0;
    if (page === 0) paint2.clear();
  }
  function start(x, y, angle, kind, power, budget, parent = 0) {
    const id = paths.length;
    const speed = { bass: 265, melody: 214, chord: 163, pluck: 330, drum: 390 }[kind];
    const colour = earth[(hue + floor4(rnd() * earth.length) + (kind === "chord" ? 3 : 0)) % earth.length];
    const line = {
      id,
      parent,
      x,
      y,
      angle,
      dx: cos6(angle),
      dy: sin6(angle),
      length: 0,
      kind,
      power,
      speed: speed * (0.65 + 0.5 * power),
      colour,
      side: rnd() < 0.5 ? -1 : 1,
      budget,
      reach: kind === "bass" ? 285 : kind === "chord" ? 212 : kind === "melody" ? 174 : kind === "pluck" ? 87 : 48,
      phase: rnd() * PI6 * 2,
      carry: 0
    };
    paths.push(line);
    tips.push(line);
  }
  function seed(kind, degree, power, budget) {
    const x = (0.2 + 0.6 * fract(degree + 0.32 * rnd())) * width2;
    const y = (0.18 + 0.64 * rnd()) * height2;
    const angle = -0.95 + degree * 1.78 + (rnd() - 0.5) * 0.26;
    start(x, y, angle, kind, power, budget);
    start(x, y, angle + PI6, kind, power, budget, paths.length - 1);
  }
  function branch(kind, degree, power, budget) {
    let parent, best = 0;
    for (let j = 0; j < 12; j++) {
      const line = paths[1 + floor4(rnd() * (paths.length - 1))];
      if (!line || line.length < 8) continue;
      const score = min5(270, line.length) * rnd();
      if (score > best) {
        best = score;
        parent = line;
      }
    }
    if (!parent) return seed(kind, degree, power, budget);
    const side = rnd() < 0.5 ? 1 : -1;
    const count2 = kind === "pluck" ? 3 : kind === "drum" ? 2 : 1;
    const center = parent.length * (0.08 + 0.84 * degree);
    for (let j = 0; j < count2; j++) {
      const offset = center + (j - (count2 - 1) / 2) * min5(14, parent.length / (count2 + 1));
      if (offset < 0 || offset > parent.length) continue;
      const x = parent.x + offset * parent.dx, y = parent.y + offset * parent.dy;
      const angle = parent.angle + side * half;
      start(x, y, angle, kind, power, budget, parent.id);
      if (kind === "bass") start(x, y, angle + PI6, kind, power, budget, parent.id);
    }
  }
  function attack(p) {
    if (p.name === "clock") {
      const dt = p.t - tick;
      if (dt > 0 && p.beats > 0) tempo = max5(0.55, min5(1.85, 0.5 * p.beats / dt));
      tick = p.t;
      return;
    }
    if (!["bass", "chord", "melody", "pluck", "drum"].includes(p.name) || !(p.amount > 0)) return;
    const id = serial[p.name] || 0;
    serial[p.name] = id + 1;
    const degree = Number.isFinite(p.pitch) ? fract(p.pitch / 1200) : fract(0.27 + id * 0.382);
    const power = min5(1, p.amount);
    const budget = reduced ? 0 : p.name === "bass" ? 3 : p.name === "chord" ? 2 : p.name === "melody" ? 1 : 0;
    if (p.name === "chord") hue = floor4(earth.length * degree);
    if (paths.length === 1 || p.name === "chord" || p.name === "bass" && steps < 1800)
      seed(p.name, degree, power, budget);
    else branch(p.name, degree, power, budget);
    if (tips.length > 36) tips.splice(0, tips.length - 36);
  }
  function grow(line, distance) {
    line.carry += distance;
    while (line.carry >= step2) {
      line.carry -= step2;
      const length = line.length + step2;
      const x = line.x + length * line.dx, y = line.y + length * line.dy;
      if (!inside(x, y)) return false;
      const cell = index(x, y);
      const owner = grid[cell];
      if (owner && owner !== line.id && length > 2) return false;
      const prior = index(x - line.dx * step2, y - line.dy * step2);
      if (Math.abs(cell - prior) > 1 && (cell - prior) % width2 !== 0) {
        const bridge = index(x, y - line.dy * step2);
        if (grid[bridge] && grid[bridge] !== line.id && length > 2) return false;
        if (!grid[bridge]) grid[bridge] = line.id;
      }
      if (!owner) grid[cell] = line.id;
      line.length = length;
      steps++;
      const nx = -line.dy * line.side, ny = line.dx * line.side;
      let reach = 2;
      while (reach < line.reach) {
        const a = x + reach * nx, b = y + reach * ny;
        if (!inside(a, b) || grid[index(a, b)]) break;
        reach += step2;
      }
      paint2.mark(line, x, y, nx, ny, reach);
    }
    return true;
  }
  function advance() {
    const active = tips;
    tips = [];
    for (const line of active) {
      if (grow(line, reduced ? width2 * 2 : line.speed * tempo / 60)) tips.push(line);
      else if (line.budget > 0) branch("melody", rnd(), line.power * 0.87, line.budget - 1);
    }
    const density = max5(steps / 95e3, paths.length / 9e3);
    const coats = floor4(60 * max5(0, density - 0.7)) + (page ? min5(18, floor4(steps / 900)) : 0);
    while (washed < coats) {
      paint2.wash();
      washed++;
    }
    if (density >= 1) {
      page++;
      clear();
    }
  }
  return ({ t, reset, resetAt, pulses }) => {
    if (!paths || reset || t < now) {
      now = origin = resetAt ?? t;
      tick = void 0;
      tempo = 1;
      page = 0;
      clear();
    }
    const until = (time) => {
      if (reduced) return;
      const target = floor4((time - origin) * 60 + 1e-7);
      for (let frame = floor4((now - origin) * 60 + 1e-7); frame < target && tips.length; frame++)
        advance();
      now = time;
    };
    for (const p of pulses) {
      if (p.t > t) continue;
      until(max5(now, p.t));
      attack(p);
      if (reduced) advance();
    }
    until(t);
    now = t;
    return { steps, active: tips.length, page };
  };
}
function substrate(c, reduced = false) {
  const sheet = c.createImageData(width2, height2);
  const pixels = new Uint32Array(sheet.data.buffer);
  let rnd, pigment, dirty;
  function grain(x, y, size, colour, amount) {
    const x1 = min5(width2, x + size), y1 = min5(height2, y + size);
    for (let v = max5(0, floor4(y)); v < y1; v++) {
      const intensity = amount * (min5(v + 1, y1) - max5(v, y));
      for (let u = max5(0, floor4(x)); u < x1; u++) {
        const index2 = v * width2 + u;
        const alpha = floor4(intensity * (min5(u + 1, x1) - max5(u, x)));
        pixels[index2] = mix(pixels[index2], colour, alpha);
      }
    }
  }
  const advance = city(
    {
      clear() {
        rnd = random2(271);
        pixels.fill(paper2);
        dirty = true;
      },
      wash() {
        for (let i = 0; i < pixels.length; i++) pixels[i] = mix(pixels[i], paper2, 19);
        dirty = true;
      },
      mark(line, x, y, nx, ny, reach) {
        const fan = reach * (0.76 + 0.13 * sin6(line.phase + line.length / 53) + 0.09 * sin6(line.length / 18));
        const grains = min5(67, 6 + floor4(reach * 0.25));
        const strength = 256 * (0.36 + 0.64 * line.power) * pigment;
        for (let i = 0; i < grains; i++) {
          const u = rnd();
          const r = u * u * fan;
          grain(
            x + nx * r + rnd() - 0.5,
            y + ny * r + rnd() - 0.5,
            1.6,
            line.colour,
            strength * (0.25 - 0.225 * u)
          );
        }
        const weight = line.kind === "bass" ? 1.8 : line.kind === "chord" ? 1.55 : 1.1;
        grain(x - weight / 2, y - weight / 2, weight, seam, 166 + 72 * rnd());
        dirty = true;
      }
    },
    reduced
  );
  return (frame) => {
    pigment = max5(0, min5(1.5, frame.values?.pigment ?? 1));
    advance(frame);
    if (dirty) c.putImageData(sheet, 0, 0);
    dirty = false;
  };
}

// surface.js
var paintings = {
  SF12: { paint: plate, width: 1024 },
  Overtone: { paint: overtone, width: 1024 },
  Substrate: { paint: substrate, width: paperWidth },
  "Aestus Lagoon": { paint: lagoon, width: 1656 }
};
function isDynamic(name) {
  return Object.hasOwn(paintings, name);
}
function renderDynamic(context, name, reducedMotion) {
  if (!isDynamic(name)) throw Error("Unknown study " + name);
  return paintings[name].paint(context, reducedMotion);
}
function mountDynamic(root, name, reducedMotion, fail) {
  return mountSurface(
    root,
    name,
    reducedMotion,
    fail,
    renderDynamic,
    new URL("./stray-signals-worker.js", import.meta.url),
    paintings[name].width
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
function mountSurface(root, name, reducedMotion, fail, renderPrint, workerURL, width3 = 1024) {
  const canvas = document.createElement("canvas");
  canvas.width = width3;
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
      if (busy) pending = Array.isArray(frame.pulses) ? combinePictures(pending, frame) : frame;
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
    canvas,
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
var gart = "https://github.com/igr/gart/blob/b1d72bb12787bf58975272a1e7d43d32d7f31dc3/arts/";
var print = (path) => ({ artist: "Igor Spasić · Gȧrt", href: gart + path + ".png" });
var pair = ["bass", "melody"];
var full = [...pair, "chord", "pluck", "drum", "clock"];
var catalogue = /* @__PURE__ */ new Map();
function register(name, inputs, credit = null, key, label) {
  catalogue.set(
    name,
    Object.freeze({
      name,
      inputs: Object.freeze(inputs),
      credit: credit && Object.freeze(credit),
      control: key ? Object.freeze({ key, label, min: 0, max: 1.5, initial: 1 }) : null
    })
  );
}
register("SF12", [...pair, "pluck"], print("sf/sf12"));
register("Tidal", pair);
register("Epicycle", pair);
register("Overtone", full, print("retro/overtone"), "lens", "Refraction");
register(
  "Substrate",
  full,
  {
    artist: "Jared S Tarbell",
    href: "https://www.jaredstarbell.com/algorithms/substrate/"
  },
  "pigment",
  "Pigment"
);
register("Aestus Lagoon", full, print("pixelmania/aestus-lagoon"), "swell", "Swell");
var studies = Object.freeze([...catalogue.keys()]);
function studyInfo(name) {
  return catalogue.get(name);
}
var localNames = { bass: "flare", melody: "reply", pluck: "knock" };
var legacyInputs = /* @__PURE__ */ new Set(["Tidal", "Epicycle", "SF12"]);
function pictureFor(info, t, pulses, values, reset) {
  const due = [];
  for (const pulse of pulses) {
    if (!info.inputs.includes(pulse?.name)) continue;
    const { name, t: at2 = t, amount = 1, beats = 1, pitch, duration: duration2, source } = pulse;
    if (!Number.isFinite(at2) || at2 > t) continue;
    if (name === "clock") {
      if (Number.isFinite(beats) && beats > 0) due.push({ name, t: at2, beats });
      continue;
    }
    if (!Number.isFinite(amount) || amount <= 0) continue;
    const hit = {
      name: legacyInputs.has(info.name) ? localNames[name] : name,
      t: at2,
      amount: Math.min(amount, 1),
      source: typeof source === "string" ? source : name
    };
    if (Number.isFinite(pitch)) hit.pitch = pitch;
    if (Number.isFinite(duration2) && duration2 >= 0) hit.duration = duration2;
    due.push(hit);
  }
  due.sort((a, b) => a.t - b.t);
  const picture = { t, reset, pulses: due, values: {} };
  if (info.control) {
    const { key, min: min6, max: max6, initial } = info.control;
    const value = values[key];
    picture.values[key] = Number.isFinite(value) ? Math.max(min6, Math.min(max6, value)) : initial;
  }
  return picture;
}
function mountStudy(root, name, {
  reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches,
  onError = (error) => console.error(error)
} = {}) {
  const info = studyInfo(name);
  if (!info) throw new RangeError("Unknown study " + name);
  let work, observer, last, disposed = false;
  function dispose() {
    if (disposed) return;
    disposed = true;
    observer?.disconnect();
    work?.dispose();
  }
  function failed(error) {
    if (disposed) return;
    dispose();
    onError(error);
  }
  function frame(t, pulses = [], values = {}) {
    if (disposed) return;
    if (t !== null && !Number.isFinite(t)) throw new TypeError("Expected seconds or null");
    const stopped = t === null;
    if (stopped && last?.stopped) return;
    const reset = stopped || !last || last.stopped || t < last.t;
    const picture = pictureFor(info, t ?? 0, stopped ? [] : pulses, values, reset);
    last = { ...picture, stopped, pulses: [], reset: false };
    try {
      work.draw(picture);
    } catch (error) {
      failed(error);
    }
  }
  try {
    work = isDynamic(name) ? mountDynamic(root, name, reducedMotion, failed) : study(name).mount(root, { reducedMotion });
    const { canvas } = work;
    canvas.style.cssText = "display:block;width:100%;height:100%;object-fit:contain";
    if (!isDynamic(name)) {
      const resize = () => work.resize(root.clientWidth, root.clientHeight, devicePixelRatio || 1);
      resize();
      observer = new ResizeObserver(() => {
        if (disposed) return;
        try {
          resize();
          work.draw(last);
        } catch (error) {
          failed(error);
        }
      });
      observer.observe(root);
    }
    frame(null);
    return { canvas, frame, dispose };
  } catch (error) {
    dispose();
    throw error;
  }
}
export {
  mountStudy,
  studies,
  studyInfo,
  version
};
