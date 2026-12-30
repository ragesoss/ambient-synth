// Spectrogram: a picture of the sound itself, after Chrome Music Lab's Spectrogram (built by Jeramy Morrill, Boris Smus and Use All Five, 2016). The pitches are side by side, the last
// seconds go back into the depth, and what is loud is high. So far that is theirs. It is made anew, with none of their code, and it knows the music: what sounds has the
// colour of the chord that it sounds in, as that is on the wheel, and each bar has a line across. The other pictures are drawn from the notes (art.js); this one is given what goes to the
// speakers (guard.js), a row of numbers for each 21 ms of it (spectrum.js), and draws it when it is heard.
//
// It has a time of its own, in seconds, that stands still while there is nothing to show. Each row has its place in that for good; what moves is the time that is seen in front
import { clear, COLUMNS, FINE, FLOOR, HOP, LOW, PARTS, Spectrum } from "./spectrum.js";

const LAB = "https://github.com/googlecreativelab/chrome-music-lab/tree/e54bb414908da2b6286a6ad6431a5fcf8b68dc3f/spectrogram", THEIRS = [["visualizer.js", "javascripts/3D", 469], ["sonogram-vertex.shader", "bin/shaders", 73], ["sonogram-fragment.shader", "bin/shaders", 41]];
// Each part's colour, in the order of PARTS
const COLORS = { melody: [1, 0.72, 0.14], pulse: [0.05, 0.86, 0.95], pad: [0.5, 0.3, 1], bass: [1, 0.12, 0.5], texture: [0.16, 0.5, 1], drums: [0.82, 0.88, 1] };
// As studyInfo() of the collection gives it. `inputs`: none of the notes. A control with no label is set on the picture itself, and is in its link
export const INFO = {
  name: "Spectrogram", inputs: [],
  controls: [{ key: "height", label: "Height", min: 0, max: 1.5, initial: 1 }, { key: "soft", label: "Soft sounds", min: 0, max: 1, initial: 0.5 }, { key: "span", label: "Time", min: 0.5, max: 2.5, initial: 1 },
    { key: "turn", min: -2, max: 2, initial: 0 }, { key: "tilt", min: -1, max: 1, initial: 0 }],  // these two in right angles
  choices: [{ key: "color", label: "Colour", options: { voice: "A line for each voice", loudest: "By the loudest voice", loudness: "By how loud it is" }, legend: { melody: "Melody", pulse: "Rhythm part", pad: "Chords", bass: "Bass", texture: "Atmosphere", drums: "Drums" }, colors: COLORS }],  // the first, if none is chosen; and whose which colour is, but for the last
  credit: { work: "Spectrogram", relation: "interpretation", text: "After Chrome Music Lab’s Spectrogram", artist: "Chrome Music Lab", by: "Jeramy Morrill, Boris Smus and Use All Five", href: "https://musiclab.chromeexperiments.com/Spectrogram/", implementation: "Mode Collapse", source: "https://github.com/ragesoss/mode-collapse/blob/main/web/spectrogram.js", sourceLicense: { status: "published", spdx: "Apache-2.0" } },
  placard: {
    title: "Spectrogram", artist: "Chrome Music Lab", collection: null, href: "https://musiclab.chromeexperiments.com/Spectrogram/", date: { value: "2016", kind: "artwork", href: "https://developers.googleblog.com/en/introducing-chrome-music-lab/" },
    description: "A spectrogram is a picture of a sound: which pitches are in it, how loud each is, and how that changes. Here the pitches lie side by side, the low ones at the left, and each has its height by how loud it is. What sounds now is in front, and the last seconds go back into the distance. So a note that is held is a ridge, and one that is struck a cliff that falls away as it dies.",
    response: "Few of the ridges are notes that anybody plays: most are their overtones, the higher pitches that a string or a pipe sounds at once with its own, and that make a dobro another sound than a trumpet. A drum has no pitch, and is a wall across all of them.",
    code: { original: { lines: THEIRS.reduce((all, [, , lines]) => all + lines, 0), byLanguage: { JavaScript: THEIRS[0][2], GLSL: THEIRS[1][2] + THEIRS[2][2] }, files: THEIRS.map(([name, folder, lines]) => ({ name, lines, href: `${LAB}/src/${folder}/${name}` })) }, shared: false },
  },
};

const ROWS = 2048, A_ROW = HOP / 48000;  // ROWS: how many are kept, 43 s
const WIDE = 10, HIGH = 2.6;  // the surface: all the pitches, and the loudest
const TILT = 2;  // dB an octave: so much are the higher ones raised, as in nearly all music they are softer
const RANGE = [66, 30], OVER = 2;  // dB, from the highest to the ground, by "Soft sounds"; and how much room there is over the loudest
const TALLEST = [-18, -56], SINKS = 1.5;  // dB: what the loudest is taken to be at first, and at least; and by how much in a second that goes down while there is nothing as loud. So soft music has its mountains too
const SILENT = -75, RINGS = [36, 20], REST = 0.3;  // dB; how far under the loudest the sound has to go after a stop to have rung out, and to come again to be seen; and seconds of nothing between what was seen and what comes after it, if some of the sound was missed
const SILENCE = new Float32Array(COLUMNS).fill(FLOOR), NOBODY = new Float32Array(PARTS.length * COLUMNS);

// How it is looked at, by its shape: [as wide as twice its height, or wider; as high as twice its width]. Between them it is in between
const VIEW = { deep: [10, 31], seconds: [8, 16], tilt: [28, 47], turn: [-9, -3] }, SHAPES = [2, 0.5], ANGLE = 20;  // degrees, but for `deep`, that is as WIDE
const TILTS = [5, 90], NEARER = 1.25;
const viewOf = (shape) => { const x = Math.min(1, Math.max(0, Math.log(SHAPES[0] / shape) / Math.log(SHAPES[0] / SHAPES[1]))); return Object.fromEntries(Object.entries(VIEW).map(([k, [a, b]]) => [k, a > 0 ? a * (b / a) ** x : a + (b - a) * x])); };

const GROUND = [8, 13, 17].map((x) => x / 255);
const SHARED = `#version 300 es
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DArray;
uniform float now, seconds, deep, top, range, high, metre; uniform int sweep, voices;
`;
const VERTEX = `${SHARED}
uniform sampler2D cells, rows; uniform sampler2DArray parts; uniform mat4 view; uniform int head, last, front, near, step_, fine, around, strips, behind, crew; uniform float part;
out float level, pitched, back, bar, when, column, foot; flat out float key, root; out vec3 hue; out float all; flat out int lead;
const int COLUMNS = ${COLUMNS};
vec2 cell(int row, int c) { return texelFetch(cells, ivec2(clamp(c, 0, COLUMNS - 1), row & ${ROWS - 1}), 0).rg; }
// voices: how many of the parts have a line of their own, and crew: which, three bits for each; or 1: then a line is for all of them together
// Whose that is: 0 the melody, 1 the rhythm part, 2 the chords, 3 the bass, 4 the atmosphere, 5 the drums, as PARTS has them. How much of its power is that part's, 0 to 1: they make 1 together, or 0 where nobody has
// played yet. So a part is as loud there as cell(row, c).r + 10 log10 of this, in dB
float whose(int part, int row, int c) { float x = texelFetch(parts, ivec3(clamp(c, 0, COLUMNS - 1), row & ${ROWS - 1}, part >> 2), 0)[part & 3]; return x * x; }
const vec3 HUES[6] = vec3[6](${PARTS.map((x) => `vec3(${COLORS[x].map((y) => y.toFixed(3))})`).join()});
vec3 mixed(int row, int c) { vec3 sum = vec3(0.0); float all = 1e-5; for (int p = 0; p < 6; p++) { float w = whose(p, row, c); w *= w; sum += w * HUES[p]; all += w; } return all > 1e-3 ? sum / all : vec3(0.55, 0.75, 1.0); }  // whoever is loudest there has most of it; and if it is not known whose it is, it is pale
vec4 told(int row) { return texelFetch(rows, ivec2(row & ${ROWS - 1}, 0), 0); }  // when it is; its bar; its key, and the root of its chord; how much of it there is
float alone(int part, int row, int c) { return 10.0 * log(max(1e-6, whose(part, row, c))) / log(10.0); }  // how much softer that part is there than all of them together, in dB
float loud(float db, int c) { return clamp((db + ${TILT}.0 * (float(c) / ${12 * FINE}.0 - 3.0) - top) / range + 1.0, 0.0, 1.15); }
float up(float db, int c) { return high * pow(loud(db, c), 1.7); }
void main() {
  int c = min((gl_VertexID >> 1) * fine, COLUMNS - 1), side = gl_VertexID & 1, one = gl_InstanceID / voices, who = (crew >> 3 * (gl_InstanceID % voices)) & 7, i = (behind == 1 ? strips - 1 - one : one) + side - 1 + sweep, row = head;
  bool edge = sweep == 0 && (front == 1 || i < 0);  // the edge in front is now, which is between two rows
  if (front == 0 && !edge) row = sweep == 1 ? head - (head % around - (around - 1 - i) + around) % around : head - head % step_ - (i < near ? i * step_ : near * step_ + (i - near) * 2 * step_);
  vec2 its = cell(row, c); vec4 of = told(row); all = loud(its.r, c) * of.a; lead = int(gl_InstanceID % voices == 0);
  if (voices > 1) { its.r += alone(who, row, c); hue = HUES[who]; } else hue = mixed(row, c);
  float y = up(its.r, c) * of.a, at = of.r;
  if (edge) { vec4 more = told(min(head + 1, last)); vec2 next = cell(min(head + 1, last), c); if (voices > 1) next.r += alone(who, min(head + 1, last), c); its = mix(its, next, part); y = mix(y, up(next.r, c) * more.a, part); of.g = mix(of.g, more.g, part); at = now; }
  level = loud(its.r, c) * of.a; pitched = its.g; key = floor(of.b); root = fract(of.b) * 16.0 / 12.0; bar = of.g; when = at; column = float(c); foot = 0.0; back = (now - at) / seconds;
  if (sweep == 1) {  // it stands still, and the new rows go over the old ones, from the back to the front, again and again
    float old = 1.0 - smoothstep(0.94, 0.985, float(head - row) / float(around)); y *= old; level *= old; back = 1.0 - float(row % around) / float(around - 1);
  }
  float ends = smoothstep(1.0, 0.72, back); y *= ends; level *= ends;
  if (front == 1 && side == 1) { y = -0.35 * float(1 - sweep); foot = 1.0; }
  gl_Position = view * vec4((column / float(COLUMNS - 1) - 0.5) * ${WIDE}.0, y, 0.01 * foot - back * deep, 1.0);
}`;
const FRAGMENT = `${SHARED}
in float level, pitched, back, bar, when, column, foot; flat in float key, root; in vec3 hue; in float all; flat in int lead; out vec4 color;
uniform int loudness;
uniform float moving;
vec3 hsl(float h, float s, float l) { vec3 k = clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); return l + s * (k - 0.5) * (1.0 - abs(2.0 * l - 1.0)); }
float line(float x, float wide) { return 1.0 - smoothstep(wide * 0.4, wide * 1.5, abs(fract(x + 0.5) - 0.5)); }
// A line at every whole x, as wide on the screen wherever it is, with some light round it. Where they are too close to be told apart they go out
float drawn(float x, float wide, float glow) { float g = max(fwidth(x), 1e-6), d = abs(fract(x + 0.5) - 0.5) / g; return (1.0 - smoothstep(0.5 * wide, 0.5 * wide + 1.0, d) + glow * exp(-0.45 * d)) * (1.0 - smoothstep(0.16, 0.42, g)); }
// Its colour, by how loud it is: what is soft goes into the dark
vec3 warmth(float v) { return mix(mix(mix(vec3(0.16, 0.04, 0.34), vec3(0.02, 0.32, 0.62), smoothstep(0.1, 0.38, v)), vec3(0.05, 0.85, 0.55), smoothstep(0.35, 0.62, v)), vec3(1.0, 0.86, 0.25), smoothstep(0.6, 0.95, v)); }
void main() {
  float v = clamp(level, 0.0, 1.0), far = 1.0 - smoothstep(0.35, 1.0, back), seen = smoothstep(0.03, 0.3, v);
  vec3 c = loudness == 1 ? warmth(v) : mix(hue * mix(vec3(0.16, 0.12, 0.3), vec3(1.0), smoothstep(0.08, 0.55, v)), vec3(1.0), 0.4 * smoothstep(0.7, 1.1, v));  // whose it is; what is soft goes into the dark, and what is loud is nearly white
  c = mix(vec3(dot(c, vec3(0.333))), c, 0.7 + 0.3 * pitched);  // what has no pitch, a drum or a pick, is paler
  // What sounds on each sixteenth note, and more of it on the beat and on the first of the bar. Music without bars has a line for each 0.15 s
  float timed = step(1e-7, fwidth(bar)), sixteenth = drawn(mix(when / 0.15, bar * metre * 4.0, timed), 0.9, 0.10), beat = drawn(bar * metre, 1.1, 0.12) * timed, whole = drawn(bar, 1.4, 0.16) * timed;
  float light = max(max(0.9 * sixteenth, 1.15 * beat), 1.3 * whole);
  light = max(light, mix(0.75, 0.07, smoothstep(0.0, 1.2, high)) * smoothstep(0.1, 0.9, v));  // and between them nearly nothing; but a flat map is filled in
  vec3 its = mix(c, vec3(1.0), 0.16 * whole) * light * seen;
  if (lead == 1) its += vec3(0.10, 0.13, 0.34) * (1.0 - smoothstep(0.03, 0.3, all)) * max(0.8 * whole, drawn((${LOW}.0 + column / ${FINE}.0 - key) / 12.0, 1.0, 0.1));  // the ground, where it is quiet: each bar, and the home note in each octave
  if (foot > 0.0) its = c * 1.3 * seen * exp(-26.0 * foot);  // the edge in front, now
  color = vec4(its * far, (1.0 - pow(0.6, 1.0 / float(voices))) * seen * far * (1.0 - foot));  // what is behind it is seen through it, a little darker
}`;
const UNDER = [`#version 300 es
void main() { gl_Position = vec4(vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4.0 - 1.0, 0.0, 1.0); }`, `#version 300 es
precision mediump float; out vec4 color;
void main() { color = vec4(${GROUND.map((x) => x.toFixed(4)).join()}, 1.0); }`];  // the dark behind it all

const times = (a, b) => Float32Array.from({ length: 16 }, (_, i) => { let sum = 0; for (let k = 0; k < 4; k++) sum += a[4 * k + i % 4] * b[4 * (i >> 2) + k]; return sum; });
// From where so much of its depth is seen, `part`, and all that is in front of that, when it is looked at from so many degrees round and up: how far off, and what is in the middle
function fitted(shape, turn, tilt, deep, high, part = 1) {
  const [t, u] = [turn, tilt].map((x) => x * Math.PI / 180), [ct, st, cu, su] = [Math.cos(t), Math.sin(t), Math.cos(u), Math.sin(u)], f = 1 / Math.tan(ANGLE * Math.PI / 360), corners = [];
  for (const x of [-WIDE / 2, WIDE / 2]) for (const z of [deep / 2, deep * (0.5 - part)]) for (const y of [-0.2, high * (z === deep / 2 ? 0.75 : 0.45)]) { const X = ct * x + st * z, Z = ct * z - st * x; corners.push([X, cu * y - su * Z, su * y + cu * Z]); }
  let far = 60, x = 0, y = 0;
  for (let i = 0; i < 30; i++) {
    const across = corners.map((c) => f / shape * (c[0] - x) / (far - c[2])), upward = corners.map((c) => f * (c[1] - y) / (far - c[2])), [l, r, b, t] = [Math.min(...across), Math.max(...across), Math.min(...upward), Math.max(...upward)];
    x += (l + r) / 2 * far * shape / f; y += (b + t) / 2 * far / f; far *= Math.max((r - l) / 1.96, (t - b) / 1.94) * 0.9 + 0.1;
  }
  return { ct, st, cu, su, f, far, x, y };
}
// The matrix for that. A long one, as it is on an upright phone, would be small when it is turned across. So then what is farthest back is left out of the frame. usual: how far off it is when it is not turned
function viewed(shape, turn, tilt, deep, high, usual) {
  let part = 1, its; do { its = fitted(shape, turn, tilt, deep, high, part); part *= 0.92; } while (its.far > NEARER * usual && part > 0.2);
  const { ct, st, cu, su, f, far, x, y } = its;
  const [near, end] = [Math.max(1, far - deep - WIDE), far + deep + WIDE];
  return times([f / shape, 0, 0, 0, 0, f, 0, 0, 0, 0, (end + near) / (near - end), -1, 0, 0, 2 * end * near / (near - end), 0], times([ct, su * st, -cu * st, 0, 0, cu, su, 0, st, -su * ct, cu * ct, 0, -x, -y, -far, 1], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, deep / 2, 1]));
}

// What there is to see before any music: a phrase that nobody plays, worked out from the notes of four chords and their overtones, the I, the IV, the V and the I again, `age` seconds ago. Into `levels`, and into `shares`, whose it is
const ROOTS = [0, 7, 5, 0], BAR = 2.4, PARTIALS = 14;  // the last one first
function phrase(age, third, key, levels, shares) {
  levels.fill(FLOOR); shares.fill(0); const [melody, rhythm, bass] = ["melody", "pulse", "bass"].map((x) => PARTS.indexOf(x)), by = new Uint8Array(COLUMNS);
  const strike = (who, began, midi, loud, dies) => {
    const since = began - age; if (since < 0 || since > 4 * dies) return;
    for (let n = 1; n <= PARTIALS; n++) {
      const at = midi + 12 * Math.log2(n), its = loud - 13 * Math.log10(n) - 5 * Math.abs(Math.sin(n * midi)) - 8.7 * since / dies * (0.8 + 0.12 * n), wide = Math.max(0.55, 0.55 + (50 - at) / 20);
      for (let c = Math.max(0, Math.ceil((at - LOW - 4 * wide) * FINE)); c <= Math.min(COLUMNS - 1, (at - LOW + 4 * wide) * FINE); c++) { const x = its - 5 * ((c / FINE + LOW - at) / wide) ** 2; if (x > levels[c]) { levels[c] = x; by[c] = who; } }
    }
  };
  for (let ago = Math.max(0, Math.floor(age / BAR) - 1), end = ago + 3; ago < end; ago++) {
    const root = ROOTS[ago % 4], from = (ago + 1) * BAR, low = 36 + (key + root) % 12, chord = [0, 7, 12, 12 + third(root), 19, 24, 19, 12 + third(root)];
    strike(bass, from, low, -20, 1.1); strike(bass, from - BAR / 2, low + 7 - 12 * (low > 43), -24, 0.9); chord.forEach((n, i) => strike(rhythm, from - i * BAR / 8, low + 12 + n, -26 - 3 * (i % 2), 0.5));
    strike(melody, from - BAR / 4, low + 36 + 7 * (ago % 2), -25, 0.8); strike(melody, from - BAR * 5 / 8, low + 36 + third(root), -27, 0.7);
  }
  for (let c = 0; c < COLUMNS; c++) if (levels[c] > FLOOR) shares[by[c] * COLUMNS + c] = 1;
}

class Surface {  // what is on the graphics card: the rows, and how they are drawn
  count = 0; at = new Float64Array(ROWS); bar = new Float64Array(ROWS); chord = new Float64Array(ROWS); much = new Float32Array(ROWS);  // count: how many rows there have been; and of the last ones, what told() has
  #gl; #program; #under; #frame = null; #where = {}; #cells = new Float32Array(2 * COLUMNS); #clear = new Float32Array(COLUMNS); #parts = new Uint8Array(2 * 4 * COLUMNS); #told = new Float32Array(4); #there = PARTS.map(() => -Infinity);  // the last row that each part was in
  constructor(canvas) {
    const gl = this.#gl = canvas.getContext("webgl2", { antialias: false, depth: false, powerPreference: "low-power" }); if (!gl) throw new Error("There is no WebGL here");
    const made = (...texts) => {
      const program = gl.createProgram();
      texts.forEach((text, i) => { const s = gl.createShader(i ? gl.FRAGMENT_SHADER : gl.VERTEX_SHADER); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(program, s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(s)); });
      gl.linkProgram(program); if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program)); return program;
    }, program = this.#program = made(VERTEX, FRAGMENT); this.#under = made(...UNDER); gl.useProgram(program);
    for (const name of [...`${VERTEX}${FRAGMENT}`.matchAll(/uniform \w+ ([^;]+);/g)].flatMap(([, names]) => names.split(", "))) this.#where[name] = gl.getUniformLocation(program, name);
    [[gl.RG16F, COLUMNS, ROWS], [gl.RGBA32F, ROWS, 1]].forEach(([format, w, h], i) => {
      gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, gl.createTexture()); gl.texStorage2D(gl.TEXTURE_2D, 1, format, w, h); for (const x of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D, x, gl.NEAREST);
    });
    // The square root of each part's share, so that one 48 dB under the others is still there. Four parts to a layer, and in the second two places are free
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D_ARRAY, gl.createTexture()); gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 1, gl.RGBA8, COLUMNS, ROWS, 2); for (const x of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_2D_ARRAY, x, gl.NEAREST);
    gl.uniform1i(this.#where.cells, 0); gl.uniform1i(this.#where.rows, 1); gl.uniform1i(this.#where.parts, 2); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE_MINUS_DST_ALPHA, gl.ONE); gl.clearColor(0, 0, 0, 0);  // from the front to the back: each only where it is still to be seen
  }
  // Whether there is no graphics card, and the processor has to do it all, which is some ten times as slow
  get weak() { const gl = this.#gl, its = gl.getExtension("WEBGL_debug_renderer_info"); return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(gl.getParameter(its ? its.UNMASKED_RENDERER_WEBGL : gl.RENDERER)); }
  // It is drawn in here, with so many samples to a point, and then put on the canvas: a canvas has the one number of them for good
  #into(width, height, samples) {
    const gl = this.#gl, its = this.#frame, of = [width, height, samples].join(); if (its?.of === of) return its.to;
    if (its) { gl.deleteFramebuffer(its.to); its.kept.forEach((x) => gl.deleteRenderbuffer(x)); }
    const to = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, to);
    const kept = [[gl.RGBA8, gl.COLOR_ATTACHMENT0]].map(([format, where]) => { const x = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, x); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, width, height); gl.framebufferRenderbuffer(gl.FRAMEBUFFER, where, gl.RENDERBUFFER, x); return x; });
    this.#frame = { of, to, kept }; return to;
  }
  get last() { return this.count ? this.at[(this.count - 1) % ROWS] : 0; }
  add(at, levels, shares, bar, chord, much = 1) {
    const gl = this.#gl, its = this.#cells, pitched = clear(levels, this.#clear), row = this.count++ % ROWS; for (let c = 0; c < COLUMNS; c++) { its[2 * c] = levels[c]; its[2 * c + 1] = pitched[c]; }
    gl.activeTexture(gl.TEXTURE0); gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, row, COLUMNS, 1, gl.RG, gl.FLOAT, its);
    for (let p = 0; p < PARTS.length; p++) for (let c = 0, i = p * COLUMNS; c < COLUMNS; c += 2) if (shares[i + c] > 0.05 && levels[c] > SILENT) { this.#there[p] = this.count; break; }
    const parts = this.#parts; for (let p = 0, i = 0; p < PARTS.length; p++) for (let c = 0, to = 4 * COLUMNS * (p >> 2) + (p & 3); c < COLUMNS; c++, to += 4) parts[to] = 255 * Math.sqrt(shares[i++]) + 0.5;
    gl.activeTexture(gl.TEXTURE2); gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, row, 0, COLUMNS, 1, 2, gl.RGBA, gl.UNSIGNED_BYTE, parts);
    this.at[row] = at; this.tell(this.count - 1, bar, chord, much);
  }
  tell(i, bar, chord, much = this.much[i % ROWS]) {
    const gl = this.#gl, row = i % ROWS; this.bar[row] = bar; this.chord[row] = chord; this.much[row] = much; this.#told.set([this.at[row], bar, chord, much]);
    gl.activeTexture(gl.TEXTURE1); gl.texSubImage2D(gl.TEXTURE_2D, 0, row, 0, 1, 1, gl.RGBA, gl.FLOAT, this.#told);
  }
  // The rows that are not before `at`, the last first
  *since(at) { for (let i = this.count - 1; i >= Math.max(0, this.count - ROWS) && this.at[i % ROWS] >= at; i--) yield i; }
  // coarse: 0 to 2, how much is left out, for a slow computer: at 2 the parts have one line together. A map that is flat has that too
  draw({ now, seconds, deep, top, range, high, metre, matrix, behind, width, height, sweep, coarse, color }) {
    const gl = this.#gl, { count, at } = this, crew = color === "voice" && coarse < 2 && high ? PARTS.map((_, p) => p).filter((p) => count - this.#there[p] <= seconds / A_ROW + 8) : [], voices = Math.max(1, crew.length), where = this.#where, last = count - 1, around = Math.min(ROWS - 8, Math.ceil(seconds / A_ROW)); let head = last; if (!sweep) while (head > 0 && last - head < ROWS / 2 && at[head % ROWS] > now) head--;
    // Rows are left out where they are too close to be told apart, twice as many far away as near. They have to be the same ones each time, or the surface would tremble as it goes
    const step = sweep ? 1 : Math.max(1, Math.round(around / 480)) * (coarse > 0 ? 2 : 1), all = Math.floor(Math.min(head, around) / step), near = sweep ? ROWS : 2 * Math.ceil(all / 5) + Math.floor(head / step) % 2;
    const strips = Math.max(0, sweep ? Math.min(last, around - 1) : Math.min(all, near) + Math.floor(Math.max(0, all - near) / 2)), fine = coarse > 1 ? 2 : 1, [a, b] = [at[head % ROWS], at[(head + 1) % ROWS]];
    const into = this.#into(width, height, coarse > 1 ? 0 : 4); gl.bindFramebuffer(gl.FRAMEBUFFER, into); gl.viewport(0, 0, width, height); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(this.#program); gl.uniformMatrix4fv(where.view, false, matrix);
    for (const [k, v] of Object.entries({ now, seconds, deep, top, range, high, metre, part: head < last ? Math.min(1, Math.max(0, (now - a) / (b - a))) : 0 })) gl.uniform1f(where[k], v);
    for (const [k, v] of Object.entries({ head, last, near, step_: step, fine, around, strips, behind: +behind, sweep: +sweep, voices, crew: crew.length ? crew.reduce((all, p, i) => all | p << 3 * i, 0) : 0, loudness: +(color === "loudness") })) gl.uniform1i(where[k], v);
    const strip = 2 * ((COLUMNS - 1) / fine + 1), part = (front, many) => { gl.uniform1i(where.front, front); if (many) gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, strip, many * voices); }; if (!behind) part(1, 1); part(0, strips); if (behind) part(1, 1);
    gl.useProgram(this.#under); gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, into); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, null); gl.blitFramebuffer(0, 0, width, height, 0, 0, width, height, gl.COLOR_BUFFER_BIT, gl.NEAREST); gl.invalidateFramebuffer(gl.READ_FRAMEBUFFER, [gl.COLOR_ATTACHMENT0]);
  }
  dispose() { this.#gl.getExtension("WEBGL_lose_context")?.loseContext(); }
}

const FLICK = 450, MOVED = 8, TWICE = 450, A_PIXEL = 1 / 300, A_KEY = 1 / 18;  // a finger that is off again within so many ms has swiped, to the next picture; one that stays on turns this one. MOVED: px, from where it is a drag. TWICE: ms between two taps. How far a pixel and a key turn it, in right angles
const JUMP = 0.25, SETTLES = 1, WAITS = 0.2, CATCHES = 0.03;  // s: when the clock is set anew, as it is so far out; how long it takes to put right what is less; how long the picture waits for the sound at most, if the page is busy; and how much of that it makes good in a second
const SHARP = [2, 1.5, 1], SLOW = 1 / 45, WATCHES = 1.5, FRAME = [0.0105, 0.0105, 0.03];  // points of the screen to a pixel at most, by how much is left out: more is, when a frame takes longer than SLOW, on average over WATCHES s. FRAME: s from one frame to the next at least
const between = (x, a, b) => Math.min(b, Math.max(a, x));

// root: the element that it fills. sound: the engine (engine.js); without it this stays at rest. still: whoever looks has asked for less motion. Then nothing goes by: see `sweep`
export function mount(root, { onError = console.error, sound = null, still = false } = {}) {
  const canvas = document.createElement("canvas"), surface = new Surface(canvas), spectrum = new Spectrum(sound?.context?.sampleRate ?? 48000), over = new AbortController(), on = (what, does, of = canvas) => of.addEventListener(what, does, { signal: over.signal });
  Object.assign(canvas, { tabIndex: 0, className: "turns" }); canvas.setAttribute("role", "img"); canvas.setAttribute("aria-label", "The sound of the last seconds in lines like mountains, a colour for each voice: low pitches at the left, what sounds now in front, what is loud is high. The arrow keys turn it");
  canvas.style.cssText = "display:block;width:100%;height:100%"; root.append(canvas);
  let values = {}, music = { key: 0, beat: 0.5, metre: 4, scale: [] }, playing = false, flat = null, begun = false, gone = false, resting = null, drawn = null, coarse = surface.weak ? 2 : 0, slow = { sum: 0, many: 0, was: null, tried: surface.weak, gaps: null };
  // flat: whether there was music already in the first frame, so that nothing is seen of what was before; null until then. begun: whether it has had any of the sound. resting: for what the picture at rest was made
  // Its own time. `shift` is from the sound's clock to it; `front`, what is seen in front; `clock`, from the page's clock to what is heard, by the sound's; `late`, how much later than that it is seen
  let shift = 0, front = 0, clock = null, late = 0, came = -1, top = TALLEST[0], missed = null, bar = { at: 0, bars: -0.5, long: 0 }, tonic = null, over_ = 0, ticked = 0;  // tonic: the key of the chord that sounds, if one has; over_: its root, above that
  const page = () => performance.now() / 1000, barsAt = (at) => bar.bars + (bar.long ? (at - bar.at) / bar.long : 0), chord = () => (tonic ?? music.key) + over_ / 16;

  function look() {  // how it is looked at now
    const shape = canvas.width / canvas.height, view = viewOf(shape), { height = 1, soft = 0.5, span = 1, turn = 0, tilt = 0 } = values;
    return { shape, deep: view.deep, seconds: view.seconds * span, turn: view.turn + 90 * turn, tilt: between(view.tilt + 90 * tilt, ...TILTS), high: Math.max(0.001, HIGH * height), range: RANGE[0] + (RANGE[1] - RANGE[0]) * (1 - soft) };
  }
  function rest() {  // before it has any sound: the phrase, or nothing if the music goes on already
    const levels = new Float32Array(COLUMNS).fill(FLOOR), shares = new Float32Array(NOBODY), many = Math.min(ROWS - 8, Math.ceil(look().seconds / A_ROW)) + !still, third = (root) => (music.scale.some((x) => Math.abs(((x - 100 * root) % 1200 + 1200) % 1200 - 400) < 45) || !music.scale.length ? 4 : 3);
    surface.count = 0; front = 0;
    for (let i = many - 1; i >= 0; i--) { const age = i * A_ROW, ago = Math.floor(age / BAR); if (!flat) phrase(age, third, music.key, levels, shares); surface.add(-age, levels, shares, flat ? -0.5 : -age / BAR, flat ? chord() : music.key + ROOTS[ago % 4] / 16); }
  }

  // The sound, as it is made: a little before it is heard. Each time it is a row
  function heard({ at, sound: its, parts }) {
    if (gone || flat == null) return;
    tick(); const when = spectrum.add(its, at, parts, coarse > 0), { levels, shares } = spectrum; let most = FLOOR; for (let c = 0; c < COLUMNS; c++) most = Math.max(most, levels[c] + TILT * (c / FINE / 12 - 3));
    if (!playing && most < top - RINGS[came < 0 ? 1 : 0]) { came = -1; return; }  // it has rung out: here it stands still
    begun = true;
    if (came < 0 || when - came > 1.5 * A_ROW) {  // it goes on from where it stands; and if some was missed, as nobody was looking, there is a gap
      if (came >= 0 || missed) { const from = surface.last; for (let t = A_ROW; t < REST; t += A_ROW) surface.add(from + t, SILENCE, shares, barsAt(from), chord(), 0); front = surface.last; }
      shift = Math.max(front - (clock + page()), surface.last + A_ROW - when); late = Math.max(0, clock + page() + shift - front); bar = { at: 0, bars: Math.ceil(barsAt(front)) + 0.5, long: 0 }; missed = null;
    }
    came = when; top = most > top ? top + (most - top) * 0.3 : most > SILENT ? Math.max(TALLEST[1], most, top - SINKS * A_ROW) : top;
    surface.add(when + shift, levels, shares, barsAt(when + shift), chord());
  }
  function tick() {  // what is heard now, by the sound's clock. That goes in steps, and the picture must not
    if (!sound?.context) return;
    const now = sound.context.currentTime - sound.latency() - page(), since = Math.min(1, (page() - ticked) / SETTLES); ticked = page(); clock = clock == null || Math.abs(now - clock) > JUMP ? now : clock + (now - clock) * since;
  }

  let port = null;
  function listen(yes) {  // only while it is seen: otherwise nothing is sent, and nothing worked out
    if (!sound || yes === !!port) return;
    if (yes) { const { port1, port2 } = new MessageChannel(); port = port1; port1.onmessage = ({ data }) => { try { heard(data); } catch (e) { fail(e); } }; sound.tap(port2); } else { port.close(); port = null; sound.tap(null); missed = came >= 0; }
  }
  const awake = () => listen(!document.hidden); on("visibilitychange", awake, document);
  function fail(e) { if (gone) return; dispose(); onError(e); }
  on("webglcontextlost", () => fail(new Error("The graphics card gave up")));

  // It is turned with a drag, or with the arrow keys, and put back with two taps. A quick swipe is let through, as is a tap: those are the page's, that goes to the next picture or shows its buttons (buildFill in page.js)
  let grip = null, turned = false, tapped = -Infinity;
  const turnTo = (turn, tilt) => { const at = viewOf(canvas.width / canvas.height).tilt; values.turn = (turn + 6) % 4 - 2; values.tilt = between(tilt, (TILTS[0] - at) / 90, (TILTS[1] - at) / 90); };
  on("pointerdown", (e) => { turned = false; if (e.isPrimary && !e.button) grip = { x: e.clientX, y: e.clientY, at: e.timeStamp, turn: values.turn ?? 0, tilt: values.tilt ?? 0 }; });
  on("pointermove", (e) => {
    if (!grip || !e.isPrimary) return; const dx = e.clientX - grip.x, dy = e.clientY - grip.y; if (!turned && Math.hypot(dx, dy) < MOVED) return;
    if (!turned) { turned = true; canvas.style.cursor = "grabbing"; try { canvas.setPointerCapture(e.pointerId); } catch {} }
    turnTo(grip.turn + dx * A_PIXEL, grip.tilt + dy * A_PIXEL);
  });
  const letGo = (e) => {
    const was = grip, { clientWidth } = root; grip = null; canvas.style.cursor = ""; if (!was || !turned) return;
    if (e.type !== "pointerup" || e.pointerType === "mouse" || e.timeStamp - was.at > FLICK) { e.stopPropagation(); return; }
    const its = values; setTimeout(() => { if (gone || root.clientWidth !== clientWidth) Object.assign(its, { turn: was.turn, tilt: was.tilt }); });  // the page took it for a swipe: then it is as it was before that
  };
  on("pointerup", letGo); on("pointercancel", letGo);
  on("click", (e) => { if (turned) { turned = false; e.stopPropagation(); return; } if (e.timeStamp - tapped < TWICE) { delete values.turn; delete values.tilt; } tapped = e.timeStamp; });
  on("keydown", (e) => { const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (!way || e.altKey || e.ctrlKey || e.metaKey) return; e.preventDefault(); e.stopPropagation(); turnTo((values.turn ?? 0) + way[0] * A_KEY, (values.tilt ?? 0) + way[1] * A_KEY); });

  // So many frames took so long. If that is too long, less is drawn; and if it did not help, as it is the screen that is slow, or a phone that saves its battery, all is drawn again. The sound comes
  // first: where the browser counts the gaps in it, one more has less drawn at once, and for good
  function tryLess(took) {
    const gaps = sound.context.playbackStats?.underrunEvents ?? 0, one = slow.gaps != null && gaps > slow.gaps; slow = { ...slow, sum: 0, many: 0, gaps };
    if (one) { coarse = Math.min(coarse + 1, SHARP.length - 1); slow.tried = true; } else if (took > SLOW && !slow.tried) { if (slow.was && took > 0.9 * slow.was) { coarse--; slow.tried = true; } else { coarse++; slow.was = took; slow.tried = coarse === SHARP.length - 1; } }
  }

  // Once a frame. now: null if there is no music; events: the conductor's, that have come due; its: of the music, `key`, from C, `root`, of the chord, above that, `beat`, in seconds, `metre`, and `scale`, in cents; given: its settings, which a drag changes too
  function frame(now, events, its, given) {
    if (gone) return;
    try {
      values = given; const wide = Math.round(root.clientWidth * Math.min(devicePixelRatio || 1, SHARP[coarse])), tall = Math.round(root.clientHeight * Math.min(devicePixelRatio || 1, SHARP[coarse])); music = { ...music, ...its }; if (!wide || !tall) return;
      if (canvas.width !== wide || canvas.height !== tall) { canvas.width = wide; canvas.height = tall; drawn = null; }
      if (now != null && !playing && its.root != null) over_ = its.root; playing = now != null; flat ??= playing; tick();
      const { seconds } = look(), of = JSON.stringify([music.key, music.scale]); if (!begun && (resting?.of !== of || (still ? seconds !== resting.seconds : seconds > resting.seconds))) { rest(); resting = { of, seconds }; drawn = null; }
      // A chord and a beat have their moment, to which some rows that are there already come after
      for (const e of events) {
        if (e.kind !== "chord" && !(e.kind === "step" && e.k != null)) continue;
        const at = e.t + (sound?.offset ?? 0) + shift; if (e.kind === "chord") { over_ = e.root; tonic = e.key ?? tonic; } else { const k = e.k / 4 / its.metre; bar = { at, bars: (bar.long ? Math.floor(barsAt(at) - k + 0.5) : Math.ceil(barsAt(at))) + k, long: its.beat * its.metre }; }
        for (const i of surface.since(at)) surface.tell(i, barsAt(surface.at[i % ROWS]), chord());
      }
      if (came >= 0) { const due = clock + page() + shift; late = between(Math.max(late - CATCHES * Math.min(0.1, page() - (drawn?.t ?? 0)), due - surface.last), 0, WAITS); front = between(due - late, front, surface.last); }
      const v = look(), t = page(), color = sound?.parts === false ? "loudness" : values.color ?? "voice", says = [color, front, still && surface.count, top, v.seconds, v.turn, v.tilt, v.high, v.range, wide, tall].join(); if (says === drawn?.says || t - drawn?.t < FRAME[coarse]) return;
      if (drawn && playing && sound && !still && t - drawn.t < 0.5) { slow.sum += t - drawn.t; slow.many++; if (slow.sum > WATCHES) tryLess(slow.sum / slow.many); }
      const at = `${v.shape} ${v.turn} ${v.tilt} ${v.deep} ${v.high}`, matrix = drawn?.at === at ? drawn.matrix : viewed(v.shape, v.turn, v.tilt, v.deep, v.high, fitted(v.shape, viewOf(v.shape).turn, viewOf(v.shape).tilt, v.deep, v.high).far); drawn = { says, t, at, matrix };
      surface.draw({ ...v, metre: music.metre, behind: Math.cos(v.turn * Math.PI / 180) < 0, now: still ? surface.last : front, top: top + OVER, matrix, width: wide, height: tall, sweep: still, coarse, color }); if (!canvas.dataset.ready) canvas.dataset.ready = "true";
    } catch (e) { fail(e); }
  }
  function dispose() { if (!gone) { gone = true; listen(false); over.abort(); canvas.remove(); surface.dispose(); } }
  awake();
  return { frame, dispose };
}
