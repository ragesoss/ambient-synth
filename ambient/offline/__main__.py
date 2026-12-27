"""python3 -m ambient.offline performance.json folder [--stems] [--rate 48000]: its sound, as WAV files in a folder."""

import argparse
import json
from pathlib import Path

from . import render, write

ask = argparse.ArgumentParser(description="The sound of a performance (performances.md), as WAV files: mix.wav and, with --stems, one of every part.")
ask.add_argument("performance", type=Path, help="a performance, as JSON")
ask.add_argument("folder", type=Path, help="where the files go")
ask.add_argument("--stems", action="store_true", help="a file for every part too")
ask.add_argument("--rate", type=int, default=48000, help="samples a second")
given = ask.parse_args()
sound = render(json.loads(given.performance.read_text(encoding="utf-8")), stems=given.stems, sample_rate=given.rate)
given.folder.mkdir(parents=True, exist_ok=True)
for name, samples in {"mix": sound["mix"], **sound["stems"]}.items():
    write(given.folder / f"{name}.wav", samples, given.rate)
    print(given.folder / f"{name}.wav")
