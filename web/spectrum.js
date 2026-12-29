// What is in a sound: how loud each pitch is, 47 times a second. The window that is listened through is the longer the lower the pitch is. A plain FFT is as fine
// everywhere in hertz, and so too coarse in the bass, where a half step is 2 or 3 Hz, or else too slow in the treble. Here two notes a whole step
// apart can be told from each other from about 80 Hz up. Under that the window would have to be longer than a third of a second, and one note would run into the next.
// One FFT does for all of them: each pitch is the sum of a few of its bins, weighed so that it is what a window of its own would have given (Brown and Puckette, 1992).
// And whose each pitch is, if the parts come beside it. Numbers in and numbers out: about 0.2 ms for a row, on a desktop computer, and as much again or a little more for whose it is.

export const LOW = 26, OCTAVES = 8, FINE = 4;  // from D1, 36.7 Hz, to D9, 9.4 kHz, in quarters of a half step. LOW is a MIDI number
export const COLUMNS = 12 * OCTAVES * FINE + 1, HOP = 1024;  // HOP: how many samples it is from one row to the next. guard.js sends as many at once
export const FLOOR = -120;  // dB: nothing
const SIZE = 8192;  // of the FFT, at half the rate. So this is the longest window, 341 ms
const SHORTEST = 512, CYCLES = 34;  // the shortest, 21 ms, as a row; and between the two, so many cycles of the pitch
const EARLY = 0.2;  // a note is seen when it fills this much of its window: it is 26 dB under its level then, and on its way up. So it is as early in the bass as in the treble
const APART = 1.1;  // where the columns are further from each other than this many times one over the window, each is the sum of a few places in it, or a pitch between two columns would be missed
const BLUR = 200;  // from this column up, 650 Hz, more and more columns are taken together: a note's overtones are close there, and noise is rough
export const PARTS = ["melody", "pulse", "pad", "bass", "texture", "drums"];  // each by itself, in the order in which they come out of the orchestra (gkApart in ambient.orc)
const LESS = 4096, HALF = FINE / 2, PLACES = 12 * OCTAVES * HALF + 1, LATE = Math.round(EARLY * (SIZE - LESS));  // for whose a pitch is, a shorter FFT will do, at half the rate too, 171 ms, and half as many columns. LATE: so many samples it ends before the other, so that both are of one moment

// Every other sample is left out, after a filter that takes away what is over a quarter of the rate: a sinc, Blackman's window over it. Its even taps are zero, but for the middle one
const TAPS = 23, ODD = Array.from({ length: 12 }, (_, i) => { const n = 2 * i + 1, x = Math.PI * n / (TAPS + 1); return (0.42 + 0.5 * Math.cos(x) + 0.08 * Math.cos(2 * x)) * Math.sin(Math.PI * n / 2) / (Math.PI * n); });

class FFT {  // of so many complex numbers. That does for twice as many real ones, or for two sounds of as many each
  constructor(n) {
    const bits = Math.log2(n), of = (f) => Float64Array.from({ length: n + 1 }, (_, i) => f(Math.PI * i / n));
    this.n = n; this.re = new Float64Array(n + 1); this.im = new Float64Array(n + 1); this.cos = of(Math.cos); this.sin = of(Math.sin);
    this.turned = Uint32Array.from({ length: n }, (_, i) => { let r = 0; for (let b = 0; b < bits; b++) r |= (i >> b & 1) << (bits - 1 - b); return r; });
  }
  #run() {  // two halvings at a time, which is quicker than one by one; and the first by itself, if their number is odd
    const { n, re, im, cos, sin } = this; let part = 1;
    if (Math.log2(n) % 2) { part = 2; for (let i = 0; i < n; i += 2) { const x = re[i + 1], y = im[i + 1]; re[i + 1] = re[i] - x; im[i + 1] = im[i] - y; re[i] += x; im[i] += y; } }
    for (; part < n; part *= 4) {
      const step = n / part / 2;
      for (let k = 0; k < part; k++) {
        const c1 = cos[k * step], s1 = -sin[k * step], c2 = c1 * c1 - s1 * s1, s2 = 2 * c1 * s1, c3 = c1 * c2 - s1 * s2, s3 = c1 * s2 + s1 * c2;
        for (let i = k; i < n; i += 4 * part) {
          const j = i + part, l = j + part, m = l + part, bx = re[j] * c2 - im[j] * s2, by = re[j] * s2 + im[j] * c2, cx = re[l] * c1 - im[l] * s1, cy = re[l] * s1 + im[l] * c1, dx = re[m] * c3 - im[m] * s3, dy = re[m] * s3 + im[m] * c3;
          const px = re[i] + bx, py = im[i] + by, qx = re[i] - bx, qy = im[i] - by, rx = cx + dx, ry = cy + dy, sx = cx - dx, sy = cy - dy;
          re[i] = px + rx; im[i] = py + ry; re[l] = px - rx; im[l] = py - ry; re[j] = qx + sy; im[j] = qy - sx; re[m] = qx - sy; im[m] = qy + sx;
        }
      }
    }
    re[n] = re[0]; im[n] = im[0];
  }
  one(ring, from) {  // ring: twice as many numbers, the first of them at `from`. Then `re` and `im` have its bins, 0 to n
    const { n, re, im, cos, sin, turned } = this, mask = ring.length - 1;
    for (let i = 0; i < n; i++) { const j = turned[i]; re[j] = ring[(from + 2 * i) & mask]; im[j] = ring[(from + 2 * i + 1) & mask]; }
    this.#run();
    for (let k = 0; k <= n / 2; k++) {  // the numbers in the even places and those in the odd ones, that went through it as one, are put together
      const m = n - k, ar = (re[k] + re[m]) / 2, ai = (im[k] - im[m]) / 2, br = (im[k] + im[m]) / 2, bi = (re[m] - re[k]) / 2, x = br * cos[k] + bi * sin[k], y = bi * cos[k] - br * sin[k];
      re[k] = ar + x; im[k] = ai + y; re[m] = ar - x; im[m] = y - ai;
    }
  }
  two(a, b, from) {  // as many of each. Then `re` and `im` have the bins of the first, 0 to n / 2, and from there on, backwards, those of the second
    const { n, re, im, turned } = this, mask = a.length - 1;
    for (let i = 0; i < n; i++) { const j = turned[i], at = (from + i) & mask; re[j] = a[at]; im[j] = b[at]; }
    this.#run();
    for (let k = 0; k < n / 2; k++) { const m = n - k, x = re[k], y = im[k], u = re[m], v = im[m]; re[k] = (x + u) / 2; im[k] = (y - v) / 2; re[m] = (y + v) / 2; im[m] = (u - x) / 2; }
  }
}

// For each place, one or more to a column: whose it is, its first bin, how many there are, and by what each is multiplied. The window is Blackman's, whose sides are 58 dB down. With a Hann
// window every loud note would have a skirt
function weights(rate, size = SIZE, fine = FINE, most = APART) {
  const of = [], first = [], many = [], re = [], im = [], sum = (x, length) => (Math.abs(Math.sin(x / 2)) < 1e-9 ? length : Math.sin(length * x / 2) / Math.sin(x / 2)), hertz = (c) => 440 * 2 ** ((LOW + c / fine - 69) / 12);
  for (let c = 0; c <= 12 * OCTAVES * fine; c++) {
    const length = 2 * Math.round(Math.min(size, Math.max(SHORTEST, CYCLES * rate / hertz(c))) / 2), bin = 2 * Math.PI / size, step = 2 * Math.PI / length, wide = 3 * size / length;
    const middle = size - EARLY * (size - length) - length / 2, apart = (hertz(c + 0.5) - hertz(c - 0.5)) * length / rate, places = Math.ceil(apart / most), all = places > 1 ? Math.sqrt(1.73 * places / apart) : 1;  // 1.73: how wide Blackman's window is, for power
    for (let place = 0; place < places; place++) {
      const at = 2 * Math.PI * hertz(c + (place + 0.5) / places - 0.5) / rate, from = Math.max(0, Math.ceil(at / bin - wide)), to = Math.min(size / 2, Math.floor(at / bin + wide)); of.push(c); first.push(from); many.push(to - from + 1);
      for (let k = from; k <= to; k++) {
        const x = k * bin - at, its = (0.42 * sum(x, length) + 0.25 * (sum(x - step, length) + sum(x + step, length)) + 0.04 * (sum(x - 2 * step, length) + sum(x + 2 * step, length))) / (0.21 * length * size * all);
        re.push(its * Math.cos(x * middle)); im.push(its * Math.sin(x * middle));
      }
    }
  }
  return { rate, of: Uint16Array.from(of), first: Uint16Array.from(first), many: Uint16Array.from(many), re: Float32Array.from(re), im: Float32Array.from(im) };
}
// Columns that are taken together: how many to each side, and by what their sum is multiplied. `fine`: to a half step
class Blur {
  constructor(fine) {
    const step = FINE / fine, all = (c, by) => { let sum = 1; for (let d = by; d < this.wide[c]; d += by) sum += 2 * (1 - d / this.wide[c]); return sum; };
    this.step = step; this.wide = Float64Array.from({ length: 12 * OCTAVES * fine + 1 }, (_, c) => Math.max(0, (c * step - BLUR) / 32) + 1);
    this.by = this.wide.map((_, c) => all(c, 1) ** 0.75 / all(c, step));  // (it is more than their mean: a tone is in only a few of them. So it is within 2.5 dB of what it is)
  }
  blur(power, out) {
    const { wide, by, step } = this;
    for (let c = 0; c < by.length; c++) { let sum = power[c]; for (let i = 1, d = step; d < wide[c]; i++, d += step) sum += (1 - d / wide[c]) * ((power[c - i] ?? 0) + (power[c + i] ?? 0)); out[c] = sum * by[c]; }
  }
}
let made = null;  // they take 10 ms, and are the same each time

class Halved {  // the last of a sound, `many` samples of it, at half the rate
  constructor(many) { this.ring = new Float32Array(many); this.last = new Float32Array(HOP + 2 * TAPS); this.to = 0; }  // to: where the next goes, and so where the first is
  clear() { this.ring.fill(0); this.last.fill(0); }
  add(sound) {  // HOP samples
    const { ring, last } = this; last.copyWithin(0, HOP); last.set(sound, 2 * TAPS);
    for (let i = TAPS; i < TAPS + HOP; i += 2) {
      let x = last[i] / 2; for (let k = 0; k < ODD.length; k++) x += ODD[k] * (last[i - 2 * k - 1] + last[i + 2 * k + 1]);
      ring[this.to] = x; this.to = (this.to + 1) & (ring.length - 1);
    }
  }
}

const EACH = new Blur(FINE), OTHERS = new Blur(HALF);

export class Spectrum {
  levels = new Float32Array(COLUMNS);  // the last row: how loud each column is, in dB. 0 is a tone of amplitude 1
  shares = new Float32Array(PARTS.length * COLUMNS);  // and whose that is: how much of its power is the melody's, column by column, then the rhythm part's, and so on. They make 1, or all 0 before anybody has played there
  #rate; #its; #fft = new FFT(SIZE / 2); #sound = new Halved(SIZE); #next = null; #heard = new Float64Array(COLUMNS); #power = new Float64Array(COLUMNS);  // #next: when more of it is due, in seconds
  #wide = new Float64Array(COLUMNS); #parts = null;
  constructor(rate) { this.#rate = rate; if (made?.rate !== rate / 2) made = weights(rate / 2); this.#its = made; }
  // A row can be made when there is this much more of the sound, in seconds. Most of it is there before it is heard, as that takes the browser as long
  get ahead() { return (2 * EARLY * SIZE + TAPS) / this.#rate; }

  // sound: HOP samples, the first of them at `at`, in seconds; parts: the same of the orchestra's channels for the parts, one after the other, or nothing. less: work
  // out whose it is for every second row only, about half as much work. Returns when it is that `levels` and `shares` now have. If some of the sound was missed, or there was none before, it begins anew
  add(sound, at, parts = null, less = false) {
    const power = this.#power, anew = this.#next == null || Math.abs(at - this.#next) > 0.001;
    if (anew) { this.#sound.clear(); power.fill(0); }
    this.#next = at + HOP / this.#rate; this.#sound.add(sound); this.#fft.one(this.#sound.ring, this.#sound.to);
    const { of, first, many, re, im } = this.#its, { re: a, im: b } = this.#fft, heard = this.#heard.fill(0);
    for (let j = 0, i = 0; j < of.length; j++) {
      let x = 0, y = 0; for (let k = first[j], end = k + many[j]; k < end; k++, i++) { x += a[k] * re[i] - b[k] * im[i]; y += a[k] * im[i] + b[k] * re[i]; }
      heard[of[j]] += x * x + y * y;
    }
    for (let c = 0; c < COLUMNS; c++) power[c] = heard[c] > power[c] ? heard[c] : (heard[c] + power[c]) / 2;  // up at once, and down by 3 dB in a row at most, so that noise does not flicker
    EACH.blur(power, this.#wide); for (let c = 0; c < COLUMNS; c++) this.levels[c] = Math.max(FLOOR, 10 * Math.log10(this.#wide[c] + 1e-12));
    if (parts) { this.#parts ??= new Parts(this.#rate / 2); if (anew) this.#parts.clear(); this.#parts.add(parts, this.#wide, this.shares, less); }
    return this.#next - this.ahead;
  }
}

// Whose it is. What a part sends to the echo and what the reverb makes of it long after are nobody's: so whatever the parts do not account for, of what is heard at a pitch, stays with those who
// sounded there last. This is worked out from less of the sound than how loud it is, but for the same moment, and it comes and goes as that does
class Parts {
  #its; #fft = new FFT(LESS); #mix = new Float64Array(PARTS.length);
  #to = 0; #all = PARTS.map(() => ({ ring: new Float32Array(2 * LESS), silent: Infinity, heard: new Float64Array(PLACES), power: new Float64Array(PLACES), wide: new Float64Array(PLACES) }));  // silent: for how many rows
  constructor(rate) { this.#its = weights(rate, LESS, HALF, 2 * APART); }
  clear() { for (const p of this.#all) { p.ring.fill(0); p.power.fill(0); p.silent = Infinity; } }
  add(parts, loud, shares, less) {  // parts: two to a channel, a sample of the one and a sample of the other. loud: how much power there is at each pitch in all
    const { of, first, many, re, im } = this.#its, { n, re: a, im: b } = this.#fft, all = this.#all, mix = this.#mix, sounds = [];
    all.forEach((p, i) => {
      let some = 0; for (let n = 0, from = (i >> 1) * HOP + (i & 1); n < HOP / 2; n++) { const x = parts[from + 2 * n]; p.ring[(this.#to + n) & (2 * LESS - 1)] = x; some ||= x; }
      p.silent = some ? 0 : p.silent + 1; p.heard.fill(0); if (p.silent * HOP / 2 < LESS + LATE) sounds.push(p); else if (p.silent > 60) p.power.fill(0);
    });
    this.#to += HOP / 2; if (less && this.#to % HOP) return;
    for (let s = 0; s < sounds.length; s += 2) {  // two at a time
      const p = sounds[s], q = sounds[s + 1] ?? p, { heard } = p, other = q.heard; this.#fft.two(p.ring, q.ring, this.#to - LESS - LATE);
      for (let j = 0, i = 0; j < of.length; j++) {
        let x = 0, y = 0, u = 0, v = 0; for (let k = first[j], end = k + many[j]; k < end; k++, i++) { const m = n - k, c = re[i], d = im[i]; x += a[k] * c - b[k] * d; y += a[k] * d + b[k] * c; u += a[m] * c - b[m] * d; v += a[m] * d + b[m] * c; }
        heard[of[j]] += x * x + y * y; if (q !== p) other[of[j]] += u * u + v * v;
      }
    }
    for (const { heard, power, wide } of all) {
      for (let c = 0; c < PLACES; c++) power[c] = heard[c] > power[c] ? heard[c] : (heard[c] + power[c]) / 2;
      OTHERS.blur(power, wide);
    }
    for (let c = 0; c < COLUMNS; c++) {
      const at = c * HALF / FINE, i = Math.floor(at), j = Math.ceil(at); let sum = 0, had = 0;
      for (let p = 0; p < mix.length; p++) { const { wide } = all[p]; sum += mix[p] = i === j ? wide[i] : (wide[i] + wide[j]) / 2; had += shares[p * COLUMNS + c]; }
      if (sum > 0) { const part = had ? Math.min(1, sum / (loud[c] + 1e-12)) : 1; for (let p = 0; p < mix.length; p++) shares[p * COLUMNS + c] += part * (mix[p] / sum - shares[p * COLUMNS + c]); }
    }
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
