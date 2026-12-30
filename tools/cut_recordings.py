#!/usr/bin/env python3
"""Cut an instrument out of a SoundFont, into what the synth plays it from: one FLAC file of its samples end to end,
and its entry in recordings/recordings.json (where each sample starts, the keys it is for, its pitch and its loop).

    tools/cut_recordings.py SOURCE.sf2 BANK PROGRAM NAME [LONGEST] [--even] [--speaks MS]

The synth plays every recording at one velocity (100) and in mono, so other velocities' samples are left out and a
left and right pair is mixed. LONGEST (seconds) shortens longer samples, with a fade. With --even each
sample's loudest 0.4 s is as loud (ITU-R BS.1770) as those of the others are on average. With --speaks
a note that takes longer than so many ms to speak loses that much of its slow beginning. What is in recordings/ was made
with this; it only runs again to change one. Needs NumPy and the `flac` program.
"""
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent / "recordings"
RATE = 48000  # the synth's; each FLAC says it too, so that a browser decodes it as it is. A sample's own rate is in its root
VELOCITY = 100
GUARD = 64  # zeros after a sample that ends, for the interpolation to run into
REC = {"phdr": "<20sHHHIII", "pbag": "<HH", "pgen": "<HH", "inst": "<20sH", "ibag": "<HH", "igen": "<HH",
       "shdr": "<20sIIIIIBbHH"}
INSTRUMENT, KEYS, VELS, SAMPLE, ROOT, COARSE, FINE, MODE, QUIETER = 41, 43, 44, 53, 58, 51, 52, 54, 48
LOOP_OFFSETS = (2, 3, 45, 50)


def signed(v: int) -> int:
    return v - 65536 if v >= 32768 else v


def chunks(data: bytes, start: int, end: int):
    while start < end:
        size = struct.unpack("<I", data[start + 4:start + 8])[0]
        yield data[start:start + 4].decode("latin-1"), start + 8, start + 8 + size
        start += 8 + size + (size & 1)


def read(path: Path):
    """(the sample data, the preset data's records by chunk)"""
    data = path.read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"sfbk":
        raise SystemExit(f"{path} is not a SoundFont")
    smpl, p = None, {}
    for cid, a, b in chunks(data, 12, len(data)):
        if cid != "LIST":
            continue
        for sub, c, d in chunks(data, a + 4, b):
            if sub == "smpl":
                smpl = np.frombuffer(data[c:d], "<i2")
            elif sub in REC:
                n = struct.calcsize(REC[sub])
                p[sub] = [struct.unpack(REC[sub], data[j:j + n]) for j in range(c, d, n)]
    return smpl, p


def zones(bags, gens, first: int, last: int, points_at: int):
    """The zones from first to last as {generator: amount}, with their global zone's filled in: those that sound."""
    glob = {}
    for z in range(first, last):
        d = dict(gens[bags[z][0]:bags[z + 1][0]])
        if points_at not in d:
            if z == first:
                glob = d
            continue
        d = {**glob, **d}
        v = d.get(VELS, 0x7F00)
        if (v & 255) <= VELOCITY <= (v >> 8):
            yield d


def cut(smpl, p, bank: int, program: int, longest: float | None) -> list[dict]:
    k = next(k for k, h in enumerate(p["phdr"][:-1]) if (h[2], h[1]) == (bank, program))
    found: dict[tuple, dict] = {}
    for pz in zones(p["pbag"], p["pgen"], p["phdr"][k][3], p["phdr"][k + 1][3], INSTRUMENT):
        if KEYS in pz:
            raise SystemExit("a preset split by key: not handled")
        i = pz[INSTRUMENT]
        for z in zones(p["ibag"], p["igen"], p["inst"][i][1], p["inst"][i + 1][1], SAMPLE):
            if any(z.get(g, 0) for g in LOOP_OFFSETS):
                raise SystemExit("a loop moved by its zone: not handled")
            _, a, b, loop0, loop1, rate, key, cents, *_ = p["shdr"][z[SAMPLE]]
            key = z[ROOT] if 0 <= signed(z.get(ROOT, 0xFFFF)) <= 127 else key
            # cents: the font's own correction of a sample recorded a little sharp or flat (Csound's sfplay leaves it out)
            tune = sum(signed(g.get(COARSE, 0)) + signed(g.get(FINE, 0)) / 100 for g in (pz, z)) + cents / 100
            # the frequency it sounds at when read a sample at a time at RATE
            root = 440 * 2 ** ((key - 69 - tune) / 12) * RATE / rate
            gain = 0.3 * 2 ** (-(signed(pz.get(QUIETER, 0)) + signed(z.get(QUIETER, 0))) / 60)  # as Csound's sfplay
            loop = (loop0 - a, loop1 - a) if z.get(MODE, 0) in (1, 3) else None
            keys = z.get(KEYS, 0x7F00)
            sound = smpl[a:b] / 32768 * gain
            if loop:  # round the loop for a little longer than it is, for the interpolation at its end
                sound = np.concatenate([sound[:loop[1]], np.resize(sound[loop[0]:loop[1]], GUARD)])
            elif longest and len(sound) > longest * rate:
                fade = int(0.3 * rate)
                sound = sound[:int(longest * rate)] * np.minimum(1, np.arange(int(longest * rate), 0, -1) / fade)
            at = (keys & 255, keys >> 8, round(root, 6), loop)
            if at in found:  # the other side of a stereo pair
                if len(found[at]["sound"]) != len(sound):
                    raise SystemExit("a pair of different lengths")
                found[at]["sound"] = found[at]["sound"] + sound
            else:
                found[at] = {"keys": [keys & 255, keys >> 8], "root": round(root, 6), "loop": loop, "sound": sound}
    out = sorted(found.values(), key=lambda s: s["keys"])
    covered = [k for s in out for k in range(s["keys"][0], s["keys"][1] + 1)]
    if len(covered) != len(set(covered)):
        raise SystemExit("two samples for one key")
    return out


def store(name: str, samples: list[dict]) -> None:
    """Write an instrument's samples and its entry."""
    parts, listed, at = [], [], 0
    for s in samples:
        sound = s["sound"] if s["loop"] else np.concatenate([s["sound"], np.zeros(GUARD)])
        scale = np.abs(sound).max() / 0.98  # each as loud as the file takes, and its gain brings it back
        parts.append(np.round(sound / scale * 32767).astype("<i2"))
        listed.append({"at": at, "length": len(sound), "keys": s["keys"], "root": s["root"],
                       "gain": float(f"{scale * 32768 / 32767:.6g}"), **({"loop": list(s["loop"])} if s["loop"] else {}), **({"stroke": s["stroke"]} if "stroke" in s else {})})
        at += len(sound)
    raw = np.concatenate(parts).tobytes()
    subprocess.run(["flac", "-s", "-8", "-f", "--force-raw-format", "--endian=little", "--sign=signed", "--channels=1",
                    "--bps=16", f"--sample-rate={RATE}", "-o", str(HERE / f"{name}.flac"), "-"], input=raw, check=True)
    index = HERE / "recordings.json"
    known = json.loads(index.read_text()) if index.exists() else {}
    known[name] = listed
    index.write_text("{\n" + ",\n".join(
        f'  "{n}": [\n' + ",\n".join("    " + json.dumps(s) for s in known[n]) + "\n  ]" for n in sorted(known)) + "\n}\n")
    print(f"{name}: {len(listed)} samples, {at / RATE:.0f} s, {(HERE / f'{name}.flac').stat().st_size / 1e6:.2f} MB "
          f"({len(raw) / 1e6:.2f} before)")


def even(samples: list[dict]) -> None:
    """Make each as loud as they are on average."""
    from level_notes import powers
    loud = [10 * np.log10(powers(np.concatenate([s["sound"], np.zeros(RATE // 2)])[:, None]).max()) for s in samples]
    for s, its in zip(samples, loud):
        print(f"{s['keys']}: {np.mean(loud) - its:+.1f} dB")
        s["sound"] = s["sound"] * 10 ** ((np.mean(loud) - its) / 20)


def speaks(sound: np.ndarray) -> float:
    """How long it takes to come to 70% of its level a quarter of a second on, ms (SPEAKS in ambient/samples.py)."""
    e = np.sqrt(np.convolve(sound[:RATE] ** 2, np.ones(RATE // 100) / (RATE // 100), "same"))
    return float(np.argmax(e > 0.7 * np.sqrt((sound[RATE * 9 // 40:RATE * 11 // 40] ** 2).mean()))) * 1000 / RATE


def hurry(samples: list[dict], ms: float) -> None:
    """Leave out what makes any of them take longer than that to speak."""
    for s in samples:
        off = 0
        while (late := speaks(s["sound"][off:]) - ms) > 0.5:  # (what is left can still be growing)
            off += round(late * RATE / 1000)
        if off:
            print(f"{s['keys']}: its first {1000 * off / RATE:.0f} ms are left out")
            s["sound"] = s["sound"][off:] * np.minimum(1, np.arange(1, len(s["sound"]) - off + 1) / (RATE // 200))
            s["loop"] = s["loop"] and (s["loop"][0] - off, s["loop"][1] - off)
    print("ms to speak:", ", ".join(f"{speaks(s['sound']):.0f}" for s in samples))


def main() -> None:
    given = [a for a in sys.argv[1:] if a != "--even"]
    most = float(given.pop(given.index("--speaks") + 1)) if "--speaks" in given else None
    given = [a for a in given if a != "--speaks"]
    if len(given) not in (4, 5):
        raise SystemExit(__doc__)
    source, bank, program, name = given[:4]
    samples = cut(*read(Path(source)), int(bank), int(program), float(given[4]) if len(given) > 4 else None)
    if "--even" in sys.argv:
        even(samples)
    if most:
        hurry(samples, most)
    store(name, samples)


if __name__ == "__main__":
    main()
