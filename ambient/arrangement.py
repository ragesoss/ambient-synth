"""Live variations within an arrangement. A band's choices belong to the
performance. The score, the settings the listener chose and Evolve's history
remain the inputs to it. A new part can borrow the pickup of the next one.
"""

import random

from . import dance, genres, tunes


def landmarks(melody, k):
    """Section and phrase starts that actually fall on backing downbeats."""
    parts = {a // k for a, _ in melody.part_bars() if a % k == 0}
    phrases = {a // k for a, _ in melody.phrases() if a % k == 0}
    return parts, phrases


def sections(melody, k):
    """Backing bars on which a new strain can start. Prefer a part boundary.
    Divide a long part at a phrase, allowing at least four bars to settle.
    A pickup, or an odd written bar in a pair, never makes a new downbeat."""
    end = melody.bars // k
    parts, phrases = landmarks(melody, k)
    cuts = [0]
    for bar in sorted(parts | phrases):
        if bar - cuts[-1] < 4 or end - bar < 4:
            continue
        if bar in parts or (bar - cuts[-1] >= 8 and not any(0 < p - bar < 4 for p in parts)):
            cuts.append(bar)
    return [*cuts, end]


class Form:
    """One clock for the band, another count for written bars. The latter
    can change only upon returning to the first bar of the whole tune."""

    def __init__(self, tune, seed):
        self.name = tune.name
        self.rng = random.Random(seed)
        self.k = tune.k
        self.cuts = sections(tune.melody, self.k)
        self.bar, self.turn = -1, 0
        self.held = False
        self.speed = None  # an explicit change to chart speed

    def advance(self, tune, can_change_speed=True):
        self.bar += 1
        top = self.bar == self.cuts[-1]
        if top:
            self.turn += 1
            self.bar = 0
        if self.bar in self.cuts and (self.bar or top) and not self.held:
            self.land()
        if top:
            if can_change_speed and not self.held:
                self.k = self.speed or self.preferred_speed()
            self.cuts = sections(tune.melody, self.k)
        if not self.held:
            left = next(b for b in self.cuts if b > self.bar) - self.bar
            self.prepare(left)
        return top


# These neighbours share a rhythm, a register or a sound with the
# outgoing band. Visit every corner before returning to an earlier one.
NEIGHBOURS = {
    dance.GARAGE: (dance.BASS_HOUSE, dance.ELECTRO, dance.DUBSTEP),
    dance.BASS_HOUSE: (dance.BROSTEP, dance.ELECTRO, dance.GARAGE),
    dance.ELECTRO: (dance.FUTURE, dance.BASS_HOUSE, dance.GARAGE),
    dance.FUTURE: (dance.TRAP, dance.DUBSTEP, dance.ELECTRO),
    dance.TRAP: (dance.DUBSTEP, dance.FUTURE, dance.BROSTEP),
    dance.DUBSTEP: (dance.GARAGE, dance.TRAP, dance.BROSTEP),
    dance.BROSTEP: (dance.DUBSTEP, dance.BASS_HOUSE, dance.TRAP),
}


class Techno(Form):
    """Play through the transition. The incoming hats anticipate the change,
    the chords answer them, and the kick and bass move together. The first
    bar of the new section still has the old lead."""

    def __init__(self, tune, seed):
        super().__init__(tune, seed)
        self.current = self.previous = dance.GARAGE
        self.visited = {self.current}
        self.target = self.choose()
        self.requested = None
        self.stage = 0

    def choose(self):
        if len(self.visited) == len(dance.STYLES):
            self.visited = {self.current}
        near = [s for s in NEIGHBOURS[self.current] if s not in self.visited]
        return self.rng.choice(near or [s for s in dance.STYLES if s not in self.visited])

    def preferred_speed(self):
        return self.current.chart_speed

    def cue(self, name):
        style = next((s for s in dance.STYLES if s.NAME == name), None)
        if not style:
            raise ValueError("Choose one of the band's electronic styles.")
        self.held = False
        if self.stage in (1, 2):  # the pickup has already begun
            self.requested = style
        else:
            self.target = style

    def land(self):
        self.previous, self.current = self.current, self.target
        self.visited.add(self.current)
        self.target = self.requested or self.choose()
        self.requested = None
        self.stage = 3

    def prepare(self, left):
        if self.stage == 3 and self.bar in self.cuts:
            return
        # A held pickup can span a section. Resume from the same blend
        # until the next downbeat where the band can land together.
        self.stage = max(self.stage if self.stage in (1, 2) else 0, 3 - left)

    def blend(self):
        """Outgoing, incoming, and how far the sound has moved."""
        if self.stage == 3:
            return self.previous, self.current, 0.8
        if self.stage in (1, 2):
            return self.current, self.target, 0.25 * self.stage
        return self.current, self.current, 0.0

    def status(self):
        a, b, mix = self.blend()
        pickup = self.stage in (1, 2)
        next_style = self.requested if pickup else self.target
        return dict(style=self.current.NAME, start=a.NAME, end=b.NAME, mix=mix, pickup=pickup,
                    next=next_style.NAME if next_style else "", held=self.held, speed=self.k,
                    turn=self.turn + 1, bar=max(1, self.bar + 1), bars=self.cuts[-1])

    def play(self, c, state, tune):
        a, b, mix = self.blend()
        # Rebuild from the listener's settings every time. There is no
        # accumulating drift. Keep changes made by hand or by Evolve.
        base = dance.GARAGE
        locks = state["locks"]
        beat, layers, shape = (state[p].copy() for p in ("beat", "layers", "shape"))
        pad = b if mix >= 0.5 else a
        for part, style in (("drums", self.current), ("bass", self.current), ("chords", pad)):
            if beat[part] == base.pattern and "beat." + part not in locks:
                beat[part] = style.pattern
        c.hats = b if beat["drums"] == self.current.pattern and "beat.drums" not in locks else None
        for part, setting, default in (("bass", self.current.bass, base.bass), ("pad", pad.pad, base.pad),
                                       ("melody", a.lead, base.lead), ("drums", ("Electronic", self.current.kit), ("Electronic", base.kit))):
            old = layers[part]
            if old["voice"] == default[0] and "layers." + part not in locks:
                layers[part] = dict(voice=setting[0], level=setting[1] if old["level"] == default[1] else old["level"])
        for key in ("swing", "pump", "drive", "motion", "bright", "space", "echo"):
            if shape[key] == getattr(base, key) and "shape." + key not in locks:
                shape[key] = (1 - mix) * getattr(a, key) + mix * getattr(b, key)
        h = state["harmony"]
        if tune.k != self.k:
            h = {**h, "loop": tunes.at_speed(tune, self.k).loop}
        live = {**state, "beat": beat, "layers": layers, "shape": shape, "harmony": h}
        if live != c.state or c.after_bar:
            c.apply(live)
        if c.band and c.band.style is not a:
            c.band.style = a
            c.band.passes.clear()


class Playback:
    """Connect the room's settings to a live band. Offline auditions can
    use the same performance with a seed. A single exported phrase still
    uses the starting arrangement and its specified chart speed."""

    def __init__(self, conductor, seed=None):
        self.c = conductor
        self.seed = seed
        self.form = None

    def apply(self, state, restart=False):
        t = tunes.playing(state)
        genre = genres.of(t)
        factory = genre and genre.variations
        if not factory:
            self.form = self.c.before_bar = self.c.hats = None
            self.c.apply(state)
            return
        start = restart or not self.form or self.form.name != t.name
        if start:
            self.form = factory(t, self.seed)
            self.c.before_bar = self.before_bar
        elif self.tune.k != t.k:
            self.form.speed = t.k
        self.tune, self.state = t, state
        self.form.play(self.c, state, t)
        if start and self.c.bar >= 0:
            # A different band can join in the middle of the same chart.
            self.form.turn, self.form.bar = divmod(self.c.bar, self.form.cuts[-1])

    def before_bar(self):
        f, c = self.form, self.c
        unlocked = "harmony.loop" not in self.state["locks"] and bool(tunes.chart_speed(self.tune))
        top = f.advance(self.tune, unlocked)
        f.play(c, self.state, self.tune)
        if top:
            # The conductor counts bars in this reading of the chart. Keep
            # its absolute step and next note time, including across 2× → 1×.
            c.bar = f.turn * f.cuts[-1] - 1
