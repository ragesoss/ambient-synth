"""The forty musical choices, their boundaries, and exact replay of the same JSON that the worker sees."""

import json
from copy import deepcopy

import pytest
from mutation_cases import (ANSWER, ASYMMETRIC, BINARY, BOUNDARY, CASES, FOUR, HOLD, MODEL, PAIR, PHRASES, REPEATS,
                            THREE, TRIPLETS, even, ids, weighted)

from ambient import breaks, compose, material, mutations
from ambient.alter import likeness
from ambient.mutations import apply_edit, invert_edit, mutate, spread
from ambient.perform import perform
from ambient.state import MOODS, Invalid


def score(notes, **more):
    return {"key": "C", "chords": "C | C", "notes": notes, **more}


def lead(tune):
    return [[n["beat"], n["beats"], n["midi"]] for n in tune["notes"] if n["how"] != "double"]


def copy_json(value):
    return json.loads(json.dumps(value))


def step(tune, options):
    parent = material.inspect(tune)
    untouched = deepcopy([tune, options])
    result = mutate(tune, **options)
    assert result == copy_json(result) == mutate(copy_json(parent), **copy_json(options))
    assert [tune, options] == untouched
    child, edit = result["tune"], copy_json(result["edit"])
    assert edit and not result["reason"], result["reason"]
    assert lead(child) != lead(parent)
    assert all(child[k] == parent[k] for k in ("chords", "bars", "beats", "metre", "parts", "key", "scale"))
    assert material.inspect(child) == child == apply_edit(tune, edit)
    reverse = copy_json(invert_edit(edit))
    assert apply_edit(copy_json(child), reverse) == parent
    assert invert_edit(reverse) == edit == result["edit"]
    return child, edit


def decline(tune, **options):
    result = mutate(tune, **options)
    assert result["tune"] == material.inspect(tune)
    assert not result["edit"] and result["reason"]
    return result["reason"]


def direct(notes, move, site, *, donor=None, **params):
    child, _ = step(score(notes), dict(seed=3, move=move, site=site, params=params, donor=donor, arrivals=False, repeats="one"))
    return lead(child)


def test_catalogue():
    book = mutations.mutations()
    assert [x["number"] for x in book] == list(range(1, 41))
    assert [x["name"] for x in book] == [x[0] for x in CASES]
    assert all(set(x["parameters"]) == set(x["defaults"]) for x in book)
    assert {x["family"] for x in book} == {"pitch", "rhythm", "count", "figure"}
    assert len(set(x["name"] for x in book)) == 40
    book[0]["parameters"]["direction"].append("changed")
    assert book != mutations.mutations()


@pytest.mark.parametrize("move,tune,options,expected,refused", CASES, ids=[f"{n:02}-{x[0]}" for n, x in enumerate(CASES, 1)])
def test_choice(move, tune, options, expected, refused):
    child, edit = step(tune, options)
    assert edit["move"] == move and edit["description"] and edit["changes"]["attacks"]
    assert lead(child) == expected
    before = material.inspect(tune)
    if edit["family"] == "pitch":
        assert [n[:2] for n in lead(child)] == [n[:2] for n in lead(before)]
    if edit["family"] == "rhythm":
        assert [n[2] for n in lead(child)] == [n[2] for n in lead(before)]
    if move == "boundary":
        assert [p["beats"] for p in child["phrases"]] == [12, 4]
    assert child["credit"]["terms"] == "test"
    decline(tune, **refused)
    # The only enabled choice. Try the example site and let the dice find one by themselves.
    for pick in (weighted(options), {k: v for k, v in weighted(options).items() if k not in ("site", "donor")}):
        assert step(tune, pick)[1]["move"] == move


def test_pitch_in_both_directions_and_units():
    assert direct(PAIR, "diatonic", ids(1), direction=-1) == even(60, 62)
    assert direct(PAIR, "chromatic", ids(1), direction=1) == even(60, 65)
    assert direct(PAIR, "chord", ids(1), direction=-1) == even(60, 60)
    assert direct(PAIR, "interval", ids(0, 1), mode="contract", amount=1) == even(60, 63)
    assert direct(PAIR, "octave", ids(1), direction=1) == even(60, 76)
    assert direct(THREE, "transpose", ids(0, 1, 2), units="semitones", direction=-1, amount=2) == even(58, 60, 62)
    assert direct(THREE, "invert", ids(0, 1, 2), units="degrees", pivot=60) == even(60, 59, 57)
    assert direct(even(60, 60), "repeat", ids(0, 1), mode="break", direction=-1) == even(60, 59)


def test_the_other_ways_to_give_and_take_time():
    assert direct(PAIR, "delay", ids(1), mode="rest", amount=0.25) == [[0, 1, 60], [1.25, 0.75, 64]]
    short = direct(PAIR, "pair", ids(0, 1), mode="short-long")
    assert short == [[0, 0.5, 60], [0.5, 1.5, 64]]
    assert direct(short, "pair", ids(0, 0.5), mode="even") == PAIR
    assert direct(even(60, 62, start=1), "displace", ids(1, 2), amount=1, direction=-1) == even(60, 62)
    assert direct(even(60, 62, start=2), "augment", ids(2, 3), factor=2, anchor="end") == even(60, 62, beats=2)
    assert direct(THREE, "diminish", ids(1, 2), mode="hold", factor=0.5, anchor="end") == [[0, 2, 60], [2, 0.5, 62], [2.5, 0.5, 64]]
    assert direct(TRIPLETS, "subdivision", {"beat": 0, "beats": 1}, mode="straight") == BINARY
    swapped = direct(MODEL + ANSWER, "rhythm", ids(2, 3), donor=ids(0, 1), mode="exchange")
    assert swapped == [[0, 1, 60], [1, 1, 62], [2, 0.5, 65], [3, 1, 67]]
    # A different budget scales the donor's gaps too.
    assert direct(MODEL + even(65, 67, start=2, beats=2), "rhythm", ids(2, 4), donor=ids(0, 1), mode="borrow") == MODEL + [[2, 1, 65], [4, 2, 67]]


def test_the_other_ways_to_change_the_attack_count():
    assert direct(even(60, 59, 60), "neighbour", ids(0, 1, 2), mode="remove") == [[0, 3, 60]]
    assert direct([[-0.5, 0.5, 59], *PAIR], "pickup", ids(0), mode="remove") == PAIR
    assert direct(THREE, "elide", ids(1), mode="next") == [[0, 1, 60], [1, 2, 64]]
    assert direct(HOLD, "elide", ids(0), mode="carve", direction=1, amount=1) == even(60, 62)
    assert direct(even(60, 64, 67), "arpeggiate", ids(0, 1, 2), mode="sustain") == [[0, 3, 60]]
    gap = [*MODEL, [4, 1, 67]]
    assert direct(gap, "space", {"beat": 2, "beats": 2}, donor=ids(0, 1), mode="fill") == [*MODEL, [2, 0.5, 60], [3, 1, 62], [4, 1, 67]]
    decline(score(gap), seed=1, move="space", site={"beat": 2, "beats": 1}, donor=ids(0, 1), params={"mode": "fill"})


def test_figure_modes():
    assert direct(FOUR, "route", ids(0, 1, 2, 3), mode="turn", direction=-1) == even(60, 59, 60, 65)
    assert direct(FOUR, "route", ids(0, 1, 2, 3), mode="chord", direction=1) == even(60, 64, 67, 65)
    assert direct(MODEL + ANSWER, "borrow", ids(2, 3), donor=ids(0, 1), mode="pitches") == MODEL + even(60, 62, start=2)
    assert direct(MODEL + ANSWER, "borrow", ids(2, 3), donor=ids(0, 1), mode="rhythm") == MODEL + [[2, 0.5, 65], [3, 1, 67]]
    assert direct(MODEL + ANSWER, "sequence", ids(2, 3), donor=ids(0, 1), units="degrees", amount=1, direction=-1) == MODEL + [[2, 0.5, 59], [3, 1, 60]]
    turn = [[0, 1, 60], [1, 2, 62], [3, 1, 65]]
    assert direct(turn, "extend", ids(0, 1), mode="rhythm") == even(60, 62, 62, 65)
    assert direct(turn, "extend", ids(0, 1), mode="interval") == FOUR
    assert direct(FOUR, "truncate", ids(0, 1, 2, 3), mode="rest", index=1) == FOUR[:1]
    assert direct(PAIR, "approach", ids(0, 1), mode="below") == even(62, 64)
    assert direct(ASYMMETRIC, "reverse", ids(0, 1, 3), mode="pitches") == [[0, 0.5, 64], [1, 1.5, 62], [3, 1, 60]]
    assert direct(ASYMMETRIC, "reverse", ids(0, 1, 3), mode="rhythm") == [[0, 1, 60], [1.5, 1.5, 62], [3.5, 0.5, 64]]


def test_the_opening_example_and_a_fork():
    t = score([*HOLD, [2, 1, 64], [3, 2, 67]])
    one, split = step(t, dict(seed=1, move="split", site=ids(0)))
    second, = split["changes"]["additions"]
    assert split["ancestry"][second] == ["0"]
    two, drift = step(one, dict(seed=2, move="diatonic", site=ids(second), params={"direction": 1}))
    three, early = step(two, dict(seed=3, move="anticipate", site=ids(second), params={"amount": 0.5}))
    assert lead(three) == [[0, 0.5, 60], [0.5, 1.5, 62], [2, 1, 64], [3, 2, 67]]
    undone = apply_edit(three, invert_edit(early))
    other, _ = step(undone, dict(seed=3, move="delay", site=ids(second), params={"mode": "hold", "amount": 0.5}))
    assert lead(other)[:2] == [[0, 1.5, 60], [1.5, 0.5, 62]]
    assert apply_edit(apply_edit(undone, invert_edit(drift)), invert_edit(split)) == material.inspect(t)
    assert early["changes"]["onsets"] == [second] and early["changes"]["releases"] == ["0"]
    assert len(drift["changes"]["intervals"]) == 2


def test_sequence_then_take_a_rhythm_and_a_different_approach():
    source = score([*MODEL, *ANSWER, [4, 1, 67], [5, 1, 69], [6, 2, 72]])
    a, _ = step(source, dict(seed=1, move="sequence", donor=ids(0, 1), site=ids(2, 3), params={"direction": 1, "amount": 2}))
    b, _ = step(a, dict(seed=2, move="rhythm", donor=ids(2, 3), site=ids(4, 5), params={"mode": "borrow"}))
    c, _ = step(b, dict(seed=3, move="approach", site=ids(4, 5, 6), params={"mode": "above"}))
    assert lead(c) == [*MODEL, [2, 0.5, 62], [3, 1, 64], [4, 0.5, 76], [5, 1, 74], [6, 2, 72]]


def test_linked_and_related_follow_the_original_notes_after_retiming():
    t = score(REPEATS, phrases=PHRASES)
    one, _ = step(t, dict(seed=1, move="delay", site=ids(1), params={"amount": 0.25, "mode": "rest"}, repeats="one"))
    linked, edit = step(one, dict(seed=1, move="chromatic", site=ids(5), original=t, params={"direction": 1}))
    assert lead(linked)[1] == [1.25, 0.75, 63] and lead(linked)[5] == [5, 1, 64]
    assert edit["occurrences"] == [0, 1] and len(edit["fragments"]) == 2
    assert any(len({p["direction"] for p in step(one, dict(seed=i, move="chromatic", site=ids(5), original=t, repeats="related"))[1]["details"]}) == 2
               for i in range(1, 10))
    decline(one, seed=1, move="chromatic", site=ids(1), original=t, protect={"notes": ["5"]})
    removed, _ = step(one, dict(seed=1, move="elide", site=ids(5), repeats="one", params={"mode": "previous"}))
    decline(removed, seed=1, move="chromatic", site=ids(1), original=t)
    different, _ = step(t, dict(seed=1, move="resemble", donor=ids(0), site=ids(4), repeats="one", params={"mode": "further", "direction": 1}))
    assert lead(different)[4][2] == 62
    # A matching insertion keeps an identity too.
    split, edit = step(t, dict(seed=1, move="split", site=ids(0), original=t))
    changed, second = step(split, dict(seed=2, move="diatonic", site=ids(edit["changes"]["additions"][0]), original=t))
    assert second["changes"]["pitches"] == edit["changes"]["additions"]


def test_spread_is_a_separate_transaction_and_checks_its_destination():
    t = score(REPEATS, phrases=PHRASES)
    one, edit = step(t, dict(seed="one", move="chromatic", site=ids(1), params={"direction": 1}, repeats="spread"))
    later = copy_json(edit["later"])
    assert lead(one)[1][2] == 63 and lead(one)[5][2] == 63
    between, _ = step(one, dict(seed=2, move="split", site=ids(2), repeats="one"))
    two = spread(between, later)
    assert two["edit"]["changes"]["pitches"] == ["5"]
    assert apply_edit(two["tune"], invert_edit(two["edit"])) == between
    conflict = spread(two["tune"], later)
    assert conflict["tune"] == two["tune"] and not conflict["edit"] and "conflict" in conflict["reason"]


def test_arrivals_are_protected_even_as_neighbours_and_on_the_return():
    t = score(THREE, phrases=[{"beat": 0, "arrival": 1}])
    decline(t, seed=1, move="anticipate", site=ids(2), params={"amount": 0.5})
    decline(t, seed=1, move="elide", site=ids(1))
    decline(t, seed=1, move="rest", site=ids(1))
    loop = score([[0, 2, 60], [2, 6, 62]])
    decline(loop, seed=1, move="pickup", site=ids(0), params={"mode": "add"})
    child, _ = step(loop, dict(seed=1, move="pickup", site=ids(0), params={"mode": "add", "amount": 0.5}, arrivals=False))
    assert lead(child)[-1] == [2, 5.5, 62] and lead(child)[0][0] == -0.5
    assert all(n.end <= 8 + breaks.EPS for n in material.read(child).melody.into_another())


def test_a_numbered_pickup_is_recognised_on_the_first_and_the_next_pass():
    child, _ = step(score(FOUR), dict(seed=1, move="pickup", site=ids(0), params={"mode": "add", "amount": 0.5}))
    assert ":" in child["notes"][0]["id"] and child["notes"][0]["beat"] == -0.5
    played = perform(MOODS["Mode Collapse"], seed=1, tune=child, moves={}, fidelity=1, phrases=2)
    for time in (1, 2):
        heard = likeness(child, played, time=time)
        assert heard["pitches"] == heard["rhythm"] == {"share": 1, "of": 5, "differ": []}


@pytest.mark.parametrize("protect", [
    {"openings": True}, {"strong": True}, {"long": 1}, {"notes": ["0"]}, {"intervals": [["0", "1"]]},
    {"spans": [{"beat": 0, "beats": 0.25}]}, {"chords": True}, {"range": [60, 60]}, {"rhythm_only": True},
])
def test_hard_protections(protect):
    decline(score(FOUR), seed=1, move="diatonic", site=ids(0), params={"direction": 1}, protect=protect)


def test_protect_time_count_and_even_the_silence_within_a_motif():
    decline(score(FOUR), seed=1, move="rest", site=ids(1), protect={"pitch_only": True})
    decline(score(FOUR), seed=1, move="split", site=ids(1), protect={"count": True})
    decline(score(MODEL), seed=1, move="hold", site=ids(0), protect={"spans": [{"beat": 0.5, "beats": 0.5}]})
    step(score(FOUR), dict(seed=1, move="pair", site=ids(0, 1), protect={"rhythm_only": True}))
    step(score(FOUR), dict(seed=1, move="diatonic", site=ids(1), protect={"pitch_only": True}))


def test_double_stops_bends_legato_and_original_overlap():
    t = score([[0, 1, 60, "slide-in", 2], [0, 0.5, 55], [1, 1, 62, "hammer"], [2, 1.5, 64], [3, 2, 67]])
    child, edit = step(t, dict(seed=1, move="chromatic", site=ids(0), params={"direction": 1}))
    assert child["notes"][0]["bend"] == 2 and child["notes"][1]["midi"] == 56
    assert len(edit["fragments"][0]["before"]) == 2
    split, _ = step(t, dict(seed=1, move="split", site=ids(0)))
    assert split["notes"][1]["beats"] == 0.25 and lead(split)[2:] == lead(child)[1:]
    decline(t, seed=1, move="rest", site=ids(0))
    decline(t, seed=1, move="octave", site=ids(1))
    after, _ = step(t, dict(seed=1, move="chromatic", site=ids(2)))
    assert lead(after)[2][1] == 1.5  # the written overlap stays


def test_phrases_with_uneven_bars_and_in_two():
    crooked = score(BOUNDARY, chords="C | C | C | C", bars=[3, 4, 5, 4], phrases=[2, 2])
    later, _ = step(crooked, dict(seed=1, move="boundary", site={"phrase": 0}, params={"direction": 1}, arrivals=False))
    assert [p["beat"] for p in later["phrases"]] == [0, 12]
    early, _ = step(crooked, dict(seed=1, move="boundary", site={"phrase": 0}, params={"direction": -1}, arrivals=False))
    assert [p["beat"] for p in early["phrases"]] == [0, 3]
    in_two = score(even(*([60, 62] * 8), beats=2), chords=" | ".join(["C"] * 8), phrases=[4, 4], in_two=True)
    child, _ = step(in_two, dict(seed=1, move="boundary", repeats="one", site={"phrase": 0}, params={"direction": 1}, arrivals=False))
    assert [p["bars"] for p in child["phrases"]] == [6, 2]
    played = perform(MOODS["Mode Collapse"], seed=7, tune=child, phrases=2, moves={}, fidelity=1)
    assert [p["beats"] for p in played["composition"]["phrases"]] == [24, 8]


def test_moving_a_division_updates_references_and_an_inferred_arrival_replays():
    t = score(BOUNDARY, chords="C | C | C | C", phrases=[{"beat": 0}, {"beat": 8, "repeats": 0}])
    child, _ = step(t, dict(seed=1, move="boundary", site={"phrase": 0}, params={"direction": 1}, repeats="one", arrivals=False))
    assert child["phrases"][1]["repeats"] is None
    explicit = score(even(60, 60, 64), phrases=[{"beat": 0, "arrival": 1}])
    joined, edit = step(explicit, dict(seed=3, move="merge", site=ids(0, 1), arrivals=False))
    assert "arrivals" in joined["found"] and "found" in edit["metadata"]
    assert edit["ancestry"] == {"0": ["0", "1"]}


def test_attachment_recovers_local_details_including_a_missing_note():
    t = score(THREE)
    child, _ = step(t, dict(seed=1, move="elide", site=ids(1), params={"mode": "previous"}))
    recovered, _ = step(child, dict(seed=2, move="fill", site=ids(0, 2), original=t, attachment=1))
    assert recovered["notes"] == material.inspect(t)["notes"]
    up, _ = step(t, dict(seed=1, move="diatonic", site=ids(0), params={"direction": 1}))
    back, _ = step(up, dict(seed=1, move="diatonic", original=t, attachment=1))
    assert back["notes"] == material.inspect(t)["notes"]
    # A caller's direction wins even against full attachment.
    more, _ = step(up, dict(seed=1, move="diatonic", site=ids(0), params={"direction": 1}, original=t, attachment=1))
    assert lead(more)[0][2] == 64


def test_edits_decline_stale_parents_and_malformed_json():
    source = score(REPEATS, phrases=PHRASES)
    child, edit = step(source, dict(seed=1, move="split", site=ids(0)))
    stale = deepcopy(source)
    stale["notes"][4][2] = 59
    with pytest.raises(Invalid, match="stale"):
        apply_edit(stale, edit)
    assert stale["notes"][0] == [0, 1, 60]
    changed = deepcopy(edit)
    changed["fragments"][-1]["before"][0]["midi"] = 61
    for bad in (None, 1, [], {}, {**edit, "version": 0}, changed):
        with pytest.raises(Invalid):
            invert_edit(bad)
        with pytest.raises(Invalid):
            apply_edit(source, bad)
    assert apply_edit(child, invert_edit(edit)) == material.inspect(source)


def test_unknown_requests_and_empty_search():
    for rejected in ({"move": "unknown"}, {"weights": {"split": -1}}, {"move": "diatonic", "params": {"direction": 0}},
                     {"families": {"other": 1}}, {"params": {}}, {"move": "chord", "params": {"amount": 1}},
                     {"attachment": 1}, {"repeats": "any"}, {"protect": {"notes": [1]}}, {"size": 2}):
        with pytest.raises(Invalid):
            mutate(score(THREE), seed=1, **rejected)
    assert "no melody" in decline({"key": "C", "chords": "C"}, seed=1)
    assert "no eligible" in decline(score(THREE), seed=1, weights={"chromatic": 1}, exclude=["chromatic"])
    assert "limit" in decline(score(THREE), seed=1, weights={"merge": 1}, budget=1)
    decline(score(THREE), seed=1, move="split", site=ids(99))
    decline(score([[0, 1/64, 60], [2, 2, 64]]), seed=1, move="split", site=ids(0))


def test_a_chain_with_a_pickup_a_triplet_and_a_fork_keeps_history_out_of_the_tune():
    t = score([[-0.5, 0.5, 59], *TRIPLETS, [1, 2, 64], [3, 1, 67], [4, 2, 65], [6, 1, 64]],
              bars=[3, 5], phrases=[1, 1], credit={"text": "The original", "url": "https://example.org/", "terms": "test"})
    history = [material.inspect(t)]
    edits = []
    for i in range(30):
        child, edit = step(history[-1], dict(seed=i, mix="full", original=t, arrivals=False))
        assert child["credit"]["text"].count("melody varied") == 1 and child["credit"]["terms"] == "test"
        assert child.keys() == history[0].keys()
        history.append(child)
        edits.append(edit)
    branch, _ = step(history[15], dict(seed=100, mix="gentle", original=t))
    assert branch != history[16]
    for parent, edit in reversed(list(zip(history, edits))):
        child = apply_edit(child, invert_edit(edit))
        assert child == parent


def test_every_family_and_both_mixes():
    t = compose.tune(MOODS["Perplexity Waltz"])
    for family in ("pitch", "rhythm", "count", "figure"):
        _, edit = step(t, dict(seed=9, families={family: 1}))
        assert edit["family"] == family
    gentle = {x["name"] for x in mutations.mutations() if x["gentle"]}
    assert mutate(t, seed=4)["edit"]["move"] in gentle
    assert any(mutate(t, seed=i, mix="full")["edit"]["move"] not in gentle for i in range(6))
