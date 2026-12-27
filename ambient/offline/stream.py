"""The sound of musicians while they play, for a program that listens to it (ambient/ensemble.py has the musicians). Needs NumPy, and
Csound's library, csound64, which comes with its program.

    from ambient.offline.stream import Stream
    sound = Stream()
    sound.add(player.advance(t)["events"])   # what is to sound, as far as that is decided
    sound.read(t)["mix"]                     # samples x 2: all since the last time

Csound plays each single note by itself, here in this process, and that is added to the others where it belongs. So what is read is what
`render` makes of the whole performance in the end, sample by sample; and a note that is held for longer after all can still become
that while it sounds. (A curve that is cut has its last point on a millionth: what was read can differ by up to `SAME` for that.)
"""

import ctypes
import ctypes.util
from functools import lru_cache
from threading import Lock

import numpy as np

from ..compare import apart
from ..score import PARTS
from ..state import Invalid
from ..voices import BLOCKS_S, lets_go
from . import BLOCK, line, orchestra, span, voices

QUIET = 1 | 2  # Csound is not to take care of signals, nor of the end of the program
SAME = 1e-6  # nobody hears that: a sample of 16 bits has steps thirty times as large


@lru_cache
def library():
    """Csound's library, with what is needed of it."""
    name = ctypes.util.find_library("csound64") or ctypes.util.find_library("CsoundLib64")
    if not name:
        raise RuntimeError("a Stream needs Csound's library, csound64, which comes with the program csound")
    lib, it, number, text = ctypes.CDLL(name), ctypes.c_void_p, ctypes.c_int, ctypes.c_char_p
    for call, gives, *takes in (("Initialize", number, number), ("Create", it, it), ("CreateMessageBuffer", None, it, number), ("SetOption", number, it, text),
                                ("CompileOrc", number, it, text), ("Start", number, it), ("InputMessage", None, it, text), ("PerformKsmps", number, it),
                                ("GetSpout", ctypes.POINTER(ctypes.c_double), it), ("GetMessageCnt", number, it), ("GetFirstMessage", text, it),
                                ("PopFirstMessage", None, it)):
        f = getattr(lib, f"csound{call}")
        f.restype, f.argtypes = gives, takes
    lib.csoundInitialize(QUIET)
    return lib


class Csound:
    """One of them, which plays one note after another."""

    def __init__(self, recordings: tuple[str, ...], rate: int):
        self.lib, self.lock, self.rate, self.block = library(), Lock(), rate, 0
        self.it = self.lib.csoundCreate(None)
        self.lib.csoundCreateMessageBuffer(self.it, 0)
        for option in "-n", "-d", "-m0":
            self.lib.csoundSetOption(self.it, option.encode())
        if self.lib.csoundCompileOrc(self.it, orchestra(recordings, rate).encode()) or self.lib.csoundStart(self.it):
            raise RuntimeError("csound: " + self.said()[-2000:])
        self.out = np.ctypeslib.as_array(self.lib.csoundGetSpout(self.it), (BLOCK, 3))

    def said(self) -> str:
        out = []
        while self.lib.csoundGetMessageCnt(self.it):
            out.append(self.lib.csoundGetFirstMessage(self.it).decode(errors="replace"))
            self.lib.csoundPopFirstMessage(self.it)
        return "".join(out)

    def step(self) -> np.ndarray:
        if self.lib.csoundPerformKsmps(self.it):
            raise RuntimeError("csound: " + self.said()[-2000:])
        self.block += 1
        if self.out[0, 2] != self.block:
            raise RuntimeError("csound lost count of its blocks")
        return self.out[:, :2]

    def play(self, n: dict) -> np.ndarray:
        """A note by itself, left and right, from the beginning of the block that it begins in."""
        out = np.empty((span(n, self.rate)[1] // BLOCK + 1, BLOCK, 2))
        with self.lock:
            self.lib.csoundInputMessage(self.it, (line(n, self.rate, self.block + 1) + "\n").encode())
            self.step()
            for block in out:
                block[:] = self.step()
            self.said()
        return out.reshape(-1, 2)


csound = lru_cache(maxsize=None)(Csound)  # one for the voices without a recording, and one for each recording


def same(a: np.ndarray, b: np.ndarray) -> bool:
    """Whether two sounds are the same, also where only one of them goes on."""
    if len(a) < len(b):
        a, b = b, a
    return bool(np.abs(a[:len(b)] - b).max(initial=0) <= SAME and np.abs(a[len(b):]).max(initial=0) <= SAME)


class Sound:
    """A single note, and what it sounds: that is made when it is needed, and again when it would not be right any more."""

    def __init__(self, e: dict, rate: int):
        self.e, (self.start, long) = e, span(e, rate)
        self.first = self.start - self.start % BLOCK
        self.last = self.first + (long // BLOCK + 1) * BLOCK
        self.sound, self.of, self.right = None, None, 0  # the sound of what it was told to be some time, and until which sample that is right


class Stream:
    """`stems` and `voices` as for `render`; but with True there are always the stems of all parts, and a voice can only stand in for one that
    does not fade out sooner: a musician lets go of a note that long before its end, and not sooner."""

    def __init__(self, *, stems=False, voices: dict | None = None, sample_rate: int = 48000):
        self.stems = {p: [p] for p in PARTS} if stems is True else {k: [v] if isinstance(v, str) else list(v) for k, v in (stems or {}).items()}
        for name, parts in self.stems.items():
            if no := [p for p in parts if p not in PARTS]:
                raise Invalid(f"the stem {name} has no part {no[0]}: there are {', '.join(PARTS)}")
        self.voices, self.rate, self.at = voices or {}, sample_rate, 0  # so many samples have been read
        self.notes: dict[str, Sound] = {}  # what still sounds, or is to

    def add(self, events: list[dict]) -> None:
        """What is to sound. If one of the same `id` is there already, it sounds otherwise from now on; or, if it is `gone`, no more."""
        for e in events:
            before = self.notes.get(e["id"])
            if e.get("gone"):
                if before and before.start < self.at:
                    raise Invalid(f"{e['id']} has sounded already, until {self.at / self.rate}: it cannot be gone")
                self.notes.pop(e["id"], None)
                continue
            if (name := self.voices.get(e["voice"], e["voice"])) not in (all_ := voices()):
                raise Invalid(f"there is no voice {name}: there are {', '.join(all_)}")
            if lets_go(name, e) > lets_go(e["voice"], e):
                raise Invalid(f"{name} fades out more slowly than {e['voice']}: it cannot stand in for it here, only in the whole (render)")
            x = Sound({**e, "voice": name}, self.rate)
            if x.start != (before.start if before else None) and min(x.start, before.start if before else x.start) < self.at:
                raise self.too_late(e)
            if before and before.sound is not None and x.start == before.start:
                same_for = min(1e6, max(0, apart(before.of, x.e) - BLOCKS_S))
                x.sound, x.of, x.right = before.sound, before.of, x.start + int(same_for * self.rate)
            if x.start < self.at:
                self.sounds(x, self.at)
            self.notes[e["id"]] = x

    def too_late(self, e: dict) -> Invalid:
        return Invalid(f"{e['id']} begins at {e['start']}, and what sounds until {self.at / self.rate} has been read already: that cannot become another")

    def sounds(self, x: Sound, until: int) -> np.ndarray:
        """What a note sounds, right until a sample at least. What has been read of it has to stay the same."""
        if x.sound is None or x.right < until:
            recording = voices()[x.e["voice"]].get("recording")
            sound, read = csound((recording,) if recording else (), self.rate).play(x.e), max(0, self.at - x.first)
            if x.start < self.at and not same(x.sound[:read], sound[:read]):
                raise self.too_late(x.e)
            x.sound, x.of, x.right = sound, x.e, 1 << 62
        return x.sound

    def read(self, until: float) -> dict:
        """What sounds until then, from where the last ended: { mix, stems }, samples x 2 each."""
        end = span({"start": until, "duration": 0}, self.rate)[0]
        if end < self.at:
            raise Invalid(f"what sounds until {self.at / self.rate} has been read already: it does not go back to {until}")
        own: dict[str, np.ndarray] = {}
        for x in self.notes.values():
            if x.first < end:
                sound = self.sounds(x, end)
                a, b = max(x.first, self.at), min(x.first + len(sound), end)
                if a < b:
                    own.setdefault(x.e["part"], np.zeros((end - self.at, 2)))[a - self.at:b - self.at] += sound[a - x.first:b - x.first]
        own = {part: own[part].astype(np.float32) for part in PARTS if part in own}
        silence = np.zeros((end - self.at, 2), np.float32)
        add = lambda parts: sum((x for part, x in own.items() if part in parts), silence)
        self.at, self.notes = end, {i: x for i, x in self.notes.items() if x.last > end}
        return {"mix": add(PARTS), "stems": {name: add(parts) for name, parts in self.stems.items()}}
