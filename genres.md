# A tune in another genre

**[Mode Collapse, gypsy jazz](https://ragesoss.github.io/ambient-synth/#mode-collapse-gypsy-jazz)** is
[Mode Collapse](https://ragesoss.github.io/ambient-synth/#mode-collapse), a waltz, as two guitars, a fiddle and a bass would play it who
have listened to the Hot Club of France. This page is for whoever wants to put another tune in another genre: a person, or an agent that a
person has asked to.

The synth's patterns go over any chords, a bar at a time. A genre's band knows the tune: which time through it is, who has the lead, where a
note is long enough for someone to answer it, and where everyone stops. What all such bands share is `ambient/genres.py`. There are two:
`ambient/gypsy.py`, which this page goes through, and `ambient/tango.py`, which does some things [otherwise](#another-one-tango).

## What to decide

Read about the genre first, and keep the sources. Then say for each of these what makes it that genre:

| | gypsy jazz has | in `ambient/gypsy.py` |
| --- | --- | --- |
| the beat | four to a bar at 200 a minute, swung. A bar lasts as long as the waltz's three at 150: 1.2 seconds | `arrange` |
| who keeps it | a guitar that pumps, for there are no drums, and a bass in two, which walks under the solos | `pompe`, `swing_bass` |
| the chords | a sixth on the minor ones, a seventh on the others, and before the harmony moves a chord that leads there | `chart` |
| the tune | on the fiddle, an octave up; long notes slid into, and sometimes early | `HotClub.head` |
| the others meanwhile | a second guitar answers in the long notes, and goes along a third above with the quick ones | `HotClub.answers` |
| what is made up | a chorus each for the guitar and the fiddle, out of bars that every player of this music has in the hands | `CELLS`, `solo` |
| the end of a time through | the band stops for two bars, and one player leads into the next | `HotClub.stop`, `silent`, `into` |
| the sound | two acoustic guitars, an upright bass and a fiddle, close together | `PRESET` |

And say what stays, so that the tune can still be followed. Here that is every note of it, in order and on its beat or half a beat early, and its
form: 32 bars are still 32 bars.

A tune in three goes into four with `in_four` (`ambient/genres.py`): the first beat of each bar is twice as long, and notes that run in a figure
run on with it.

## A small one

This is a whole genre, `ambient/ballad.py`:

```python
"""A ballad: the tune as it is written, slowly, and a guitar that joins in under its long notes."""

from dataclasses import replace

from .genres import Band, Genre, Play, add

NAME = "ballad"


def arrange(t):
    """The tune as the genre has it: here slower, straight, and with a seventh on the fifth."""
    loop = [{**e, "chord": "V7"} if e["chord"] == "V" else e for e in t.loop]
    return replace(t, name=f"{t.name}, {NAME}", genre=NAME, credit=f"{t.credit}; arranged here", loop=loop, tempo=0.4, swing=0)


class Ballad(Band):
    def write(self, pass_i, rng):
        """The lead's line and the second player's, one time through, in the tune's beats."""
        tune = self.tune.melody
        lead = [Play(n.t, 0.95 * n.dur, n.midi, vibrato=20 if n.dur >= 2 else 0) for n in tune]
        second = [Play(n.t + 1, n.dur - 1, self.under(n), vel=rng.uniform(0.5, 0.7)) for n in tune if n.dur >= 3]
        return lead, second

    def under(self, n):
        """The chord's next note but one below."""
        return [m for m in range(n.midi - 1, 0, -1) if m % 12 in self.chord_at(n.t)][1]


PRESET = ("The tune in three", "Slow waltz", "Hot club", {"beat": {"pulse": "Second line"}})  # melody, beat, sound, and what else
add(Genre(NAME, "a fiddle and two guitars, slowly", arrange, Ballad, PRESET), "Mode Collapse")
```

Import it beside `gypsy` in `ambient/presets.py`, and there is a preset "Mode Collapse, ballad" with an address of its own,
`#mode-collapse-ballad`.

- `arrange` gives a `Tune` (`ambient/tunes.py`). `tempo` is the page's control, 0 to 1 for 50 to 150 beats a minute. A tune that is faster is
  laid in two, `k=2`: two of its bars are one of the synth's. The page knows a tune by its metre and its chart, so a genre has to change one of
  them.
- `loop` is the chart: `{"chord", "beats"}` each, in the synth's beats. A chord is a step of the scale, 1 to 7, or a numeral: `V7`, `i6`, `♭VI7`,
  `iiø`, `V7♭9`.
- `write` gives the melody part's line and the rhythm part's (its pattern is "Second line"). `self.chord_at(t)` is the chord there,
  `self.scales[t]` its scale, and `self.pull` how much of the tune the listener wants to keep, 0 to 1.
- A `Play` is a note: from beat `t`, `dur` beats long, `midi`, how loud (`vel`), from how many half steps away it slides in (`bend`), its
  `vibrato` in cents, how `late` it is in seconds, and how much of a recording's slow beginning it leaves out (`quick`, 0 to 1).
- `silent(pass_i, t)` says where the band stops, and `intro` how many of the synth's bars there are before the tune.
- A pattern of its own for the guitar or the bass goes into `BAND_CHORDS` or `BAND_BASS` in `ambient/conductor.py`, and with a few words about it into
  `ambient/sounds.py`, as `pompe` and `swing_bass` do.

Another tune is one more file in `tunes/`, laid out like `tunes/mode-collapse.json`, a preset for it in `ambient/presets.py`, and its name in `add`.

## Another one: tango

`ambient/tango.py` has the same tune in 4/4 at 126, with nobody making anything up: three times through are one tango of three minutes, and then it
begins again. What it needed that gypsy jazz did not:

- **Runs that stay in their bar.** `into_four` begins the tune's figure of three eighths again at every bar line, so that a bar of eight is three, three
  and two, which is where this music leans. (`in_four` lets the figure run on over the bar line.)
- **One rhythm for the bass and the guitar, bar by bar.** `Quartet.feel` says which of `FEELS` a bar has, and both patterns, `marcato` and
  `marcato_bass`, ask it. Where there is no such band they play plain marcato.
- **An introduction over the tune's last chords.** `intro` alone has the tune's first chord under it; with `over_the_end = True` it has those that
  the tune ends with, on the page too.
- **A bass that slides.** An entry of `bass_plan` can have a `Play` as its fourth item, and is then played as that says: here a slide up, just before
  a bar that matters. (Only the recorded bass can.)
- **A second player on a reed.** The rhythm part has a voice "Harmonica", which begins at once and holds. It is in `FOR_BANDS`, and the patterns are in
  `OF_BANDS` (`ambient/sounds.py`), each with the genre that it is for: Evolve leaves them to that one, so nothing changes for the others.
- **An end.** The last time through stops for good, two strokes and a bar of nothing, and `silent` says so.

## Checking it without hearing it

```
python3 tools/see.py "Mode Collapse, gypsy jazz" --bars 34                    # every part's notes, a line to a bar
python3 tools/hear.py "Mode Collapse, gypsy jazz" 60 out.wav --parts          # as sound, all together and each part, and how loud
python3 -m pytest tests/test_genres.py                                        # what has to be so in any genre
```

`hear.py` needs the Python that Csound's module is installed for: on Debian that is `/usr/bin/python3`.

Read all the notes once from beginning to end. Is the tune there? Which notes are against their chord, and on a beat? Does a line leap where a hand would
not? Is a silence silent? Then measure the sound. What was found that way in gypsy jazz:

- At 200 a minute an eighth lasts 0.15 seconds, and the fiddle's recordings take 0.05 to 0.16 to speak. Quick lines were a blur, though every note was right.
  That is what `quick` is for.
- In the first version the rhythm guitar was the loudest of all, at −21 LUFS, and the second guitar was hardly there, at −32. Now the fiddle has −23 or
  −24, the second guitar −24 or −25, and the rhythm guitar −28.

Whether it swings, or is any good, does not show there. Someone has to listen.

## What else it touches

- **An instrument that the synth does not have.** Take the nearest that it has, and say so. A harmonica stands in for the tango's bandoneon.
- **A voice that is new to a part** needs its level in `ambient/balance.json`. `/usr/bin/python3 tools/level_parts.py "Harmonica"` measures it.
- **What is written down about all presets.** Their number is in `README.md` and in `tests/compose.cjs`. `python3 tests/test_compose.py` writes
  `tests/compose.json` again: only the new preset's two lines may change, for every other preset has to play on as it did.

## Giving it to someone to listen to

`python3 tools/build.py` and `python3 -m http.server -d _site 8000`, and it is at `http://localhost:8000/#mode-collapse-tango` on your own computer. The page
cannot jump to a bar. The sound file that `hear.py` makes has the same timing, and anyone can jump about in it: give that too.

Give the link, two or three places to listen to, in seconds, and what you would like to know about them. Say what you have checked and what you could not.
If something is wrong, change that one thing and give both to compare. The first version is a draft.

The arrangement stays under the terms of the tune, and its credit goes with it: the page shows it. If no licence is stated for a tune, ask who
made it before you publish it in another genre.
