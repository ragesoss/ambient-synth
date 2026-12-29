// A picture stirred like wet paint, by the music. It lies over the canvas of another picture, `source`, and in each frame carries what it shows a little way along a current, and mixes
// in a little of the source as it is now. So where the current goes there are streaks of its colours, and nothing in it can be made out; and where nothing moves it comes back to the source.
// The current is made of whirls, one for each note, at a place for its pitch, and of long waves over all of the sheet, that the whole music drives and each chord sends another way
const WIDE = 960, HIGH = 768, WHIRLS = 16, WAVES = 4;
// How large the whirl of a note is, in sheets' heights, how fast it turns at its strongest, and in how many seconds it is spent
const NOTES = { bass: [0.42, 0.42, 1.4], melody: [0.22, 0.48, 0.9], pluck: [0.14, 0.38, 0.6], drum: [0.3, 0.36, 0.5] };
const DRUMS = { kick: [0.5, 0.5], snare: [0.28, 0.3], clap: [0.72, 0.3], hat: [0.8, 0.72], ohat: [0.2, 0.72] };  // where the whirl of each is, from the left and from the foot: a drum has no pitch. Any other is where the snare is
const PUSH = { bass: 1, drum: 0.8, chord: 0.8, melody: 0.7, pluck: 0.35 }, SPENT = 0.6, WHILE = 12;  // what each does to the waves, how long that lasts, and how long the music is remembered, in seconds
const HELD = 0.5;  // how strongly a bass or a chord that is held drives the waves, for as long as it is
const FRESH = 1.2;  // in how many seconds most of it is the source's again
const VERTEX = `#version 300 es
out vec2 at; void main() { at = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.; gl_Position = vec4(at * 2. - 1., 0, 1); }`;
const STIR = `#version 300 es
precision highp float; in vec2 at; out vec4 ink;
uniform sampler2D paint, source; uniform float passed, fresh; uniform int whirls; uniform vec4 whirl[${WHIRLS}], wave[${WAVES}];  // whirl: its place, 1 / its size, how fast; wave: which way and how close, where it is, how fast
const vec2 SHEET = vec2(${WIDE / HIGH}, 1);
vec2 current(vec2 p) {
  vec2 v = vec2(0);
  for (int i = 0; i < ${WAVES}; i++) v += wave[i].w * cos(dot(wave[i].xy, p) + wave[i].z) * normalize(vec2(wave[i].y, -wave[i].x));
  for (int i = 0; i < whirls; i++) { vec2 d = (p - whirl[i].xy) * whirl[i].z; v += whirl[i].w * exp(-dot(d, d)) * vec2(d.y, -d.x); }
  return v;
}
void main() { vec2 p = at * SHEET, half_way = p - .5 * passed * current(p); ink = mix(texture(paint, (p - passed * current(half_way)) / SHEET), texture(source, at), fresh); }`;
const SHOW = `#version 300 es
precision highp float; in vec2 at; out vec4 ink; uniform sampler2D paint; uniform float much;  // what is stirred comes nearer to one colour, that of all of it together, by which it is seen here: so the others are brought out again
void main() { vec3 c = texture(paint, at).rgb, all = vec3(.45, .33, .21); ink = vec4(all * (1. + .12 * much) + (c - all) * (1. + 1.2 * much), 1); }`;

const pitchClass = (n) => ((n % 12) + 12) % 12;
export class Swirl {
  #gl; #source; #stir; #show; #sheets; #from; #i = 0; #whirls = []; #level = 0; #usual = 1; #at = 0; #much = 0; #way = 0; #wanted = 0; #before = 0; #hits = 0; #sounds = 0; #held = 0; #begun = false;  // #sounds: for how much longer something is held
  // slow: without a graphics card, or with a slow one, the sheet is a third as wide and as high, and it is done in every other frame. All in it is blurred, so little is lost
  #slow; #new = true; #skip = false; #owed = 0; #kept = [];
  constructor(source, slow = false) {
    this.#slow = slow; const [wide, high] = [WIDE, HIGH].map((x) => (slow ? x / 3 : x)), canvas = this.canvas = Object.assign(document.createElement("canvas"), { width: wide, height: high }), gl = this.#gl = canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false }); this.#source = source;
    if (!gl) throw new Error("no WebGL 2");
    canvas.style.pointerEvents = "none";  // the page's style puts each canvas of a picture in the same place, turned or not. How large: see frame()
    const made = (kind, text) => { const its = gl.createShader(kind); gl.shaderSource(its, text); gl.compileShader(its); return its; };
    const program = (text) => { const its = gl.createProgram(); gl.attachShader(its, made(gl.VERTEX_SHADER, VERTEX)); gl.attachShader(its, made(gl.FRAGMENT_SHADER, text)); gl.linkProgram(its); if (!gl.getProgramParameter(its, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(its)); return { its, at: (name) => gl.getUniformLocation(its, name) }; };
    this.#stir = program(STIR); this.#show = program(SHOW);
    const fine = gl.getExtension("EXT_color_buffer_float") || gl.getExtension("EXT_color_buffer_half_float");  // with 8 bits, a little of the source would often be too little to count
    const sheet = (kind, wrap) => { const its = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, its); if (kind) gl.texStorage2D(gl.TEXTURE_2D, 1, kind, wide, high); for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, wrap], [gl.TEXTURE_WRAP_T, wrap]]) gl.texParameteri(gl.TEXTURE_2D, k, v); return its; };
    this.#sheets = [0, 1].map(() => { const its = sheet(fine ? gl.RGBA16F : gl.RGBA8, gl.MIRRORED_REPEAT), into = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, into); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, its, 0); return { its, into }; });
    this.#from = sheet(null, gl.CLAMP_TO_EDGE); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.viewport(0, 0, wide, high);
    source.after(canvas);
  }
  // Once a frame: how long since the last, in seconds, the signals that came in it, how far it may go, 1 as a rule, and whether the source is another than it was
  frame(passed, given, drift = 1, renewed = true) {
    const gl = this.#gl; if (gl.isContextLost()) throw new Error("the graphics card is gone");
    const { width, height, objectFit } = this.#source.style, mine = this.canvas.style; if (mine.width !== width || mine.height !== height || mine.objectFit !== objectFit) Object.assign(mine, { width, height, objectFit });  // the window can become larger or smaller at any time
    this.#new ||= renewed; if (this.#slow) { this.#owed += passed; this.#kept.push(...given); if (this.#skip = !this.#skip) return; passed = this.#owed; given = this.#kept; this.#owed = 0; this.#kept = []; }
    passed = Math.min(passed, 0.1); this.#level *= Math.exp(-passed / SPENT); this.#sounds = Math.max(0, this.#sounds - passed);
    for (const { name, amount = 1, pitch, source, duration = 0 } of given) {
      this.#level += amount * (PUSH[name] ?? 0); if (name === "bass" || name === "chord") this.#sounds = Math.max(this.#sounds, duration);
      if (name === "chord" && pitch != null) this.#wanted = 2 * Math.PI * pitchClass(7 * Math.round(pitch / 100)) / 12;  // the circle of fifths, all the way round
      if (name === "drum") { const [x, y] = DRUMS[source] ?? DRUMS.snare, [size, fast, spent] = NOTES.drum; this.#add({ x: x * WIDE / HIGH, y, size: source === "kick" ? 2 * size : size, spent, fast: fast * amount * (this.#hits++ % 2 ? 1 : -1), age: 0 }); }  // to and fro
      if (!NOTES[name] || pitch == null || name === "drum") continue;
      const n = Math.round(pitch / 100), of = pitchClass(n), up = name !== "melody" || n >= this.#before; if (name === "melody") this.#before = n;  // a melody that goes up turns it to the right, and one that goes down to the left
      const [size, fast, spent] = NOTES[name], y = 0.12 + 0.76 * (((of * 0.618034 + Math.floor(n / 12) / 5 + 0.5) % 1 + 1) % 1);
      this.#add({ x: (of + 0.5) / 12 * WIDE / HIGH, y, size, spent, fast: fast * amount * (up ? 1 : -1), age: 0 });
    }
    this.#usual += (this.#level - this.#usual) * (1 - Math.exp(-passed / WHILE));
    this.#held += ((this.#sounds ? HELD : 0) - this.#held) * (1 - Math.exp(-passed)); const strong = Math.max(this.#held, Math.min(2.2, this.#level / Math.max(0.3, this.#usual))); this.#much += (Math.min(1, strong) - this.#much) * (1 - Math.exp(-passed / 1.5));  // against the last while: so soft music stirs it too
    this.#at += passed * strong; this.#way += (((this.#wanted - this.#way) % (2 * Math.PI) + 3 * Math.PI) % (2 * Math.PI) - Math.PI) * (1 - Math.exp(-passed / 0.8));
    for (const w of this.#whirls) w.age += passed;
    this.#whirls = this.#whirls.filter((w) => w.age < 5 * w.spent);

    if (this.#new) { gl.bindTexture(gl.TEXTURE_2D, this.#from); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, this.#source); this.#new = false; }
    const [now, next] = [this.#sheets[this.#i], this.#sheets[1 - this.#i]], { its, at } = this.#stir; this.#i = 1 - this.#i;
    gl.useProgram(its); gl.bindFramebuffer(gl.FRAMEBUFFER, next.into); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.#from); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, now.its); gl.uniform1i(at("source"), 1);
    gl.uniform1f(at("passed"), passed); gl.uniform1f(at("fresh"), this.#begun ? 1 - Math.exp(-passed / FRESH) : 1); this.#begun = true;
    gl.uniform1i(at("whirls"), this.#whirls.length); if (this.#whirls.length) gl.uniform4fv(at("whirl"), this.#whirls.flatMap((w) => [w.x, w.y, 1 / w.size, drift * w.fast * Math.min(1, w.age / 0.06) * Math.exp(-w.age / w.spent)]));
    gl.uniform4fv(at("wave"), Array.from({ length: WAVES }, (_, i) => { const way = this.#way + i * 2.399963, close = 3.2 + 1.7 * i; return [close * Math.cos(way), close * Math.sin(way), 1.7 * i + this.#at * (0.35 + 0.13 * i) * (i % 2 ? 1 : -1), drift * strong * 0.12 / (1 + 0.25 * i)]; }).flat());
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.useProgram(this.#show.its); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.bindTexture(gl.TEXTURE_2D, next.its); gl.uniform1f(this.#show.at("much"), this.#much); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  #add(whirl) { this.#whirls.push(whirl); if (this.#whirls.length > WHIRLS) this.#whirls.shift(); }
  dispose() { this.#gl.getExtension("WEBGL_lose_context")?.loseContext(); this.canvas.remove(); }
}
