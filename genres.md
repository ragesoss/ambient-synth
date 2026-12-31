# A tune in another genre

**[Mode Collapse, gypsy jazz](https://modecollapse.ragesoss.com/#mode-collapse-gypsy-jazz)** is
[Mode Collapse](https://modecollapse.ragesoss.com/#mode-collapse), a waltz, as two guitars, a fiddle and a bass would play it who
have listened to the Hot Club of France. Every tune can be had in every genre: a genre is written once, and is then given all of them. This page is for
whoever wants to make another genre: a person, or an agent that a person has asked to.

The synth's patterns go over any chords, a bar at a time. A genre's band knows the tune: which time through it is, who has the lead, where a
note is long enough for someone to answer it, and where everyone stops. All eighteen bands share `ambient/genres.py`.
`ambient/gypsy.py`, which this page goes through, `ambient/tango.py`, which does some things [otherwise](#another-one-tango),
`ambient/dub.py`, where someone plays [the mixing desk](#a-third-dub), `ambient/bossa.py`, which is mostly about
[what to leave out](#a-fourth-bossa-nova), `ambient/acid.py`, which does [without the chords](#a-fifth-acid-techno),
`ambient/technopunk.py`, which does [without their thirds](#a-sixth-techno-punk), `ambient/neworleans.py`, where
[three horns play at once](#a-seventh-new-orleans-jazz), `ambient/mathrock.py`, which has every tune
[in bars that it was never counted in](#an-eighth-math-rock), `ambient/ambient.py`, where
[nobody keeps time](#a-ninth-ambient), and `ambient/irish.py`, where [one guitar backs a fiddle](#irish-traditional).
Seven [electronic arrangements](#electronic-arrangements) and [Techno](#variations-within-a-genre) share the players in `ambient/electronic.py`.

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
run on with it. Tango, dub, bossa nova and acid techno each have a way of their own, `into_four`. It need not go into four: in
techno punk it stays in three.

**Or in any other metre.** `ambient/metres.py` puts a tune in 3, 4, 5 or 7, before a genre has it: "Red Wing in three", "Red Wing in three, techno punk". A genre says
which of them its band can play: `Genre(..., metres=(3, 4))`. Then `arrange` gets the tune in that metre, with its chart in it, and the page offers it. A genre that says
nothing has one metre of its own for everything. `metres.recast(melody, cycle, changes)` takes bars of any lengths, over and over, of whole beats and halves: `(3.5, 3.5)` makes two bars
of four into two of 7/8, which are one bar of seven here. It gives the melody, and a function that says where each beat of the old one is now.
A band need not wait to be asked: with `Genre(..., bars=f)`, `f(tune, metre)` says which bars it wants for a tune, `(3.5, 3.5)` or `(5,)`, and the tune is in them before `arrange` gets
it. `metre` is what the listener chose, and the bars have to add up to it; `None` is nobody chose, and then it is the band's to say. Then "Red Wing" in that genre is in seven, say, and
"Red Wing in four" in it is another. The band finds the lengths of the bars in `tune.cycle`. If one can end on half a beat, the band has `grain = 2`, and is told twice in each beat which
chord there is. [Math rock](#an-eighth-math-rock) does all this.
In five a bar leans on its first beat and its fourth, in seven on its first and its fifth (`breaks.strong_beats`, `patterns.GROUPS`). The synth's own patterns have
all four metres; a pattern that a band brings has to have them as well, for anyone can pick it.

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

Put it after the others in `BANDS`, in `ambient/presets.py`, and there is a preset "Mode Collapse, ballad" with an address of its own,
`#mode-collapse-ballad`. On the page it is one more button under "Tune & genre".

- `arrange` gives a `Tune` (`ambient/tunes.py`). `tempo` is the page's control, 0 to 1 for 50 to 150 beats a minute. A tune that is faster is
  laid in two, with `k=2` and two bars in one of the synth's. The first chord carries the tune's name for lookup. Two arrangements
  can share a chart without adding an extra attack. The band receives the chart with the name stripped off.
- `loop` is the chart: `{"chord", "beats"}` each, in the synth's beats. A chord is a step of the scale, 1 to 7, or a numeral: `V7`, `i6`, `♭VI7`,
  `iiø`, `V7♭9`.
- `write` gives the melody part's line and the rhythm part's (its pattern is "Second line"). `self.chord_at(t)` is the chord there,
  `self.scales[t]` its scale, and `self.pull` how much of the tune the listener wants to keep, 0 to 1.
- A `Play` is a note: from beat `t`, `dur` beats long, `midi`, how loud (`vel`), from how many half steps away it slides in (`bend`), its
  `vibrato` in cents, how `late` it is in seconds, and how much of a recording's slow beginning it leaves out (`quick`, 0 to 1). `bend`, `vibrato`
  and `quick` are for recordings. Of the models the flute is told the last two, the 303 has [a `turn`](#a-fifth-acid-techno), and the
  overdriven guitar and the electric one [an `amp`](#a-sixth-techno-punk) and `bend`; any other knows which note, how long and how loud.
- The band is tuned as the scale is, in equal temperament until somebody chooses just intonation, and the wheel shows it: take every pitch from `c.hz`,
  as `play` does. A line's note that comes before its chord is tuned as that chord has it. A stroke that does, or a bass's note, says which chord it belongs to: `over`.
- `silent(pass_i, t)` says where the band stops, and `intro` how many of the synth's bars there are before the tune. The page fades in over half a
  second, so a band that opens with a hard stroke needs something soft before it.
- A pattern of its own for the guitar, the bass or the drums goes into `BAND_CHORDS`, `BAND_BASS` or `BAND_DRUMS` in `ambient/conductor.py`, with a
  few words about it into `ambient/sounds.py`, as `pompe` and `swing_bass` do, and with how lively it is into `ambient/evolve.py`. Anyone can pick it
  by hand under another genre's band, or with none, so it looks whose band it is (`isinstance(c.band, HotClub)`) before it asks for what only that
  one has.

`add` puts the tunes that it names in the genre: here one, for this beat is for a waltz. If it names none, it is every tune that says under what
`terms` it is. Another tune is one more file in `tunes/`, laid out like `tunes/mode-collapse.json`, and a preset for it in `ambient/presets.py`.

## Any other tune

All these bands were made for one tune, a waltz of 32 bars with long notes and runs in threes, and that is the one that has been listened to. They
play every other in `tunes/` too, by the same rules. What a band must not take for granted:

- **32 bars.** `divided(tune, 4)` gives the bars at which a tune falls into four stretches: where its parts begin, if they are long enough, or else after
  eight bars, or four, or two. For 18 bars of eight and ten that is 0, 4, 8, 12 and 18. The tables of dub, acid techno and techno punk are laid over these.
- **Runs in threes.** `in_threes(tune)` says whether a tune has them. If not, accents and slides go by the beat, or by three, three and two eighths.
- **Any runs.** In acid techno's second time through the tune's machine has only what runs, over the bass. Where nothing does, it has every other two bars.
- **How fast it already is.** Techno punk is at least 184 beats a minute. A tune that is quicker goes at its own pace, up to 208, for this genre should
  not slow a tune down.
- **A long note to answer in.** Gypsy jazz's second guitar has its say in notes that are held for almost two bars, or runs along with what runs. A
  tune that has neither it answers in two beats, at the end of a note of three beats or more. In the tango the bandoneon does the same, and under a
  tune that goes on and on it holds chords, ends every eight bars with the fiddle, and marks the beat the last time.
- **A place to stop.** Where gypsy jazz stops, the next player leads on. But a tune that is still running there has the stop to itself. In bossa nova
  everyone stops for the tune's last run, and then the flute is alone with the guitar. If there is none, they stop for two other bars near the end that have enough in them.
- **A major key.** Mode Collapse is in A minor. A tune in G rests on G, and a major seventh under that, as bossa nova has it, is a half step away: there
  it has the sixth.
- **An end at home.** Mode Collapse ends on its dominant, Solventless Hop runs on until its last eighth and does not come home at all, and Cedar Point
  Reel is home only from the middle of its last bar. The tango looks for the bar in which it can end. Red Wing holds its last note until the end,
  and there lets go of it for the tango's last two strokes.
- **Chords of whole bars.** They change on any beat, and in a waltz put into four on one that has to be found (`bars_of`). Dub's bass goes with them.
  Where a beat goes by too quickly for a chord of its own, `halves=True` puts it on the half bar. Techno punk has one chord to half a bar in four and to a bar
  in three, the one that has more of the tune's notes.

### How every score reaches a band

The catalog reader and the MusicXML reader both call `tunes.score`. The pickup leads into the next pass.
An optional `lead` names an instrument in the original setting. A genre supplies its own players.

For every score, `genres.arranged` prepares the line, calls the band's `arrange` once, and fits the resulting chart.
The tests in `tests/test_brought.py` compare the notes sent to the synth after a score is imported under a different name and reloaded.

- **A short or odd number of bars.** The score goes round until the band has an even number of bars and at least 16.
- **Repeated chords.** Each written symbol begins an attack. Above 64 entries the chart joins consecutive identical chords.
  A chart fits up to 256 entries of up to 64 beats each. When it runs out of space, `harmony.fitted` leaves out the shortest changes.
- **Identical charts.** After arrangement, `tunes.signed` puts the arrangement's name on its first chord.
- **It has rests, even for four bars.** `min()` of no notes is an error.
- **Its notes are shorter than what a band takes off them** for a breath or a cut. `some` leaves half.
- **It is too low or too high.** `within_reach` brings a note that the instrument does not have an octave nearer. A band's own grace notes under it are for the band to keep there.

`tests/test_genres.py` puts every tune in `tunes/` in every genre, and then tunes that it makes up. The six in
`tests/shapes.py`, which nobody would play, come as scores do.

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

## A third: dub

A dub is a version of a record that is made at the mixing desk: parts are taken out and put back at once, a stroke is thrown into the echo and
left to repeat over the bass and the drums, a filter is turned. `ambient/dub.py` has the tune at 75, two of its bars to one of the synth's, four
times through in three and a half minutes: the tune; the drums and the bass, with what is left of it; the bass has it; everyone, to one last
stroke. The band is an organ, an electric guitar, a bass and drums, and a harmonica in a melodica's place. What it needed that the other two did not:

- **A way of its own through the desk, for any note.** An instrument sends always as much of itself to the reverb and to the echo, and `space` and
  `echo` are for all of them and take four seconds. Now a note can say it: `Play(..., desk=Desk(dry, hall, echo, cut))`, how much of it is heard as
  it is, how much goes to the reverb and to the echo, and the frequency in Hz under which it is cut away. `Desk(0, 0, 1)` is only its echo. It
  goes along with the note, as four more values (`Send`, `Hit` and `Desk` in `ambient/orc/ambient.orc`), so the next note is as it would have been,
  and nothing has to be put back. A pattern gives it to the engine with `through(desk, ...)`. A note without one goes where its instrument sends it.
- **Drums that a band plays.** The synth's drum patterns are a bar long, and the drums never went to the echo. A pattern in `BAND_DRUMS` plays
  sixteenth by sixteenth, as the bass's and the guitar's do, with `Conductor.strike`: any of the kit, how hard, with a desk of its own, and a kick
  at another pitch is a tom.
- **An echo that keeps step.** On the left it comes back after three sixteenths, which is as long as the tune's figure of three notes: it goes on
  playing the run. On the right it takes half as long again, between two sixteenths. `echo_right = 2.0` makes that twice as long, for as long as
  this band plays.
- **A run that leaves room.** The waltz's twelve notes stay twelve in `into_four`, one straight after another, and the two beats that are over are
  for the echo.
- **The desk as a table.** `MIXES` has a line for each part and a sign for every two bars of the tune: what is open, what is thrown, where the filter
  is, where there is a fill. Whoever wants another version changes signs. A test holds the notes to it. Over a tune that has not 32 bars each half of the
  table still ends as it does here (`laid`).

So that the listener knows where in the 32 bars they are, what is left of the tune is always in its own place, and never away for more than four
bars. The chords stay. A fill leads into bar 17 and back to bar 1, and a splash is on the beat after it.

## A fourth: bossa nova

A bossa nova is a tune sung hardly louder than speech, to a nylon-string guitar that is the whole beat by itself. `ambient/bossa.py` has this one in
4/4 at 132, three times through in three minutes: a flute in the singer's place; vibes; and the flute again, before the beat or behind it, until it is
alone with the guitar. What it needed that the other three did not:

- **A waltz's beats on the strokes of a stick.** Two bars of the waltz have six beats. In two bars of this the cross-stick has five strokes, three,
  three, four, three and three eighths apart. `into_four` lays the six on those five and on the bar line between them, and a run in threes has
  its threes where the stick falls. So the tune has the rhythm before anyone else plays.
- **Rules about what is left out.** No kick drum. The guitar's fingers and the stick are never on 3, where the low note is hardest. The guitar's thumb
  is still where a bass plays. The players come in one at a time: the bass in bar 9, the brush in bar 17, the stick and the vibes the second time
  through. The tests hold the band to it.
- **Chords that move inside.** This tune stays on a chord for four bars. In `chart` one of its notes goes down by a half step from bar to bar, and the
  others stay: `i imaj7 i7 i6`. The last time through the vibes bring out a line of that kind, a note to a bar.
- **A tune with less in it.** The second time the vibes have five or six of a run's twelve notes, in the same two bars: the first of each three, or every
  other three, or its first notes slowly, one to a stroke of the stick (`LESS`). No two runs in a row have it the same way.
- **A model that can be told how to play.** The flute is not a recording, and a model was told only which note, how long and how loud. It took an
  eighth of a second to speak, and a note shorter than 0.7 seconds ended with a click. Now the models in `BLOWN` (`ambient/genres.py`) are told as well
  how `quick` a note is, its `vibrato` and where the player stands. So far that is the flute.
- **Two more kinds of chord,** a ninth, and a minor one with a major seventh. What a preset has, the page has to be able to make: `KINDS` in
  `ambient/harmony.py` is what its chord picker offers, and `INNER` keeps Evolve from using these two where a chart has neither.

## A fifth: acid techno

Acid techno is a drum machine and a TB-303, which was made to stand in for a bass player: it has one voice, sixteen steps and a filter that
whistles, and goes round and round while somebody turns its knobs. `ambient/acid.py` has the tune on two of them, at 138, four times through in
four minutes: the tune, while the drum machine fills up around it; the bass has it, inside a line of its own; the tune alone, while its filter opens
from the first bar to the last; and everything, until little is left. What it needed that the other four did not:

- **One note in the place of the chords.** This music has hardly any. The tune has nine in 32 bars, but each of them begins with a long note in the
  tune, and that note is its root: over a bass that stays at home it is enough to tell them apart. So `chart` has one chord for 28 bars, and another
  one only where the tune has the half step under the home note for a beat or more. In a tune that says less by itself its chords are lost here: Cedar
  Point Reel has 42, and one is left.
- **A waltz's beats as a figure over four.** Two bars of the waltz are two bars here, with two beats more. The long notes have those. A run of A B C
  becomes sixteenths that go round ten times, three steps over a drum that counts four, and both sides of the echo keep step with it.
- **A model that is told step by step.** The bass voice "Acid" is a 303, but it began every note anew. A note can now have a
  `turn=Turn(opens, to, accent, held)`: how far the filter is open when it begins and when it ends, how much the machine leans on it, and whether it is
  held, so that the next one slides on from it and has no beginning of its own. It is an instrument by itself (`instr 19`, and `TOLD` in
  `ambient/genres.py`). A bass that is told nothing is the one that there always was.
- **A hand on the filter for minutes.** The page's brightness is one for everybody, and is there in four seconds. `HANDS` says for every eight bars how
  far each machine's filter is open; in between it moves in a straight line. For its first two times through the bass has hardly a new note.
- **One thing at a time.** `MIXES` is a table like dub's, a sign to every eight bars, but what matters in it is the column before: only one part comes in or
  goes out. The tests hold the notes to it.
- **Two machines alike that keep out of each other's way.** While the tune holds a note the bass is busy; when it runs the bass is between the beats,
  or runs along an octave under it.
- **Another way to say that the tune is heard.** Here the kick is the loudest of all, and has to be. What counts is the range that the tune is in: from 200
  to 4000 Hz it is at least 9 dB over the drums in every eight bars that have a kick, and it is the louder one in most of each kick's first 80 ms too.

## A sixth: techno punk

This one set out to be punk rock. Sage Ross listened to it and said that it is more like techno punk. So that is its name, and punk rock is
still to be made. It is guitars, a bass and drums, and as few chords, notes and minutes as will do. `ambient/technopunk.py` has the tune at 200 beats a minute,
three times through in a minute and a half: the tune, with a hand on the strings until the middle; the break; and everyone. Then the sticks count
the next one in. What it needed that the other five did not:

- **A tune in three that stays in three.** Everybody strikes eighths, six to a bar, over a kick on the first beat and a snare on the two others. Where
  the tune runs in threes, kick and snare do too. No source says how a punk band plays a waltz. This is what seemed likely: that it is played as it is, too fast.
- **Chords without a third.** Through an overdriven amplifier a third is a growl. So the guitar has a root, its fifth and the octave (`power`), and
  whether that is major or minor the tune has to say. In the last bar of a line the second guitar has the whole chord, in the rhythm that
  everybody strikes there: that is the gang, for nobody can shout.
- **An amplifier.** The overdriven guitar that there was is overdriven a string at a time, and the page's Drive is one for the whole band. Neither
  makes two strings one sound: the tones that an amplifier adds between a root and its fifth were 51 to 71 dB under the chord. A guitar's note can now
  have an `amp=Amp(chord, hand, place)`: whether the fifth and the octave are struck with it and go through the same amplifier, how much of a hand
  lies on the strings, and where it stands. With that those tones are 18 to 20 dB under the chord. It is an instrument by itself (`instr 20`, and
  `AMPED` in `ambient/genres.py`). A guitar that is told nothing is the one that there always was.
- **A tune over guitars, on a guitar.** It is an octave higher than elsewhere, up to the 24th fret, because in the octave of the rhythm guitar nobody could
  tell it from that. It stands in the middle, and the others to the left and the right.
- **A form made of how much there is.** No part of the band plays anything that is hard to follow, so `MIXES` has for every quarter of the tune who is
  there, and how: a hand on the strings or not, drums at half the speed or at twice. The break begins with one stroke to two bars, and the
  tune alone in between. Two bars before the end of the third time everybody stops for good but the tune.
- **A solo of two notes,** if the listener has "The tune" low. It is after the one in "Boredom", by Buzzcocks.

What it was read up in: Wikipedia on [punk rock](https://en.wikipedia.org/wiki/Punk_rock), [power chords](https://en.wikipedia.org/wiki/Power_chord),
[Johnny Ramone](https://en.wikipedia.org/wiki/Johnny_Ramone), who struck everything down, [Blitzkrieg Bop](https://en.wikipedia.org/wiki/Blitzkrieg_Bop),
which is at about 177, the [D-beat](https://en.wikipedia.org/wiki/D-beat) and [gang vocals](https://en.wikipedia.org/wiki/Gang_vocals); and Esa Lilja on
[what distortion does to a chord](http://iipc.utu.fi/MHM/Lilja2.pdf).


## A seventh: New Orleans jazz

A trumpet, a clarinet and a trombone, all at once, over a banjo, a tuba and drums: the early, traditional kind. The band before it had been too much of a
machine to be punk, with everything on the beat at one strength and the drums' table on repeat. So here feel came first. `ambient/neworleans.py` has the tune in four, at 126 to 176
beats a minute, four times through: the tune, plainly; solos; stop-time; and the last chorus, which is louder and freer. What it needed that the other six did not:

- **A third line.** `Band.third` names the voice that has it, and `write` returns three lines. It goes by the rhythm part's level, and its recording is
  fetched with the others' (`besides`). A band without one is as it was.
- **Three horns that keep out of each other's way.** The trumpet's line is written first, and the two others against it. The clarinet has running
  eighths above it, busiest where the trumpet holds a note (`room`, `weave`: a search through bars that lie in a clarinettist's hands). The trombone
  answers underneath where there is room, and slides into the next chord so that it arrives on the first beat (`tailgate`).
- **Horns that are blown.** A note can have a `breath=Breath(hard, slur, slide, fall, growl)`. How hard it is blown decides how bright it is. `blow` takes a line a
  breath at a time: it grows to its top and lets go, quick notes are tongued off the beat and slurred onto it, and long ones shake at the end. A horn's
  recording takes up to 90 ms to speak, so its note is sent that much sooner. The models that play until the recordings are in know only a part of this.
  A horn's lengths are counted in swung time (`in_swing`), or a slur onto the beat would sound two notes at once, and one off it would have a hole.
- **A place around the beat for each player** (`PLAYERS`). The trumpet is about 17 ms behind on the beat, and with the drums between the beats, as soloists have been
  measured to be. The clarinet is a little ahead, the trombone behind. Each lies back more or less from one breath to the next, not from note to note.
- **A swing that depends on the speed**: two to one at 126, down to seven to four at 176 (`uneven`).
- **A drummer without a table.** Every bar is made as it comes, and outside the stop-time hardly ever the same twice running: press rolls that go on into the next beat, a woodblock, the rim, a choked cymbal, a hard
  stroke of the big drum on the last beat of every second bar, a fill at the end of every eighth. Where the trumpet leans on a note before the beat, he strikes with it.
- **Chords that lead on, where the tune bears it.** VI7 and II7 before V7, a diminished chord between IV and I. Each is weighed against the melody (`rubs`) and
  left out if it would be more in its way than the tune's own chord. A dominant nearly always has its seventh.
- **Waltzes in four.** These bands did play waltzes as waltzes, for dancing. But others went into their books in four, and everything this band does hangs on four beats.
  A dotted note and the short one that fills its beat are a swung pair here (`undotted`): as written, the short one came 40 ms before the next beat.
- **An end that is not one:** where the tune rests in its last two bars, the last chorus has two more strokes, on the second beat and the third, when everybody thinks it is over.
  Before its last lines the drums have four bars alone.

What it was read up in: the [Traditional Jazz Curriculum Kit](https://jazzednet.org/tradjazz/), with its
[style guide](https://jazzednet.org/tradjazz/content/assets/tjck-style-guide-2014.pdf) (vibrato, smears, "plunk-plunk-plunk-plunk", press rolls, double endings) and its page on
[George Lewis's "Panama"](https://jazzednet.org/tradjazz/content/track--7.html), whose form this one is near; Wikipedia on [Baby Dodds](https://en.wikipedia.org/wiki/Baby_Dodds), who
carried each roll into the next beat and wanted something different for every chorus, and on [Buddy Bolden](https://en.wikipedia.org/wiki/Buddy_Bolden) and the big four;
[more on Dodds](https://drumsinthetwenties.com/2016/12/08/heroes-1-warren-baby-dodds-1898-1959/), who had another sound for each horn; the
[National Park Service](https://www.nps.gov/jazz/learn/historyculture/jazz_history.htm) on the music's history; [one blog](https://acloserwalknola.com/?p=876) on "Over the Waves" and
"Let Me Call You Sweetheart" in four; and, for the swing, [Friberg and Sundström](https://www.speech.kth.se/music/performance/Texts/ensemble_swing.htm) and
[Nelias and others](https://www.nature.com/articles/s42005-022-00995-z) (of the latter only what a search shows of it).

## An eighth: math rock

Two clean electric guitars, a bass and drums, in odd bars. There are several kinds of it: a heavy one, all corners and sudden stops; a bright and busy one; and a clean, wistful one, in
which two guitars tap figures that fit into each other. This is the last of these, with the drums and the stops of the others, and it is loud for a while near the end. The tunes here are quick and run
on. Tapping is how this music carries something quick; under the heavy kind the tune would be buried, and it would be techno punk again. `ambient/mathrock.py` has a tune at
126 to 150 beats a minute, three times through: as it is, up to a stop; in pieces; and loud. In the first ten seconds one guitar taps the tune's first bars, alone and on the left, another
joins it on the right, then everybody does, and there is one stroke and a hole. What it needed that the other seven did not:

- **Bars that a tune was never counted in** (`bars`). A tune that nobody has chosen a metre for loses a little of what it goes in, or gets more. If it runs in eighths, it loses one from
  every bar: that is 7/8, and two of those are a bar of seven here. If it goes in quarters, it loses a beat from every other bar. A waltz gets two beats more. So Big Sciota, Cedar Point Reel, Cognitive
  Surrender and Solventless Hop are in 7/8, Red Wing and Down Yonder in four and three, and Mode Collapse and Perplexity Waltz in five. If a bar would last more than two seconds, there is
  time for all seven beats in each. Any of the four metres can be chosen, and `BEATS` has a drum pattern of its own for each: seven is not eight with the end cut off.
- **A tune that is tapped** (`tapped`). Each of its notes is there on its beat, and rings. The other hand has the sixteenths until the next one, and hammers two notes of the chord in them, in
  threes and twos, less than half as hard. That is a run without a gap, and still the tune.
- **Two guitars that make one run.** Where the tune is only picked, the second guitar has the sixteenths that it leaves (`between`), from the other side of the stage. Nobody
  plays what is heard. The more of them there are, the softer they are: under Mode Collapse's long notes they were as loud as the tune (0.9 dB less, from 300 to 4000 Hz; now it is 5).
- **A band that goes where the tune leans.** `leans_on` finds that in every bar: its first beat, and up to three others that have a long note, a high one, one between two beats, or a new chord. That is
  where the kick is, and the bass with it, and where everybody strikes at the end. An open hi-hat on the last eighth says where an odd bar is over.
- **A straight beat over odd bars** (`ACROSS`). The second time through begins with a plain beat in four that takes no notice of the tune's sevens, and bass and second guitar go with the drums. When it has gone
  round seven times the tune has had four bars, and they are together again. The tune stays in its own. (For a tune in four the beat is in 7/8.)
- **Stops, and everybody on the same notes.** The first time through and the third end with a few strokes together, a hole, and one guitar that taps on alone. In the second, the whole band has
  the tune for two bars, note for note, the drums too, and one guitar has the next two by itself.
- **Quiet beside loud.** After that hardly anybody plays: the tune's bones in harmonics, and a slow figure, 8 dB under the rest. Then a climb, and the third time begins with big chords and the tune in octaves.
- **Chords that stay, and are not quite the tune's** (`chart`, `shape`). They have major sevenths, minor sevenths and ninths, on strings that ring on while the tune moves. When it comes back to something, what stood on the first chord
  stands on others that share its notes, and only falls home at the end of the line. Most of what is wistful in it is there. A chord that would be in the tune's way is left as it was (`goes_with`).
- **An electric guitar that is clean.** The one that there was is always overdriven. This one was recorded without an amplifier ([recordings/README.md](recordings/README.md)) and gets one here:
  all strings of a part go through the same (`instr 7`), so it breaks up when they are struck hard, or when it is turned up. `Amp` has three more fields for that: `drive`,
  `chime` (a harmonic) and `other` (the second guitar, which is another guitar on another amplifier).
- **Drums that were played.** On the kits that are made here a harder stroke is the same sound, only louder. A snare drum that is hardly touched does not sound like one that is hit, and these drums live by
  that. So there is a recorded kit, with a few strengths of each stroke, and two or three of each strength, which take turns (`samples.stroke`). It is called "Jazz kit", and any preset can have it. Dub, bossa nova and New Orleans jazz have it since 2026-12-29.
  The backbeat is some milliseconds behind the kick (`lies`), and the strokes between that are hardly heard are loose, and not the same from one bar to the next.

What it was read up in: Wikipedia on [math rock](https://en.wikipedia.org/wiki/Math_rock), its metres, its stops, its tapping and how much its drums have to do;
[a guide by Bandcamp Daily](https://daily.bandcamp.com/lists/brutalist-riffs-a-guide-to-math-rock) to its kinds, for which time signatures are "a tool, not a prison";
[Raga Junglism](https://ragajunglism.org/tunings/menu/f-math-rock/) on F A C G C E, a tuning that is a chord with a major seventh and a ninth by itself; a lesson with
[Yvette Young](https://www.guitarworld.com/news/sick-riffs-yvette-young-teaches-you-the-celestial-fingerpicking-of-covets-parachute) in Guitar World, which suggests a clean amplifier on the
edge of breaking up; [Riffhard](https://www.riffhard.com/how-to-write-math-rock/) on a second guitar that has another rhythm than the first; and Nicole Biamonte on
[beats that are grouped against the bar](https://mtosmt.org/issues/mto.14.20.2/mto.14.20.2.biamonte.html), and when they meet it again. No riff is from a recording.

## A ninth: ambient

A felt piano and a dobro in a long room, over a chord that hardly moves. No drums, no voices, no synth lead. The other eight are quick, or at least walk; here a tune has 55 to 72 beats a minute, a third of
the speed that a reel is written in. `ambient/ambient.py` goes round in four (`Duo.ROUND`), which takes five to twelve minutes: the tune; its bones; three pieces of it that come apart; hardly anything. Then
the tune is back, and the two players have changed about. For about half of that nobody could say which tune it is, and that is meant. What it needed that the other eight did not:

- **Slow enough, and still the tune** (`pace`). People know a tune that they know down to about one note in two and a half seconds. So the more notes a tune has to a beat, the slower the beat, between those two
  limits: Cedar Point Reel gets 1.7 notes a second, Red Wing 0.8. A tune that is slow already gets no quicker.
- **Light and shade in place of leaving out** (`lit`). Every note is there the first time. Of those in each two beats one is lit and rings on over the next, the longest and strongest one that the chord likes; the
  quick ones between are 11 dB softer (measured), and mostly reverb. A softer `vel` alone does not do that: a voice at 0.3 is only 4.5 dB under one at 0.8. The rest is a `Desk` that sends less of it.
- **About one chord in ten seconds** (`chart`). It stands for one bar, two or four, whichever lasts long enough, and is the one of the tune's own chords there that has the most of what is lit. A chord from outside the scale
  that a lit note needs is kept, and so are chords that last long already: the ones in Perplexity Waltz are what it is known by.
- **A bed that gives way to the tune** (`Duo.bedded`). The bass holds the key's first note and its fifth, the chord's where the tune does not bear that. Over it are three voices that come in one after another and swell. They
  leave out what is a half step from a lit note, and take a ninth or a sixth in place of it.
- **Three loops that do not meet** (`Duo.apart`). Three pieces of two or three lit notes come again after 19, 23 and 29 beats, counted from the beginning of the music, so no time through has them as another had. Their
  notes are chosen to have no half step among them (`calm`). The idea is Brian Eno's. As they go round they wear off, the weakest notes first, as William Basinski's tapes did.
- **A round that somebody can wait for.** A tune so long that four times through would be a quarter of an hour or more has a round of two: itself, and then the other three in a third of it each (`stages`).

And what it added for whoever comes next:

- `Play.swell`: how slowly a held note of the chords or the bass comes and goes, in seconds. Without it they are there at once, as they were.
- `Band.rings`: the lead's notes ring on into each other. Math rock's do too.
- `Genre.tempo`: from how many beats a minute to how many it is still this music. Evolve keeps to that, also when it has changed the chords so much that the tune is gone. The listener need not.
- `Genre.sparse`: how many notes it has beside the others. The tests that count notes go by that, so the others are asked for as many as before.

The page's "The tune" has only the first two of the four when it is far up, and mostly the last two when it is far down. "Note density" is how much there is of the shade, down to none.

What it was read up in: Wikipedia on [Music for Airports](https://en.wikipedia.org/wiki/Ambient_1:_Music_for_Airports), "as ignorable as it is interesting", and on
[Discreet Music](https://en.wikipedia.org/wiki/Discreet_Music), whose second side takes Pachelbel's Canon apart; Eno's [talk of 1996](https://inmotionmagazine.com/eno1.html) and
[JavaScript Systems Music](https://teropa.info/blog/2016/07/28/javascript-systems-music.html) by Tero Parviainen on loops whose lengths have nothing in common;
[Andrews, Dowling, Bartlett and Halpern](https://labs.utdallas.edu/mpac/files/2021/03/1998-1.pdf) on how slow a tune can be and still be known;
[Janata and others](https://escholarship.org/uc/item/4bn224p3) on what keeps people listening to a loop, which is above all an instrument that comes in; Sound on Sound on
[The Disintegration Loops](https://www.soundonsound.com/techniques/classic-tracks-william-basinski-disintegration-loops); and Bandcamp Daily on
[ambient country](https://daily.bandcamp.com/lists/ambient-country-list). No phrase is from a recording.

## Irish traditional

Listen to [Em's Dash](https://modecollapse.ragesoss.com/em-s-dash/). The right hand starts from the down–up–down pattern in [Flynn Cohen's jig lesson](https://www.pegheadnation.com/string-school/courses/irish-backup-guitar/jig-rhythm-part-1/). [Aodán Coyne](https://aodancoyne.com/how-to-accompany-irish-music-traditional-jig-strumming/) shows how the emphasis can shift from one to four. For the quick turn of the wrist across the highest strings, see [Irish Chords on strumming triplets](https://irishchords.com/applied-notes/).

Here the guitar plays a four-bar pattern. In the first bar it lets the second chord ring. In the second it plays a treble, three quick strokes up–down–up on the high strings leading into four while the bass strings keep ringing. In the third bar the accent comes early, on three. The last bar ends with a treble leading back to one.

The 6/8 score goes through the same reader as an upload. Two bars make four dotted beats. The `jig` flag keeps those groups distinct from a reel's pairs. With Swing at zero the eighths are even. With the 5:3 marking in Em's Dash the second eighth comes a little later, and the last eighth and next beat stay in place. The guitar and fiddle use the same timing.

Choosing Irish traditional on another tune keeps the written changes. In a reel the guitar alternates low strokes and chords, and in a waltz the low note has the first beat to itself. On later passes, the fiddle can separate repeated notes with a brief higher note. Raising the melody's fidelity reduces those cuts.

## Electronic arrangements

Try switching between these on a tune you know. The opening pass keeps the melody, moving the whole line by octaves to sit above the bass. To fit a waltz into four, the first beat takes two, including any notes and chord changes within it. On later passes the lead can play a long note again, sometimes an octave higher. Fidelity and Notes govern how often it does so.

| Genre | BPM | What to listen for |
| --- | ---: | --- |
| [Dubstep](https://www.edmprod.com/how-to-make-dubstep/) | 140 | A half-time clap and rim, a pulsing low bass and organ chords going to the echo |
| [Brostep](https://splice.com/blog/what-is-dubstep-music/) | 146 | Short growls jumping up an octave in the spaces around the snare |
| [Electro house](https://www.edmprod.com/genres/) | 128 | The saw lead and clipped chords over a kick on every beat with the bass between kicks |
| [Trap](https://www.edmprod.com/how-to-make-trap-music/) | 144 | Runs of thirty-second notes on the hat over a ringing 808, with the tune on a bell |
| [Future bass](https://www.edmprod.com/how-to-make-future-bass-like-flume/) | 150 | Chords spread across octaves that swell after the kick, under a plucked lead |
| [UK garage](https://www.attackmagazine.com/technique/beat-dissected/uk-garage/) | 132 | A swung two-step beat, with electric piano over short organ chords |
| [Bass house](https://www.edmprod.com/how-to-make-bass-house/) | 126 | Four steady kicks with the weight of the syncopation in the bass |

Each row in `ambient/dance.py` gives a band two bars each of kit, chords and bass. The last beat of every eighth bar leaves room for a fill or an echo. The bass takes its notes from the chord actually sounding, even when the chord changes mid-bar. The three patterns can be chosen separately in Wheel. The trap band's patterns are called **Trap rolls** so that the older **Trap** beat, sound and preset keep their meaning.

**Chart speed** is in Genre during playback and in Tune & genre on the Wheel. Dubstep and future bass start at 1×. The other five start at 2×. At 2× the band fits two written bars into one backing bar. The melody and harmony move together. The drum pattern, bass rhythm and chord accents keep their place, with any explicit slash bass following its chord. Switch during play and the new speed takes effect on the next downbeat.

`Genre.chart_speed` gives a band this choice and sets its default. The player stores chord lengths in backing beats and marks the first chord of a double-speed reading with `double`. The melody editor always works in written beats, so the same edits survive both readings. A chart can only double if it still fits the sixteenth-note grid.

The two new bass voices are in `ambient/orc/ambient.orc`. Wobble runs saw waves through a moving filter over a steady sine. Growl uses frequency modulation with two moving resonances. Each counts its sweeps within the length of a note, so changing the tempo changes the articulation too.

## Variations within a genre

**Techno** opens in UK garage at 136 BPM. The kit keeps time while the band moves between the seven styles above.
Each style has neighbours with a rhythm or a sound in common. Left to itself the band visits all seven before
coming back to one it already played. In **Genre** you can choose a destination or **Hold here**, even during a transition.

Listen for the new hats two bars before a change. One bar later the chords join them. The bass and the rest of the
kit switch together on the downbeat of the new section. The outgoing lead plays one more bar. The swing, brightness,
drive, motion, pumping, space and echo move a quarter of the way across, then halfway, then four fifths, then all the way.
Only at the top of the whole form does the chart take up the incoming style's speed, if the score allows both readings.

`Genre.variations` gives a band a way to make these choices. In `ambient/arrangement.py`, `Form` counts backing bars,
uses written part and phrase boundaries and keeps the two counts together across a speed change. `Techno` supplies
the musical choices. Each bar starts from the listener's settings, including any changes from Evolve. The performance
borrows instruments and rhythms from the styles without writing them back into the score, Undo history or shared link.
The link starts a fresh performance. Single phrase exports use the opening arrangement. To repeat a whole performance
locally, render with a seed using `python3 tools/hear.py "Mode Collapse, techno" 118 out.wav --seed 1`.

Automatic Evolve uses the same part and phrase starts. The schedule in `ambient/evolution_timing.py` counts every
eligible downbeat, including short sections where Techno would let a groove continue. The conductor checks it before
planning the new bar and before the band can switch chart speed at the top. The whole step follows that timing,
including written edits, instrument changes and controls that glide in Csound. Holding the band leaves Evolve free
to go on changing the tune. Switching Evolve off leaves the band free to play its variations.

The incoming reading sets the length of a tempo change. For instance, when a 32-bar tune goes from 2× to 1×
at the top, a whole-pass tempo change takes 32 backing bars. The conductor divides the BPM difference equally
across the sixteenths, integrates the changing beat length to place notes and chord endings on the audio clock,
and sends the beat and delay times to Csound on that same grid. One entry in Evolve covers the entire transition.

## Checking it without hearing it

```
python3 tools/see.py "Mode Collapse, gypsy jazz" --bars 34                    # every part's notes, a line to a bar
python3 tools/hear.py "Mode Collapse, gypsy jazz" 60 out.wav --parts          # as sound, all together and each part, and how loud
EVERY=1 python3 -m pytest -n 6 tests/test_genres.py tests/test_brought.py      # what has to be so in any genre, with every tune (without EVERY: with some)
```

`hear.py` needs the Python that Csound's module is installed for: on Debian that is `/usr/bin/python3`.

Read all the notes once from beginning to end. Is the tune there? Which notes are against their chord, and on a beat? Does a line leap where a hand would
not? Is a silence silent? Then measure the sound. What was found that way in gypsy jazz:

- At 200 a minute an eighth lasts 0.15 seconds, and the fiddle's recordings take 0.05 to 0.16 to speak. Quick lines were a blur, though every note was right.
  That is what `quick` is for.
- In the first version the rhythm guitar was the loudest of all, at −21 LUFS, and the second guitar was hardly there, at −32. Now the fiddle has −23 or
  −24, the second guitar −24 or −25, and the rhythm guitar −28.

Whether it swings, or is any good, does not show there. Someone has to listen.

What the tests ask of any band, with any tune, so that you do not have to find it out from them:

- The first time through, the lead's own line has the whole tune up to where the band stops: in order, each note on its beat or half a beat early.
- A note's `vel` is 1.3 at most, and the lead stays on its instrument: from 55 to 88 for one that has no range of its own in `ambient/breaks.py`.
  A part's level on the page ends at 1, so for a soft lead turn the others down.
- The band has its lines on every scale that the page offers, those with gaps too, and nothing goes wrong with another genre's patterns.
- Where the band is silent, no chord and no bass note begins, and none rings on for more than two beats.
- The same dice give the same performance, and others another.

And one thing that they do not ask: `self.pull` is the page's control "The tune", how much of it is kept. In a band that never looks at it, that does nothing.

## What else it touches

- **An instrument that the synth does not have.** Take the nearest that it has, and say so. A harmonica stands in for the tango's bandoneon, and
  for the melodica in dub. In bossa nova a flute stands in for the singer, and a modelled snare drum hit very softly for the brushes (the recorded kit was played with sticks). In techno punk a guitar
  does, another one for the gang, an open hat in the reverb for the crash cymbal, and a kick drum tuned up for the toms.
  In New Orleans jazz a trumpet is there for the cornet, and the parade's bass drum is a small kit's kick, played slower.
- **The recorded drums** ("Jazz kit") are mixed for math rock: near, and bright. A band that was made with the modelled kit has a mix of its own for them, by the name of its pattern
  for the drums (`MIXED` in `ambient/samples.py`), or its hi-hat is 10 dB too loud. A drum that is `None` there stays modelled.
- **A voice that is new to a part** needs its level in `ambient/balance.json`. `/usr/bin/python3 tools/level_parts.py "Harmonica"` measures it.
  If the voice is new to the synth, `tools/level_notes.py` has to have measured it before that.
- **A drum that no kit has** (`TRAPS` in `ambient/conductor.py`) needs a name in `DRUMS` in `ambient/players.py` too, and one in `BY_CHANCE` in
  `ambient/compare.py` if chance is in its sound: performances play the bands as well.
- **Chance in a pattern** comes from `c.luck`. In a performance those are other dice (`Own` in `ambient/dice.py`), and `gauss` fails with them: take `triangular`.
  The `rng` that a band's `write` gets is Python's own, and has everything.
- **A voice that no part had yet** needs more. Its line in `ambient/sounds.py` has a trim that makes it as loud as others of its kind, and `PHRASE` says how
  loud a tune is on it. `MELODY_STEPS` in `ambient/conductor.py` says how long its notes are where no tune does, `ambient/evolve.py` how lively it is, and
  `melodyFx` in `web/page.js` how it looks. If it is there for one band, `FOR_BANDS` keeps it out of what Evolve and Surprise pick.
- **What is written down about all presets.** Their number is in `README.md` and in `tests/compose.cjs`, and that of the genres, with "as written", in
  `tests/page.cjs`. `python3 tests/test_compose.py` writes `tests/compose.json` again: only the new presets' lines may change, for every other preset has to play on as it did.

## Giving it to someone to listen to

`python3 tools/build.py` and `python3 -m http.server -d _site 8000`, and it is at `http://localhost:8000/#mode-collapse-tango` on your own computer. The page
cannot jump to a bar. The sound file that `hear.py` makes has the same timing, and anyone can jump about in it: give that too.

Give the link, two or three places to listen to, in seconds, and what you would like to know about them. Say what you have checked and what you could not.
If something is wrong, change that one thing and give both to compare. The first version is a draft.

The arrangement stays under the terms of the tune, and its credit goes with it: the page shows it. If no licence is stated for a tune, ask who
made it before you publish it in another genre. Until its file says under what `terms` it is, `add` leaves it out,
unless it says why it can be there without (`open`): Cedar Point Reel does, since Sage Ross decided on 2026-12-28 that it can, in the spirit of the folk process.
Whose it is stays with it.
