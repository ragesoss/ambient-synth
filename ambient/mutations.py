"""Take one reversible step from the current melody (tunes.md). No session, audio or performance state.

Choose a family, a move, a site and its model. Propose the edit at every affected occurrence.
Check the whole line, including notes *outside* the selection. Only the winning proposal becomes a
score and one transaction. The vocabulary is in figures.py and exact replay in edits.py.
"""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import replace

from . import alter, asked, breaks, edits, material, tunes
from .breaks import EPS, Note
from .dice import Own
from .edits import apply_edit, invert_edit
from .figures import CHOICES, FAMILIES, FAMILY, Cannot, Figure, Patch, Span, beat, key, mutations, require
from .form import number
from .state import Invalid


MARK = "; melody varied by Mode Collapse"
UNLICENSED = tuple(t.credit for t in tunes.TUNES.values() if not t.terms)


def credit_text(text):
    if text.startswith(UNLICENSED) and "no licence" not in text.lower():
        text = text.removesuffix(MARK) + ". No licence was given"
    return text if text.endswith(MARK) else text + MARK


def failure(score, reason):
    return {"tune": score, "edit": None, "reason": str(reason)}


def roots(score):
    out = []
    for j, p in enumerate(score["phrases"]):
        out.append(j if p["repeats"] is None else out[p["repeats"]])
    return out


class Line(alter.Melody):
    """The reader supplies the form, chord lookup, scale, added voices and arrival identities."""

    def __init__(self, score, original):
        super().__init__(material.read(score))
        self.score = score
        self.scale = {(self.laid.key + s) % 12 for s in self.t.slots}
        self.starts = [p["beat"] for p in score["phrases"]]
        self.times = [n.t for n in self.notes]
        self.index = {name: i for i, name in enumerate(self.names)}
        self.members = [[] for _ in self.starts]
        for i, n in enumerate(self.notes):
            if n.t >= 0:
                self.members[self.phrase(n.t)].append(i)
        self.lands = {self.phrase(self.notes[i].t): i for i in self.arrivals}
        self.subdivisions = {beat(t % 1) for t in self.times}
        self.roots = roots(original or score)
        grouped = defaultdict(list)
        for j, root in enumerate(self.roots):
            grouped[root].append(j)
        self.groups = [grouped[root] for root in self.roots]
        self.source, self.at, self.born = {}, {}, {}
        # Map the ORIGINAL attacks of each phrase, even if a note has moved or been deleted since.
        ref = original or score
        starts = [p["beat"] for p in ref["phrases"]]
        for name, notes in edits.groups(ref).items():
            n = notes[0]
            self.source[name] = n
            if n["beat"] < 0:
                continue
            j = bisect_right(starts, n["beat"]) - 1
            at = beat(n["beat"] - starts[j])
            if not original:
                # Beat names survive retiming. Custom IDs outside the phrase have no such meaning.
                named = float(name.split(":")[0]) - starts[j]
                if 0 <= named < ref["phrases"][j]["beats"] and ":" not in name:
                    at = named
            self.born[name] = (j, at)
            self.at[j, at] = name
        self.by_suffix = {(self.phrase(n.t), n.id.partition(":")[2]): i for i, n in enumerate(self.notes)
                          if ":" in n.id and self.names[i] not in self.born}
        self.taken = {k.removesuffix("@0") for k in (*self.names, *self.source)}
        self.low, self.high = min(n["midi"] for n in self.source.values()), max(n["midi"] for n in self.source.values())
        self.missing = {n["beat"]: n for name, n in self.source.items() if name not in self.index}
        self.away = set()
        for i, (name, n) in enumerate(zip(self.names, self.notes)):
            if name not in self.source or self.distance(n):
                self.away.add(i)
        for t in self.missing:
            i = bisect_left(self.times, t)
            self.away.update([i - 1, i])

    def phrase(self, t):
        return max(0, bisect_right(self.starts, t + EPS) - 1)

    def strong(self, t):
        return super().strong(t + self.laid.beats if t < 0 else t)

    def distance(self, n):
        base = self.source.get(key(n))
        if not base:
            return 2
        return (float(n.midi != base["midi"]) + min(1, abs(n.midi - base["midi"]) / 6)
                + min(1, 4 * abs(n.t - base["beat"])) + min(1, 4 * abs(n.dur - base["beats"])))

    def span(self, indices):
        require(indices, "there are no attacks here")
        first, last = self.notes[indices[0]], self.notes[indices[-1]]
        return Span(tuple(indices), first.t, last.end, self.phrase(first.t))

    def resolve(self, name):
        if not isinstance(name, str):
            raise Invalid("a note ID is a string")
        if name not in self.index and name + "@0" in self.index:
            name += "@0"
        require(name in self.index, f"there is no note with id {name}")
        return self.index[name]

    def selector(self, given):
        """An exact span, or a phrase in which to choose one."""
        if given is None:
            return None
        if not isinstance(given, dict):
            raise Invalid("a melody site gives ids, a beat and optional beats, or a phrase and optional occurrence")
        if set(given) == {"ids"}:
            ids = asked.names(given["ids"], "ids")
            indices = [self.resolve(k) for k in ids]
            require(indices == sorted(set(indices)), "select the notes once each in score order")
            return self.span(indices)
        if set(given) in ({"beat"}, {"beat", "beats"}):
            t = beat(asked.number(given["beat"], "beat", -16, self.laid.beats))
            i = bisect_left(self.times, t - EPS)
            if "beats" not in given:
                require(i < len(self.notes) and abs(self.times[i] - t) <= EPS, "there is no attack on this beat")
                return self.span([i])
            end = beat(t + asked.number(given["beats"], "beats", 1 / 64, material.LONGEST))
            require(end <= self.laid.beats + EPS, "the selection extends beyond the loop")
            last = bisect_left(self.times, end - EPS)
            return Span(tuple(range(i, last)), t, end, self.phrase(t))
        if set(given) in ({"phrase"}, {"phrase", "occurrence"}):
            j = asked.whole(given["phrase"], "phrase", 0, len(self.starts) - 1)
            if "occurrence" in given:
                group = self.groups[j]
                j = group[asked.whole(given["occurrence"], "occurrence", 0, len(group) - 1)]
            return j
        raise Invalid("choose ids, a beat and optional beats, or a phrase and optional occurrence")

    def counterpart(self, site, j, move):
        if j == site.phrase:
            return site
        if move == "boundary":
            return self.span(self.members[j][:1])
        offset = self.starts[j] - self.starts[site.phrase]
        if not site.indices:
            return self.selector({"beat": site.start + offset, "beats": site.end - site.start})
        indices = []
        for i in site.indices:
            name = self.names[i]
            if name in self.born:
                origin, at = self.born[name]
                require(origin == site.phrase, "the note has left its original phrase")
                other = self.index.get(self.at.get((j, at)))
            else:
                other = self.by_suffix.get((j, name.partition(":")[2]))
            require(other is not None and other in self.members[j], "the matching repeat has no corresponding attack")
            indices.append(other)
        require(indices == sorted(indices), "the matching repeat has changed order")
        return self.span(indices)

    def new_note(self, seed, restore):
        """IDs never use a deleted original's name by accident. Linked insertions share a suffix."""
        reserved, used = set(), {k.partition(":")[2] for k in self.taken}
        salt = int(Own(f"melody {seed}").random() * 10**9) + 100
        suffixes = []
        def fresh(t, dur, pitch, nth):
            missing = self.missing.get(t) if restore else None
            if missing and missing["midi"] == pitch and missing["id"] not in reserved:
                name = missing["id"]
            else:
                base = number(t if t >= 0 else t + self.laid.beats)
                while len(suffixes) <= nth:
                    suffix = suffixes[-1] + 1 if suffixes else salt
                    while str(suffix) in used:
                        suffix += 1
                    suffixes.append(suffix)
                name = f"{base}:{suffixes[nth]}"
                require(name not in reserved, "the insertions would have the same identity")
            reserved.add(name)
            return Note(t, dur, pitch, id=name)
        return fresh

    def voices(self, n):
        """Keep the interval, the onset and the proportion of the melody note a double stop takes."""
        i = self.index.get(key(n))
        if i is None:
            return []
        was = self.notes[i]
        return [replace(x, t=n.t, midi=x.midi + n.midi - was.midi,
                        dur=x.dur if n.dur == was.dur else beat(x.dur * n.dur / was.dur)) for x in self.along[i]]

    def phrased(self, notes, divisions, protected):
        phrases = [dict(x) for x in self.score["phrases"]]
        for j, bar in divisions.items():
            t = self.laid.line(bar)
            p, q = phrases[j - 1:j + 1]
            p.update(bars=bar - p["bar"], beats=t - p["beat"])
            q.update(bars=q["bar"] + q["bars"] - bar, bar=bar, beats=q["beat"] + q["beats"] - t, beat=t)
        by_id = {key(n): n for n in notes}
        starts = [p["beat"] for p in phrases]
        present = {bisect_right(starts, n.t) - 1 for n in notes if n.t >= 0}
        require(all(not members or j in present for j, members in enumerate(self.members)), "the phrase would lose its last note")
        # Keep the current landing by identity whenever it still belongs to this phrase. Otherwise
        # material.inspect finds a new arrival using the actual length of the last bar.
        for j, p in enumerate(phrases):
            old = self.lands.get(j)
            n = by_id.get(self.names[old]) if old is not None else None
            if n and p["beat"] <= n.t < p["beat"] + p["beats"]:
                p["arrival"] = n.t
            else:
                require(not protected or old is None, "the protected landing would leave its phrase")
                p["arrival"] = None
            if divisions:
                p["repeats"] = next((k for k in self.groups[j] if k < j and phrases[k]["beats"] == p["beats"]
                                     and phrases[k]["bars"] == p["bars"]), None)
        return phrases

    def finish(self, notes, phrases):
        def written(n):
            return {**({"id": n.id} if n.how != "double" else {}), "beat": n.t, "beats": n.dur, "midi": n.midi,
                    "how": n.how, **({"bend": n.bend} if n.bend else {})}
        ns = [written(x) for n in notes for x in [n, *self.voices(n)]]
        credit = self.score["credit"]
        if credit:
            credit = {**credit, "text": credit_text(credit["text"])}
        return material.inspect({**self.score, "credit": credit, "notes": ns, "phrases": phrases})


class Rules:
    """Hard constraints checked on the proposed result. The same tests apply to all forty moves."""

    def __init__(self, line, protect, arrivals):
        self.line, self.arrivals = line, arrivals
        if protect is None:
            protect = {}
        if not isinstance(protect, dict):
            raise Invalid("protect is an object giving the properties to keep")
        flags = ("pitch_only", "rhythm_only", "count", "openings", "strong")
        material.known(protect, (*flags, "range", "long", "notes", "spans", "intervals", "chords"), "protect")
        keep = {k for k in flags if asked.yes_or_no(protect.get(k, False), k)}
        self.pitch = "pitch_only" in keep
        self.rhythm = "rhythm_only" in keep
        self.count = self.pitch or self.rhythm or "count" in keep
        self.lo, self.hi = asked.span(protect.get("range", [12, 120]), "range", 12, 120, 0)
        long = asked.number(protect.get("long", 257), "long", 1/64, 257)
        self.strong, self.openings = "strong" in keep, "openings" in keep
        self.frozen = {i for i, n in enumerate(line.notes) if n.dur >= long or self.strong and line.strong(n.t)}
        if self.openings:
            self.frozen.update(v[0] for v in line.members if v)
        self.frozen.update(line.resolve(k) for k in asked.names(protect.get("notes", []), "notes"))
        self.spans = []
        for site in material.listed(protect.get("spans"), "protected spans"):
            s = line.selector(site)
            if isinstance(s, int):
                p = line.score["phrases"][s]
                s = line.selector({"beat": p["beat"], "beats": p["beats"]})
            if not isinstance(s, Span):
                raise Invalid("a protected span needs a site")
            self.spans.append((s.start, s.end))
            self.frozen.update(s.indices)
        self.pairs = []
        for pair in material.listed(protect.get("intervals"), "intervals"):
            if not isinstance(pair, list) or len(pair) != 2:
                raise Invalid("an interval gives two note IDs")
            i, j = (line.resolve(k) for k in pair)
            require(i < j, "choose the interval in score order")
            self.pairs.append((i, j))
        chords = protect.get("chords", False)
        self.chords = (set(range(len(line.notes))) if chords else set()) if isinstance(chords, bool) else {
            line.resolve(k) for k in asked.names(chords, "chords")}

    def check(self, patch):
        line, old = self.line, self.line.notes
        changed = patch.changed
        require(changed or patch.inserted, "the selected music would be unchanged")
        require(not self.frozen.intersection(changed), "a protected note would change")
        for i, n in changed.items():
            was = old[i]
            if self.arrivals and i in line.arrivals:
                require(n and n.t == was.t and n.midi == was.midi and n.dur >= was.dur,
                        "the edit would move or shorten a protected arrival")
            if i in self.chords:
                require(n and (n.midi % 12 in line.chord(n.t)) == (was.midi % 12 in line.chord(was.t)),
                        "the edit would change chord membership")
            if n:
                require((n.t < 0) == (was.t < 0), "a pickup cannot exchange identity with a note inside the loop")
        retained = [changed.get(i, n) for i, n in enumerate(old) if changed.get(i, n) is not None]
        require(all(x.t < y.t for x, y in zip(retained, retained[1:])), "the edit would reverse the order of attacks")
        notes = sorted([*retained, *patch.inserted], key=lambda n: n.t)
        require(notes and notes[-1].t >= 0, "the melody needs a note inside the loop")
        require(not self.count or len(old) == len(notes), "the number of notes is fixed")
        require(all(self.lo <= n.midi <= self.hi for n in notes), "the melody would leave the allowed register")
        if self.strong:
            require([n for n in old if line.strong(n.t)] == [n for n in notes if line.strong(n.t)], "a protected strong beat would change")
        if self.pitch:
            require(all((a.t, a.dur) == (b.t, b.dur) for a, b in zip(notes, old)), "only pitches may change")
        if self.rhythm:
            require(all(a.midi == b.midi for a, b in zip(notes, old)), "only rhythm may change")
        if self.pairs:
            where = {key(n): i for i, n in enumerate(notes)}
            for i, j in self.pairs:
                a, b = where.get(line.names[i]), where.get(line.names[j])
                require(a is not None and b is not None and b - a == j - i and notes[b].midi - notes[a].midi == old[j].midi - old[i].midi,
                        "a protected interval would change")
        for lo, hi in self.spans:
            require([n for n in old if n.t < hi and n.end > lo] == [n for n in notes if n.t < hi and n.end > lo],
                    "a protected passage would change")
        require(any((a.t, a.dur, a.midi) != (b.t, b.dur, b.midi) for a, b in zip(old, notes)) or len(old) != len(notes),
                "the selected music would be unchanged")
        self.playable(notes)
        phrases = line.phrased(notes, patch.divisions, self.arrivals)
        if self.openings:
            times = [n.t for n in notes]
            for j, members in enumerate(line.members):
                if members:
                    first = bisect_left(times, phrases[j]["beat"])
                    require(notes[first] == old[members[0]], "a protected opening would change")
        return notes, phrases

    def playable(self, notes):
        line = self.line
        end = line.laid.beats
        pickup = min(notes[0].t, 0)
        require(pickup >= line.laid.lines[-2] - end, "the pickup is longer than the final bar")
        cut = end + pickup
        old_cut = end + min(line.notes[0].t, 0)
        previous = None
        for n in notes:
            i = line.index.get(key(n))
            old = line.notes[i] if i is not None else None
            if n != old:
                require(n.t < end and (n.end <= end + EPS or old and n.end <= old.end + EPS),
                        "the note would extend beyond the loop")
                for x in [n, *line.voices(n)]:
                    require(1/64 <= x.dur <= 256, "a note would be too short or too long")
                    require(12 <= x.midi <= 120, "a note would be out of range")
                    require(x.end <= end + EPS or old and n.t == old.t and n.dur == old.dur, "a voice would overrun the loop")
            if pickup and n.t >= 0 and n.end > cut + EPS:
                require(old and old_cut <= cut and old.end >= n.end and old.t == n.t,
                        "the returning pickup would take time from the last bar")
            prev = line.notes[i - 1] if i else None
            if old != n or prev != previous:
                if previous:
                    require(n.t > previous.t + EPS, "two lead notes would start together")
                    overlap = max(0, prev.end - old.t) if prev and key(prev) == key(previous) else 0
                    require(previous.end <= n.t + overlap + 2 * EPS, "the edit needs more room")
                if n.how in breaks.LEGATO:
                    require(previous and previous.end >= n.t - EPS and alter.reaches(n.how, n.midi - previous.midi),
                            "a slide, hammer or pull would lose its starting note")
            previous = n


def mix_of(move, mix, weights, families, exclude, size, arrivals, repeats):
    """Weights are conditional: family first, then choice. No counts of available sites enter the draw."""
    if mix not in ("gentle", "full"):
        raise Invalid("the melody mix is gentle or full")
    if move is not None and (not isinstance(move, str) or move not in CHOICES):
        raise Invalid(f"unknown melody move {asked.said(move)}")
    if move and (weights is not None or families is not None or exclude):
        raise Invalid("give either a specific move or a mixture")
    def checked(given, what, names):
        return {k: asked.number(w, k, 0, 10**6) for k, w in asked.parts_of(given, what, names).items()}
    family = checked(families, "families", FAMILIES)
    wanted = checked(weights, "weights", CHOICES)
    skip = set(asked.names([] if exclude is None else exclude, "exclude", CHOICES))
    if move:
        return {FAMILY[move]: 1}, {move: 1}
    gentle = mix == "gentle" and weights is None and families is None
    if families is None:
        family = ({"pitch": 4, "rhythm": 4, "count": 2} if gentle else
                  {"pitch": 3, "rhythm": 3, "count": 2, "figure": 0.25 + size * 2})
    if weights is None:
        wanted = {k: x.gentle if gentle else 1 if x.gentle else 0.25 + size for k, x in CHOICES.items()}
    if arrivals:
        skip.add("cadence")
    if repeats != "one":
        skip.add("resemble")
    return family, {k: wanted[k] for k in CHOICES if wanted.get(k) and k not in skip and family.get(FAMILY[k])}


def ordered(family, wanted, rng):
    left = dict(wanted)
    while left:
        groups = [k for k in FAMILIES if any(FAMILY[m] == k for m in left)]
        which = rng.choices(groups, [family[k] for k in groups])[0]
        choices = [k for k in left if FAMILY[k] == which]
        chosen = rng.choices(choices, [left[k] for k in choices])[0]
        del left[chosen]
        yield chosen


def contiguous(site):
    return not site.indices or site.indices[-1] - site.indices[0] + 1 == len(site.indices)


def named(line, span):
    if span is None:
        return None
    if not span.indices:
        return {"beat": span.start, "beats": beat(span.end - span.start)}
    return {"ids": [line.names[i] for i in span.indices]}


class Search:
    """Select short passages without building a cross-product of possible models and destinations."""

    def __init__(self, line, rules, seed, site, donor, size, repeats, attachment, params):
        self.line, self.rules, self.seed = line, rules, seed
        self.site, self.donor = line.selector(site), line.selector(donor)
        self.size, self.repeats, self.attachment = size, repeats, attachment
        self.rng, self.params = Own("mutate " + seed), params
        self.pool = {}

    def sample(self, places):
        require(places, "there is no eligible site for this move")
        if self.line.away and self.attachment and self.rng.random() < self.attachment:
            near = [i for i in places if i in self.line.away]
            if near:
                return self.rng.choice(near)
        return self.rng.choice(places)

    def positions(self, move, count, scope):
        """Eligible beginnings. Keep each random trial linear even on long scores."""
        address = move, count, scope
        if address in self.pool:
            return self.pool[address]
        line = self.line
        ns = line.notes
        places = []
        for i in range(len(ns) - count + 1):
            a, z = ns[i], ns[i + count - 1]
            j = line.phrase(a.t)
            if (scope is not None and j != scope) or line.phrase(z.t) != j:
                continue
            if move in ("cadence", "approach") and i + count - 1 not in line.arrivals:
                continue
            if move == "boundary" and (i not in line.members[j][:1] or j + 1 == len(line.starts)):
                continue
            if move == "resemble" and len(line.groups[j]) < 2:
                continue
            if move == "merge" and not all(n.midi == a.midi for n in ns[i:i + count]):
                continue
            if move == "fill" and not 2 <= abs(a.midi - z.midi) <= 12:
                continue
            if move == "simplify" and not all(0 < (y.midi - x.midi) * alter.sign(z.midi - a.midi) <= 3
                                                for x, y in zip(ns[i:i + count - 1], ns[i + 1:i + count])):
                continue
            if move == "hold" and a.end >= (ns[i + 1].t if i + 1 < len(ns) else line.laid.beats) - EPS:
                continue
            if move == "sequence" and i < count:
                continue
            if move in ("split", "arpeggiate", "neighbour", "rest") and count == 1 and a.dur < 0.25:
                continue
            if move == "arpeggiate" and a.midi % 12 not in line.chord(a.t):
                continue
            places.append(i)
        self.pool[address] = places
        return places

    def length(self, move):
        x, mode = CHOICES[move], self.params.get("mode")
        if isinstance(self.donor, Span) and move != "space":
            return len(self.donor.indices)
        if move in ("neighbour", "arpeggiate"):
            return 3 if mode in ("remove", "sustain") or (not mode and self.rng.random() < 0.3) else 1
        if move == "merge":
            return 2
        low = max(2, x.least) if move == "space" else x.least
        if x.most == low:
            return low
        return self.rng.randint(low, low + round(3 * self.size))

    def target(self, move):
        if isinstance(self.site, Span):
            return self.site
        if move == "space" and self.params.get("mode") != "leave":
            required = self.params.get("mode") == "fill" or self.donor is not None
            if required or self.rng.random() < 0.6:
                ns = self.line.notes
                gaps = [(a.end, b.t) for a, b in zip(ns, ns[1:]) if a.end + 1/64 <= b.t
                        and (self.site is None or self.line.phrase(a.end) == self.site)]
                if gaps:
                    a, b = self.rng.choice(gaps)
                    return self.line.selector({"beat": a, "beats": b - a})
                require(not required, "there is no rest to fill")
        count = self.length(move)
        require(count, "a donor needs notes")
        if move == "sequence" and self.site is None and isinstance(self.donor, Span):
            i = self.donor.indices[-1] + 1
            require(i + count <= len(self.line.notes), "there is no room for the sequence")
        else:
            i = self.sample(self.positions(move, count, self.site))
        return self.line.span(range(i, i + count))

    def model(self, move, site):
        needed = move in ("sequence", "borrow", "rhythm", "resemble") or move == "space" and not site.indices
        if not needed:
            require(self.donor is None, f"{move} does not use a donor here")
            return None
        if isinstance(self.donor, Span):
            require(self.donor.indices and contiguous(self.donor), "the donor needs consecutive notes")
            return self.donor
        if move == "sequence":
            hi = site.indices[0]
            require(hi >= len(site.indices), "no model could precede the sequence")
            donor = self.line.span(range(hi - len(site.indices), hi))
            require(self.donor is None or donor.phrase == self.donor, "the donor must immediately precede the sequence")
            return donor
        if move == "resemble":
            group = [j for j in self.line.groups[site.phrase] if j != site.phrase and (self.donor is None or j == self.donor)]
            require(group, "there is no corresponding phrase")
            return self.line.counterpart(site, self.rng.choice(group), move)
        count = len(site.indices) or 2
        positions = self.positions("donor", count, self.donor)
        if site.indices:
            positions = [i for i in positions if i + count <= site.indices[0] or i > site.indices[-1]]
        else:
            positions = [i for i in positions if self.line.notes[i + count - 1].end - self.line.notes[i].t <= site.end - site.start + EPS]
        require(positions, "there is no other figure of that length")
        i = self.rng.choice(positions)
        return self.line.span(range(i, i + count))

    def toward(self, site, move):
        """Try the local direction or timing that would recover an original detail, subject to the usual checks."""
        if not self.attachment or not site.indices or self.rng.random() >= self.attachment:
            return self.params
        line = self.line
        i = site.indices[0]
        n = line.notes[i]
        base = line.source.get(line.names[i])
        if not base:
            return self.params
        params = {}
        if move in ("diatonic", "chromatic", "chord", "octave", "cadence") and base["midi"] != n.midi:
            params["direction"] = alter.sign(base["midi"] - n.midi)
        elif move in ("rest", "hold", "delay", "anticipate"):
            diff = base["beat"] - n.t if move in ("delay", "anticipate") else base["beat"] + base["beats"] - n.end
            if diff * (1 if move in ("delay", "hold") else -1) > EPS:
                params["amount"] = beat(abs(diff))
        elif move == "elide" and (missing := line.missing.get(beat(n.t + base["beats"]))) and n.dur > base["beats"]:
            params.update(mode="carve", amount=beat(n.dur - base["beats"]), direction=alter.sign(missing["midi"] - n.midi) or 1)
        return {**params, **self.params}

    def proposal(self, move):
        site = self.target(move)
        line = self.line
        require(move == "exchange" or contiguous(site), "a figure needs consecutive attacks")
        require(move != "resemble" or self.repeats == "one", "changing just one occurrence needs repeats='one'")
        require(move != "cadence" or not self.rules.arrivals, "a protected landing cannot change")
        require(site.indices or move == "space", "there are no notes in this span")
        donor = self.model(move, site)
        require(not donor or donor.indices, "the donor has no notes")
        groups = line.groups[site.phrase]
        js = [site.phrase]
        if self.repeats in ("linked", "related"):
            for span in (site, donor):
                if span and span.indices:
                    last = line.phrase(line.notes[span.indices[-1]].t)
                    require(last == span.phrase or len(groups) == len(line.groups[last]) == 1,
                            "a linked figure cannot cross between repeated phrases")
            js.extend(j for j in groups if j != site.phrase)
        patch, sites, details = Patch(), [], []
        fresh = line.new_note(self.seed, self.attachment > 0)
        for j in js:
            here = line.counterpart(site, j, move)
            require(move == "exchange" or contiguous(here), "the corresponding figure has been interrupted")
            there = donor
            if donor and j != site.phrase and (move == "sequence" or donor.phrase == site.phrase or
                                              move == "rhythm" and details[0]["mode"] == "exchange"):
                k = donor.phrase + j - site.phrase
                require(k in line.groups[donor.phrase], "the matching donor is missing")
                there = line.counterpart(donor, k, move)
            params = details[0] if details and self.repeats == "linked" else self.toward(here, move)
            variation = Figure(line, move, here, there, params, self.rng, self.size, fresh)
            proposed = variation.propose()
            require(proposed.changed or proposed.inserted, "the selection would be unchanged")
            if move == "rhythm" and variation.params["mode"] == "exchange" and self.repeats in ("linked", "related"):
                require(len(line.groups[there.phrase]) == len(js), "a rhythm exchange needs matching donor occurrences")
            # An edit to the edge of a selection must not rewrite a model by accident.
            if there and not (move == "rhythm" and variation.params["mode"] == "exchange"):
                require(not proposed.changed.keys() & set(there.indices), "the edit would also change its model")
            patch.include(proposed)
            sites.append(here)
            details.append(variation.params)
        if donor and not (move == "rhythm" and details[0]["mode"] == "exchange"):
            require(not patch.changed.keys() & set(donor.indices), "a linked change would also change its model")
        if patch.inserted and (first := min(n.t for n in patch.inserted)) < 0 and move == "pickup":
            end = line.laid.beats + first
            last = line.notes[-1]
            if last.end > end + EPS:
                require(last.t < end - EPS, "the returning pickup would erase the last attack")
                patch.changed[len(line.notes) - 1] = replace(last, dur=round(end - last.t, 6))
        notes, phrases = self.rules.check(patch)
        return patch, sites, donor, details, notes, phrases

    def cost(self, patch, notes):
        """Small preferences, independent of performance fidelity. Include intervals on both sides."""
        line = self.line
        cost, pull = self.rng.random(), 0
        touched = set(patch.parents)
        for i, n in patch.changed.items():
            old = line.notes[i]
            touched.add(key(old))
            pull += (line.distance(n) if n else (3 if key(old) in line.source else 0)) - line.distance(old)
        for n in patch.inserted:
            pull += line.distance(n) - (3 if key(n) in line.source else 0)
        last = None
        for n in notes:
            if key(n) in touched:
                cost += 0.12 * (beat(n.t % 1) not in line.subdivisions)
                cost += 0.17 * (line.strong(n.t) and n.midi % 12 not in line.chord(n.t))
                cost += 0.2 * max(0, line.low - n.midi, n.midi - line.high)
                cost += 0.4 * (n.dur < 0.125)
            if last and (key(last) in touched or key(n) in touched):
                cost += 0.09 * max(0, abs(n.midi - last.midi) - 7)
            last = n
        return cost + self.attachment * 2 * pull

    def run(self, family, wanted, budget):
        if not wanted:
            raise Cannot("no eligible melody choices with these weights and protections")
        tried, reason = 0, "there are no legal sites"
        order = list(ordered(family, wanted, self.rng))
        explicit = len(order) == 1 and isinstance(self.site, Span)
        sole = CHOICES[order[0]]
        exact = explicit and set(self.params) == set(sole.parameters) and (
            self.donor is not None or sole.name not in ("borrow", "rhythm", "resemble", "space"))
        if exact:
            return sole.name, self.proposal(sole.name)
        while tried < budget:
            for move in order:
                best = None
                for trial in range(min(budget - tried, 8)):
                    tried += 1
                    try:
                        candidate = self.proposal(move)
                    except Cannot as e:
                        reason = str(e)
                        continue
                    cost = self.cost(candidate[0], candidate[-2])
                    if best is None or cost < best[0]:
                        best = (cost, candidate)
                    if tried >= budget or self.site is not None and set(self.params) == set(CHOICES[move].parameters):
                        break
                    if trial >= (5 if self.attachment else 2):
                        break
                if best:
                    return move, best[1]
                if tried >= budget:
                    break
            if len(order) == 1 and reason.startswith("there is no eligible") and sole.least == sole.most and sole.least:
                raise Cannot(reason)
        raise Cannot(reason if explicit and budget >= 8 else f"melody search limit ({budget} attempts): {reason}")


def guard(line, site, donor):
    """What must still be true when a scheduled change arrives. Unrelated edits may have happened meanwhile."""
    out = []
    for span in (site, donor):
        if not span:
            continue
        i = span.indices[0] if span.indices else bisect_left(line.times, span.start)
        j = span.indices[-1] + 1 if span.indices else bisect_left(line.times, span.end)
        group = edits.groups(line.score)
        out.append([line.score["phrases"][span.phrase],
                    [[group[line.names[k]], list(line.chord(line.notes[k].t))] for k in range(max(0, i - 1), min(len(line.notes), j + 1))]])
    return edits.fingerprint(out)


def scheduled(line, move, site, donor, params, seed, protect, arrivals, size):
    group = line.groups[site.phrase]
    at = group.index(site.phrase) + 1
    if at == len(group):
        return None
    try:
        other = line.counterpart(site, group[at], move)
        if donor and (move in ("sequence", "rhythm") or donor.phrase == site.phrase):
            j = donor.phrase + other.phrase - site.phrase
            require(j in line.groups[donor.phrase], "the next occurrence has no matching model")
            donor = line.counterpart(donor, j, move)
    except Cannot:
        return None
    return {"move": move, "site": named(line, other), "donor": named(line, donor), "params": params,
            "seed": seed, "protect": protect, "arrivals": arrivals, "size": size, "expected": guard(line, other, donor)}


def spread(tune, later):
    """Try a scheduled step. The caller owns its date. A conflict consumes neither a step nor an inverse."""
    score = material.inspect(tune)
    if not later:
        return failure(score, "there is no later occurrence for this change")
    if not isinstance(later, dict) or set(later) != {"site", "donor", "move", "params", "seed", "protect", "arrivals", "size", "expected"}:
        raise Invalid("spread needs the later request of an edit")
    try:
        line = Line(score, None)
        site, donor = line.selector(later["site"]), line.selector(later["donor"])
        if not isinstance(site, Span) or donor is not None and not isinstance(donor, Span):
            raise Invalid("spread needs exact sites")
        require(guard(line, site, donor) == later["expected"], "the destination or its model has changed")
        result = mutate(score, **{k: v for k, v in later.items() if k != "expected"}, repeats="one")
        require(result["edit"], result["reason"])
        return result
    except (Cannot, Invalid) as e:
        return failure(score, f"spread conflict: {e}")


def mutate(tune, *, seed, move=None, site=None, donor=None, params=None, mix="gentle", size=0.5, weights=None,
           families=None, exclude=None, protect=None, arrivals=True, repeats="linked", original=None, attachment=0, budget=64):
    """A canonical tune and one edit, or the unchanged canonical tune with edit=None and a reason."""
    seed = asked.seed(seed)
    size = asked.number(size, "size", 0, 1)
    attachment = asked.number(attachment, "attachment", 0, 1)
    budget = asked.whole(budget, "budget", 1, 1024)
    arrivals = asked.yes_or_no(arrivals, "arrivals")
    if repeats not in ("one", "linked", "related", "spread"):
        raise Invalid("repeats is one, linked, related or spread")
    if attachment and original is None:
        raise Invalid("attachment needs the original tune")
    if move is None and params is not None:
        raise Invalid("give a move with its params")
    family, wanted = mix_of(move, mix, weights, families, exclude, size, arrivals, repeats)
    params = CHOICES[move].check({} if params is None else params) if move else {}
    score = material.inspect(tune)
    if not score["notes"]:
        return failure(score, "the tune has no melody")
    reference = material.inspect(original) if original is not None else None
    if reference and (not reference["notes"] or reference["bars"] != score["bars"] or reference["metre"] != score["metre"]
                      or reference["parts"] != score["parts"] or len(reference["phrases"]) != len(score["phrases"])):
        raise Invalid("the original and current melody need the same form")
    try:
        line = Line(score, reference)
        rules = Rules(line, protect, arrivals)
        search = Search(line, rules, seed, site, donor, size, repeats, attachment, params)
        chosen, (patch, sites, model, details, notes, phrases) = search.run(family, wanted, budget)
        child = line.finish(notes, phrases)
        later = scheduled(line, chosen, sites[0], model, details[0], seed, protect, arrivals, size) if repeats == "spread" else None
        options = {"move": move, "mix": mix, "size": size, "repeats": repeats, "arrivals": arrivals, "attachment": attachment,
                   "weights": weights, "families": families, "exclude": exclude, "protect": protect, "budget": budget,
                   "site": named(line, sites[0]), "donor": named(line, model), "params": params}
        edit = edits.record(line, child, chosen, seed, options, sites, details, patch.parents, later)
        return {"tune": child, "edit": edit, "reason": None}
    except Cannot as e:
        return failure(score, e)


CALLS = {"mutations": mutations, "mutate": mutate, "applyEdit": apply_edit, "invertEdit": invert_edit, "spread": spread}
