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
[disturb some of its properties, and measure them](#some-of-it-kept-some-disturbed). With `mutate` you can make and undo
[one change at a time](#one-change-at-a-time). It has `version` and `load()` as in [`perform-1.js`](performances.md).

## What a tune says

| `tune.` | is | if left out |
| --- | --- | --- |
| `key` | `"G"`, `"Bb"`; or with its scale, `"Am"`, `"D dorian"` | needed |
| `notes` | the melody: `[beat, beats, midi]` each, or `{ beat, beats, midi, how, bend, id }` | there have to be chords, and the musicians make up a line over them |
| `chords` | a chart, `"G \| C / D / \| G"`, or `{ beat, beats, name }` each | [found](#a-melody-alone-or-chords-alone) for the melody |
| `metre` | 4, 3, 5 or 7 beats to a bar, determining which patterns the band plays | 4 |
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
bass first. A chord with a separate `bass` (0 to 11) keeps its upper notes in `pitches`. For example, the two endings in
Chatbot Psychosis put a G under a B major triad. Chords begin on a beat or half way to the next.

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
are in them, and that it ends at home. It is a simple guess. Given only the melodies of the eight tunes in the original test, it has their charts' own chord, but for
the sevenths, on 71 of 100 beats. On Chatbot Psychosis it matches 60 of 96 beats.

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

Of the eight tunes in this test, each played 20 times, this much was left in the lead's first time through (only Red Wing, Down Yonder and Big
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

## One change at a time

A musician splits a held note into two attacks. On another pass the second attack goes up a scale step. Later it comes an eighth early. Each decision changes what the musician will play *next time*. Keep the actual changes and we can go back through them, exactly.

```js
import { inspect, mutations, mutate, applyEdit, invertEdit } from "https://modecollapse.ragesoss.com/tunes-1.js";

const original = await inspect({ key: "C", chords: "C | C", notes: [[0, 2, 60], [2, 1, 64], [3, 2, 67]] });
const choices = await mutations();
let current = original;
const history = [];
async function change(move, id, params) {
  const result = await mutate(current, { seed: history.length, move, site: { ids: [id] }, params, original });
  if (!result.edit) throw new Error(result.reason);
  history.push(result.edit);
  current = result.tune;
}
await change("split", "0", { count: 2 });
const second = history[0].changes.additions[0];
await change("diatonic", second, { direction: 1 });
await change("anticipate", second, { amount: 0.5 });
const early = current;   // C for half a beat, D for a beat and a half, then the E and G as written

const saved = JSON.parse(JSON.stringify(history));
for (const edit of saved.slice().reverse()) current = await applyEdit(current, await invertEdit(edit));
// Now back at the original. Keep the first two edits and try a different third.
for (const edit of saved.slice(0, 2)) current = await applyEdit(current, edit);
history.length = 2;
await change("delay", second, { mode: "hold", amount: 0.5 });
```

`mutate(tune, options)` returns `{ tune, edit, reason }`. The tune is laid out as by `inspect`. A request can be valid yet impossible here. Then `edit` is `null`, `reason` says why and the tune is unchanged. A malformed request throws an error. Nothing writes to an input. In Python the calls are `mutations()`, `mutate(tune, seed=..., ...)`, `apply_edit(tune, edit)`, `invert_edit(edit)` and `spread(tune, later)` in `ambient.mutations`.

| Option | How to choose |
| --- | --- |
| `seed` | Required number or string. The seed for a performance is separate. |
| `move`, `params` | One name from the table below and its parameters, such as `{ move: "pair", params: { mode: "short-long" } }`. An impossible choice is never replaced by another. Leave out `move` and `params` for a random walk. |
| `site`, `donor` | Destination and, for a copy or exchange, model. Select each by stable IDs, by beat, or by phrase. Omit either to let the dice choose it in the current score. |
| `mix` | `"gentle"` by default. Scale steps, chord tones, anticipation, delay, pairs, rests, splits, joins, passing notes, runs and neighbours. `"full"` includes every eligible move. |
| `size` | 0 to 1, initially 0.5. Larger steps allow bigger intervals, shifts and figures, and give larger moves more weight in Full. |
| `weights` | Give relative weights to just the enabled moves, e.g. `{ split: 1, merge: 2 }`. `exclude: ["merge"]` removes a move even from a preset mix. |
| `families` | Relative weights such as `{ pitch: 1, rhythm: 1 }`. The family is drawn first, then the move, then a site. Supplying `families` or `weights` replaces the preset list. A family alone enables all its choices. |
| `arrivals` | `true` by default. Each landing retains its pitch and onset, can ring longer and cannot be cut short, even by a neighbour. Turn this off to allow `cadence`. |
| `repeats` | `"linked"` by default. See [the second time through](#the-second-time-through). |
| `protect` | Additional hard rules listed below. |
| `original`, `attachment` | Give the original arrangement with its original IDs and phrase relationships. Attachment is 0 to 1, initially 0. Higher values favour sites and directions that recover earlier pitches, timings and missing attacks. Positive attachment needs the original. |
| `budget` | The search considers at most this many proposals, 64 by default, from 1 to 1024. A search limit means another seed or more attempts might help. No failed attempt counts as a generation. |

**Selecting a site.** `{ ids: ["4","5","6"] }` means exactly these attacks in order. Use consecutive lead notes except for `exchange`. A double stop travels with its lead. In a selector or edit a pickup has `@0` after its ID when its name needs distinguishing from a last-bar note. `{ beat: 6 }` takes the attack there. `{ beat: 6, beats: 2 }` takes all attacks from 6 up to 8, leaving an attack at 8 alone. An empty interval can receive a motif. `{ phrase: 0 }` chooses a suitable site within the first phrase. `{ phrase: 0, occurrence: 1 }` chooses in its second occurrence. Both indices start at zero. To choose *all* of a phrase use its `beat` and `beats`. Intervals are in written beats even when two bars make one band bar.

**Protecting the line.** Set `protect` to an object with any of these fields. A pitch-only walk uses `{ pitch_only: true }` to keep all onsets, releases and rests. `rhythm_only: true` preserves the ordered pitches. `count: true` fixes the number of attacks. `openings: true` and `strong: true` protect phrase openings and strong beats. `long: 2` protects notes of at least two beats. `range: [55, 82]` limits the lead to those MIDI numbers inclusive. `notes: ["4"]` fixes one note, `intervals: [["4","5"]]` keeps that signed interval and its spacing in attacks, and `spans: [{ beat: 0, beats: 4 }]` preserves a whole passage, including silence. `chords: ["4"]` keeps that note inside or outside its chord as it was. `chords: true` does so for every existing attack.

**What the edit carries.** Its `move`, `seed`, `options`, chosen `details` and affected phrase indices (`occurrences`) explain the step. `changes` lists affected attack IDs, changes of pitch, onset and release (`pitches`, `onsets`, `releases`), `additions`, `removals`, changed chord membership (`chords`), adjacent `intervals` before and after, and `beats` covered by the changed notes, counting overlaps once. `ancestry` records where insertions and joins came from. Replay uses the saved fragments with their neighbours, added voices, articulations and changed metadata. It rejects a damaged record or a different parent. Store the edits separately from the score. Only one variation notice is appended to any original credit, retaining its terms and source. The [original credits](README.md#the-tunes) apply to derivatives too. In particular, Cedar Point Reel has an AI-generated melody chosen, arranged, given chords, named and tabbed by [Marcel Ardans](https://lessonswithmarcel.com/product/cedar-point-reel-marcel-ardans-intermediate/). No licence was given.

### The choices

`mutations()` lists the names, families, selection sizes, parameters, modes, defaults and Gentle weights. A null default is decided from the site or the seed. Omit parameters you want left open. A `direction` of 1 is up or later, −1 down or earlier. An `amount` of time is in beats. Pitch shifts are positive whole amounts with a separate direction. `units` is `semitones` by default, or `degrees` for notes in the scale. A mode is given as `params.mode`.

Each number and name is the suffix of a test, e.g. `test_choice[01-diatonic]`. [The cases](tests/mutation_cases.py) give the input, expected notes and a request that must be declined for every row. [Python](tests/test_mutations.py) checks them and the other modes. [The worker](tests/perform.cjs) takes the same examples.

| # | `move` | Music, modes and parameters |
| --- | --- | --- |
| 01 | `diatonic` | Next scale pitch in `direction`. |
| 02 | `chromatic` | One semitone in `direction`. |
| 03 | `chord` | Next tone in the chord at this attack in `direction`. |
| 04 | `interval` | Two notes. `expand` or `contract` by `amount` semitones, keeping the direction of the step. |
| 05 | `turn` | Reverse one interval. `index` selects its second attack within the figure, starting at 1. |
| 06 | `octave` | One note or a whole figure, an octave in `direction`. |
| 07 | `transpose` | Move a figure by `amount` in `units` and `direction`. |
| 08 | `invert` | Reflect a figure around MIDI `pivot`, initially the first pitch, in `units`. |
| 09 | `exchange` | Exchange two selected pitches in place. |
| 10 | `repeat` | `repeat` the first pitch or `break` a repetition by a step in `direction`. |
| 11 | `anticipate` | Start earlier by `amount`, shortening a preceding hold when needed. |
| 12 | `delay` | Start later by `amount`. `hold` the preceding note or leave a `rest`. |
| 13 | `pair` | `long-short`, `short-long` or `even` across the two notes' original span. |
| 14 | `displace` | Shift a figure by `amount` in `direction` without changing its gaps. |
| 15 | `augment` | Stretch by `factor` greater than 1. Set `anchor` to `start` (default) or `end`. |
| 16 | `diminish` | Compress by `factor` below 1. Same anchors. Leave a `rest` or use `end` and `hold` the preceding sound. |
| 17 | `regroup` | Put gaps of `amount` after every `group` attacks and close the old gaps. |
| 18 | `subdivision` | Three attacks in `straight` timing (half, quarter, quarter) or as an even `triplet`. |
| 19 | `rest` | Release a note earlier by `amount`. |
| 20 | `hold` | Extend by `amount` into a rest, or take all of it. |
| 21 | `rhythm` | `borrow` the `donor` rhythm or `exchange` rhythms. Equal attack counts. Scale the gaps too. |
| 22 | `split` | Sound a held pitch `count` times, 2 by default. |
| 23 | `merge` | Sustain a group of adjacent repetitions. |
| 24 | `fill` | Fill a short leap by scale steps in the first note's time. |
| 25 | `simplify` | Keep a run's endpoints. Give the interior's time to the first note. |
| 26 | `neighbour` | `add` a step in `direction` and return within a hold, or `remove` such a three-note turn. |
| 27 | `pickup` | Select the fixed entrance. `add` a pickup of `amount` approaching in `direction`, or `remove` its short lead-in. Check the return around the loop too. |
| 28 | `elide` | Give a note's time to the `previous` or `next` note, or `carve` a step of length `amount` out of a hold in `direction`. |
| 29 | `arpeggiate` | `add` an arpeggio in `direction` to a held chord tone, or `sustain` the arpeggio's first tone. |
| 30 | `space` | `leave` silence in place of several notes, or `fill` a rest with a `donor` that fits. |
| 31 | `route` | Keep both endpoints. Take `steps` between them, a `turn` or a `chord` route. The last two take `direction`. |
| 32 | `sequence` | Take the immediately preceding `donor`, its rhythm and its intervals up or down by `amount` in `direction` and `units`. Select the same number of attacks. |
| 33 | `borrow` | Copy `pitches`, `rhythm` or `both` from a `donor` of the same attack count. Scale its timing to fit. |
| 34 | `extend` | Continue a motif's opening `interval`, `rhythm` or `both` into the following hold or gap. |
| 35 | `truncate` | Cut from `index` within the motif, counting from zero. Let the preceding note `ring` or leave a `rest`. |
| 36 | `cadence` | Choose a different landing on the same chord in `direction`. Requires `arrivals: false`. |
| 37 | `approach` | Approach the last selected note, a landing, from `above` or `below`. Leave that note intact. |
| 38 | `resemble` | Bring two figures `closer` by copying a different pitch from the `donor`, or `further` apart by changing a shared pitch in `direction`. Requires `repeats: "one"`. |
| 39 | `boundary` | Choose the phrase before the division. Move its handoff one bar in `direction`, two written bars when felt in two. Make a breath or pickup there and update arrivals and repeat references. |
| 40 | `reverse` | Reverse `pitches`, `rhythm` including gaps, or `both`. |

Every change keeps the bars, parts and loop length. Both phrases at a moved division need notes and must belong to one part. The reader's minimum written note is 1/64 beat. The checks reject new overlaps and stranded legato instructions. Short figures, familiar subdivisions, small leaps and chord tones on strong beats are preferred. A dissonance can still pass.

### The second time through

`repeats: "one"` changes only the chosen occurrence. `"linked"` requests the same relative change at all its repeats. `"related"` applies the same move with separate choices for parameters left open. If one site fails, the entire linked or related step fails. Supply the original to track the original relationships as the notes move.

`"spread"` edits the first selected occurrence now. Store `edit.later` outside the tune until your chosen generation. If there is no next counterpart, it is `null`. `spread(current, later)` checks the destination, neighbours and model again. It produces a separate reversible step or reports a conflict.

```js
import { inspect, mutate, spread } from "https://modecollapse.ragesoss.com/tunes-1.js";

const original = await inspect({ key: "C", form: "AA", sections: {
  A: { chords: "C", notes: [[0, 1, 60], [1, 1, 62], [2, 2, 64]] },
} });
const first = await mutate(original, { seed: 1, move: "chromatic", site: { ids: ["1"] }, repeats: "spread" });
const between = await mutate(first.tune, { seed: 2, move: "split", site: { ids: ["0"] }, repeats: "one" });
const second = await spread(between.tune, first.edit.later);
const conflict = await spread(second.tune, first.edit.later);  // this attack has already changed
```

### From a motif to a walk

Here one motif is sequenced, its new rhythm borrowed and the last two notes led down into a fixed landing. The band can play any checkpoint with the same performance seed.

```python
from ambient.compose import preset
from ambient.material import inspect
from ambient.mutations import mutate
from ambient.perform import perform

original = inspect({"key": "C", "chords": "C | C", "notes": [
    [0, 0.5, 60], [1, 1, 62], [2, 1, 65], [3, 1, 67], [4, 1, 67], [5, 1, 69], [6, 2, 72],
]})
def ids(*beats):
    return {"ids": [str(b) for b in beats]}

a = mutate(original, seed=1, move="sequence", donor=ids(0, 1), site=ids(2, 3),
           params={"direction": 1, "amount": 2})
b = mutate(a["tune"], seed=2, move="rhythm", donor=ids(2, 3), site=ids(4, 5), params={"mode": "borrow"})
c = mutate(b["tune"], seed=3, move="approach", site=ids(4, 5, 6), params={"mode": "above"})
played = perform(preset("Mode Collapse"), seed=17, tune=c["tune"], fidelity=1, moves={})
```

[The walk script](tools/melody_walk.py) keeps checkpoints, branches, edits and observations outside the score. The [walk report](research/melody-walks.md) describes paired walks and how to compare them. The measurements describe the written changes. Recognising the tune is a separate question.

```sh
python3 tools/melody_walk.py 'Mode Collapse' --steps 100 --mix full --fork 50 --observe-chords --out /tmp/theseus
python3 tools/melody_walk.py 'Mode Collapse' --steps 100 --mix full --paired --out /tmp/paired
python3 -m pytest -q tests/test_mutations.py
python3 tools/build.py
ONLY='forty melody|tunes.md' node tests/perform.cjs chromium
```

## In a performance

- `composition.credit` is what the tune says. It goes for whatever is made from it.
- `composition.once` is how many beats one time through it has. If its bars are not all alike, `composition.lines` says on which beat each
  begins, and where in the band's bar that is.
- The beats of a pickup at the beginning belong to the time before: they are named `47@0`, as is the note there, `melody:47@0`. They are
  part of the first phrase, and their bar says how far into it they begin, `from`.
- `provenance.options.tune` is the tune as you gave it, and `provenance.state` the state with its key, scale, metre, tempo and chords.

## What is simple in it

- The metre is 4, 3, 5 or 7. A tune in 6/8 can be written in bars of 3, or with triplets on its beats, `1 / 3` of a beat each.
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
other = alter(tune, seed=1, contour=0.5, keep=["rhythm"])
likeness(tune, other)["contour"]["share"]
```
