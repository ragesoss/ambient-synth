#!/usr/bin/env python3
"""Cut a drum kit out of takes, one stroke of it as one microphone heard it to a FLAC file, into what the synth plays it from.

    tools/cut_kit.py FOLDER NAME

FOLDER has the files of Virtuosity Drums that STROKES says, by their own names (recordings/README.md says where they are from). A stroke here is two of them, a
microphone near the drum and one farther away, added up as they are, with the second one moved to where it is most like the first: sound takes a while to get
there. A cymbal is what hangs over the kit heard, and so is the woodblock. What has two channels is made into one. Of each this keeps what comes from 1 ms before
the stick is there to as long as the table says, with a fade over the last third, or for a roll over its last 0.1 s. A roll goes on for a dozen seconds, and
what is kept begins in the middle of it: `snare_roll_vl3@2` is that take from the first stroke after 2 s on. Its `gain` makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others; how loud they
are beside each other is in ambient/samples.py. Nothing else is done to them. Needs NumPy and the `flac` program.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))  # (so that it also runs with python3 -I, as it should where the takes came from somewhere else)
from cut_recordings import RATE, store  # noqa: E402
from cut_takes import LOUD, read, struck  # noqa: E402
from level_notes import powers  # noqa: E402

BEFORE = 0.001  # s
APART = 0.008  # s: how much later the farther microphone can hear it
# Its strokes, in their order: which part of the kit, how hard (0 to 1), by which microphones, for how long (s), and the takes that are as hard, to go round
STROKES = [
    ("kick", 0.5, ("kickmic", "mid"), 0.4, ("kick_snoff_vl3_rr1", "kick_snoff_vl3_rr3")),
    ("kick", 0.9, ("kickmic", "mid"), 0.45, ("kick_snoff_vl4_rr1", "kick_snoff_vl4_rr2", "kick_snoff_vl4_rr3")),
    ("snare", 0.2, ("snaremic", "oh"), 0.22, ("snare_center_vl6", "snare_center_vl7", "snare_center_vl8")),
    ("snare", 0.45, ("snaremic", "oh"), 0.28, ("snare_center_vl17", "snare_center_vl18", "snare_center_vl19")),
    ("snare", 0.65, ("snaremic", "oh"), 0.36, ("snare_center_vl24", "snare_center_vl25", "snare_center_vl26")),
    ("snare", 0.9, ("snaremic", "oh"), 0.5, ("snare_rimshot_vl10", "snare_rimshot_vl11", "snare_rimshot_vl12")),
    ("rim", 0.7, ("snaremic", "oh"), 0.2, ("snare_crossstick_vl12", "snare_crossstick_vl13")),
    ("hat", 0.2, ("oh",), 0.16, ("hh_closed_vl2_rr1", "hh_closed_vl2_rr2", "hh_closed_vl2_rr4")),
    ("hat", 0.4, ("oh",), 0.2, ("hh_closed_vl3_rr2", "hh_closed_vl3_rr3", "hh_closed_vl3_rr4")),
    ("hat", 0.8, ("oh",), 0.26, ("hh_closed_vl4_rr2", "hh_closed_vl4_rr3", "hh_closed_vl4_rr4")),
    ("ohat", 0.5, ("oh",), 0.6, ("hh_half_vl3_rr2", "hh_half_vl3_rr3")),
    ("ohat", 0.9, ("oh",), 0.8, ("hh_half_vl4_rr2", "hh_half_vl4_rr3")),
    ("ride", 0.4, ("oh",), 0.8, ("ride_ride_vl2_rr1", "ride_ride_vl2_rr3")),
    ("ride", 0.8, ("oh",), 0.9, ("ride_ride_vl3_rr1", "ride_ride_vl3_rr2")),
    ("crash", 0.9, ("oh",), 2.2, ("crash_crash_vl3_rr1", "crash_crash_vl3_rr2")),
    ("high tom", 0.5, ("mid", "oh"), 0.4, ("htom_center_vl10", "htom_center_vl11")),
    ("high tom", 0.9, ("mid", "oh"), 0.5, ("htom_center_vl14", "htom_center_vl15")),
    ("low tom", 0.5, ("mid", "oh"), 0.5, ("ltom_center_vl10", "ltom_center_vl11")),
    ("low tom", 0.9, ("mid", "oh"), 0.65, ("ltom_center_vl14", "ltom_center_vl15")),
    ("roll", 0.35, ("snaremic", "oh"), 1.6, ("snare_roll_vl2@2", "snare_roll_vl2@7")),
    ("roll", 0.6, ("snaremic", "oh"), 1.6, ("snare_roll_vl3@2", "snare_roll_vl3@7")),
    ("roll", 1.0, ("snaremic", "oh"), 1.6, ("snare_roll_vl4@2", "snare_roll_vl4@7")),
    ("block", 0.35, ("woodblock",), 0.25, ("lo_vl3_rr2", "lo_vl3_rr4")),
    ("block", 0.55, ("woodblock",), 0.25, ("lo_vl4_rr1", "lo_vl4_rr2")),
    ("block", 0.95, ("woodblock",), 0.25, ("lo_vl5_rr3", "lo_vl5_rr4")),
]
ROLL_FADES = 0.1  # s


def heard(folder: Path, mics: tuple[str, ...], take: str) -> np.ndarray:
    """A stroke by its microphones, in one channel; or a roll from where it is to begin, between two of its strokes."""
    take, _, start = take.partition("@")
    files = [next(f for f in (folder / f"{mic}_{take}{x}" for x in (".flac", ".wav")) if f.exists()) for mic in mics]
    near, *far = (read(f).mean(axis=1)[round(float(start or 0) * RATE):] for f in files)
    for x in far:
        most = round(APART * RATE)
        long, size = (2 * RATE, 1 << 18) if start else (RATE // 8, 1 << 15)  # (in a roll each stroke is like the next: a short stretch of it says little)
        stretch = near[most:long]
        like = np.fft.irfft(np.fft.rfft(x[:long + most], size) * np.conj(np.fft.rfft(stretch, size)), size)[:2 * most]  # with each shift
        d = int(np.argmax(np.abs(like))) - most
        x = np.concatenate([np.zeros(max(0, -d)), x[max(0, d):]])
        size = min(len(near), len(x))
        near = near[:size] + x[:size]
    if start:
        ms = RATE // 1000
        near = near[int(np.argmin(np.convolve(near[:RATE // 10] ** 2, np.ones(4 * ms), "valid"))) + 2 * ms:]
    return near


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder, out = Path(sys.argv[1]), []
    for part, hard, mics, longest, takes in STROKES:
        for take in takes:
            x = heard(folder, mics, take)
            at = max(0, struck(x) - round(BEFORE * RATE))
            x = x[at:at + round(longest * RATE)]
            fade = round(ROLL_FADES * RATE) if part == "roll" else len(x) // 3
            x = x * np.minimum(1, np.arange(1, len(x) + 1) / (RATE // 2000)) * np.minimum(1, np.arange(len(x), 0, -1) / fade)
            its = np.sqrt(powers(np.concatenate([x, np.zeros(RATE // 2)])[:, None]).max())
            out.append({"keys": [len(out)] * 2, "root": 1.0, "loop": None, "stroke": [part, hard], "sound": x * LOUD / its})
            print(f"{len(out) - 1:3} {part} {hard}: {take}, from {1000 * at / RATE:.1f} ms on, {20 * np.log10(its):.1f} dB")
    store(sys.argv[2], out)


if __name__ == "__main__":
    main()
