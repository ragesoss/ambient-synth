#!/usr/bin/env python3
"""Cut the author's mandolin out of its SoundFont, into what the synth plays it from.

    tools/cut_mandolin.py mandolin-flatiron.sf2 NAME

The SoundFont has two presets. One is single notes, a string each (program 25). The other is chops (program 27): each is a whole major chord, struck over all
strings and damped at once, for four roots, three times over (one for each way that it is struck, by velocity). So a chop is not a note, and is never to be
played for each note of a chord. Here both are one instrument: the notes are for the keys that a mandolin has, from KEYS on, and the chops lie below them,
where it has none, by their chord's root: C is 0, 12 or 24, whichever of the three it is, C sharp 1, 13 or 25, and so on.

Of each sample the `gain` makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others, so that a chop is not an accent because it is another take.
Nothing else is done to them but what tools/cut_recordings.py does. Needs NumPy and the `flac` program.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cut_recordings  # noqa: E402
from cut_takes import LOUD  # noqa: E402
from level_notes import powers  # noqa: E402

NOTES, CHOPS = 25, 27  # programs
STRUCK = (60, 100, 127)  # velocities, one in each of its three layers
ROOTS = 60  # the key that the chops begin at in the SoundFont, a C
KEYS = 12 * len(STRUCK)


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    font, out = cut_recordings.read(Path(sys.argv[1])), []
    for i, cut_recordings.VELOCITY in enumerate(STRUCK):
        for s in cut_recordings.cut(*font, 0, CHOPS, None):
            down = ROOTS - 12 * i
            out.append({**s, "keys": [k - down for k in s["keys"]], "root": round(s["root"] / 2 ** (down / 12), 6)})
    cut_recordings.VELOCITY = 100
    for s in cut_recordings.cut(*font, 0, NOTES, None):
        out.append({**s, "keys": [max(KEYS, s["keys"][0]), s["keys"][1]]})
    for s in out:
        its = np.sqrt(powers(np.concatenate([s["sound"], np.zeros(cut_recordings.RATE // 2)])[:, None]).max())
        print(f"{s['keys']}: {len(s['sound']) / cut_recordings.RATE:.2f} s, {20 * np.log10(its):.1f} dB")
        s["sound"] = s["sound"] * LOUD / its
    cut_recordings.store(sys.argv[2], out)


if __name__ == "__main__":
    main()
