// What is in a sound: how loud each pitch is, 47 times a second. The window that is listened through is the longer the lower the pitch is. A plain FFT is as fine
// everywhere in hertz, and so too coarse in the bass, where a half step is 2 or 3 Hz, or else too slow in the treble. Here two notes a whole step
// apart can be told from each other from about 80 Hz up. Under that the window would have to be longer than a third of a second, and one note would run into the next.
// One FFT does for all of them: each pitch is the sum of a few of its bins, weighed so that it is what a window of its own would have given (Brown and Puckette, 1992).
// Numbers in and numbers out: about 0.2 ms for a row, on a desktop computer.

export const LOW = 26, OCTAVES = 8, FINE = 4;  // from D1, 36.7 Hz, to D9, 9.4 kHz, in quarters of a half step. LOW is a MIDI number
export const COLUMNS = 12 * OCTAVES * FINE + 1, HOP = 1024;  // HOP: how many samples it is from one row to the next. guard.js sends as many at once
export const FLOOR = -120;  // dB: nothing
const SIZE = 8192;  // of the FFT, at half the rate. So this is the longest window, 341 ms
const SHORTEST = 512, CYCLES = 34;  // the shortest, 21 ms, as a row; and between the two, so many cycles of the pitch
const EARLY = 0.2;  // a note is seen when it fills this much of its window: it is 26 dB under its level then, and on its way up. So it is as early in the bass as in the treble
const APART = 1.1;  // where the columns are further from each other than this many times one over the window, each is the sum of a few places in it, or a pitch between two columns would be missed
const BLUR = 200;  // from this column up, 650 Hz, more and more columns are taken together: a note's overtones are close there, and noise is rough

// Every other sample is left out, after a filter that takes away what is over a quarter of the rate: a sinc, Blackman's window over it. Its even taps are zero, but for the middle one
const TAPS = 23, ODD = Array.from({ length: 12 }, (_, i) => { const n = 2 * i + 1, x = Math.PI * n / (TAPS + 1); return (0.42 + 0.5 * Math.cos(x) + 0.08 * Math.cos(2 * x)) * Math.sin(Math.PI * n / 2) / (Math.PI * n); });

class FFT {  // of so many real numbers, by one of half as many complex ones
  constructor(size) {
    const n = this.n = size / 2, bits = Math.log2(n), of = (f) => Float64Array.from({ length: n + 1 }, (_, i) => f(Math.PI * i / n));
    this.re = new Float64Array(n + 1); this.im = new Float64Array(n + 1); this.cos = of(Math.cos); this.sin = of(Math.sin);
    this.turned = Uint32Array.from({ length: n }, (_, i) => { let r = 0; for (let b = 0; b < bits; b++) r |= (i >> b & 1) << (bits - 1 - b); return r; });
  }
  run(ring, from) {  // ring: the numbers, the first of them at `from`. Then `re` and `im` have the bins, 0 to size / 2
    const { n, re, im, cos, sin, turned } = this, mask = 2 * n - 1;
    for (let i = 0; i < n; i++) { const j = turned[i]; re[j] = ring[(from + 2 * i) & mask]; im[j] = ring[(from + 2 * i + 1) & mask]; }
    for (let half = 1; half < n; half *= 2) {
      const step = n / half;
      for (let k = 0; k < half; k++) {
        const c = cos[k * step], s = -sin[k * step];
        for (let i = k; i < n; i += 2 * half) { const j = i + half, x = re[j] * c - im[j] * s, y = re[j] * s + im[j] * c; re[j] = re[i] - x; im[j] = im[i] - y; re[i] += x; im[i] += y; }
      }
    }
    re[n] = re[0]; im[n] = im[0];
    for (let k = 0; k <= n / 2; k++) {  // the numbers in the even places and those in the odd ones, that went through it as one, are put together
      const m = n - k, ar = (re[k] + re[m]) / 2, ai = (im[k] - im[m]) / 2, br = (im[k] + im[m]) / 2, bi = (re[m] - re[k]) / 2, x = br * cos[k] + bi * sin[k], y = bi * cos[k] - br * sin[k];
      re[k] = ar + x; im[k] = ai + y; re[m] = ar - x; im[m] = y - ai;
    }
  }
}

// For each place, one or more to a column: whose it is, its first bin, how many there are, and by what each is multiplied. The window is Blackman's, whose sides are 58 dB down. With a Hann
// window every loud note would have a skirt
function weights(rate) {
  const of = [], first = [], many = [], re = [], im = [], sum = (x, length) => (Math.abs(Math.sin(x / 2)) < 1e-9 ? length : Math.sin(length * x / 2) / Math.sin(x / 2)), hertz = (c) => 440 * 2 ** ((LOW + c / FINE - 69) / 12);
  for (let c = 0; c < COLUMNS; c++) {
    const length = 2 * Math.round(Math.min(SIZE, Math.max(SHORTEST, CYCLES * rate / hertz(c))) / 2), bin = 2 * Math.PI / SIZE, step = 2 * Math.PI / length, wide = 3 * SIZE / length;
    const middle = SIZE - EARLY * (SIZE - length) - length / 2, apart = (hertz(c + 0.5) - hertz(c - 0.5)) * length / rate, places = Math.ceil(apart / APART), all = places > 1 ? Math.sqrt(1.73 * places / apart) : 1;  // 1.73: how wide Blackman's window is, for power
    for (let place = 0; place < places; place++) {
      const at = 2 * Math.PI * hertz(c + (place + 0.5) / places - 0.5) / rate, from = Math.max(0, Math.ceil(at / bin - wide)), to = Math.min(SIZE / 2, Math.floor(at / bin + wide)); of.push(c); first.push(from); many.push(to - from + 1);
      for (let k = from; k <= to; k++) {
        const x = k * bin - at, size = (0.42 * sum(x, length) + 0.25 * (sum(x - step, length) + sum(x + step, length)) + 0.04 * (sum(x - 2 * step, length) + sum(x + 2 * step, length))) / (0.21 * length * SIZE * all);
        re.push(size * Math.cos(x * middle)); im.push(size * Math.sin(x * middle));
      }
    }
  }
  return { rate, of: Uint16Array.from(of), first: Uint16Array.from(first), many: Uint16Array.from(many), re: Float32Array.from(re), im: Float32Array.from(im) };
}
let made = null;  // they take 10 ms, and are the same each time

export class Spectrum {
  levels = new Float32Array(COLUMNS);  // the last row: how loud each column is, in dB. 0 is a tone of amplitude 1
  #rate; #its; #fft = new FFT(SIZE); #ring = new Float32Array(SIZE); #to = 0;  // #ring: the sound at half the rate; #to: where the next of it goes
  #last = new Float32Array(HOP + 2 * TAPS); #next = null; #heard = new Float64Array(COLUMNS); #power = new Float64Array(COLUMNS);  // #last: the sound for the filter; #next: when more of it is due, in seconds
  constructor(rate) { this.#rate = rate; if (made?.rate !== rate / 2) made = weights(rate / 2); this.#its = made; }
  // A row can be made when there is this much more of the sound, in seconds. Most of it is there before it is heard, as that takes the browser as long
  get ahead() { return (2 * EARLY * SIZE + TAPS) / this.#rate; }

  // sound: HOP samples, the first of them at `at`, in seconds. Returns when it is that `levels` now has. If some of the sound was missed, or there was none before, it begins anew
  add(sound, at) {
    const last = this.#last, ring = this.#ring, power = this.#power;
    if (this.#next == null || Math.abs(at - this.#next) > 0.001) { ring.fill(0); last.fill(0); power.fill(0); }
    this.#next = at + HOP / this.#rate; last.copyWithin(0, HOP); last.set(sound, 2 * TAPS);
    for (let i = TAPS; i < TAPS + HOP; i += 2) {
      let x = last[i] / 2; for (let k = 0; k < ODD.length; k++) x += ODD[k] * (last[i - 2 * k - 1] + last[i + 2 * k + 1]);
      ring[this.#to] = x; this.#to = (this.#to + 1) & (SIZE - 1);
    }
    this.#fft.run(ring, this.#to);
    const { of, first, many, re, im } = this.#its, { re: a, im: b } = this.#fft, heard = this.#heard.fill(0);
    for (let j = 0, i = 0; j < of.length; j++) {
      let x = 0, y = 0; for (let k = first[j], end = k + many[j]; k < end; k++, i++) { x += a[k] * re[i] - b[k] * im[i]; y += a[k] * im[i] + b[k] * re[i]; }
      heard[of[j]] += x * x + y * y;
    }
    for (let c = 0; c < COLUMNS; c++) power[c] = heard[c] > power[c] ? heard[c] : (heard[c] + power[c]) / 2;  // up at once, and down by 3 dB in a row at most, so that noise does not flicker
    for (let c = 0; c < COLUMNS; c++) {
      const wide = Math.max(0, (c - BLUR) / 32); let sum = power[c], all = 1;
      for (let d = 1; d < wide + 1; d++) { const w = 1 - d / (wide + 1); sum += w * ((power[c - d] ?? 0) + (power[c + d] ?? 0)); all += 2 * w; }
      this.levels[c] = Math.max(FLOOR, 10 * Math.log10(sum / all ** 0.25 + 1e-12));  // (not by all: a tone is in only a few of them. So it is within 2.5 dB of what it is)
    }
    return this.#next - this.ahead;
  }
}

// How far each column belongs to a pitch, 0 to 1: how far the top that it is on the side of stands out of what is beside it. A string has such tops, and a voice. A drum has none: it is all pitches at once
const STANDS = [3, 15];  // dB
export function clear(levels, out) {
  for (let from = 0, to; from < COLUMNS - 1; from = to) {
    let top = from; while (top < COLUMNS - 1 && levels[top + 1] >= levels[top]) top++;
    to = top; while (to < COLUMNS - 1 && levels[to + 1] < levels[to]) to++;
    const stands = levels[top] - Math.max(from ? levels[from] : FLOOR, to < COLUMNS - 1 ? levels[to] : FLOOR);
    out.fill(Math.min(1, Math.max(0, (stands - STANDS[0]) / (STANDS[1] - STANDS[0]))), from, to + 1);
  }
  return out;
}
