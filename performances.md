# Performances to compare

For experiments with music: several phrases played by the synth's musicians, with every decision that they made. Change one
thing in it, let the musicians answer or not, render both, and see which notes and which samples are not the same. Everything
is reproducible, and it all runs in the page, or in Python.

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary, compare, render, differing } from "https://modecollapse.ragesoss.com/perform-1.js";

const one = await perform(await preset("Solventless Hop"), { seed: 42 });  // 339 notes in 27 seconds
const other = await vary(one, { interventions: { decide: "melody:6.5:ornament", as: false } });

const { notes, sound } = await compare(one, other);
notes.changed;  // [{ id: "melody:6.5", how: ["slide-in", "pick"], bend: [1, null], by: ["slide-in", "tune"] }]
notes.because;  // { "melody:6.5": ["melody:6.5:ornament"] }
sound;          // [[2.415, 2.487]]: where it can be heard, in seconds

differing(await render(one), await render(other));
// { samples: 3456, first: 115920, last: 119375, sound: [[2.415, 2.487]] }: every other sample is the same
```

| `perform-1.js` has | which is |
| --- | --- |
| `perform(state, options)` | a performance of what a state plays (a preset's, or any that [`compose-1.js`](README.md#composition-from-your-own-page) gives) |
| `vary(performance, options)` | the performance with interventions in it |
| `compare(one, other)` | what is different between two, layer by layer, and why |
| `trace(performance, name)` | all there is about one thing in it, by its name; without a name, the whole of it by its layers |
| `render(performance, options)` | its sound, and the sound of its parts |
| `differing(one, other)` | which samples of two sounds are not the same |
| `version`, `renderer` | the versions of what plays, and of what makes the samples |
| `load()` | settles when the composer is there. It is the same one that `compose-1.js` uses |

`differing`, `version` and `renderer` are there at once; the others are functions that return promises. What makes no sense is
an `Error` that says why. Nothing that you give is changed.

| An option of `perform` | is | if left out |
| --- | --- | --- |
| `seed` | a number or a string: the dice | needed |
| `tune` | [a tune of your own](tunes.md), to be played instead of the state's | the state's |
| `key`, `musicians`, `range` | another key, other instruments, `{ melody: "Fiddle" }`, and the lowest and highest note of the melody: see [there](tunes.md#in-another-key-on-other-instruments) | the state's |
| `phrases` | how many phrases, 1 to 100: time after time through the tune | once through the tune; 4 where none is played |
| `parts` | who plays: any of `melody`, `pad` (the chords), `bass`, `pulse` (the rhythm), `drums`, `texture` (the atmosphere) | all that the state has |
| `fidelity`, `density` | how much of the tune the line keeps, and how many notes it has, 0 to 1: as for [`phrase`](README.md#composition-from-your-own-page) | the state's |
| `moves` | how likely each thing is that they do with a tune, one by one: see [there](#what-they-do-with-a-tune) | as the fidelity has it |
| `timing` | the clock, and how early, late, loud or soft each musician is: see [Time](#time) | all keep perfect time |
| `articulation` | the melody in strokes, with slides that can be heard, vibrato and strings that are stopped: see [Hands and strings](#hands-and-strings) | each note by itself |
| `recordings` | `false`: the synthesised instruments, which need no download | `true` |

## What a performance is

Plain JSON, and it is all there is: keep it, send it, compare it, render it, or go on from it another day.

| `performance.` | is |
| --- | --- |
| `composition` | what is played: `tune`, `credit`, `key`, `metre`, `tempo`; `beats`, the names of its beats; `bars`, `phrases` and `chords`; and `melody`, the tune as written |
| `decisions` | the musicians' choices: `{ id, part, what, beat, outcome, chance, from, odds, notes, gone }` each |
| `notes` | what they play: `{ id, part, voice, beat, beats, midi, frequency, chord, how, by, gain, start, timing }` each |
| `gestures` | what the strings do, where a line is played by string (the Dobro), or [what the hands do](#hands-and-strings): `{ id, string, at, until, notes, ended }` each |
| `events` | the single notes for [`notes-1.js`](README.md#single-notes-from-your-own-page) that make its sound, each with the `note` that it belongs to, or all its `notes`. When musicians [hear each other](ensemble.md), one can end sooner or later than it was `meant` to |
| `clock` | when each beat comes, in seconds, and the end |
| `timing` | if you asked for one: what [lies on each beat](#time) |
| `musicians`, `voices`, `duration` | who plays what, the recordings it needs, and its length in seconds |
| `provenance` | where it comes from: its `id`, the `parent`'s, the `composer`'s version, `seed`, `state`, `options`, and all `interventions` |

A note is meant to be at `beat` and sounds at `start`, in seconds; `timing` is what lies between the two, such as
`{ swing: 0.0375 }`. `how` it is played and what put it there, `by`, are as for [`phrase`](README.md#composition-from-your-own-page).

A decision has an `outcome`: `false`, `true`, or what was chosen. `chance` is how likely it was not to come out `false`; `from` is
what there was to choose from, and `odds` how likely each was. `notes` came of it, and it took away those that are `gone`. The
melody's are: `substitute`, `anticipate`, `passing`, `octave`, `fill`, `free` (a bar that leaves the tune), `approach` and `lick`
(a run into the note that a phrase lands on, or on it), `ornament`, `density` with `more` and `thin` (how many notes a phrase
is to have), `slide` and `slide-in`. The others have theirs, such as the bass's `walk-up` and the drums' `ghost`; and where a preset
has no chart the musicians choose the chords, `chord:16:choice`.

A gesture is one pick and all that comes of it until the string is still: a pick can sound several `notes`, those that are slid
to, hammered on or pulled off. `ended` is `rang out`, `damped`, or the note that took the string.

**Everything has a name, and keeps it.** `melody:6.5` is the note that the melody has at beat 6.5 of the tune, `chord:32` the chord
that comes at beat 32, `bar:16` and `phrase:16` the bar and the phrase that begin at 16. The second time through the tune, and
in a copy, it is `melody:6.5@2`. A decision is named after what it is about, `melody:6.5:ornament`. A name stays with its thing
wherever that goes: with a bar put in before it, `melody:24` is still the same note, four beats later.

**Every decision has dice of its own**, thrown from the seed and its name. So what is decided in one place never changes the
dice of another.

## Interventions

`vary(performance, { interventions, propagate })` does them one after another. `interventions` is one or an array:

| Intervention | does |
| --- | --- |
| `{ change: "melody:24", midi: 62 }` | another pitch for a note; or another `beat`, `beats` (its length), `gain`, or `how`: `pick`, `slide-in` (with a `bend` of so many half steps), `slide`, `hammer`, `pull` |
| `{ change: "melody:24", late: 0.03 }` | a note comes that much later than meant, in seconds; below 0, sooner. With `missed: true` it does not sound |
| `{ omit: "melody:24" }` | leaves a note out |
| `{ insert: { part: "melody", midi: 62, beat: 24.5, beats: 0.5 } }` | puts a note in. What you do not say, it has from the note before it |
| `{ change: "chord:32", to: "Dm" }` | another chord. With `beat: 31` it comes sooner, with or without another chord |
| `{ omit: "chord:32" }` | the chord before goes on instead |
| `{ insert: { chord: "G7", beat: 34, beats: 2 } }` | puts a chord in |
| `{ repeat: "bar:16", times: 1 }` | plays a beat, a bar or a phrase again |
| `{ omit: "bar:16" }` | leaves a beat, a bar or a phrase out |
| `{ insert: "phrase:0", at: 32 }` | puts in a copy of a beat, a bar or a phrase |
| `{ insert: { beats: 2 }, at: 32 }` | holds: beats on which nothing new begins |
| `{ change: "phrase:48", to: "phrase:0" }` | another ending: a copy of one phrase, bar or beat in the place of another |
| `{ change: "melody", voice: "Fiddle" }` | a part on another instrument |
| `{ decide: "melody:6.5:ornament", as: "hammer" }` | a decision comes out as you say: `false`, `true`, or one of its `from`. With a `seed` instead of `as`, it is thrown for again |
| `{ branch: 32, seed: 7 }` | from beat 32 on everything is thrown for again; before it nothing changes |
| `{ moves: { fill: 1 } }` | [other chances](#what-they-do-with-a-tune) for what they do with the tune, and the same dice. What it does not name stays as it was; `null` takes something back |
| `{ timing: { tempo: 120 } }` | another [timing](#time) for the same notes; `null` in the same way |
| `{ articulation: { vibrato: 0.2 } }` | the same notes [played otherwise](#hands-and-strings); `null` in the same way |
| `{ change: "melody:24", string: 2 }` | the same note on another string; and more that [a hand can do](#hands-and-strings) with one note |

A place is a number of beats from the start, or a beat's name, `"17.5@2"`.

A phrase of a tune names the note that it lands on, its `arrival`, and those that lead there, its `approach`. So
`{ change: one.composition.phrases[0].arrival, midi: 67 }` lands somewhere else after the same approach.

**An intervention is an edit**: it does what it says and nothing else. A changed chord changes what the chords and the bass play over
it, and not the melody. A decision changes the notes that it is about, and no other decision, but for those that come up only with
it or only without it.

**With `propagate: true` the musicians answer it.** They play it all again with the same dice, knowing what was done: a changed note
of the tune can be varied otherwise, a line that follows no tune goes along with another chord, and where a preset has no chart the
chords after a changed one are chosen anew. What does not hang on it comes out as before. What was edited by hand stays, unless
they play something else there now. It can be said for one intervention alone: `{ change: "chord:32", to: "Dm", propagate: true }`.

A chord changed under the same melody, alone and answered:

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary, compare, trace } from "https://modecollapse.ragesoss.com/perform-1.js";

const one = await perform(await preset("Bluegrass"), { seed: 1 });  // it has a chart, and no tune
const chord = { change: "chord:8", to: "E7" };
const alone = await vary(one, { interventions: chord });
const answered = await vary(one, { interventions: chord, propagate: true });

const parts = (found) => new Set(found.notes.changed.map((n) => n.id.split(":")[0]));
parts(await compare(one, alone));     // bass, pad, pulse
parts(await compare(one, answered));  // and melody

const note = answered.notes.find((n) => n.part === "melody" && n.beat >= 8);
await trace(answered, note.id);  // where it is composed, what was decided about it, how it is played, the pick, the sound
```

Two musicians who play the same opening and then part ways:

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary, compare } from "https://modecollapse.ragesoss.com/perform-1.js";

const one = await perform(await preset("Solventless Hop"), { seed: 42 });
for (const seed of [7, 8, 9]) {
  const other = await vary(one, { interventions: { branch: 32, seed } });
  const { first } = await compare(one, other);
  // Each decides for itself from beat 32 on, one.clock[32]: 12 seconds. But the one with seed 7 can only be
  // told from the first at first.start, 13.35 seconds: { start: 13.35, events: ["melody:35.5"] }
}
```

## What they do with a tune

Below fidelity 1 the musicians play with a tune, and each thing that they do with it is a decision. `moves` gives any of them a chance
of its own, each time that it can be made, in place of the one that comes of the fidelity. With `fidelity: 1` all the rest is as
written: that is one mechanism by itself.

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary, compare } from "https://modecollapse.ragesoss.com/perform-1.js";

const state = await preset("Mode Collapse");
const play = (moves) => perform(state, { seed: 1, fidelity: 1, moves });
const written = await play({});                          // 86 notes of melody, as the tune has them
const filled = await play({ fill: 1 });                  // 192: every held note is filled
const slid = await play({ ornament: { "slide-in": 0.3 } });    // 17 of its notes are slid into
const slid6 = await play({ ornament: { "slide-in": 0.6 } });   // 46: the same 17, and others
const led = await play({ approach: { chromatic: 1 } });  // each phrase lands from below, by half steps

(await compare(written, led)).first;  // { start: 4, events: ["melody:10", "melody:11.5:approach:0"] }
```

`{ fill: 0.5 }` is the chance that a note is filled at all. `{ fill: { run: 0.4, roll: 0.1 } }` is that of some kinds, together 1 at
most. What you do not name, a move or a kind, stays as likely as it was. The dice are the same at any chance, so what is done at 0.3 is
done at 0.6 as well.

| `moves.` | is | each time that |
| --- | --- | --- |
| `substitute` | another note of its chord | a note is on a strong beat, 1 or 3 of four, 1 of three |
| `passing` | another note, between its neighbours | a note is on none |
| `anticipate` | an eighth early, tied over the beat | a note is on a strong beat |
| `fill` | in eighths, `arpeggio`, `run` or `neighbour`, or in triplets, `roll` (the Banjo and the Dobro, in four) | a note lasts a beat or more |
| `ornament` | `slide-in`, `hammer`, `pull`, `double` or `triplet`, where the instrument can | a picked note lasts half a beat or more |
| `octave` | the first half of a phrase an octave higher or lower | a phrase begins, and there is room |
| `approach` | three eighths that lead into it, from `above`, from `below`, or `chromatic` | a phrase lands |
| `lick` | a run on the note that it lands on | a phrase lands on the home note over its major chord, for two beats or more, in four |
| `free` | a bar of the band's that leaves the tune | a phrase does not land in that bar |
| `slide`, `slide-in` | the hand's way from note to note | a line of their own is played on a string, with no tune or in a bar that leaves it |
| `walk-up`, `rest` | the bass walks to the next chord; it leaves a note out | it plays `Walk-ups`; it plays `Funk` |
| `ghost` | a soft hat | the drums' hat has nothing |
| `play`, `glint` | a note of the pulse | it plays `Arp` or `Arp 16ths`; it plays `Glints` |

The note on which a phrase lands and the two before it are never substituted or passing, and it comes early only at a fidelity of 0.6 or
less. The first note of a phrase is not substituted above 0.3. At fidelity 0 there is no tune to do anything with. How likely each was,
and what there was to choose from, its decision says: `chance`, `from`, `odds`.

How many notes a phrase has is no move but the `density`. For one phrase, and at any fidelity, it can be told:
`{ decide: "melody:0:density", as: 5 }` leaves the five that carry it.

How much of the tune is left when they have played with it, in its rhythm, its contour and so on, says `likeness`; and `alter` disturbs
these in the tune itself, before anyone plays it: [tunes.md](tunes.md#some-of-it-kept-some-disturbed).

## Time

Unless you ask for more, everyone keeps perfect time but for the swing. A `timing` gives them a clock that changes, and each a
way of their own with it. It never changes which notes are played, or on which string.

Someone who is always late, and someone who is slowing down:

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform } from "https://modecollapse.ragesoss.com/perform-1.js";

const state = await preset("Solventless Hop");
const play = (melody) => perform(state, { seed: 42, timing: { musicians: { melody } } });
const late = await play({ behind: 0.04 });                   // always 40 ms behind the beat
const slowing = await play({ pace: [[0, 1], [32, 0.97]] });  // a tempo of its own: by beat 32, 97% of the others'

const start = new Map(slowing.notes.map((n) => [n.id, n.start]));
const alike = late.notes.filter((n) => n.part === "melody" && Math.abs(n.start - start.get(n.id)) < 0.02);
[alike[0].beat, alike.at(-1).beat];  // [11, 18]: from beat 11 to 18 each note of one is within 20 ms of the other's
start.get("melody:32") - 12;         // and at beat 32 one is still 0.04 seconds late, the other 0.1837
```

The clock that all go by:

| `timing.` | is |
| --- | --- |
| `tempo` | beats a minute, as `composition.tempo`: a number, or a curve |
| `pace` | a share of the tempo: 0.9 is a tenth slower. A number, or a curve |
| `phrases` | `{ slowing: 0.1, over: 4 }`: each phrase slows down by a tenth over its last 4 beats (below 0, it speeds up). `{ arch: 0.1 }`: each begins and ends a tenth slower than its middle. Or both |
| `rubato` | the tempo wanders by itself. `0.05`: mostly by less than 5%. Or `{ amount: 0.05, beats: 4 }`: with fewer `beats` it changes sooner |
| `pauses` | `[{ before: 32, seconds: 0.5 }]`: it stands still before a beat. With `held: true` what ends there is held until it goes on |
| `clock` | in place of all these but `pauses`: when each beat comes, in seconds, such as the beats of a recording. After the last one the tempo stays |
| `swing` | 0 to 1, in place of the state's |
| `musicians` | how each goes by the clock, by the name of the part, or `all` of them |
| `seed` | dice for all that is thrown for in the timing. Left out: the performance's |

A curve is a list of points, `[beat, number]`. Between two of them it changes evenly, and with two at one beat it jumps:
`tempo: [[0, 100], [16, 100], [32, 80], [32, 120]]` keeps time for 16 beats, slows down for 16, and is then at once fast.

A musician:

| `timing.musicians.melody.` | is |
| --- | --- |
| `behind` | how late it is, in seconds; below 0 it is ahead. A number, or a curve |
| `pace` | a clock of its own: its tempo as a share of the common one. A number, or a curve. As late as it gets, it stays |
| `drift` | it wanders ahead and behind. `0.01`: mostly by less than 10 ms. Or `{ seconds: 0.01, beats: 4 }`: with fewer `beats` it changes sooner |
| `jitter` | every attack is a little early or late by itself. `0.005`: mostly by less than 5 ms |
| `swing` | its own |
| `beat`, `bar` | how late each equal part of a beat, or of a bar, is. `beat: [0, 0.02]`: all in the second half of a beat comes 20 ms later |
| `hesitate` | it hesitates before an attack, and catches up. `0.02`: before one in fifty. Or `{ chance: 0.02, seconds: 0.2, recover: 2 }`: for how long (or from how long to how long, `[0.1, 0.3]`), and in how many beats it has caught up; with `recover: false` it stays late |
| `miss` | it misses an attack. `0.02`: one in fifty. Or `{ chance: 0.02, beats: 2 }`: with all that come less than 2 beats after it |
| `level` | how much louder it plays, in dB. A number, or a curve |
| `swell` | each phrase is softer at its beginning and end than in its middle, by so many dB |
| `accents` | how much louder each equal part of a bar is, in dB |
| `touch` | every attack is a little louder or softer by itself, in dB |

An attack is all that a musician plays at one moment: a note, or a chord. "Mostly" is two times out of three: what is thrown for is
normally distributed, up to three times as much. What wanders does so like a random walk that is drawn back to where it should be: what
it is at one beat says a third as much about the beat that is `beats` later.

What comes of it is said for each note. `beat` is where it is meant to be, `start` when it sounds, and `timing` is all that lies
between the clock and that, in seconds: `{ swing: 0.0375, behind: 0.04, jitter: -0.0031 }`, by the names above; `asked` for what you
changed by hand, and `wait` where it has to wait for the note before it, or for the beginning. Its `dynamics`, in dB, make it louder
or softer than its `gain`. A note that was missed has `missed: true` and no sound.

`clock` is when each beat comes, and `musicians.melody.clock` when that musician has it: with `pace`, `behind` and `drift`, but without
what belongs to single notes. The performance's `timing` has what these come from, beat by beat, each as `[at its beginning, at its
end]`; that is what an edit of the form takes along. Hesitations and missed attacks are decisions like any other, `melody:16:hesitate`,
whose outcome is a number of seconds, and `melody:16:miss`.

- Nothing sounds before 0. To give those who are ahead room at the beginning, start with a pause: `{ before: 0, seconds: 0.5 }`.
- As an edit, a bar that is played again has the same small errors again. With `propagate: true` it has its own.

## Hands and strings

Unless you ask for more, each note of the melody is a single note of the synth. An `articulation` has it played in strokes: one
pick, bow or breath, and all that comes of it until it is still, is one single note, whose pitch, loudness and brightness change as it
sounds. Which notes are played, and when, stays the same.

Pairs of performances for a listener to tell apart:

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary, compare, render } from "https://modecollapse.ragesoss.com/perform-1.js";

const state = await preset("Big Sciota");
state.melody.style = "Phrases";  // not the tune, but a line of the player's own over its chords, with more slides in it
const one = await perform(state, { seed: 5, phrases: 4, articulation: {} });
const played = (...interventions) => vary(one, { interventions });

// One pick, two notes
one.gestures.find((g) => g.id === "melody:56");
// { id: "melody:56", by: "pick", string: 3, at: 33.6, until: 34.665, ended: "melody:57.75", place: 8.844,
//   moves: [{ leaves: 34.037, arrives: 34.2, from: 8.844, to: 10.883, path: "smooth" }],
//   notes: [{ id: "melody:56", at: 33.6, fret: 9 }, { id: "melody:57", at: 34.2, fret: 11, how: "slide" }], ... }

// Slides from one pitch to another, at the same moments, by different ways
const early = await played({ change: "melody:57", slide: { leaves: -0.2, path: "early" } });
const late = await played({ change: "melody:57", slide: { leaves: -0.2, path: "late" } });
(await compare(early, late)).first;  // { start: 33.997, events: ["melody:56"] }: until then every sample is the same

// An old string that gets louder, or the same string picked again
const louder = await played({ change: "melody:50", level: [[0.7, 0], [0.72, 6]] });
const again = await played({ change: "melody:50", again: 0.7 });

// The same, while another string sounds 10 cents higher
const beside = { insert: { part: "melody", midi: 62, beat: 50, beats: 4, string: 2, off: 10, rings: 2 } };
const masked = await played(beside, { change: "melody:50", again: 0.7 });

// One note on two strings: open on the first it rings on, stopped on the second it ends when the bar leaves
const second = await played({ change: "melody:50", string: 2 });
// ... and with a sound in which one string is not like another (below)
const voices = { Dobro: "Dobro (string)" };
const sounds = [await render(one, { voices }), await render(second, { voices })];

// One note, picked near the middle of its string. In the recordings there is nothing to hear of that
const middle = await played({ change: "melody:50", pick: 0.4 });
(await compare(one, middle)).sound;              // []
(await compare(one, middle, { voices })).first;  // { start: 30, events: ["melody:50"] }
```

All of it is optional:

| `articulation.` | is | if left out |
| --- | --- | --- |
| `slide` | how the hand goes to a note that is slid to: `{ leaves, arrives, speed, path }` | it arrives as that note is to come, at 12.5 half steps a second |
| `slideIn` | the same for a note that is slid into from its `bend` below | it leaves with the pick, as fast |
| `hammer` | `{ takes: 0.01, adds: 0 }`: in how many seconds a hammer-on or a pull-off is at its pitch, and how much of a pick it adds, 0.2 being a fifth. A number alone is what it adds | as it says here |
| `vibrato` | `{ depth: 0.2, rate: 5.5, from: 0.15, over: 0.15, least: 0.4 }`: how many half steps to each side, how often a second, how many seconds after the note's beginning and growing for how long; for notes that are written for `least` seconds or more. A number alone is its depth | none |
| `off` | how far off the hand lands, in cents: mostly by less than this | 0 |
| `strings` | the open strings, the highest first, as midi numbers: `[61.9, 59, 55, 50, 47, 43]` is a Dobro whose first string is 10 cents flat | as the instrument is tuned |
| `reach` | how many frets apart the hand can hold. What it stopped farther away is still when it leaves | 0 for the Dobro's bar, 4 for fingers |
| `ring` | for how many seconds a string rings | 4 on the Dobro; on others as long as their sound |
| `damp` | in how many seconds a string is still under the hand | 0.04 |
| `pick` | where a string is picked, as a share of all of it from the bridge: 0.1 is near the bridge, 0.5 the middle. Only `Dobro (string)` lets you hear it | as in the recordings of the Dobro, 0.15 |
| `seed` | dice for all that is thrown for in it | the performance's |

`leaves` and `arrives` are in seconds from when the note is to come; before it they are below 0. If only one of them is given, the
other comes of the `speed`, but half of the note before is always heard. The `path` is `even`, `smooth` (it sets off and settles
gently), `early` or `late` (most of the way at once, or at the end), or a list of points, `[share of the time, share of the way]`:
`[[0, 0], [0.6, 1.1], [1, 1]]` goes too far and comes back. `leaves`, `arrives`, `speed`, `pick` and the vibrato's `depth`, `rate`,
`from` and `over` can be `[least, most]`: each note has its own, from dice of its own.

What can be asked of one note, as in `{ change: "melody:50", vibrato: 0.3 }`, or as it is put in:

| Of one note | is |
| --- | --- |
| `slide`, `vibrato` | as above, for this note |
| `off` | how far off its place the hand is, in cents: a number, or a curve |
| `level` | how much louder it is, in dB: a number, or a curve |
| `brightness` | 0 to 1; 0.5 is as recorded. A number, or a curve |
| `again` | it is picked again so many seconds after its beginning: a number, or a list |
| `string` | its string; 1 is the highest |
| `rings` | for how many seconds it rings, wherever the hand goes, unless its string is picked again |
| `damp` | in how many seconds it is still after that |
| `pick` | where its string is picked; for a note that is slid to or hammered on there is no pick to place |

A curve is a list of points, `[seconds from the note's beginning, number]`. `null` is as if you had not asked. What you asked of one
note stays when the `articulation` is changed.

`string`, `rings`, `damp` and `pick` are for what is played by string: `Dobro`, `Acoustic guitar`, `Nylon guitar`, `Electric guitar`, `Guitar`,
`Banjo` and `Mandolin`. A voice that is held, such as `Fiddle`, `Harmonica` or `Flute`, plays one note at a time, each as loud as it is meant to
be; on a string only the pick is loud or soft, and what is slid to is as loud as what is left of it. What is struck and rings, such
as `Vibes` or `Harp`, is played as without an articulation.

Three things are kept apart. `notes` are what is meant. `gestures` are what the hands do: what set a string going (`by`: a `pick`,
or a `hammer` or `pull` that adds something), when, on which `string`, what that sounds when it is `open`, in hertz, and where it was
picked (`pick`), if you asked for that; the hand's `place`, in half steps above the open string, its `moves`, its `vibrato`; until when it sounds, what `ended` it, and in how many
seconds it was stopped (`damp`). `events` are what sounds: one for each gesture, by the same name, with curves for `notes-1.js` and
with the `notes` that it sounds.

**What of an instrument is in the sound, and what is not:**

| | Recorded voices | Synthesised voices | `Dobro (string)` |
| --- | --- | --- | --- |
| Pitch | goes where the hand goes, sample by sample, on top of what is in the recording. The Dobro's notes begin some 3 cents sharp and are then mostly within 2.5; the fiddle's have a vibrato of about 20; low notes of the harmonica come up from as much as 50 below in their first 0.1 seconds | goes there in steps of 128 samples. But `Dobro (model)` slides into each pick from a half step below, in 0.09 seconds, and has 7 cents of vibrato from 0.3 seconds on. The models of the fiddle and the harmonica, `Flute`, `Voice` and most leads have such habits too, and the performance does not know of them | goes there in steps of 128 samples, and has no habits |
| Partials | those of one real pick, at the nearest of the recorded pitches (22 for the Dobro). In a slide all of it goes along, like a tape that is sped up: how fast they fade, and the noise of the pick | a model's. Those of the plucked strings fade each at its own rate | up to 48, each as loud as the place of the pick and the body make it. Each fades in its own time, fast at first and then slower, the high ones first, and beats a little: a string swings in two directions |
| How long it lasts | as long as the recording, which can be over before its gesture is: 6 seconds for the Dobro's lowest notes, 4.6 at the D of its first string, 1.6 to 3 from A above that | the plucked ones fade to nothing by themselves, high notes sooner | as its string does. A string that is stopped higher dies sooner |
| Body | goes along as well: right for a half step or two, and less so for more | stays where it is | stays where it is, and knocks at every pick |
| Stiffness of the string | as recorded | none: the partials are exact multiples | that of each string, higher partials being sharper |
| Which string, and where it is picked | not heard. The string counts for what ends what | the same | heard |
| How hard it is picked | louder, not brighter | the same | the same |
| Damping | the whole sound goes to nothing on a straight line | the same | the same |
| Two strings at once | each is there by itself, and they add up: they beat, but do not drive each other | the same | the same |
| Not there at all | the noise of bar, fingers and pick on the string, buzzing, what the bar does to other strings that it slides over, strings that sound along | the same | the same; also that a hard pick is sharp at first, and the faint partials at exact multiples that come of a string's changing tension |

And in how it is played: a vibrato shakes only the string of its note, a slide stills what was stopped on other strings and does not
take it along, frets are where the scale needs them, and only the melody is played like this.

**A voice that has strings.** `Dobro (string)` is made of what the recordings of the Dobro say about its six strings and its body
(`tools/measure_strings.py` measures it, `tools/strings.json` is what it found). Any performance can be rendered with it, instead of
any voice, and so can single notes (`string`, `open` and `pick`: README.md). The same D, 293.7 Hz, on four of its strings:

| | its tenth partial is sharp by | above 2 kHz it loses in the first second | its third and fourth partials, against the first |
| --- | --- | --- | --- |
| first string, open | 4 cents | 17 dB | +9 and +2 dB |
| second, at fret 3 | 11 | 24 | +8 and −1 |
| third, at fret 7 | 5 | 31 | +5 and −10 |
| fourth, at fret 12 | 13 | 49 | −5 and −8 |

How near it is: beside the 22 recorded notes, its partials are off by 3 dB at the median after 0.1 seconds, by 5 after 0.6 and by 6
after 1.5 and after 3. In a real string they differ more from each other, and each loses its own amount. In particular the first partial
of the lowest string dies much faster on the real instrument, where the body takes it (below 120 Hz). The first string was recorded all
the way up; what the others do beyond their third fret follows from the physics here, not from a recording. Nor was the voice made to
sound beautiful: the recorded `Dobro` does.

To measure pitch without anyone's habits, this is the voice for it: every partial is within 0.2 cents of where a stiff string has it.
If you want exact multiples instead, `render(one, { voices: { Dobro: "Acoustic guitar (model)" } })` is within 1 cent of what the
performance says.

## What is different, and why

| `compare(one, other).` | is |
| --- | --- |
| `same` | whether nothing is different |
| `first` | the first moment that can sound different: `{ start, events }`. In 490 pairs made at random the first sample that was different came 0 to 0.06 seconds later |
| `sound` | the stretches of time, `[from, to]` in seconds, in which something sounds that the other does not have. Outside of them the samples are the same. Of two single notes that begin alike, whatever they are called, it is what comes after they part |
| `composition`, `decisions`, `notes`, `gestures`, `events` | layer by layer the names of what is `added` and what is `gone`, and what is `changed`: `{ id, midi: [60, 62] }`, the first and the other. For musicians who [heard each other](ensemble.md) also `reactions` |
| `notes.because` | what each note that is not the same hangs on: `asked`, `timing`, `articulation`, `musicians` (what those go by who hear each other), or the name of a decision, a chord, a beat or a phrase, `branch:32`, of a [reaction](ensemble.md#what-comes-of-it), or the note beside it |
| `moved` | what is the same but comes later or sooner: `[{ from: "20", beats: -4, seconds: -1.5 }]` |

What can be heard depends on the voices. If you render both with others, say so here too: `compare(one, other, { voices })`.

A place is compared by its name. So with `bar:16` left out, its notes are gone and all others are the same, though they come 1.5
seconds sooner.

## Its sound

| An option of `render` | is | if left out |
| --- | --- | --- |
| `stems` | `true`: every part by itself. Or which parts go together: `{ lead: "melody", band: ["pad", "bass"] }` | none |
| `voices` | other voices to play the same notes with: `{ Banjo: "Banjo (model)" }`, or `{ Dobro: "Dobro (string)" }` to hear [which string it is](#hands-and-strings) | the performance's |
| `sampleRate`, `duration` | as for `render` of [`notes-1.js`](README.md#single-notes-from-your-own-page) | 48000; until the last note has ended |

It gives `{ mix, stems, sampleRate, duration, renderer }`: the sounds are `AudioBuffer`s, of one length. The mix is always its
parts' sounds added up, whether you ask for them or not.

`differing(one, other)` takes two of these, or two `AudioBuffer`s, and gives `{ samples, first, last, sound }`: how many samples are
not the same, which is the first and which the last, and the stretches in seconds.

To play a performance on your page's own clock, give its events to `notes-1.js`:
`synth.note(one.events.map((e) => ({ ...e, start: start + e.start })))`.

## From Python

The same calls have the same answers in Python, 3.10 or later, from a copy of this repository and with nothing to install:

```python
from ambient.perform import perform, vary, compare, trace
from ambient.state import MOODS

one = perform(MOODS["Solventless Hop"], seed=42)
other = vary(one, interventions={"change": "melody:24", "midi": 62})
compare(one, other)["notes"]["changed"]
# [{'id': 'melody:24', 'midi': [60, 62], 'frequency': [261.625565, 294.328761]}]
```

Its sound needs NumPy and the program `csound`, version 6.18 (in Debian and Ubuntu the package `csound`), and is made about 100 times
as fast as it plays:

```python
from ambient.offline import render, write

sound = render(one, stems=True)  # {'mix': samples x 2, 'stems': {'melody': ..., 'pad': ..., 'bass': ...}, 'sample_rate': 48000, ...}
write("mix.wav", sound["mix"])
```

Or from a command line, for a performance kept as a file: `python3 -m ambient.offline performance.json folder --stems`. What musicians who
hear each other play can be [heard step by step](ensemble.md#hearing-what-they-play), while they play it.

The recorded instruments are the same samples as in the browser (or, where a curve bends them, within 0.000000002). The synthesised
ones are the same notes at the same moments, but some of their oscillators are a few thousandths of a hertz off: up to 0.007 of
difference in a sample, so compare a sound from Python with another from Python.

## What is simple in it

- The musicians do not hear each other: no one waits for who is late, or slows down with who slows down. In [an ensemble](ensemble.md) they do.
- When a hesitation leaves no time for the notes that come next, they follow 20 ms apart until it is caught up with.
- Without an `articulation` a slide, a hammer-on or a pull-off is a new single note that takes the place of the one before, with the
  sound of a pick, and what lies between the two pitches is not heard; a note that is slid into has a short note before it; and only
  the Dobro is played by string.
- Which string a note is on is chosen by a simple rule: the nearest to where the hand is.
- What is simple in how the hands play is said [there](#hands-and-strings).

## Before you use it

- `perform` has dice of their own for all decisions, so with the same seed it plays something else than `phrase` does, by the same
  rules.
- To undo an intervention, go back to the performance that it was made from.
- When the composer changes, so does `version`, and the same seed can play something else. A performance is kept as it was: it can be
  compared, rendered and edited by hand with any version. But only the version that played it can ask its musicians again (`decide`,
  `branch`, a chord, `propagate`).
- The same events are the same samples, in any browser (tried in Chromium and WebKit).
- The first call downloads about 6.5 MB (compressed), as for `compose-1.js`. After that the 27 seconds above are played in about
  0.08 seconds. An intervention takes 0.05 to 0.15, comparing 0.03, and the sound about 0.6; the first sound, one or two seconds.
- That performance is 200 kB of JSON. One can have up to 4,096 beats.
- `composition.credit` says whose tune or chords it plays, under what terms. It goes for whatever is made from it: say it where that
  is heard.
- The address stays as it is. If a later version ever has to work differently, it will be `perform-2.js`.
