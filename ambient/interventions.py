"""An intervention in a performance (ambient/perform.py), as it is asked for: checked, with its places by their names.

{ change: a note, midi, beat, beats, how, bend, gain }   any of these
{ change: a chord, to: another chord, beat: where it is to begin }   either or both
{ change: a beat, a bar or a phrase, to: another, whose copy takes its place }
{ change: a part, voice: another instrument }
{ omit: a note, a chord, a beat, a bar or a phrase }
{ insert: { part, midi, beat, beats, how, bend, gain } }   a note
{ insert: { chord, beat, beats } }
{ insert: a beat, a bar or a phrase, at: where a copy of it goes }
{ insert: { beats }, at }   beats on which nothing new begins
{ repeat: a beat, a bar or a phrase, times }
{ decide: a decision, as: how it is to come out }   or { decide, seed }: it is thrown for again
{ branch: a beat, seed }   from there on everything is thrown for again

All but a part are given by their names. A place is a number of beats from the start, or a name.
"""

from . import asked, form
from .asked import said
from .breaks import IDIOMS
from .sounds import LAYERS, OFF
from .state import Invalid

ABOUT = ("change", "omit", "insert", "repeat", "decide", "branch")
FORM = ("beat", "bar", "phrase")
HOWS = ("pick", "slide-in", "slide", "hammer", "pull", "double")
NOTE = ("midi", "beat", "beats", "how", "bend", "gain")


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
    not say so itself; a branch they always do."""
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
        what, may = beat_name(what, c, "branch"), ("seed",)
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
        may = () if about == "omit" else tuple(k for k in NOTE if k in note or k in ("beat", "beats", "gain") or k == "bend" and "how" in note)
    for k in given:
        if k not in may:
            raise Invalid(f"to {about} {said(what)} takes {', '.join(may) or 'nothing else'}, not {k}")
    if about == "change" and not given or about == "branch" and "seed" not in given or about == "insert" and may and "at" not in given:
        raise Invalid(f"to {about} {said(what)} takes {' or '.join(may)}")
    e = {about: what, **{k: field(k, v, x, take) for k, v in given.items()}}
    if "bend" in e and e.get("how", take.notes.get(what, {}).get("how")) != "slide-in":
        raise Invalid("a bend is for a note that is slid into: how: \"slide-in\"")
    e["propagate"] = about == "branch" or asked.yes_or_no(x.get("propagate", propagate), "propagate")
    if about == "insert" and not formal(e):
        e["id"] = take.new_name("chord" if "chord" in what else what["part"], what["beat"])
    return e


def put_in(what, take) -> dict:
    """A note or a chord to put in."""
    if not isinstance(what, dict) or "beat" not in what or ("chord" in what) == ("part" in what):
        raise Invalid('to insert takes a note, { part: "melody", midi: 62, beat: 12.5, beats: 0.5 }, a chord, { chord: "D7", beat: 12 }, '
                      f'held beats, {{ beats: 1 }}, or the name of a beat, a bar or a phrase, not {said(what)}')
    may = ("chord", "beat", "beats") if "chord" in what else ("part", "voice", *NOTE)
    for k in what:
        if k not in may:
            raise Invalid(f"a {'chord' if 'chord' in what else 'note'} to put in has {', '.join(may)}, not {k}")
    if "chord" in what:
        form.chord(take.state, what["chord"], 3)
    elif what["part"] not in take.options["parts"] or what["part"] == "texture":
        raise Invalid(f"a note goes into one of the parts {', '.join(p for p in take.options['parts'] if p != 'texture')}, not {said(what['part'])}")
    elif what["part"] not in ("drums",) and "midi" not in what:
        raise Invalid("a note to put in needs its midi, a number")
    return {k: v if k in ("part", "chord", "voice") else field(k, v, what, take) for k, v in what.items()}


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
    if k == "times":
        return asked.whole(v, "times", 1, 64)
    if k == "seed":
        return asked.seed(v)
    if k in ("beat", "at"):
        return beat_name(v, c, k, end=k == "at")
    if k == "how":
        if v not in HOWS:
            raise Invalid(f"how is one of {', '.join(HOWS)}, not {said(v)}")
    elif k == "voice":
        part = x["change"]
        if v not in LAYERS[part] or v == OFF:
            raise Invalid(f"the {part} has no voice {said(v)}: there are {', '.join(LAYERS[part])}")
    elif k == "to" and formal(x):
        if not isinstance(v, str) or v.partition(":")[0] not in FORM:
            raise Invalid(f"{x['change']} can be changed to a beat, a bar or a phrase, by its name, not {said(v)}")
        form.span(c, v)
    elif k == "to":
        form.chord(take.state, v, 3)
    elif k == "as" and not (v is None or isinstance(v, (bool, int, float, str))):
        raise Invalid(f"a decision comes out as true, false, a number or a word, not {said(v)}")
    return v


def beat_name(x, c: dict, what: str, end: bool = False) -> str:
    """A place by its name: from a number of beats from the start, or from a name."""
    last = len(c["beats"])
    at = form.position(c, x) if isinstance(x, str) else asked.number(x, what, 0, last)
    if at >= last - form.EPS:
        if end:
            return "end"
        raise Invalid(f"{what} is before the performance's end, beat {last}")
    if what in ("branch", "at") and abs(at - round(at)) > form.EPS:
        raise Invalid(f"{what} is a whole beat, not {said(x)}")
    return form.place(c["beats"], at)

