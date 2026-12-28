# Tunes of your own

The synth's musicians can play any tune that you give them: a melody, chords, or both, as plain JSON. They play it by the rules by
which they play the tunes that are here, and what comes of it is a [performance](performances.md) like any other: to change, to
compare, and to render.

```js
import { preset } from "https://modecollapse.ragesoss.com/compose-1.js";
import { inspect } from "https://modecollapse.ragesoss.com/tunes-1.js";
import { perform, render } from "https://modecollapse.ragesoss.com/perform-1.js";

const tune = {
  name: "Amazing Grace", credit: "New Britain, traditional; public domain",
  key: "G", metre: 3, tempo: 84,
  chords: `G | G | C | G | G | G | D | D
           G | G | C | G | G | D | G | G`,
  notes: [  // [beat, beats, midi]: from which beat on, how long, and its pitch. Before beat 0 is a pickup
    [-1, 1, 62], [0, 2, 67], [2, 0.5, 71], [2.5, 0.5, 67], [3, 2, 71], [5, 1, 69], [6, 2, 67], [8, 1, 64], [9, 2, 62], [11, 1, 62],
    [12, 2, 67], [14, 0.5, 71], [14.5, 0.5, 67], [15, 2, 71], [17, 1, 69], [18, 5, 74], [23, 1, 71],
    [24, 2, 74], [26, 0.5, 71], [26.5, 0.5, 67], [27, 2, 71], [29, 1, 69], [30, 2, 67], [32, 1, 64], [33, 2, 62], [35, 1, 62],
    [36, 2, 67], [38, 0.5, 71], [38.5, 0.5, 67], [39, 2, 71], [41, 1, 69], [42, 5, 67],
  ],
};

const form = await inspect(tune);  // what the musicians take it for
form.phrases.map((p) => [p.beat, p.beats, p.repeats, p.arrival]);  // [[0, 12, null, 9], [12, 12, null, 18], [24, 12, 0, 33], [36, 12, null, 42]]
form.found;                                                        // ["bars", "parts", "phrases", "arrivals"]: this they were not told

const band = await preset("Mode Collapse");  // who plays, and how they accompany
const one = await perform(band, { seed: 1, tune });
const sound = await render(one);
```

`tunes-1.js` has `inspect(tune)`, which says what they take it for; `alter(tune, options)` and `likeness(tune, other)`, which
[disturb some of its properties, and measure them](#some-of-it-kept-some-disturbed); and `version` and `load()`, as in
[`perform-1.js`](performances.md).

## What a tune says

| `tune.` | is | if left out |
| --- | --- | --- |
| `key` | `"G"`, `"Bb"`; or with its scale, `"Am"`, `"D dorian"` | needed |
| `notes` | the melody: `[beat, beats, midi]` each, or `{ beat, beats, midi, how, bend, id }` | there have to be chords, and the musicians make up a line over them |
| `chords` | a chart, `"G \| C / D / \| G"`, or `{ beat, beats, name }` each | [found](#a-melody-alone-or-chords-alone) for the melody |
| `metre` | 4 or 3: beats to a bar, and which patterns the band plays | 4 |
| `tempo` | the tune's beats a minute, 20 to 600 | as the state has it |
| `bars` | how many it has; or, if they are not all alike, the beats of each, `[4, 4, 2, 4]` | as many as it needs |
| `phrases` | the bars of each, `[4, 4, 6]`; or `{ beat, arrival, repeats }` each | four bars each; what is left of a part goes to its last |
| `parts` | the bars of each, `[8, 8]`; or `{ beat, name }` each | it is one part |
| `sections`, `form` | instead of the last three, `notes` and `chords`: [sections](#sections-and-endings), and in which order they are played | |
| `scale` | `lydian`, `major`, `mixolydian`, `dorian`, `minor`, `phrygian`, `locrian`, `major_pentatonic`, `minor_pentatonic`, `whole_tone`, `hirajoshi`, `chromatic`; or its notes in half steps above the key, `[0, 2, 4, 5, 7, 9, 10]` | what the key says, or `major` |
| `tuning` | how the scale is tuned: `just` or `equal` | the state's |
| `swing` | 0 to 1 | the state's |
| `in_two` | whether it is felt in two, as reels are: the band plays two of its bars as one | so it is if it is in four and faster than 150 |
| `name`, `credit` | what it is and whose, in words; a credit can also be `{ text, terms, url }` | `null` |

What makes no sense is an `Error` that says why. What [`tune(state)`](README.md#composition-from-your-own-page) gives for one of the
synth's own tunes is one too: change it, and hand it back. If you do not change it, they play what they play without it.

**Beats count from the first bar**, from 0. A melody can begin before that with a pickup, of a bar at most. Then the performance begins
there too, with the melody alone. When another time through follows, the pickup leads into it, and what the last bar has there gives way.

**Of notes that begin together** the highest is the melody's, and the others go along with it (`how: "double"`). `how` is `pick`, `slide-in`
(from `bend` half steps below), `slide`, `hammer` or `pull`. A note that does not say its `beats` lasts until the next one.

**In a chart** `|` is a bar line, and so is a new line. The signs in a bar share it evenly, and two in a bar of three have two beats and
one. `/` is the chord that goes on, and `%` the bar before again. A chord can be named as `C`, `Cm`, `C7`, `Cmaj7`, `Cm7`, `C6`, `Cm6`,
`C9`, `Cadd9`, `Csus2`, `Csus4`, `C7sus4`, `Cdim`, `Cdim7`, `Cm7b5`, `Caug`, `C5`, and in some other ways that are common, and it is these
notes and no more. `C/E` has the E in the bass. Any other chord is `{ beat, beats, pitches }`: its notes from 0 (C) to 11 (B), the
bass first. Chords begin on a beat or half way to the next.

**A bar can have any length** from 1 to 16 beats, and a phrase any number of bars. The band's pattern begins again after a bar that is
shorter or longer than the others and, in two, with each phrase. A bar that is longer than the pattern begins it again too.

**A phrase lands on its `arrival`**, the beat of a note. If you do not say which, it is the longest note that is heard in the phrase's last
bar. `repeats` is the earlier phrase that it plays again, by its number: left out, it is found (three quarters of its notes the same), and `null` is
none. Around the arrival the musicians vary the least, and a phrase that is played again they vary more.

## Sections and endings

```js
import { inspect } from "https://modecollapse.ragesoss.com/tunes-1.js";

const tune = {
  key: "D", tempo: 200, form: "AAB",
  sections: {
    A: {
      chords: "D | G | D",
      notes: [[-1, 1, 57], [0, 1, 62], [1, 1, 66], [2, 2, 69], [4, 1, 67], [5, 1, 71], [6, 2, 67], [8, 1, 69], [9, 1, 66], [10, 2, 62]],
      endings: [
        { chords: "A", notes: [[0, 1, 64], [1, 1, 61], [2, 1, 64]] },
        { chords: "D", notes: [[0, 4, 62]] },
      ],
    },
    B: {
      bars: [4, 4, 2, 4],
      chords: "G | D | A | D",
      notes: [[0, 1, 71], [1, 1, 74], [2, 2, 71], [4, 1, 69], [5, 1, 66], [6, 2, 69], [8, 1, 64], [9, 1, 61], [10, 4, 62]],
    },
  },
};

const form = await inspect(tune);
form.parts.map((p) => [p.name, p.beat, p.beats]);  // [["A", 0, 16], ["A", 16, 16], ["B", 32, 14]]
form.bars;                                         // [4, 4, 4, 4, 4, 4, 4, 4, 4, 4, 2, 4]
```

A section has `bars`, `chords`, `notes`, `phrases` and `endings`, all counted from its own beginning, and an ending has `bars`, `chords`,
`notes` and `arrival`, counted from the ending's. The second time a section is played it has the second ending, and so on; the last ending
is for all times after that. A section's pickup is played in the bar before it. `form` is a string, or a list if the sections'
names are longer. Without it they come in the order in which they are written.

## What they take it for

`inspect(tune)` gives the tune laid out from beginning to end, as one piece: `bars`, `parts`, `phrases` with their `arrival` and `repeats`,
`chords` with their `pitches`, and `notes`. `found` names what you had not said: `bars`, `parts`, `phrases`, `arrivals`, `chords`. It is a
tune too, and played it gives the same. So a form that you do not agree with you can correct there.

Each note has an `id` there, the beat that it is named after: in a performance `"17.5"` is `melody:17.5`. If you move a note and leave it its
`id`, it keeps its name, and [`compare`](performances.md) knows it again.

## A melody alone, or chords alone

A melody alone is given chords: major and minor triads of its key, one to a bar or to half of one, so that its long and its strong notes
are in them, and that it ends at home. It is a simple guess. Given only the melodies of the eight tunes here, it has their charts' own chord, but for
the sevenths, on 71 of 100 beats. It was tuned on five of them and one more: on those five it has 67, and on the other three 76.

Over chords alone the lead makes up a line, as it does in the presets that have no tune, in phrases as long as the tune's: another one
each time through.

## In another key, on other instruments

| An option of `perform` | is |
| --- | --- |
| `tune` | the tune to play, instead of the state's own |
| `key` | the key to play it in, `"A"` |
| `musicians` | who plays a part: `{ melody: "Fiddle", bass: "Off" }`. Which voices a part can have it says if you name one that it has not |
| `range` | the lowest and the highest note of the melody, `[55, 79]`, an octave apart at least |

They are there for the synth's own tunes and presets too. How far they go from the tune is the `fidelity`, and each thing that they do
with it can have [a chance of its own](performances.md#what-they-do-with-a-tune). Everything else is in the state: which patterns the band plays (`state.beat`), how
big the chords are (`state.harmony.size`), how many notes there are (`state.shape.notes`). With a tune of your own the state's key,
scale, metre, tempo and chords are the tune's. The melody is moved by whole octaves to where the instrument plays it best; a note that
is still out of its range is played an octave higher or lower.

The same tune by three musicians, each in the way of their instrument, and the same decisions on another instrument:

```js
import { preset, tune } from "https://modecollapse.ragesoss.com/compose-1.js";
import { perform, vary } from "https://modecollapse.ragesoss.com/perform-1.js";

const band = await preset("Mode Collapse");
const its = await tune(band);
its.notes[0].midi += 3;  // it begins on another note
const [dobro, fiddle, mandolin] = await Promise.all(["Dobro", "Fiddle", "Mandolin"].map((melody) =>
  perform(band, { seed: 1, tune: its, key: "G", fidelity: 0.7, musicians: { melody } })));

const same = await vary(dobro, { interventions: { change: "melody", voice: "Fiddle" } });  // the Dobro's line, note for note
```

## Some of it kept, some disturbed

What is a melody known by? `alter` makes another tune of one, in which some properties of its melody are not what they were, and others
are. `likeness` says how much of each there still is.

```js
import { preset, tune } from "https://modecollapse.ragesoss.com/compose-1.js";
import { alter, likeness } from "https://modecollapse.ragesoss.com/tunes-1.js";

const its = await tune(await preset("Mode Collapse"));  // or one of your own
const other = await alter(its, { seed: 1, contour: 0.5, keep: ["rhythm", "strong", "arrivals"] });
const left = await likeness(its, other);
left.contour;       // { share: 0.5059, of: 85, differ: ["6.5", "7.5", "8", ...] }: 43 of its 85 steps go as they went
left.strong.share;  // 1: what is on the strong beats is the same
```

| `alter`'s option | its places | what is otherwise at one of them |
| --- | --- | --- |
| `rhythm` | the bars | as many notes come at other times |
| `contour` | the steps from note to note | it goes up instead of down, or down instead of up; from a repeated note it goes either way |
| `intervals` | the steps too | it is larger or smaller, counted in steps of the scale |
| `strong` | the notes that begin on a strong beat, 1 or 3 of four, 1 of three | it is another note |
| `arrivals` | the phrases | it lands on another note |
| `ornaments` | the notes that are slid into or to, hammered on, pulled off or doubled | it is plain, and another note has its ornament |
| `chords` | the notes | it is not in the chord under it any more; or it is now |

Each is a dose from 0 to 1, the share of the places at which it is to be otherwise. The places are thrown for with dice of their own:
with the same `seed` a larger dose has those of a smaller one and some more, and what you ask of one property does not move the
places of another, as far as that can be. What is in `keep` is the same everywhere. What you name in neither changes as little as the
rest allows. If that leaves no way to do it, the `Error` says so; if it comes to more or to fewer places, `likeness` tells you how many.

So each property can be the only one that is disturbed, or the only one that is left. The same tune in five conditions, by the same
player:

```js
import { preset, tune } from "https://modecollapse.ragesoss.com/compose-1.js";
import { alter } from "https://modecollapse.ragesoss.com/tunes-1.js";
import { perform } from "https://modecollapse.ragesoss.com/perform-1.js";

const conditions = {
  "another rhythm": { rhythm: 1, keep: ["contour", "intervals", "strong", "arrivals", "chords"] },
  "only its rhythm": { contour: 0.5, intervals: 1, strong: 1, arrivals: 1, keep: ["rhythm"] },
  "only its contour": { rhythm: 1, intervals: 1, strong: 1, arrivals: 1, keep: ["contour"] },
  "only its frame": { rhythm: 1, contour: 0.5, intervals: 1, keep: ["strong", "arrivals"] },
  "over other chords": { chords: 1, keep: ["melody"] },
};
const band = await preset("Mode Collapse"), its = await tune(band), played = {};
for (const [name, options] of Object.entries(conditions)) {
  const other = await alter(its, { seed: 1, ...options });
  played[name] = await perform(band, { seed: 1, tune: other, fidelity: 1, moves: {} });  // as it is written
}
```

- A `contour` of 1 is the tune upside down. That is not the least alike: at 0.5 its steps go one way or the other as by chance.
- `keep: ["melody"]` is all but `chords`. Then the notes stay and the chart changes: the dose is the share of its chords, and in the place
  of each comes one of the key's that has the most of the notes that it had not, and the least of those that it had.
- A phrase that is played again is altered in the same way again, wherever that can be, so the form is still heard.
- The notes keep their `id`, and are as many. They stay in the scale, those that were not in it aside, and in the tune's range or near it.
  A bar's new rhythm is made of beats that are divided as the tune's are, or in quarters.
- The new tune's `credit` says what was altered, and `altered` how. It can be altered again.

The second of the two can be a performance too: what is left of the tune once the musicians have played with it? With `{ time: 2 }` it is
the second time through. It does not matter which key they play it in.

```js
import { preset, tune } from "https://modecollapse.ragesoss.com/compose-1.js";
import { likeness } from "https://modecollapse.ragesoss.com/tunes-1.js";
import { perform } from "https://modecollapse.ragesoss.com/perform-1.js";

const band = await preset("Mode Collapse"), played = await perform(band, { seed: 1, fidelity: 0.5 });
(await likeness(await tune(band), played)).contour.share;  // 0.4824
```

Of the eight tunes here, each played 20 times, this much was left in the lead's first time through (only Red Wing, Down Yonder and Big
Sciota have ornaments that are written down):

| fidelity | rhythm | contour | intervals | strong beats | arrivals | ornaments | chords |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0.9 | 0.90 | 0.95 | 0.92 | 0.95 | 1 | 0.91 | 0.96 |
| 0.75 | 0.80 | 0.88 | 0.80 | 0.88 | 1 | 0.82 | 0.91 |
| 0.5 | 0.70 | 0.74 | 0.61 | 0.70 | 1 | 0.65 | 0.81 |
| 0.25 | 0.51 | 0.50 | 0.36 | 0.41 | 1 | 0.42 | 0.59 |

`rhythm` there is the notes that begin when they did and last as long, and `pitches`, which `likeness` has as well, those that have the
same pitch. A step counts if both of its notes are there, whatever was put between them.

Listeners have been tried with distorted melodies for long: B. W. White, "Recognition of distorted melodies" (1960); W. J. Dowling and
D. S. Fujitani, ["Contour, interval, and pitch recognition in memory for melodies"](https://labs.utdallas.edu/mpac/files/2021/03/1971-2.pdf)
(1971); S. Hébert and I. Peretz, ["Recognition of music in long-term memory: Are melodic and temporal patterns equal
partners?"](https://doi.org/10.3758/BF03201127) (1997).

## In a performance

- `composition.credit` is what the tune says. It goes for whatever is made from it.
- `composition.once` is how many beats one time through it has. If its bars are not all alike, `composition.lines` says on which beat each
  begins, and where in the band's bar that is.
- The beats of a pickup at the beginning belong to the time before: they are named `47@0`, as is the note there, `melody:47@0`. They are
  part of the first phrase, and their bar says how far into it they begin, `from`.
- `provenance.options.tune` is the tune as you gave it, and `provenance.state` the state with its key, scale, metre, tempo and chords.

## What is simple in it

- The metre is 4 or 3. A tune in 6/8 can be written in bars of 3, or with triplets on its beats, `1 / 3` of a beat each.
- On the synth's own page a band plays 50 to 150 beats a minute. Here it can play at any tempo, but nobody has listened to one at 400.
- The band plays all the time. It has no stops, and there is no chart sign for silence.
- One line plays the melody. A second voice is only the lower notes that go along with it.

## From Python

```python
from ambient.alter import alter, likeness
from ambient.compose import preset
from ambient.material import inspect
from ambient.perform import perform

tune = {"key": "D", "tempo": 200, "chords": "D | G | A | D", "notes": [[0, 2, 74], [2, 2, 78], [4, 4, 79], [8, 2, 76], [10, 2, 73], [12, 4, 74]]}
one = perform(preset("Cognitive Surrender"), seed=1, tune=tune, musicians={"melody": "Fiddle"})
other = alter(tune, seed=1, contour=0.5, keep=["strong"])
likeness(tune, other)["contour"]["share"]
```
