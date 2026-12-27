// What changes while a note sounds (notes.js): its frequency, its gain and its brightness are each a number, or a curve,
// [[seconds, number], ...] from the note's start; and it can have a vibrato. ambient/curves.py is the same in Python.

const MOST = 1800;  // numbers to a note: two for each point of its curves, five for each vibrato
const ENDLESS = 1e6;

// One of a note's values as a curve that begins at its start: one point, if it does not change
export function points(note, key, usual, low, high) {
  const x = note[key] ?? usual, fits = (y) => typeof y === "number" && y >= low && y <= high;
  if (fits(x)) return [[0, x]];
  if (!Array.isArray(x)) throw new Error(`a note's ${key} is a number from ${low} to ${high}, not ${x}`);
  let from = 0;
  x.forEach((p, i) => {
    if (!Array.isArray(p) || p.length !== 2 || !fits(p[1]) || !(p[0] >= (i ? x[i - 1][0] : 0) && p[0] <= 3600)) {
      throw new Error(`a note's ${key} is a number from ${low} to ${high}, or a curve of them, [[seconds, number], ...], one after another; not one with ${JSON.stringify(p)}`);
    }
    if (p[0] === 0) from = i;  // of several at its start the last
  });
  if (!x.length) throw new Error(`a note's ${key} has no points`);
  return x.slice(from).every((p) => p[1] === x[from][1]) ? [[0, x[from][1]]] : x.slice(from);
}

// A curve of frequencies, in half steps from its first. Rounded: browsers differ in the last digit of a logarithm
const steps = (curve) => curve.map(([at, hz]) => [at, Math.round(12e9 * Math.log2(hz / curve[0][1])) / 1e9]);

// A note's vibratos: depth, rate, from, over, and when it ends, which is as it goes through the pitch itself
function vibratos(given) {
  const fits = (x, low, high) => typeof x === "number" && x >= low && x <= high;
  return (given == null ? [] : [given].flat()).map((v) => {
    const { depth, rate, from = 0, over = 0, until } = v ?? {};
    if (!fits(depth, 0, 12) || !fits(rate, 0, 40) || !fits(from, 0, 3600) || !fits(over, 0, 3600) || !(until == null || fits(until, from, 3600))) {
      throw new Error(`a vibrato is { depth: half steps up and down, to 12, rate: how often a second, to 40, from, over, until: seconds }, not ${JSON.stringify(v)}`);
    }
    const ends = until == null || !rate ? ENDLESS : from + Math.floor((until - from) * 2 * rate + 1e-9) / (2 * rate);
    return [depth, rate, from, over, Math.round(ends * 1e9) / 1e9];
  });
}

// What a note's instrument is told of it (tools/notes.py, from p17 on)
export function changes(pitch, gain, brightness, vibrato) {
  const all = [...[steps(pitch), gain, brightness].map((c) => (c.length > 1 ? c : [])), vibratos(vibrato)], numbers = all.flat(2);
  if (numbers.length > MOST) throw new Error(`a note has at most ${MOST / 2} points in all its curves, not ${numbers.length / 2}`);
  return [...all.map((c) => c.length), ...numbers];
}

function value(curve, seconds) {
  const after = curve.findIndex(([at]) => at > seconds);
  if (after === 0) return curve[0][1];
  if (after < 0) return curve.at(-1)[1];
  const [[a, x], [b, y]] = [curve[after - 1], curve[after]];
  return x + (y - x) * (seconds - a) / (b - a);
}

// A note's frequency, gain and brightness at a time after its start, as it was asked to sound
export function noteAt(note, seconds) {
  const [hz, gain, bright] = [["frequency", 440], ["gain", 1], ["brightness", 0.5]].map(([key, usual]) => points(note, key, usual, 0, Infinity));
  const bend = vibratos(note.vibrato).reduce((sum, [depth, rate, from, over, ends]) => {
    const late = seconds - from;
    return late > 0 && seconds < ends ? sum + depth * (late < over ? late / over : 1) * Math.sin(2 * Math.PI * rate * late) : sum;
  }, 0);
  return { frequency: hz[0][1] * 2 ** ((value(steps(hz), seconds) + bend) / 12), gain: value(gain, seconds), brightness: value(bright, seconds) };
}
