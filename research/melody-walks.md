# Musicianship of Theseus

**How much can we replace and still hear the same tune?** The [editor](../tunes.md#the-choices) and [score view](../README.md#the-tunes) give us a way to ask. The measurements here describe written changes. Only a listener or a recognizer can tell us whether a work is recognisable.

## Try it

Choose a tune, open Melody and press **Change one thing**. The score moves to the edited phrase when stopped. Tap a note to read it. In Flow you can undo, try a new branch or switch to Full. Turn on **Evolve the melody** there for a walk. Each nudge uses the same chance of editing the line as an automatic step. At the right end of **How often**, a step can only change the line. For automatic changes, start playback and turn up Rate.

For a controlled listening comparison, build the site and make a fixed-chord walk from the repository root.

```sh
python3 tools/build.py
python3 tools/melody_walk.py 'Mode Collapse' --steps 100 --mix full --fork 50 --observe-chords --out /tmp/theseus
python3 tools/listen_walk.py /tmp/theseus/walk.json
python3 -m http.server 8127 --bind 127.0.0.1 --directory _site
```

Open [the local comparison](http://127.0.0.1:8127/theseus.html). The page starts silent. Play, then switch among the original and versions 50 and 100. The beat keeps going. **Lead only** takes the backing out. The comparison uses a single backing track and one performance seed (204), with fidelity 1, density 0.5 and no optional moves. That keeps the performance under control while the score changes. The example is *Mode Collapse*, composed by Sage Ross, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with melody variations by Mode Collapse. The next site build removes this local listening page.

The listening tool takes the first, middle and last saved checkpoints of a built-in tune with fixed harmony and equal playback lengths. For a supplied score or a change of harmony, give each checkpoint to [perform](../performances.md) directly with the same seed.

## Reproduce the experiments

```sh
python3 tools/melody_walk.py --steps 100 --all --out /tmp/all-tunes
python3 tools/melody_walk.py 'Mode Collapse' --steps 100 --mix full --paired --out /tmp/paired
```

Each run writes a summary to standard output. Use a new output folder per experiment. By default the edit seed is 1, the size is 0.5 and the attempt limit is four times the requested number of accepted steps. The paired conditions use the same seeds, with a separate sequence for chord changes. A chord change moves one chord by a fifth, keeping its length. The chord-only condition is a control.

- `walk.json` keeps the settings, credits, checkpoints every ten steps by default, serialized edits, any chord changes, counts against both the parent and the original, and the fork if requested. The fork inherits its parent's scheduled edits at the point of departure and uses different dice thereafter. Each step must replay after a JSON round trip. Each inverse must recover the exact parent, checked at every step. A fork reverses to its departure point.
- `observations/` contains only lead attacks as triples of onset, duration and MIDI pitch, with time in written beats. With `--observe-chords`, chord triples give onset, duration and pitch classes. Identical observations get the same file name. Give a blind matcher only the contents of the observations. Keep `key.json` and the full walk separately for evaluation and attribution.
- Pass a JSON file in place of the title to start from a supplied score. Use `--family rhythm`, `--move pickup`, `--free-arrivals`, `--repeats spread --delay 3` or `--chords only` to isolate a condition. The delay counts intervening accepted edits. A conflict drops the scheduled request with a reason. A skipped attempt never changes either the melody or the chords.

## Checks on 2026-12-30

All 16 walks reached 100 accepted edits in 100 attempts each. All 1,600 edits replayed and reversed exactly. The table shows the lowest and highest **numbers of lead attacks** over each walk. A double stop counts once.

| Tune | Start | Gentle | Full |
| --- | ---: | ---: | ---: |
| Big Sciota | 116 | 112–122 | 104–134 |
| Cedar Point Reel | 240 | 232–246 | 224–242 |
| Cognitive Surrender | 203 | 193–204 | 195–216 |
| Down Yonder | 117 | 110–123 | 109–131 |
| Mode Collapse | 86 | 80–91 | 81–110 |
| Perplexity Waltz | 175 | 169–185 | 160–197 |
| Red Wing | 86 | 78–90 | 78–107 |
| Solventless Hop | 142 | 132–145 | 137–150 |

The widest pitch range grew from 21 to 40 semitones in Big Sciota. The steepest increase in density was 86 to 110 attacks in Mode Collapse. The smallest share of the loop occupied by sounding notes was 84.6%, in Perplexity Waltz. None of these walks collapsed into silence. Full can put notes far outside the starting register. The instrument may fit or simplify what it plays. Use a hard range protection in a controlled study.

See [credits and terms for the eight originals](../README.md#the-tunes). Cedar Point Reel has an AI-generated melody chosen, arranged, given chords, named and tabbed by [Marcel Ardans](https://lessonswithmarcel.com/product/cedar-point-reel-marcel-ardans-intermediate/). No licence was given.

### Paired walks on Mode Collapse

Shares are the percentages of original attacks whose pitch or rhythm still matches by known note identity, using `likeness`. Rhythm requires both onset and length to agree. Missing attacks count against the original. Insertions are counted separately in the walk. All twelve conditions reached 100 steps.

| Condition | Attempts | Final attacks | Pitch | Rhythm |
| --- | ---: | ---: | ---: | ---: |
| Full, linked, arrivals protected | 100 | 105 | 38.4% | 22.1% |
| Same with attachment 0.9 | 100 | 74 | 67.4% | 58.1% |
| Free arrivals | 100 | 90 | 27.9% | 18.6% |
| Melody and chords | 100 | 97 | 31.4% | 16.3% |
| Chords alone | 100 | 86 | 100.0% | 100.0% |
| Pitch moves | 100 | 86 | 29.1% | 100.0% |
| Rhythm moves | 100 | 86 | 100.0% | 16.3% |
| Note count moves | 100 | 118 | 32.6% | 16.3% |
| Figures | 100 | 77 | 24.4% | 18.6% |
| One occurrence | 100 | 83 | 41.9% | 30.2% |
| Related repeats | 100 | 90 | 32.6% | 19.8% |
| Spread after three steps | 109 | 90 | 43.0% | 36.0% |

The nine skipped attempts in Spread were conflicts. Seven sites or models had changed, one duration would have been invalid and one edit would have reversed attack order. No two consecutive attempts failed. The stronger attachment kept more original timing and pitch in this pair. One pair cannot establish a general effect or a threshold for recognition.

### Accepted edits by choice in the sixteen built-in walks

The same seeds were used for all eight tunes. These counts describe those seeds and the available sites. A linked edit counts once. For example, borrowing a rhythm at step 66 in the Full Perplexity Waltz walk touched 16 attacks.

| Choice | Gentle | Full | Choice | Gentle | Full |
| --- | ---: | ---: | --- | ---: | ---: |
| `diatonic` | 182 | 9 | `rhythm` | 0 | 38 |
| `chromatic` | 0 | 39 | `split` | 48 | 25 |
| `chord` | 96 | 8 | `merge` | 40 | 28 |
| `interval` | 0 | 56 | `fill` | 0 | 8 |
| `turn` | 0 | 8 | `simplify` | 34 | 37 |
| `octave` | 0 | 53 | `neighbour` | 26 | 16 |
| `transpose` | 0 | 24 | `pickup` | 0 | 0 |
| `invert` | 0 | 25 | `elide` | 0 | 15 |
| `exchange` | 0 | 16 | `arpeggiate` | 0 | 24 |
| `repeat` | 0 | 32 | `space` | 0 | 16 |
| `anticipate` | 80 | 25 | `route` | 0 | 16 |
| `delay` | 100 | 16 | `sequence` | 0 | 22 |
| `pair` | 83 | 16 | `borrow` | 0 | 8 |
| `displace` | 0 | 9 | `extend` | 0 | 8 |
| `augment` | 0 | 1 | `truncate` | 0 | 8 |
| `diminish` | 0 | 24 | `cadence` | 0 | 0 |
| `regroup` | 0 | 26 | `approach` | 0 | 24 |
| `subdivision` | 0 | 16 | `resemble` | 0 | 0 |
| `rest` | 24 | 32 | `boundary` | 0 | 15 |
| `hold` | 87 | 41 | `reverse` | 0 | 16 |

Cadence needs permission to move an arrival. Resemble needs a single occurrence. No pickup was drawn successfully in this sample, and Gentle did not draw a successful fill. Giving each of these four choices all the weight on Mode Collapse yielded ten accepted steps in ten attempts each, with arrivals free for cadence and one occurrence for resemble. See [the individual musical examples](../tests/mutation_cases.py) for all forty choices, including refusal cases.

### Playback and limits

Additional live-state walks ran 100 Full edits each with free arrivals on all eight tunes, Mode Collapse in five, Mode Collapse in techno punk and math rock, Red Wing in gypsy jazz, and Cognitive Surrender in tango. Every 25 steps we checked links, the conductor, every phrase and a performance. These are mechanical playback checks. They do not judge the playing. [The integration tests](../tests/test_variation.py) also cover a supplied pickup with uneven bars and changing chords.

The [browser composer test](../tests/compose.cjs) ran 100 consecutive Full edits of Mode Collapse with seeds 0 through 99 and matched every answer against Python, including the final tune and a phrase. In a local Chromium run the worker averaged 12.2 ms per edit, including the round trip to the page. The complete final state occupied 5,957 bytes of JSON. The [performance test](../tests/perform.cjs) compared another 249 calls for the individual moves. Timing depends on the browser and machine.

The live state keeps a difference from the source arrangement. It has no experimental history. Undo has 40 entries. A line difference is limited to 128,000 characters and the whole uncompressed link settings to 40,000 bytes. For an imported score use a local preset. For a long reproducible experiment keep the walk file. The page treats a pickup into the first bar as part of the return around the loop. A supplied score in the editor can keep a separate initial pickup.
