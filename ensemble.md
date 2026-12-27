# Musicians who hear each other

In a [performance](performances.md) all go by one clock, and nobody hears anybody. Here each musician has a clock of its own. It hears
when the others play, perhaps late and not quite right, and does something about it: it follows them, waits for who is late, finds its
place again, goes along with another chord, or leaves room for what somebody else plays. What it does hangs only on what it has heard by
then, and all of that is written down.

The bass comes in late. The soloist waits for it. The chords take that for a slower tempo:

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform, compare, trace, render } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { ensemble } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1 });  // what they mean to play
const together = await ensemble(plan, { seed: 1, musicians: {
  bass: { mishaps: [{ before: 16, pause: 0.8 }], follows: { melody: 0.25 } },  // 0.8 seconds late at beat 16
  melody: { waits: { bass: 2 }, follows: { pad: 0.25 } },                      // waits for up to 2 seconds
  pad: { follows: { melody: { phase: 0.25, tempo: 0.1 } } },                   // the chords
} });

together.reactions.find((r) => r.what === "goes on");
// { at: 6.8, who: "melody", id: "melody:goes on:bass:16", what: "goes on", for: "bass", note: "bass:16", waited: 0.7 }
const { clock } = together.musicians.pad;  // when the chords had each beat
[12, 16, 20, 24, 28, 32].map((beat) => Math.round(240 / (clock[beat + 4] - clock[beat])));
// [160, 147, 108, 150, 169, 164]: their tempo, bar by bar

(await compare(plan, together)).first;  // { start: 5.877333, events: ["bass:12"] }: a note of the bass is held for longer
const sound = await render(together, { stems: true });
```

| `ensemble-1.js` has | which is |
| --- | --- |
| `ensemble(plan, { seed, musicians, until })` | what musicians who hear each other make of a `plan`, which is what they mean to play: anything that [`perform` or `vary`](performances.md) gives. `until`: when to break off, in seconds. Left out, that is when all are done, or after ten times as long as planned |
| `musician(plan, options)` | [one of them](#with-a-program-of-your-own), to play with a program of yours |
| `version`, `load()` | as in `perform-1.js` |

There is no real time in this: a clock is only a number. The 27 seconds above are played in about 0.1.

## What a musician goes by

`musicians` has it by the name of the part. By another name, say what that one `plays`: `{ band: { plays: ["pad", "bass"], ... } }` has
one clock for both. What nobody plays comes as in the plan, and the others hear it.

| An option of a musician | is | if left out |
| --- | --- | --- |
| `follows` | whom it follows, and how | nobody |
| `waits` | for whom it waits, and for how long | nobody |
| `yields` | for whom it leaves room | nobody |
| `hears` | how well it hears the others | at once, and right |
| `reaction` | how long before it begins with a note it decides on it, in seconds: what it hears after that comes too late for this note. At least 0.008 | 0.15 |
| `pace` | its own tempo, as a share of the plan's | 1 |
| `steady` | how much of the way back to its own tempo it goes with each beat, 0 to 1 | 0: it stays at the tempo that others have brought it to |
| `limits` | how slow and how fast others can make it, times its own tempo | `[0.1, 2]` |
| `unsteady` | by itself, not all of its beats are of one length. `0.005`: mostly by less than 5 ms | 0 |
| `mishaps` | what goes wrong | nothing |
| `knows` | what it knows of what others play: `{ band: ["pad", "bass"] }`, which parts of the plan, or `{ you: 1 }`, only how many notes to a beat there can be | their parts; of somebody who plays none of them, 2 to a beat |
| `plan` | what it has in mind, if that is another performance: another version of the tune, or other chords | what all have |
| `begins` | when it begins, in seconds | 0 |
| `seed` | dice of its own | the ensemble's |

`follows`, `waits`, `yields` and `hears` have it for each of the others by name, for `all` of them, or without any name,
`hears: { latency: 0.03 }`, which is for all as well. If one of them is called `chords`, `follows: { chords: 0.5 }` is about that one.

| Of `follows` | is | if left out |
| --- | --- | --- |
| `phase` | how much of the distance to them it makes up for: with `0.25` a quarter in each beat, with `1` all at once. `follows: { bass: 0.25 }` is that alone | 0 |
| `tempo` | how much of the distance goes into its tempo: with `0.1`, when they are 50 ms late each of its beats is 5 ms longer from then on | 0 |
| `allows` | how much later than itself it expects to hear them, in seconds, such as a latency that it knows of | 0 |
| `sure` | how sure it has to be of [which note it hears](#how-it-knows-what-it-hears) to go by it, 0 to 1 | 0.5 |
| `beyond` | if they are farther away than so many seconds, it goes to where they are at once. What it comes to again it plays again; what it jumps over it does not play. With `{ seconds: 0.5, phase: 0.5, tempo: 0.1 }` it goes half of the way, and takes a tenth into its tempo | it never does |
| `chords` | that it goes along when they play [another chord](#which-chord-that-is) than it has in mind, and how sure of that it has to be: from `0.5`, as soon as another is the likelier, to 1 | it plays its own |

| Of `waits` | is | if left out |
| --- | --- | --- |
| `most` | how many seconds it waits at most. `waits: { bass: 2 }` is that alone | 2 |
| `after` | how late they have to be for it to stop, in seconds | 0.1 |
| `at` | at which of their notes it waits: the first in each `"bar"` or `"phrase"`, or the first from each of these beats on, `[16, 32]` | at all of them |
| `meanwhile` | `"bar"`: it does not stop, but goes round the bar until they come | it stands still |

| Of `yields` | is | if left out |
| --- | --- | --- |
| `more` | how many notes more than it expected they have to have just played. `yields: { melody: 2 }` is that alone | 2 |
| `beats` | in how many beats that is counted | 2 |
| `keeps` | what it plays all the same: what is on the first beat of each `"bar"` or `"phrase"`, or on these beats, `[0, 16]` | nothing |
| `softer` | by how many dB softer it plays instead | it leaves it out |

| Of `hears` | is | if left out |
| --- | --- | --- |
| `latency` | how long the sound takes to get to it, in seconds | 0 |
| `jitter` | how far off it is about when a note came. `0.005`: mostly by less than 5 ms | 0 |
| `misses` | how likely it is not to hear a note | 0 |
| `mishears` | how likely it is to take its pitch for another, up to six half steps away | 0 |
| `place` | `true`: it is told which note it hears, and need not find out | `false` |

| A mishap | does |
| --- | --- |
| `{ before: 16, pause: 0.8 }` | it comes in 0.8 seconds late at beat 16, and follows nobody until then |
| `{ before: 16, pace: 0.9 }` | its own tempo is a tenth slower from there on |
| `{ before: 16, to: 24 }` | it goes on somewhere else, as if it were there |

## What it does

**It hears** when somebody begins a note, and which pitch that has, and takes it for one of the notes that it expects of them. By how much
that comes later than by its own clock, less what it `allows`, is how `late` they are; below 0 they are ahead.

**It follows.** Its clock moves by a share of that, and its beats become longer or shorter by another. Both shares are for one beat: of two
notes in a beat each counts for its half, and a chord counts once.

**It waits.** If somebody does not come, its clock stands still, `after` seconds later than it expected them. It goes on with the note that it
waited for. After `most` seconds it goes on without it, and waits for them no more until it has heard them again. Or it goes on in time
`meanwhile`, but at the end of the bar goes back to the beginning of the one that they are to come in with, as often as that takes.

**It goes along.** If what it hears fits another chord better than the one that it has in mind, it plays what it would have played over that:
from the next beat on that it has not decided about, until that chord is over. When they go back, so does it. It expects the other chord only of
those whom it has heard play it.

**It leaves room.** Somebody plays more than it expected of them, as in a fill: then it leaves out what it would play, or plays it softer,
until they have done.

**It decides** on a note `reaction` seconds before that begins, and nothing changes it after that. If it is so late that the next note is
due as well, it leaves one out.

**It holds a note** until, by its own clock, it is where that ends. So if it waits, what sounds goes on until it does, or for as long as it
would wait at most. It lets go of a note as much sooner as that takes to fade out: 0.005 to 0.6 seconds, by the voice, and longer for a slow
chord. After that nothing changes its end. So what sounds at a moment never hangs on anything that comes later, and who hears it [step by
step](#hearing-what-they-play), while they play, hears what `render` makes of the whole.

## What comes of it

A performance like any other, to compare, to trace and to render, with this in it:

| In it | is |
| --- | --- |
| `reactions` | all that they heard and did, one after another |
| `notes` | what they played. `timing.reacts` is how much later than in the plan a note came, in seconds, and `decided` when it was decided on. A note that is played again is called `melody:12:replay`. One that is another than in the plan, or softer (`dynamics.room`, dB), because of what was heard has the names of those reactions: `because` |
| `musicians.melody.clock` | when it had each beat of the plan |
| `musicians.bass.chords` | the chords that it played over, if they are not the plan's. One that it went along with, and then had to give up again, is `gone` |
| `provenance` | the `parent` is the plan, and `options.ensemble` what they went by |

| A reaction with `what:` | says that |
| --- | --- |
| `"hears"` | it heard a `note`, `from` whom and with which `midi`; what it took that for (`as`; `null`: for none that it expects), how `sure` it was, how `late` that came by its own clock, by how much this `moves` its clock, and at which `pace` it goes on, as a share of the plan's tempo |
| `"misses"` | it did not hear one |
| `"waits"`, `"goes on"`, `"gives up"` | it stopped `for` somebody and a `note` of theirs; it went on with that, or without, having `waited` for so many seconds |
| `"leaves out"` | it left out a `note` that was so much too `late` |
| `"goes along"` | it went along `with` somebody who plays another chord (`to`) than the one that was to be there (`chord`): `since` when they do, how `sure` it was, and from which `beat` on it plays that too |
| `"goes round"` | it went back to a `beat`, to wait `for` somebody there |
| `"leaves room"` | it left out a `note` `for` somebody who had just played so many notes `more` than it expected, or played it so much `softer` |
| `"varies"` | it was [told](#with-a-program-of-your-own) to play something else: which `interventions` |
| `"mishap"` | something went wrong |

Each has an `id`, `at` which second that was, and `who` it was. So four things can be told apart: what happened (`notes`), what could be
heard of it (`at` and `midi`, with their errors), what was made of that (`as` and `sure`; and what else it could have been, in
[a snapshot](#from-a-point-on-otherwise)), and what was decided from it (`moves`, `pace`, `decided`).

`compare` says where two of them part, why each note is another, and what can be heard of that first. `trace` has the reactions that a note
hangs on; and for a chord what each had in `minds` there, if that was another:

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform, compare, trace } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { ensemble } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1 });
const play = (tempo) => ensemble(plan, { seed: 1, musicians: {
  bass: { mishaps: [{ before: 16, pause: 0.8 }], follows: { melody: 0.25 } },
  melody: { waits: { bass: 2 }, follows: { pad: 0.25 } },
  pad: { follows: { melody: { phase: 0.25, tempo } } } } });
const one = await play(0.1), other = await play(0.3);

const { reactions, first } = await compare(one, other);
reactions.changed[0];  // { id: "pad:hears:melody:18", pace: [0.968992, 0.912409] }: this is where they part
first;                 // { start: 8.192917, events: ["pad:21:0"] }: and from here on it can be heard

(await trace(other, "pad:21:0")).reactions.since.map((r) => r.id);  // what the chords had heard since their last
(await trace(other, "pad:hears:melody:18")).next.map((n) => n.id);  // what they played next after this
```

`vary` does not take what an ensemble played: change the plan, or what they go by, and let them play again.

## When somebody plays something else

Another chord, a fill, a pause; and what the others do about it:

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform, vary, compare } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { ensemble } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const tune = await preset("Cherokee Shuffle"), plan = await perform(tune, { seed: 1 });
const play = (musicians) => ensemble(plan, { seed: 1, musicians });
const did = (p, who, what) => p.reactions.filter((r) => r.who === who && r.what === what);

// The chords go to B minor instead of A, and have told nobody. The bass hears that, and goes along
const minor = await vary(plan, { interventions: { change: "chord:28", to: "Bm" }, propagate: true });
const along = await play({ pad: { plan: minor }, bass: { follows: { pad: { phase: 0.25, chords: 0.5 } } } });
did(along, "bass", "goes along")[0];
// { at: 10.438235, who: "bass", id: "bass:goes along:chord:28", what: "goes along", with: "pad", chord: "chord:28", to: "Bm", since: "28", beat: "30", sure: 0.998 }
const bass = (p) => p.notes.filter((n) => n.part === "bass" && n.beat >= 28 && n.beat < 44).map((n) => n.midi);
[bass(plan), bass(along)];  // [[45, 45, 40, 45], [45, 47, 42, 47]]: what it plays over that chord
(await compare(plan, along)).notes.because["bass:32"];  // ["bass:goes along:chord:28"]

// The soloist fills every gap in the tune. The chords leave room
const fills = await perform(tune, { seed: 1, moves: { fill: 1 } });
const room = await play({ melody: { plan: fills }, pad: { yields: { melody: { more: 2, beats: 2 } } } });
did(room, "pad", "leaves room").length;  // 33: so many of their 72 chords they leave out

// The soloist stops for 5 seconds. The others go round the bar until they are there again
const vamp = { waits: { melody: { most: 10, after: 0.3, at: "phrase", meanwhile: "bar" } } };
const round = await play({ melody: { mishaps: [{ before: 32, pause: 5 }] }, pad: vamp, bass: vamp });
did(round, "bass", "goes round").map((r) => r.at);  // [12.555882, 13.967647, 15.379412]
did(round, "bass", "goes on")[0];
// { at: 16.294118, who: "bass", id: "bass:goes on:melody:32", what: "goes on", for: "melody", note: "melody:32", waited: 4.7 }
```

## With a program of your own

`musician` gives one of them, or a whole band with one clock. Your program tells it what it plays, and hears what the musician decides on.
This one plays beats of 0.41 seconds, and the band means to play them in 0.375:

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { musician } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1 });
const band = await musician(plan, { seed: 1, name: "band", plays: ["melody", "pad", "bass"],
  knows: { you: 1 }, follows: { you: { phase: 0.25, tempo: 0.1 } } });

for (let t = 0, beat = 0; !band.ended; t += 0.05) {
  while (beat * 0.41 <= t) band.observe({ who: "you", at: beat++ * 0.41 });  // first all that you play until then
  const { notes, reactions } = await band.advance(t);                       // then all that they decide on until then
  // here your program would hear `notes`, and decide what it plays next
}
const { clock } = (await band.record()).musicians.melody;
[1, 4, 8, 12, 16, 24, 32].map((beat) => Math.round(1000 * (clock[beat] - beat * 0.41)));
// [-35, -72, -27, 14, 14, -4, 1]: how much later than yours each of these beats is, in ms
```

With `follows: { you: 0.25 }` they would stay 140 ms ahead of you: with every beat they would make up for a quarter of that, 35 ms, and be
35 ms too early again at the next, as their own tempo would still be the plan's.

| It has | which |
| --- | --- |
| `observe(notes)` | tells it what others play, one note or an array: `{ who, at }`, in seconds, with `midi` if it has a pitch, and with `beat` if it is to know which beat that is. Notes that another musician gives can be passed on as they are |
| `advance(until)` | goes on until then, in seconds, and gives `{ notes, events, reactions, now, next, ended }` |
| `vary({ interventions, propagate })` | from now on it means to play something else: its plan with that in it, as [`vary`](performances.md) of `perform-1.js` would have it. Gives the same as `advance` |
| `plan()` | gives what it has in mind now, as a performance: other chords as well, if it went along with them |
| `snapshot()` | gives all that has become of it, as plain JSON |
| `record(others)` | gives what it has played so far, as a performance; and with it what `others` have, an array of musicians |
| `name`, `plays`, `now`, `next`, `ended` | say who it is, until when it was advanced, when it does the next thing if it hears nothing before (`null`: never), and whether it is done with the plan |

- Tell it what was played until a time before you advance it to that time. Then it does the same in however many steps, and the same as in
  an `ensemble`. What you tell it later it hears later, but still knows when that was.
- The `notes` are those that it decided on. They begin `reaction` seconds after that, or later still.
- The `events` are what is to sound, for [`notes-1.js`](README.md#single-notes-from-your-own-page). One can come again by the same `id`: it
  sounds otherwise from now on, because it is held for longer, or not for as long. With `gone: true` it is not to sound after all.
- The `duration` of an event is how long it sounds as far as is known: a string rings until it is picked again, and when that will be is not
  decided on yet. If that is not how long the note was to be when it was decided on, this is there too: `meant`.
- To let several of them play with each other and with you, advance all by steps no longer than their shortest `reaction`, and pass on to
  each what the others gave. That is what an `ensemble` does.
- With `vary` your program can decide what a musician plays while it plays: `await band.vary({ interventions: { change: "chord:32", to: "Dm" },
  propagate: true })`. What it has decided on already stays, and so do the beats up to there and the instrument.

## From a point on, otherwise

A musician goes on from a snapshot as it would have; or with other options, from there on. The same plan is all that it needs besides, and
the same `version`: another refuses it. What is to be kept for longer than that is better kept as a `record()`.

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform, compare } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { musician } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1 });
const player = await musician(plan, { seed: 1, plays: "melody", knows: { you: 1 }, follows: { you: { phase: 0.25, tempo: 0.1 } } });
player.observe(Array.from({ length: 73 }, (_, beat) => ({ who: "you", at: 0.41 * beat })));  // all that you will play
await player.advance(10);
const snapshot = await player.snapshot();

const from = async (more) => { const one = await musician(plan, { snapshot, ...more }); await one.advance(40); return one.record(); };
const one = await from({}), other = await from({ steady: 0.2 });  // the same one, and one who wants its own tempo back
(await compare(one, other)).first;                      // { start: 10.485741, events: ["melody:25.5"] }
[one, other].map((p) => p.musicians.melody.clock[72]);  // [29.520001, 29.471212]: when each has come to the end
```

## Live

What is decided 0.15 seconds ahead can be made to sound in time. A band that goes along with what you tap:

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { musician } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";
import { open } from "https://ragesoss.github.io/ambient-synth/notes-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1, timing: { tempo: 110 } });
const context = new AudioContext(), synth = await open(context, { voices: plan.voices });
synth.output.connect(context.destination);
const button = document.body.appendChild(document.createElement("button"));
button.textContent = "Tap each beat";

let band, start;
button.onpointerdown = async () => {
  if (start) return band.observe({ who: "you", at: context.currentTime - start });
  await context.resume();
  start = context.currentTime + 0.2;
  band = await musician(plan, { seed: 1, name: "band", plays: ["melody", "pad", "bass"], knows: { you: 1 }, follows: { you: { phase: 0.25, tempo: 0.1 } } });
  for (const sent = new Set(); !band.ended; await new Promise((done) => setTimeout(done, 20))) {
    const { events } = await band.advance(Math.max(band.now, context.currentTime - start));
    for (const e of events.filter((e) => !e.gone && !sent.has(e.id))) { sent.add(e.id); synth.note({ ...e, start: start + e.start, duration: e.meant ?? e.duration }); }
  }
};
```

- `notes-1.js` takes a note once: that it is held for longer after all, or stopped sooner, cannot be sent after it. So each is sent as long as
  it was `meant` to be. And take a plan without an `articulation`: with one, a note that is slid to is part of the one before.
- What you hear comes a little after `context.currentTime`, by `context.outputLatency` where the browser has that, and so do your taps.
  `allows` is for that.

## How it knows what it hears

It is not told which note it hears. It knows which notes to expect of the others, and when, and goes by the pitch (in any octave) and by
the time since the one before. They can have left one out, put one in, played another chord, or gone on somewhere else. It keeps in mind all that
this can have been: a few notes later it can turn out that it was that. `sure` is how much speaks for what it takes it for, against the rest.

In the first example the chords know the soloist's first notes after the wait for what they are, but are sure of them by 0.27, then by 0.44,
and with the third by 0.6: that is the first that they follow. With `hears: { place: true }` they follow two notes sooner.

How often it was right, with four phrases of each of the six fiddle tunes, played four times (nothing was adjusted by these):

| The other | the chords hear the melody | the melody hears the chords |
| --- | --- | --- |
| plays what is expected | 100% | 100% |
| pauses for 1 to 8 beats | 100% | 98% |
| goes on half as fast, twice as fast, or something between | 100% | 95% |
| leaves out one note in ten | 99% | 94% |
| goes on 2 to 8 beats before or after | 97%; right again after 3 notes, and nine times in ten after 6 | 86%; after 5 or 6, and after 11 |
| plays another version of the tune | 83% | 100%: they are the same chords |
| plays one other chord | 100% | 97% |
| plays three other chords | 100% | 92% |

By default it only goes by what it is at least half `sure` of. When the other had gone on somewhere else it was that sure, and wrong, 2% and
9% of the time; over another chord, less than once in 1,000 notes. Of somebody of whom it only knows how many notes to a beat there can be,
it takes each for the nearest of these.

### Which chord that is

It knows which chord is to be there, and that it can be any other that a chart can name. Against each of them speaks every note that is heard
and is not in it, and every note of its own that is missing when a chord is struck; against all but the one that it expects, that they are
not expected, and a little more if they are seldom heard in that key. How much each of that counts is set by hand. What the tune has to have there
anyway says nothing, and a note of somebody who plays a line of their own says less than one of a chord or the bass.

How often it was right, when the others played one chord of a bar or more otherwise in one of the six fiddle tunes (865 trials; nothing was
adjusted by these):

| With `chords: 0.5` it goes along | the melody hears the chords and the bass | the bass hears the chords | the chords hear the bass |
| --- | --- | --- | --- |
| with that chord | 85% | 84% | 30% |
| with another on the same root, D7 instead of D | 10% | 10% | 32% |
| with one on another root | 1% | 2% | 1% |
| not at all | 4% | 5% | 36% |

Half of the time it does so within half a bar, and nine times in ten within two thirds of a bar; or one and a third, if there is only the bass
to hear. A chord that lasts for less than a bar is mostly over before it notices.

- Where all played what was expected, it was as good as never wrong. If it mishears one note in twenty, the melody goes along with a chord that
  nobody plays 3 times in 100 chords, and with those that are played 74% of the time.
- With `chords: 0.9` that is less than once in 1,000, and 72%. Without any misheard notes it is 82% instead of 85%. For somebody who hears
  only the bass this is too much to ask: 14%.
- When somebody goes on somewhere else in the tune, it takes what they play there for other chords, once or twice each time, until it knows
  where they are.

## How people do it

To make up for a share of the distance with each note, and to take a smaller share into the tempo, is the simplest rule by which people who
tap along, clap or play together have been described.

- In two string quartets that were measured, each player made up for about a quarter of the distance to each of the others with every
  note, which theory says is best for four. In one of them the first violinist did so by 0.1, and the others by 0.2 (Wing and others, 2014).
- Two people who clapped together at 90 beats a minute, and heard each other late, got slower and slower; and faster if the sound took
  less than 6 ms (Chafe and others, 2010). The straight line through what was measured is 0.039 beats a minute faster every second, less
  0.0068 for each ms. From that it follows that `tempo` is 0.033 and `allows` 0.006.

Two musicians here who go by that, one note to a beat, get faster by so many beats a minute every second:

| The sound takes | 0 ms | 9 | 20 | 35 | 54 | 77 |
| --- | --- | --- | --- | --- | --- | --- |
| people | 0.039 | −0.022 | −0.097 | −0.198 | −0.327 | −0.483 |
| two musicians here, `phase: 0.25` | 0.039 | −0.021 | −0.089 | −0.171 | −0.259 | −0.347 |
| ... with a tempo of their own, `steady: 0.1` | 0.006 | −0.003 | −0.013 | −0.026 | −0.041 | −0.057 |

With `tempo: 0` they are slower at once, and stay so, however long the sound takes. How much they make up for with each beat hardly
matters here. So for something like people, begin with `{ phase: 0.25, tempo: 0.03, allows: 0.006 }`.

## Do they recover?

The bass comes in late, the soloist waits, the chords take the wait for another tempo. What becomes of the tempo then?

```js
import { preset } from "https://ragesoss.github.io/ambient-synth/compose-1.js";
import { perform } from "https://ragesoss.github.io/ambient-synth/perform-1.js";
import { ensemble } from "https://ragesoss.github.io/ambient-synth/ensemble-1.js";

const plan = await perform(await preset("Solventless Hop"), { seed: 1, phrases: 8 });
const play = (how, more) => ensemble(plan, { seed: 1, musicians: {
  bass: { mishaps: [{ before: 16, pause: 0.8 }], follows: { melody: how }, ...more },
  melody: { waits: { bass: 2 }, follows: { pad: how }, ...more },
  pad: { follows: { melody: how }, ...more } } });
const tempos = ({ musicians: { pad: { clock } } }) => Array.from({ length: 36 }, (_, bar) => Math.round(240 / (clock[4 * bar + 4] - clock[4 * bar])));

tempos(await play({ phase: 0.25, tempo: 0.1 }));                                // they recover
tempos(await play({ phase: 0, tempo: 0.03 }));                                  // they swing
tempos(await play({ phase: 0.25, tempo: 0.1 }, { hears: { latency: 0.03 } }));  // they grind to a halt
```

| Beats a minute in bar | 4 | 5 | 6 | 7 | 8 | 10 | 12 | 14 | 16 | 18 | 20 | 24 | 28 | 32 | 36 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| they recover | 160 | 152 | 120 | 173 | 175 | 163 | 164 | 164 | 164 | 164 | 164 | 164 | 164 | 163 | 163 |
| they swing | 160 | 160 | 138 | 123 | 130 | 201 | 234 | 162 | 112 | 134 | 223 | 127 | 160 | 193 | 113 |
| they grind to a halt | 147 | 129 | 122 | 164 | 181 | 152 | 149 | 143 | 137 | 132 | 128 | 120 | 113 | 108 | 102 |

And with small errors (`unsteady: 0.005`, `jitter: 0.005`) and `phase: 0.25`: the tempo in the last 16 of 72 beats, as a share of the plan's,
in the middle one of ten trials.

| | `tempo: 0` | 0.03 | 0.1 | 0.3 |
| --- | --- | --- | --- | --- |
| they hear each other at once | 1.00 | 1.01 | 1.07 | 1.18 (0.83 to 1.50) |
| 10 ms later | 0.99 | 0.97 | 0.99 | 0.93 (0.71 to 1.16) |
| 30 ms later | 0.98 | 0.90 | 0.85 | 0.48 |
| 100 ms later | 0.93 | 0.72 | 0.50 | 0.27 |
| 100 ms later, and nobody comes in late | 0.93 | 0.70 | 0.47 | 0.26 |
| 100 ms later, with `allows: 0.1` | 0.99 | 0.98 | 1.23 | 1.67 |
| 100 ms later, with `steady: 0.1` | 0.93 | 0.88 | 0.80 | 0.72 |

- **They recover** if they make up for the distance, and take little of it into the tempo. One wait does no lasting harm: they are a little
  faster after it, as the soloist who has waited hears the chords ahead.
- **They swing** if they take the distance into the tempo and do not make up for it. Whoever is behind gets faster, and is still faster when
  they meet. If two who hear each other on every beat make up for `a` of the distance together, each swing is √(1 − a) times as large
  with every beat that passes: at 0 it never ends.
- **They grind to a halt** if they hear each other late and do not allow for it: each takes the way of the sound for a slower tempo, and slows
  down. It needs nobody who comes in late, and no wait.
- **What holds them** is a tempo of one's own (`steady`), or one of them who follows nobody. To allow for the way of the sound does as well, as
  long as they take little into the tempo; otherwise they then get faster and faster.
- **Who waits for somebody who is always a little late** loses that every time. A soloist who follows nobody keeps the tempo at 30 ms; at
  100, with `after: 0.1`, it stops for nearly every note of the bass, and with `tempo: 0.1` for the others they play at 0.87 of the tempo.
  With `after: 0.3` they keep it.

## What is simple in it

- They go along, and leave room. They do not answer what somebody plays, take it up, or fill a gap that is left for them.
- A chord that it went along with it expects no more than before the next time round.
- They hear when a note begins, and its pitch. Not how loud it is, or how long, nor anything of its sound; and they see nothing.
- They do not learn: whom they follow, and how much, stays the same all the way through, unless you change it at a snapshot.
- Each decides for itself. Two who wait for each other can both stand still, until one gives up.
- Whoever plays several parts has one clock for all of them.

## From Python

The same, from a copy of this repository and with nothing to install:

```python
from ambient.compose import preset
from ambient.ensemble import ensemble, musician
from ambient.perform import perform

plan = perform(preset("Solventless Hop"), seed=1)
together = ensemble(plan, seed=1, musicians={
    "bass": {"mishaps": [{"before": 16, "pause": 0.8}]}, "melody": {"waits": {"bass": 2}}, "pad": {"follows": {"melody": 0.25}}})

band = musician(plan, seed=1, name="band", plays=["melody", "pad", "bass"], knows={"you": 1}, follows={"you": {"phase": 0.25, "tempo": 0.1}})
t = beat = 0
while not band.ended():
    while beat * 0.41 <= t:
        band.observe({"who": "you", "at": beat * 0.41})
        beat += 1
    did = band.advance(t)  # {"now", "next", "ended", "notes", "events", "reactions"}
    t += 0.05
band.record()["musicians"]["melody"]["clock"][32]  # 13.121
```

Here `ended` is a method, the plan that it has in mind is `band.plan.p`, and `advance(until, heard)` can take what others played along with it.
A step takes less than a thousandth of a second; in a browser, two. To `vary` its plan, or to go along with another chord, takes 30 to 60.

### Hearing what they play

A program that listens can have the sound itself, as it comes. A `Stream` takes the events, and gives what sounds until a time: samples from
−1 to 1, left and right, 48,000 a second. For this it needs NumPy, and [Csound](https://csound.com/) with its library. A partner who is
told nothing, and has a beat of 0.4 seconds in mind instead of 0.375:

```python
import numpy as np
from ambient.compose import preset
from ambient.ensemble import musician
from ambient.offline.stream import Stream
from ambient.perform import perform

class Partner:
    """It hears only sound, and plays on each beat, as it takes that to be."""
    def __init__(self, beat):
        self.beat, self.next, self.before = beat, 0.0, 1.0  # how long a beat is, when the next comes, how loud it was just now

    def hears(self, sound, t):
        loud = np.abs(sound).max()
        if loud > 1.5 * self.before + 0.01:  # something begins: how much later than a beat of its own?
            late = (t - self.next + self.beat / 2) % self.beat - self.beat / 2
            if abs(late) < self.beat / 6:
                self.next, self.beat = self.next + 0.25 * late, self.beat + 0.05 * late
        self.before = max(loud, 0.9 * self.before)
        if t < self.next:
            return []
        self.next += self.beat
        return [{"who": "partner", "at": t}]

plan = perform(preset("Solventless Hop"), seed=1)
player = musician(plan, seed=1, plays="melody", knows={"partner": 1}, follows={"partner": {"phase": 0.25, "tempo": 0.1}})
sound, partner, heard, t = Stream(), Partner(0.4), [], 0.0
while not player.ended():
    t += 0.01
    sound.add(player.advance(t, heard)["events"])
    heard = partner.hears(sound.read(t)["mix"], t)
clock = player.record()["musicians"]["melody"]["clock"]
[round(480 / (clock[beat + 8] - clock[beat])) for beat in range(0, 72, 8)]  # [152, 150, 150, 148, 146, 146, 145, 143, 142]
```

They meet between their tempos, and then get slower and slower: the partner notices each note up to 0.01 seconds late, as it listens in steps
so long, and takes that for a slower tempo. If it allows for 0.02 seconds, `late = (t - 0.02 - self.next + ...`, they stay at 153 to 155.

- What was read is what `render(player.record())` has there: each note is played by itself, and all are added up. An event that would change
  what was read already is refused; a musician gives none. (By a millionth it can differ, where a curve is cut.)
- Read no further than all who play into it have been advanced: what they decide on by then is still to be added. What your program plays can
  go into it too, as [single notes](README.md#single-notes-from-your-own-page) that have an `id` and a `part` besides.
- `Stream(stems=True)` gives the parts by themselves too, `read(t)["stems"]["melody"]`; `{"band": ["pad", "bass"]}` puts some together.
  `voices={"Dobro": "Dobro (string)"}` plays the same notes with another voice, if that does not fade out more slowly: who plays the note does
  not know of it. `sample_rate` is another rate.
- A `Stream` is one ear. What its microphone is like, or the room, is up to your program: it can do to the samples what it likes before it listens.
- The example, 29 seconds of a banjo in 2,900 steps, takes half a second. A whole band takes one to four seconds for a minute.

## Before you use it

- The same plan, options and seed give the same, in Python and in any browser (tried in Chromium and WebKit). `version` says by which rules.
- An error of hearing has dice by the name of the note that is heard, and the length of a beat by the name of the beat. So with other options
  the same notes are misheard, and the same beats are long.
- `composition.credit` goes for this as well: say it where it is heard.
- The address stays as it is. If a later version ever has to work differently, it will be `ensemble-2.js`.

## What it is based on

- A computer that follows a player: R. Dannenberg, [An on-line algorithm for real-time accompaniment](https://www.cs.cmu.edu/afs/cs/Web/People/rbd/bib-accomp.html),
  and B. Vercoe, The synthetic performer in the context of live performance, both in the Proceedings of the International Computer Music
  Conference, 1984.
- To hear from the pitches of a solo where in a chord progression it is: R. Dannenberg and B. Mont-Reynaud, [Following an improvisation in real
  time](https://www.cs.cmu.edu/~rbd/papers/Following-Improvisation-ICMC-1987.pdf), Proceedings of the International Computer Music Conference,
  1987. To name a chord by what speaks for and against each: B. Pardo and W. Birmingham, Algorithms for chordal analysis, Computer Music
  Journal 26, 2002.
- Two corrections, one of the place and one of the tempo: J. Mates, [A model of synchronization of motor acts to a stimulus
  sequence](https://doi.org/10.1007/BF00203239), Biological Cybernetics 70, 1994. A share of the distance with each note: D. Vorberg and
  H.-H. Schulze, Linear phase-correction in synchronization, Journal of Mathematical Psychology 46, 2002. What has been found in people:
  B. Repp and Y.-H. Su, [Sensorimotor synchronization: a review of recent research](https://doi.org/10.3758/s13423-012-0371-2),
  Psychonomic Bulletin & Review 20, 2013.
- Four who play together: A. Wing, S. Endo, A. Bradbury and D. Vorberg, [Optimal feedback correction in string quartet
  synchronization](https://pmc.ncbi.nlm.nih.gov/articles/PMC3928944/), Journal of the Royal Society Interface 11, 2014. The numbers above are as
  told in A. Wing, S. Endo, T. Yates and A. Bradbury, [Perception of string quartet
  synchronization](https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2014.01115/full), Frontiers in Psychology 5, 2014.
- Two who hear each other late: C. Chafe, J.-P. Cáceres and M. Gurevich, [Effect of temporal separation on synchronization in rhythmic
  performance](https://ccrma.stanford.edu/~cc/vox/temporal-separation-perception.pdf), Perception 39, 2010.
