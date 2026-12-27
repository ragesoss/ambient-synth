"""An intervention in a performance (ambient/perform.py), as it is asked for: checked, with its places by their names.

{ change: a note, midi, beat, beats, how, bend, gain, late, missed }   any of these
{ change: a chord, to: another chord, beat: where it is to begin }   either or both
{ change: a beat, a bar or a phrase, to: another, whose copy takes its place }
{ change: a part, voice: another instrument }
{ omit: a note, a chord, a beat, a bar or a phrase }
{ insert: { part, midi, beat, beats, how, bend, gain, late } }   a note
{ insert: { chord, beat, beats } }
{ insert: a beat, a bar or a phrase, at: where a copy of it goes }
{ insert: { beats }, at }   beats on which nothing new begins
{ repeat: a beat, a bar or a phrase, times }
{ decide: a decision, as: how it is to come out }   or { decide, seed }: it is thrown for again
{ branch: a beat, seed }   from there on everything is thrown for again
{ timing: what of it is to be otherwise }   (ambient/timing.py)
{ moves: how likely some of the players' moves are to be }   (ambient/moves.py)
{ articulation: what of it is to be otherwise }   (ambient/articulation.py). With one, a note of the melody can have more to it,
    where it is changed or put in: slide, vibrato, off, level, brightness, again and, on a string, string, rings, damp

All but a part are given by their names. A place is a number of beats from the start, or a name.
"""

from . import articulation, asked, form, moves, timing
from .articulation import HAND, STRUNG
from .asked import said
from .breaks import IDIOMS
from .sounds import LAYERS
from .state import Invalid
from .strings import FRETS

ABOUT = ("change", "omit", "insert", "repeat", "decide", "branch", "moves", "timing", "articulation")
BY_ITSELF = ("moves", "timing", "articulation")
FORM = ("beat", "bar", "phrase")
HOWS = ("pick", "slide-in", "slide", "hammer", "pull", "double")
NOTE = ("midi", "beat", "beats", "how", "bend", "gain", "late")


def formal(e: dict) -> bool:
    """Whether an intervention is about the form: beats, bars, phrases."""
    what = e.get("change") or e.get("omit") or e.get("repeat") or e.get("insert")
    return isinstance(what, str) and what.partition(":")[0] in FORM or isinstance(what, dict) and set(what) == {"beats"}


def harmonic(e: dict) -> bool:
    """Whether it is about a chord."""
    what = e.get("change") or e.get("omit") or e.get("insert")
    return isinstance(what, str) and what.startswith("chord:") or isinstance(what, dict) and "chord" in what


def read(x, take, propagate: bool) -> dict:
    """An intervention for this performance (ambient/take.py). It says whether the players answer it (`propagate`), if it did
    not say so itself; a branch, and other chances for their moves, they always do."""
    if not isinstance(x, dict):
        raise Invalid(f'an intervention is an object, such as {{ change: "melody:12", midi: 62 }}, not {said(x)}')
    about = [k for k in ABOUT if k in x]
    if len(about) != 1:
        raise Invalid(f"an intervention has one of {', '.join(ABOUT)}: {said(x)} has {' and '.join(about) or 'none of them'}")
    about = about[0]
    given = {k: v for k, v in x.items() if k not in (about, "propagate", "id")}  # (the id: from a performance's own interventions)
    what, may = x[about], ()
    c = take.composition
    if about == "insert":
        what, may = (what, ("at",)) if formal({"insert": what}) else (put_in(what, take), ())
        if isinstance(what, str):
            form.span(c, what)
        elif formal({"insert": what}):
            what = {"beats": asked.whole(what["beats"], "beats", 1, 64)}
    elif about == "branch":
        what, may = form.named(c, what, "branch", whole=True), ("seed",)
    elif about == "moves":
        what = moves.read(what)
    elif about == "timing":
        what = timing.read(what, c, take.options["parts"])
    elif about == "articulation":
        what = articulation.read(what, take.voice())
    elif not isinstance(what, str):
        raise Invalid(f"what to {about} is given by its name, such as \"melody:12\" or \"bar:16\", not {said(what)}")
    elif about == "decide":
        may = ("as", "seed")
        if len(given.keys() & {"as", "seed"}) != 1:
            raise Invalid(f"to decide {what} again takes either as, how it is to come out, or a seed to throw it with")
        if "as" in given and what.endswith(":choice"):
            raise Invalid(f'{what} is told by changing the chord: {{ change: "{what.rpartition(":")[0]}", to: "D7" }}')
    elif formal(x):
        form.span(c, what)
        may = {"change": ("to",), "repeat": ("times",)}.get(about, ())
    elif about == "repeat":
        raise Invalid(f"a beat, a bar or a phrase can be repeated, not {what}")
    elif harmonic(x):
        form.span(c, what)
        may = ("to", "beat") if about == "change" else ()
    elif about == "change" and ":" not in what:
        may = ("voice",)
        if what not in take.options["parts"]:
            raise Invalid(f"there is no {what} in this performance: a name is like \"melody:12\", and the parts are {', '.join(take.options['parts'])}")
    else:
        note = next((n for n in c["melody"] or () if n["id"] == what), None) if x.get("propagate", propagate) else None  # as written
        note = note or take.note(what)
        may = () if about == "omit" else (*(
            k for k in (*NOTE, "missed") if k in note or k in ("beat", "beats", "gain", "late", "missed") or k == "bend" and "how" in note), *in_hand(note, take))
    for k in given:
        if k not in may:
            raise Invalid(f"{about} is an intervention by itself: {k} is not for it" if about in BY_ITSELF else
                          f"to {about} {said(what)} takes {', '.join(may) or 'nothing else'}, not {k}" + no_hand(k, take))
    if about == "change" and not given or about == "branch" and "seed" not in given or about == "insert" and may and "at" not in given:
        raise Invalid(f"to {about} {said(what)} takes {' or '.join(may)}")
    e = {about: what, **{k: field(k, v, x, take) for k, v in given.items()}}
    if "bend" in e and e.get("how", take.notes.get(what, {}).get("how")) != "slide-in":
        raise Invalid("a bend is for a note that is slid into: how: \"slide-in\"")
    on_its_string(e if about == "change" else what if isinstance(what, dict) else {}, take)
    e["propagate"] = about in ("branch", "moves") or asked.yes_or_no(x.get("propagate", propagate), "propagate")
    if about == "insert" and not formal(e):
        e["id"] = take.new_name("chord" if "chord" in what else what["part"], what["beat"])
    return e


def in_hand(note: dict, take) -> tuple[str, ...]:
    """What else can be asked of a note, by who plays it."""
    if note.get("part", "melody") != "melody":
        return ()
    strung = take.strung()
    if take.hands is None:
        return ("string",) if strung else ()
    return (*HAND, *(STRUNG if strung else ())) if articulation.by_hand({"part": "melody"}, take.voice()) else ()


def no_hand(k: str, take) -> str:
    """Why something cannot be asked of a note, if it could be with an articulation."""
    if k not in (*HAND, *STRUNG) or take.hands is not None:
        return ""
    return f": {k} is for a performance with an articulation, such as perform(state, {{ articulation: {{}} }})"


def on_its_string(e: dict, take) -> None:
    """Whether a note that is asked for on a string can be there."""
    if e.get("string"):
        midi, open_notes = e.get("midi", take.notes.get(e.get("change"), {}).get("midi")), articulation.open_strings(take.hands or {}, take.voice())
        if e["string"] > len(open_notes):
            raise Invalid(f"the {take.voice()} has {len(open_notes)} strings, and no string {e['string']}")
        lowest = open_notes[e["string"] - 1]
        if not lowest <= midi <= lowest + FRETS:
            raise Invalid(f"string {e['string']} has the notes from {lowest} to {lowest + FRETS}, and not {midi}")


def put_in(what, take) -> dict:
    """A note or a chord to put in."""
    if not isinstance(what, dict) or "beat" not in what or ("chord" in what) == ("part" in what):
        raise Invalid('to insert takes a note, { part: "melody", midi: 62, beat: 12.5, beats: 0.5 }, a chord, { chord: "D7", beat: 12 }, '
                      f'held beats, {{ beats: 1 }}, or the name of a beat, a bar or a phrase, not {said(what)}')
    may = ("chord", "beat", "beats") if "chord" in what else ("part", "voice", *NOTE, *in_hand(what, take))
    for k in what:
        if k not in may:
            raise Invalid(f"a {'chord' if 'chord' in what else 'note'} to put in has {', '.join(may)}, not {k}" + no_hand(k, take))
    if "chord" in what:
        form.chord(take.state, what["chord"], 3)
    elif what["part"] not in take.options["parts"] or what["part"] == "texture":
        raise Invalid(f"a note goes into one of the parts {', '.join(p for p in take.options['parts'] if p != 'texture')}, not {said(what['part'])}")
    elif what["part"] not in ("drums",) and "midi" not in what:
        raise Invalid("a note to put in needs its midi, a number")
    return {k: v if k in ("part", "chord", "voice") else field(k, v, what, take) for k, v in what.items()}


def voice_of(part: str, voice) -> str:
    """An instrument for a part, if it has that."""
    if not isinstance(voice, str) or voice not in LAYERS[part]:
        raise Invalid(f"the {part} has no voice {said(voice)}: there are {', '.join(LAYERS[part])}")
    return voice


def field(k: str, v, x: dict, take):
    c = take.composition
    if k == "midi":  # one that the instrument has or, if it has any, that web/notes.js takes
        part = x.get("part") or x["change"].partition(":")[0]
        voice = take.state["layers"][part]["voice"]
        lo, hi = (IDIOMS[voice].lo, IDIOMS[voice].hi) if part == "melody" and voice in IDIOMS else (12, 126)
        return asked.whole(v, f"midi on the {voice}" if lo > 12 else "midi", lo, hi)
    if k == "beats":
        return asked.number(v, "beats", 1 / 64, 64)
    if k == "bend":
        return asked.whole(v, "bend", 1, 12)
    if k == "gain":
        return asked.number(v, "gain", 0, 100)
    if k == "late":
        return asked.number(v, "late", -10, 10)
    if k == "missed":
        return asked.yes_or_no(v, "missed")
    if k in (*HAND, *STRUNG):
        return articulation.for_one(k, v, x.get("how", take.notes.get(x.get("change"), {}).get("how", "pick")))
    if k == "times":
        return asked.whole(v, "times", 1, 64)
    if k == "seed":
        return asked.seed(v)
    if k in ("beat", "at"):
        return form.named(c, v, k, end=k == "at", whole=k == "at")
    if k == "how":
        if v not in HOWS:
            raise Invalid(f"how is one of {', '.join(HOWS)}, not {said(v)}")
    elif k == "voice":
        return voice_of(x["change"], v)
    elif k == "to" and formal(x):
        if not isinstance(v, str) or v.partition(":")[0] not in FORM:
            raise Invalid(f"{x['change']} can be changed to a beat, a bar or a phrase, by its name, not {said(v)}")
        form.span(c, v)
    elif k == "to":
        form.chord(take.state, v, 3)
    elif k == "as" and not (v is None or isinstance(v, (bool, int, float, str))):
        raise Invalid(f"a decision comes out as true, false, a number or a word, not {said(v)}")
    return v

