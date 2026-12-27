#!/usr/bin/env python3
"""Measure the strings and the body of the recorded Dobro, for the voice that is made of them ("Dobro (string)", tools/notes.py),
and write tools/strings.json.

    tools/measure_strings.py

A plucked string is a sum of partials. What is known of each, and what is measured here from recordings/dobro.flac (22 single
notes at rising pitches; the string is the highest that has the note):

- Where it is: m f sqrt((1 + B m^2) / (1 + B)). A stiff string's partials are sharp, and for one string B goes with f^2, wherever it
  is stopped. `stiffness` is B / f^2 of each string. (Beside these there are weaker partials at exact multiples, from the changes of
  the string's tension. They are kept apart here, and left out of the voice.)
- How loud it is at the pick: 2 / (m pi) |sin(m pi p)|, where p is the place of the pick as a share of the sounding length, and that
  as loud as the body lets it out at its frequency. `body` is the latter in dB, one for all strings; `pick` is the place as a share
  of the whole string, at the median.
- How fast it dies away: a string swings in two directions, and one of them moves the bridge less. So a part of each partial goes
  `fast` and the rest, a `share` of it on average, `slow`: a s + b f^2 (kHz) dB a second each, where s is how much higher the string
  sounds than open: what its ends take, they take each time that its motion comes by. (The recordings hardly say how big the share is:
  with anything from 0.05 to 0.4 the rest can be so that it is as near to them.)
- How the note begins: in `rise` seconds, and with the body's own ringing, the knock: `modes`, tones of its own with a fast part and
  a slow part, each a level and dB a second, below 2 kHz; and above, a `click` of noise.

What it says at the end is how far the voice is from the recordings: partial by partial, and between them. Needs NumPy and the
`flac` program.
"""

import json
import subprocess
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RATE, BLOCK = 48000, 128
OPEN = [62, 59, 55, 50, 47, 43]  # midi numbers, the highest first
PARTIALS, LEAST = 48, 0.05  # how many the voice has; and how much of a partial is there though it is picked where it does not move
APART = 0.7  # how far apart in pitch the two directions are at most, Hz
LOW, HIGH, STEPS = 85, 12000, 64  # the body's frequencies, Hz
WINDOW = 2048  # for the knock
AFTER = [0, 0.02, 0.04, 0.06, 0.09, 0.13]  # s

hertz = lambda midi: 440 * 2 ** ((np.asarray(midi, float) - 69) / 12)
db = lambda x: 20 * np.log10(np.asarray(x) + 1e-12)


def sounds() -> list[dict]:
    """The recorded notes: samples, pitch, and on which string (0: the highest)."""
    parts = json.loads((ROOT / "recordings" / "recordings.json").read_text())["dobro"]
    raw = subprocess.run(["flac", "-sdc", "--force-raw-format", "--endian=little", "--sign=signed", str(ROOT / "recordings" / "dobro.flac")],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, "<i2") / 32768
    out = []
    for p in parts:
        key = 69 + 12 * np.log2(p["root"] / 440)
        out.append({"x": x[p["at"]:p["at"] + p["length"]] * p["gain"], "hz": p["root"], "string": next((k for k, o in enumerate(OPEN) if o <= key + 0.5), 5)})
    return out


def partial(m, hz, B):
    return m * hz * np.sqrt((1 + B * m * m) / (1 + B))


def stiffness(s: dict) -> tuple[float, float]:
    """B, and the pitch, by the peaks of the spectrum that a stiff string would have there: those that are clear of exact multiples count
    most, for that is where the string's own are apart from the others."""
    x, hz = s["x"][round(0.03 * RATE):], s["hz"]
    x = x[:round(max(0.5, 60 / hz) * RATE)]
    bin_ = RATE / (1 << 20)
    level = db(np.abs(np.fft.rfft(x * np.blackman(len(x)), 1 << 20)) / np.blackman(len(x)).sum() * 2)
    peaks = []
    for m in range(2, min(45, int(11000 / hz)) + 1):
        low, high = (int(m * hz * 2 ** (c / 1200) / bin_) for c in (-25, 90))
        l = level[low:high]
        top = np.flatnonzero((l[1:-1] > l[:-2]) & (l[1:-1] > l[2:])) + 1
        peaks += [(m, 1200 * np.log2((low + k) * bin_ / (m * hz)), l[k], l[k] - l.max()) for k in top if l[k] > max(l.max() - 32, -105)]
    m, cents, level, under = map(np.array, zip(*peaks))
    weight = np.clip((under + 32) / 32, 0.05, 1) * np.clip((level + 105) / 40, 0.1, 1)
    tolerance = 0.9 + 0.12 * 1200 / np.log(2) * RATE / len(x) / (m * hz)
    best = -1, 0, 0
    for B in np.geomspace(1e-5, 1.2e-3, 500):
        sharp = 600 * np.log2((1 + B * m ** 2) / (1 + B))
        for off in np.median(cents[(m <= 7) & (under > -1)]) + np.arange(-2.5, 2.6, 0.25):
            found = weight * (np.abs(cents - off - sharp) < tolerance) * np.where(sharp > 3, 1, 0.4)
            best = max(best, (found.sum(), B, off))
    return best[1], hz * 2 ** (best[2] / 1200)


def levels(x: np.ndarray, hz: float, B: float, times, most=60) -> tuple[np.ndarray, np.ndarray]:
    """The frequency of each partial, and its level in dB at some times."""
    f = partial(np.arange(1, most + 1), hz, B)
    f, w = f[f < HIGH], np.hanning(round(RATE * min(0.12, max(0.02, 3.2 / hz))) | 1)
    half, out = len(w) // 2, np.full((len(f), len(times)), np.nan)
    x = np.concatenate([np.zeros(half), x])
    for i, at in enumerate(times):
        piece = x[round(at * RATE):][:len(w)]
        if len(piece) == len(w):
            t = np.arange(round(at * RATE), round(at * RATE) + len(w)) / RATE
            out[:, i] = db(2 * np.abs(np.exp(-2j * np.pi * np.outer(f, t)) @ (piece * w)) / w.sum())
    return f, out


def rate(q, f, short):
    """How fast a partial (Hz) dies away on a string that sounds so many times higher than open, dB a second."""
    return q[0] * short + q[1] * (f / 1000) ** 2


def left(f, short, t, fast, slow, share):
    """How much is left of a partial after some time, dB, the two directions taken together: they begin in step, and then are as much
    in step as those of all partials are on average (`apart`)."""
    u, w = (1 - share) * 10 ** (-rate(fast, f, short) * t / 20), share * 10 ** (-rate(slow, f, short) * t / 20)
    step = np.cos(2 * np.pi * APART * np.multiply.outer(np.sin(np.arange(64) * np.pi / 32), t)).mean(0)
    return 10 * np.log10(u * u + w * w + 2 * u * w * step)


def losses(f, short, t, level, share):
    """The two rates that say best how the levels of a string's partials (each since 0.1 s) go on. What has gone under the floor (no
    number) says that it is no longer above it, `level` then being how far down that is."""
    gone, down = np.isnan(level[0]), level[1]
    def off(q):
        e = left(f, short, t, q[:2], q[2:], share) - left(f, short, 0.1, q[:2], q[2:], share) - np.where(gone, down, level[0])
        return np.minimum(np.where(gone, np.maximum(e, 0), np.abs(e)), 15).mean()
    q, step = np.array([15.0, 3.0, 7.0, 2.0]), 2.0
    now = off(q)
    while step > 1.01:
        better = [(off(x), x) for i in range(4) for by in (step, 1 / step) for x in [q * np.where(np.arange(4) == i, by, 1)] if x[2] <= x[0] and x[3] <= x[1]]
        best = min(better, key=lambda x: x[0])
        if best[0] < now - 1e-6:
            now, q = best
        else:
            step = step ** 0.6
    return now, q


def comb(m, place):
    """How loud each partial is in the string that is picked at a place, a share of what sounds."""
    return 2 / (m * np.pi) * np.sqrt(np.sin(m * np.pi * place) ** 2 + LEAST ** 2)


def body(rows, notes) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """What is common to all notes at each frequency; and of each note where it was picked, a share of the whole string, and its gain."""
    j, m, f, level = map(np.array, zip(*rows))
    at = np.clip(np.log(f / LOW) / np.log(HIGH / LOW) * (STEPS - 1), 0, STEPS - 1.001)
    A = np.zeros((len(f), STEPS))
    A[np.arange(len(f)), at.astype(int)], A[np.arange(len(f)), at.astype(int) + 1] = 1 - at % 1, at % 1
    smooth, places = np.diff(np.eye(STEPS), 2, axis=0), np.arange(0.10, 0.2101, 0.0025)
    per = np.array([n["pitch"] / hertz(OPEN[n["string"]]) for n in notes])  # a place on the whole string -> on what sounds
    combs = np.array([db(comb(m, p * per[j])) for p in places])
    best, gain, h = np.full(len(notes), 18), np.array([np.median(level[j == n]) for n in range(len(notes))]), np.zeros(STEPS)
    for _ in range(60):
        y = level - gain[j] - combs[best[j], np.arange(len(j))]
        w = 1 / np.maximum(1, np.abs(y - A @ h) / 5)
        h = np.linalg.solve(A.T @ (w[:, None] * A) + 1.5 * smooth.T @ smooth + 1e-6 * np.eye(STEPS), A.T @ (w * y))
        for n in range(len(notes)):
            e = (level - A @ h)[j == n] - combs[:, j == n]
            middle = np.median(e, axis=1)
            best[n] = np.argmin(np.minimum(np.abs(e - middle[:, None]), 15).mean(1))
            gain[n] = middle[best[n]]
        gain -= gain.mean()
    return h, places[best], gain


def note(v: dict, string: int, hz: float, seconds: float, pick: float, knock=True) -> np.ndarray:
    """What the voice plays (tools/notes.py), for comparing: a note whose pitch stays."""
    n = round(seconds * RATE)
    t, ts = np.arange(n) / RATE, np.arange(0, n + BLOCK, BLOCK) / RATE
    m = np.arange(1, PARTIALS + 1)
    f = partial(m, hz, v["stiffness"][string] * hz ** 2)
    m, f = m[f < HIGH], f[f < HIGH]
    fast, slow = (rate(v[k][string], f, hz / hertz(OPEN[string])) for k in ("fast", "slow"))
    level = comb(m, min(0.97, pick * hz / hertz(OPEN[string]))) * 10 ** (np.interp(np.log(f), np.log(np.geomspace(LOW, HIGH, STEPS)), v["body"]) / 20)
    u, w = (1 - v["share"]) * 10 ** (-np.outer(fast, ts) / 20), v["share"] * 10 ** (-np.outer(slow, ts) / 20)
    beat = np.cos(2 * np.pi * np.outer([apart(string, k) for k in m], ts))
    out = sum(np.interp(t, ts, a) * np.sin(2 * np.pi * g * t) for a, g in zip(level[:, None] * np.sqrt(u * u + w * w + 2 * u * w * beat), f))
    return out * (1 - np.exp(-t / v["rise"])) + (knocked(v, n) if knock else 0)


def apart(string: int, m: int) -> float:
    """How far apart in pitch the two directions of a partial are, Hz. This is made up: it is about as much as in the recordings, but there
    each is what it is."""
    return APART * np.sin(12.9898 * m + 78.233 * (string + 1))


HISS = np.random.default_rng(1).standard_normal(RATE)
SHAPE = (lambda f: (1j * f / 2500) / (1 + 1j * f / 2500) / (1 + 1j * f / 5000))(np.fft.rfftfreq(RATE, 1 / RATE))
HISS = np.fft.irfft(np.fft.rfft(HISS) * SHAPE)


def knocked(v: dict, n: int) -> np.ndarray:
    """The body's own ringing at a pick."""
    t, going = np.arange(n) / RATE, lambda level, rate: level * 10 ** (-rate * t / 20)
    return sum((going(a, b) + going(c, d)) * np.sin(2 * np.pi * f * t) for f, a, b, c, d in v["modes"]) + HISS[:n] * (going(*v["click"][:2]) + going(*v["click"][2:]))


BANDS = np.geomspace(60, 14000, 45)


def between(x: np.ndarray, f: np.ndarray, hz: float) -> np.ndarray:
    """What sounds between the partials: the power in each band, dB, some times after the note begins."""
    w, bins = np.hanning(WINDOW), np.arange((1 << 14) + 1) * RATE / (1 << 15)
    clear = np.abs(bins[:, None] - f[None, :]).min(1) > min(70, hz * 0.42)
    x, out = np.concatenate([np.zeros(WINDOW), x]), np.full((len(AFTER), len(BANDS) - 1), np.nan)
    for i, t in enumerate(AFTER):
        at = WINDOW // 2 + 300 + round(t * RATE)
        power = np.abs(np.fft.rfft(x[at:at + WINDOW] * w, 1 << 15)) ** 2 / (w ** 2).sum() / RATE
        for k in range(len(BANDS) - 1):
            its = power[clear & (bins >= BANDS[k]) & (bins < BANDS[k + 1])]
            if len(its) > 2:
                out[i, k] = 10 * np.log10(np.median(its) + 1e-16)
    return out


def begins(x: np.ndarray) -> int:
    """The sample where a recorded note begins."""
    power = np.convolve(x[:9600] ** 2, np.ones(96) / 96, "same")
    top = int(np.argmax(power))
    return int(np.flatnonzero(power[:top + 1] > 0.05 * power[top])[0])


def rise(notes: list[dict]) -> float:
    """In how many seconds a note is up to two thirds: from the time between a tenth and nine tenths, which is 2.2 times as long."""
    took = []
    for n in notes:
        x = np.concatenate([np.zeros(2400), n["x"][:24000]])
        spectrum, f = np.fft.rfft(x), np.fft.rfftfreq(len(x), 1 / RATE)
        for low, high in ((200, 700), (700, 1500), (1500, 3500), (3500, 9000)):
            z = np.fft.irfft(spectrum * ((f > low) & (f < high)))
            e = np.sqrt(np.convolve(z ** 2, np.hanning(round(2 * RATE / low) | 1), "same"))[:7200]
            top = int(np.argmax(e))
            under = [np.flatnonzero(e[:top + 1] < part * e[top]) for part in (0.1, 0.9)]
            if all(len(u) for u in under):
                took.append((under[1][-1] - under[0][-1]) / RATE)
    return float(np.median(took)) / 2.2


def measure() -> dict:
    notes = sounds()
    for n in notes:
        n["B"], n["pitch"] = stiffness(n)
    of = lambda k: [n for n in notes if n["string"] == k]
    v = {"partials": PARTIALS, "least": LEAST, "apart": APART, "low": LOW, "high": HIGH, "open": [round(float(hertz(o)), 3) for o in OPEN],
         "stiffness": [float(np.median([n["B"] / n["pitch"] ** 2 for n in of(k)])) for k in range(6)]}
    times, floor = np.array([0.06, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]), -80
    seen = [([], [], [], [], []) for _ in OPEN]  # of each string: frequency, how much shorter, time, how much less than after 0.1 s, how much that is at the floor
    for n in notes:
        n["short"] = n["pitch"] / hertz(OPEN[n["string"]])
        n["f"], n["levels"] = levels(n["x"], n["pitch"], v["stiffness"][n["string"]] * n["pitch"] ** 2, times)
        ends = len(n["x"]) / RATE - 0.1  # (the recording fades out)
        for f, l in zip(n["f"], n["levels"]):
            if l[1] > floor + 12:
                for t, x in zip(times[3:], l[3:]):
                    if t < ends:
                        for to, it in zip(seen[n["string"]], (f, n["short"], t, x - l[1] if x > floor else np.nan, floor - l[1])):
                            to.append(it)
    tried = {share: [losses(np.array(f), np.array(short), np.array(t), np.array([x, down]), share) for f, short, t, x, down in seen]
             for share in (0.05, 0.08, 0.12, 0.16, 0.2, 0.25, 0.3, 0.4)}
    off = {share: sum(off * len(x[0]) for (off, _), x in zip(tried[share], seen)) / sum(len(x[0]) for x in seen) for share in tried}
    share = min(off, key=off.get)
    print("the share that goes slowly, and how far off the levels are with it, dB:", {k: round(float(x), 2) for k, x in off.items()})
    v |= {"fast": [[float(x) for x in q[:2]] for _, q in tried[share]], "slow": [[float(x) for x in q[2:]] for _, q in tried[share]], "share": share}
    rows = []  # the levels at the pick: what they are in the first 0.3 seconds, and how much is gone by then
    for j, n in enumerate(notes):
        for m, (f, l) in enumerate(zip(n["f"], n["levels"]), 1):
            there = l[:5] > floor
            if there.sum() >= 3:
                rows.append((j, m, f, float(np.mean((l[:5] - left(f, n["short"], times[:5], *(v[k][n["string"]] for k in ("fast", "slow")), share))[there]))))
    h, places, gain = body(rows, notes)
    v |= {"body": [float(x) for x in h], "pick": float(np.median(places)), "rise": rise(notes)}

    # the knock, by turns: from the notes whose partials leave room to hear it
    high = [(j, n) for j, n in enumerate(notes) if n["pitch"] > 185]
    heard = np.nanmedian([between(n["x"][begins(n["x"]):], n["f"], n["pitch"]) - gain[j] for j, n in high], axis=0)
    strings = [note(v, n["string"], n["pitch"], 0.5, places[j], knock=False) for j, n in high]
    middle, wide = np.sqrt(BANDS[1:] * BANDS[:-1]), db(np.sqrt(np.diff(BANDS)))
    low, top = [k for k in range(3, len(middle)) if middle[k] < 2000], [k for k in range(len(middle)) if 2500 < middle[k] < 9000]
    v["modes"] = [[float(middle[k]), 10 ** ((heard[0, k] + wide[k]) / 20), 900.0, 10 ** ((heard[1:4, k].mean() + wide[k]) / 20),
                   float(max(60, -np.polyfit(AFTER[1:], heard[1:, k], 1)[0]))] for k in low]
    v["click"] = [0.01, 1100.0, 0.0002, 150.0]
    for _ in range(16):
        now = np.nanmedian([between(s + knocked(v, len(s)), n["f"], n["pitch"]) for s, (j, n) in zip(strings, high)], axis=0)
        more = lambda x: 10 ** (np.clip(x, -8, 8) * 0.6 / 20)
        for mode, k in zip(v["modes"], low):
            mode[1] *= more(heard[0, k] - now[0, k])
            mode[3] *= more(np.mean(heard[2:5, k] - now[2:5, k]))
        v["click"][0] *= more(np.mean(heard[0, top] - now[0, top]))
        v["click"][2] *= more(np.mean(heard[2:5, top] - now[2:5, top]))

    print("picked at (share of the string):", " ".join(f"{x:.3f}" for x in places))
    print("between the partials, at", AFTER, "s, off by (dB):", np.round(np.nanmedian(np.abs(heard - now)[:, 3:-3], axis=1), 1))
    for at in (0.1, 0.6, 1.5, 3.0):
        off = []
        for j, n in enumerate(notes):
            its, own = (levels(x, n["pitch"], v["stiffness"][n["string"]] * n["pitch"] ** 2, [at], 30)[1][:, 0]
                        for x in (n["x"], note(v, n["string"], n["pitch"], at + 0.1, places[j], knock=False)))
            off += list((its - gain[j] - own)[(its > -80) & (at < len(n["x"]) / RATE - 0.1)])
        print(f"partials after {at} s: {len(off)}, off by {np.median(np.abs(off)):.1f} dB (all of them by {np.median(off):+.1f})")
    return v


def short(x):
    return [short(y) for y in x] if isinstance(x, list) else float(f"{x:.4g}") if isinstance(x, float) else x


if __name__ == "__main__":
    found = {k: (x if k == "open" else short(x)) for k, x in measure().items()}
    (ROOT / "tools" / "strings.json").write_text("{\n" + ",\n".join(f" {json.dumps(k)}: {json.dumps(x)}" for k, x in found.items()) + "\n}\n")
    print({k: x for k, x in found.items() if k not in ("body", "modes", "open")})
