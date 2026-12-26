"""The sound engine as the conductor sees it: controls to set and notes to send, each at its time.

Csound itself runs in the page (web/engine.js), on the browser's audio thread. What the conductor sends in one go is
gathered here for the page to pass on (`take`), and the page says what time it is (`clock`). Each playing has its own
time from 0, as if Csound had just begun.
"""

import re
from pathlib import Path

from . import samples

ORC = Path(__file__).parent / "orc" / "ambient.orc"
GAIN_DB = 6.0  # the output's, before its limiter
FRESH = 4  # the instrument that clears everything for a new start


class EngineError(Exception):
    pass


def orchestra() -> str:
    """The whole orchestra: the synth's instruments, the recorded ones, and the fresh start that knows them all."""
    code = ORC.read_text() + "\n" + samples.orchestra()
    numbers = sorted({int(n) for m in re.finditer(r"^\s*instr\s+([\d, ]+)", code, re.M) for n in m[1].split(",")})
    off = "\n".join(f"    turnoff2 {n}, 0, 0" for n in numbers)
    return code + f"""
instr {FRESH} ; a fresh start: everything off, and with it the reverb's and the echo's tails; then the four that always run
  kDone init 0
  if kDone == 0 then
{off}
    kDone = 1
  else
    event "i", 1, 0, -1
    event "i", 2, 0, -1
    event "i", 98, 0, -1
    event "i", 99, 0, -1
    turnoff
  endif
endin

chn_k "ready", 3
chnset 1, "ready"  ; the page waits for this
"""


class Engine:
    def __init__(self):
        self.running = False
        self.error: str | None = None
        self.channels: dict[str, float] = {"gain_db": GAIN_DB}
        self._now = 0.0  # the score's time, s, as the page last said
        self._begun = 0.0  # that time when this playing began
        self._latency = 0.0
        self._clear()

    def _clear(self) -> None:
        self._start = self._stop = False
        self._set: dict[str, float] = {}
        self._notes: list[list[float]] = []

    # From the page

    def clock(self, now: float, latency: float = 0.0) -> None:
        self._now, self._latency = now, latency

    def take(self) -> dict | None:
        """What to pass to Csound since the last time, in this order: start, set, notes, stop."""
        if not (self._start or self._stop or self._set or self._notes):
            return None
        out = {"start": self._start, "set": self._set, "notes": self._notes, "stop": self._stop}
        self._clear()
        return out

    # From the conductor and the room

    def time(self) -> float:
        return self._now - self._begun

    def latency(self) -> float:
        """How far the score runs ahead of what is heard."""
        return self._latency

    def set(self, name: str, value: float) -> None:
        self.channels[name] = self._set[name] = float(value)

    def note(self, at: float, instr: float, dur: float, *p: float) -> None:
        """A note at score time `at` (from time()); late notes start now."""
        self._notes.append([at + self._begun, instr, dur, *p])

    def start(self) -> None:
        self.error = None
        self.running = True
        self._begun = self._now
        self._clear()
        self._start = True
        self._set = {k: v for k, v in self.channels.items() if k != "fade"}  # a start fades in from nothing

    def stop(self) -> None:
        self.running = False
        self._stop = True
