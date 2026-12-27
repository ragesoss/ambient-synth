"""Musicians who hear each other (ensemble.md).

    together = ensemble(plan, seed=1, musicians={"melody": {"waits": {"bass": 2}}, "bass": {"mishaps": [{"before": 16, "pause": 0.8}]}})

    player = musician(plan, seed=1, plays="melody", follows={"you": 0.3})
    player.observe([{"who": "you", "at": 0.36}])
    player.advance(0.5)   # what it decides to play until then
    player.vary(interventions={"change": "chord:32", "to": "Dm"}, propagate=True)   # it means to play something else from now on

`ensemble` lets several musicians (ambient/musician.py) play a plan together, that is a performance (ambient/perform.py), and gives
what they make of it: a performance too, with all that they heard and did about it. `musician` gives one of them to whoever wants to
play with it: another program, that hears its notes and tells it what it plays itself.
"""

from . import asked, score
from .asked import plain, said
from .musician import ABOUT, GIVEN, GRID, Musician, Plan
from .perform import version
from .record import recorded
from .state import Invalid

LONGEST = 10  # times the plan's length: what goes on for longer is broken off


def options_of(given: dict, name: str) -> dict:
    for k in given:
        if k not in GIVEN:
            raise Invalid(f"{name} has no option {k}: there are {', '.join(GIVEN)}")
    return given


def parts_of(plays, what: str) -> list[str]:
    return asked.names([plays] if isinstance(plays, str) else plays, what, score.PARTS)


def known_of(knows, name: str, others: dict[str, list[str]]) -> dict:
    """What one knows of each of the others: which parts of the plan they play, or only how many notes to a beat there can be."""
    if knows is None:
        return others
    if not isinstance(knows, dict):
        raise Invalid(f'knows is an object, what {name} knows of each of the others, such as {{ band: ["pad", "bass"] }}, not {said(knows)}')
    out = dict(others)
    for who, v in knows.items():
        what = f"what {name} knows of {who}"
        out[who] = GRID if v is None else asked.number(v, what, 0.01, 48) if isinstance(v, (int, float)) else parts_of(v, what)
    return out


def musician(plan, *, seed=None, plays=None, name=None, snapshot=None, begins=None, pace=None, limits=None, steady=None, unsteady=None, reaction=None,
             hears=None, follows=None, waits=None, yields=None, knows=None, mishaps=None) -> Musician:
    """One who plays a part of a plan, or several, for others to play with: they tell it what they play (`observe`), and it says what it
    decides to play until a time (`advance`). `snapshot`: as it was then; all else that is said is otherwise from there on."""
    given = {"begins": begins, "pace": pace, "limits": limits, "steady": steady, "unsteady": unsteady, "reaction": reaction, "hears": hears, "follows": follows,
             "waits": waits, "yields": yields, "knows": knows, "mishaps": mishaps}
    given, mind = {k: v for k, v in given.items() if v is not None}, [Plan(plan)]
    if snapshot is not None:
        if not isinstance(snapshot, dict) or not {"composer", "plan", "name", "seed", "options", "state"} <= snapshot.keys():
            raise Invalid(f"a snapshot is what snapshot() gave, not {said(snapshot)}")
        if snapshot["composer"] != version():
            raise Invalid(f"that snapshot is by another version of the composer, {snapshot['composer']}, and only that one can go on from it: this is {version()}")
        if snapshot["plan"] != plan["provenance"]["id"]:
            raise Invalid(f"that snapshot is of one who plays from the plan {snapshot['plan']}, and this is {plan['provenance']['id']}")
        if no := next((k for k, v in {"plays": plays, "name": name, "begins": begins}.items() if v is not None), None):
            raise Invalid(f"{no} cannot be otherwise from a snapshot on")
        given, name, plays = {**snapshot["options"], **given}, snapshot["name"], snapshot["options"]["plays"]
        seed = snapshot["seed"] if seed is None else seed
        for interventions, propagate, _ in snapshot["state"]["changes"]:
            mind.append(mind[-1].varied(interventions, propagate))
    elif seed is None or plays is None:
        raise Invalid(f"musician needs {'a seed' if seed is None else 'plays: which part, or parts'}")
    plays = parts_of(plays, "what a musician plays")
    knows = given.get("knows")  # those that it plays with; if nothing is said, whoever plays the other parts
    others = known_of(knows, "a musician", {} if knows else {part: [part] for part in score.PARTS if part not in plays and mind[0].attacks(part)})
    m = Musician(mind, name if name is not None else "+".join(plays), plays, asked.seed(seed), {**given, "plays": plays}, others)
    return m.restore(snapshot["state"], snapshot["options"]) if snapshot else m


class Players:
    """Musicians by their number, for whoever cannot hold them (ambient/calls.py) and numbers them."""

    def __init__(self):
        self.all: dict[int, Musician] = {}
        self.calls = {"musician": self.musician, "advance": self.advance, "changes": self.changes, "plan": self.plan, "snapshot": self.snapshot, "record": self.record,
                      "leaves": self.leaves}

    def musician(self, number: int, plan, **options) -> dict:
        self.all[number] = m = musician(plan, **options)
        return plain({"name": m.name, "plays": m.plays, "now": m.now, "next": m.next, "ended": m.ended()})

    def of(self, number: int, heard=()) -> Musician:
        if number not in self.all:
            raise Invalid("that musician is not there any more: what played it was started again")
        self.all[number].observe(list(heard))
        return self.all[number]

    def advance(self, number: int, until, heard) -> dict:
        return self.of(number).advance(until, heard)

    def changes(self, number: int, heard, **options) -> dict:
        return self.of(number, heard).vary(**options)

    def plan(self, number: int) -> dict:
        return self.of(number).plan.p

    def snapshot(self, number: int, heard) -> dict:
        return self.of(number, heard).snapshot()

    def record(self, number: int, others) -> dict:
        return self.of(number).record([self.of(x) for x in others])

    def leaves(self, number: int) -> None:
        self.all.pop(number, None)


def ensemble(plan, *, seed, musicians, until=None) -> dict:
    """What musicians make of a plan who hear each other: a performance, with what each heard and did about it (`reactions`).
    `musicians`: what each goes by, by the name of its part, or by another name and with what it `plays`. A part that nobody plays is
    as it is in the plan. `until`: when to break off, s."""
    if not isinstance(musicians, dict) or not musicians:
        raise Invalid(f"musicians is an object, what each of them goes by, such as {{ melody: {{ follows: {{ bass: 0.3 }} }}, bass: {{}} }}, not {said(musicians)}")
    seed, mind = asked.seed(seed), Plan(plan)
    for name, own in musicians.items():
        if not isinstance(own, dict):
            raise Invalid(f"what {name} goes by is an object, such as {{ follows: {{ bass: 0.3 }} }}, not {said(own)}")
        options_of(own, name)
    plays = {name: parts_of(own.get("plays") or name, f"what {name} plays") for name, own in musicians.items()}
    for part in score.PARTS:
        if len(who := [name for name in plays if part in plays[name]]) > 1:
            raise Invalid(f"{' and '.join(who)} play the {part}, both of them")
    alone = {part: [part] for part in score.PARTS if mind.attacks(part) and not any(part in x for x in plays.values())}
    if both := alone.keys() & plays.keys():
        raise Invalid(f"{min(both)} is the name of a part of the plan that nobody plays, and of a musician who plays another")
    all_ = []
    for name, own in musicians.items():
        others = {who: parts for who, parts in {**plays, **alone}.items() if who != name}
        for option, known in {**{k: known for k, (_, known) in ABOUT.items()}, "knows": set()}.items():
            for who in own[option] if isinstance(own.get(option), dict) else ():
                if who not in (*others, "all", *known):
                    raise Invalid(f"{name} {option} {who}, and there is nobody of that name: there are {', '.join(others)}")
        in_mind, dice = (own.get(k) for k in ("plan", "seed"))
        all_.append(Musician([mind if in_mind is None else Plan(in_mind)], name, plays[name], seed if dice is None else asked.seed(dice), own,
                             known_of(own.get("knows"), name, others)))
    for n in plan["notes"]:
        if n["part"] in alone:
            heard(all_, n["part"], mind, n)
    end = LONGEST * mind.begins[-1] if until is None else asked.number(until, "until", 0, 1e6)
    while first := min((m for m in all_ if m.next is not None and m.next <= end), key=lambda m: m.ahead[:2], default=None):
        for n in first.step():
            heard([m for m in all_ if m is not first], first.name, first.plan, n)
    for m in all_:
        m.now = max(m.t, end if m.next is not None else m.t)
    given = {name: {k: v["provenance"]["id"] if k == "plan" and v else v for k, v in own.items()} for name, own in musicians.items()}
    return recorded(mind, all_, seed, given, until, alone)


def heard(by: list[Musician], who: str, plan: Plan, n: dict) -> None:
    if not n.get("missed"):
        for m in by:
            m.hear(who, n["start"], n.get("midi"), plan.place(n["beat"]), n["id"])


CALLS = {"ensemble": ensemble}
OPTIONS = {"musician": musician, "changes": Musician.vary}  # which of the calls of one player have options, and whose these are
