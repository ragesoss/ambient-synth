// A small piece of music as sound, whose notes are known: to be heard by web/recording.js, and to be a file of somebody's own
const RATE = 48000;
// chords: [[semitones from C, the root first], ...], each `seconds` long. A bass on each beat, two octaves down, a tune above, that goes through the chord, and a drum on each eighth
function music(chords, { bpm = 120, seconds = 2 } = {}) {
  const RATE = 48000, out = new Float32Array(chords.length * seconds * RATE), hz = (n) => 440 * 2 ** ((n - 69) / 12), beat = 60 / bpm; let seed = 1; const noise = () => (seed = (seed * 16807) % 2147483647) / 1073741823 - 1;
  const note = (at, n, long, loud, fall) => { for (let i = 0, from = Math.round(at * RATE); i < long * RATE && from + i < out.length; i++) { const t = i / RATE; let x = 0; for (let h = 1; h < 5; h++) x += Math.sin(2 * Math.PI * h * hz(n) * t) / h ** 1.6; out[from + i] += loud * x * Math.min(1, t / 0.005, (long - t) / 0.02) * Math.exp(-t * fall); } };
  chords.forEach((tones, c) => {
    for (const n of tones) note(c * seconds, n + 60, seconds, 0.05, 0.4);
    for (let b = 0; b < seconds / beat; b++) { note(c * seconds + b * beat, tones[0] + 36, 0.9 * beat, 0.22, 3); note(c * seconds + b * beat, tones[b % 3] + 72, 0.8 * beat, 0.13, 4); }
    for (let b = 0; b < 2 * seconds / beat; b++) for (let i = 0, from = Math.round((c * seconds + b * beat / 2) * RATE); i < 2400; i++) out[from + i] += (b % 4 === 2 ? 0.28 : 0.1) * noise() * Math.exp(-i / 500);
  });
  return out;
}
// What an AnalyserNode says of the `size` samples before `end`: a Blackman window, and dB
function spectrum(sound, end, size) {
  const re = new Float64Array(size), im = new Float64Array(size);
  for (let i = 0; i < size; i++) re[i] = (sound[end - size + i] ?? 0) * (0.42 - 0.5 * Math.cos(2 * Math.PI * i / size) + 0.08 * Math.cos(4 * Math.PI * i / size));
  for (let i = 1, j = 0; i < size; i++) { let bit = size >> 1; for (; j & bit; bit >>= 1) j ^= bit; j ^= bit; if (i < j) [re[i], re[j]] = [re[j], re[i]]; }
  for (let n = 2; n <= size; n *= 2) for (let k = 0; k < n / 2; k++) { const c = Math.cos(-2 * Math.PI * k / n), s = Math.sin(-2 * Math.PI * k / n); for (let i = k; i < size; i += n) { const j = i + n / 2, a = re[j] * c - im[j] * s, b = re[j] * s + im[j] * c; re[j] = re[i] - a; im[j] = im[i] - b; re[i] += a; im[i] += b; } }
  return Float32Array.from({ length: size / 2 }, (_, i) => 20 * Math.log10(Math.hypot(re[i], im[i]) / size + 1e-12));
}
function wav(sound) {
  const b = Buffer.alloc(44 + 2 * sound.length); b.write("RIFF"); b.writeUInt32LE(36 + 2 * sound.length, 4); b.write("WAVEfmt ", 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(RATE, 24); b.writeUInt32LE(2 * RATE, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write("data", 36); b.writeUInt32LE(2 * sound.length, 40);
  sound.forEach((x, i) => b.writeInt16LE(Math.round(32000 * Math.max(-1, Math.min(1, x))), 44 + 2 * i)); return b;
}
// G, C, D and E minor, in G
const CHORDS = [[7, 11, 14], [0, 4, 7], [2, 6, 9], [4, 7, 11], [0, 4, 7], [7, 11, 14]];

// A two-part MusicXML file with a title to display as plain text.
const bar = (names, more = "") => `<measure>${more}${names.split(" ").map((n) => `<note><pitch><step>${n[0]}</step><octave>${n[1]}</octave></pitch><duration>1</duration></note>`).join("")}</measure>`;
const part = (id, bars) => `<part id="${id}">${bars.map((b, i) => bar(b, i ? "" : "<attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>")).join("")}</part>`;
const score = `<score-partwise><work><work-title>Brought &amp; Played</work-title></work><part-list><score-part id="a"><part-name>Flute</part-name></score-part><score-part id="b"><part-name>Bass</part-name></score-part></part-list>`
  + part("a", ["C5 E5 G5 E5", "F5 A5 C6 A5", "G5 B5 D6 B5", "C6 G5 E5 C5"]) + part("b", ["C3 G3 C3 G3", "F3 C3 F3 C3", "G3 D3 G3 D3", "C3 G3 C3 C3"]) + "</score-partwise>";
const file = (name, text) => ({ name, mimeType: "application/xml", buffer: Buffer.from(text) });
module.exports = { music, spectrum, wav, CHORDS, score, file };
