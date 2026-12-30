# Which instruments the genres are missing

**Since then:** steps 1 and 2 of [the order](#an-order) are done and published (2026-12-29): the recorded kit in dub, New Orleans jazz and bossa nova, the electric guitar in dub, and the author's own mandolin and harmonica. Bossa nova's brushes are still modelled. Step 3 is next, when the owner asks for it ([todo.md](../todo.md)).

A survey of 2026-12-29, for choosing what to add next. It changes nothing in the synth. Nobody has listened to the candidates yet, except as the clips that go with this.
"Terms" were read in the collections' own licence files, or on the page named.

## In short

- **Two gaps can be closed with recordings that are here already:** of the genres only math rock plays the recorded drum kit, while dub, bossa nova, New Orleans jazz and techno punk have the modelled
  one; and dub's guitar is an acoustic one, though there is an electric.
- **The mandolin is a model, and a recording exists:** the author's own Flatiron, in Ugly Duckling (`mandolin-flatiron.sf2`, CC0). Cut down, its chop is 0.08 MB.
- **The one instrument that most genres could use and none has is a piano.** There are good free ones.
- **Free and found:** flute, brushes, melodica, press roll, woodblock, muted trumpet, a picked bass.
- **Not found free:** a bandoneon, a pedal steel, a cornet, someone shouting.

## What there is

| | recorded | only a model |
| --- | --- | --- |
| strings | dobro, banjo, steel-string guitar, upright bass (the author's own); fiddle, nylon-string guitar (FluidR3); electric guitar (FreePats) | mandolin, harp, electric bass, string section |
| wind | trumpet, clarinet, trombone, tuba, harmonica (FluidR3) | flute, voice |
| struck | a jazz kit played with sticks (Virtuosity Drums) | piano, electric piano, vibraphone, marimba, brushes, press roll, woodblock |

Every recording but the kit has one loudness: a trumpet that is played softly is the loud one turned down, with a filter. Taking in recordings at several loudnesses needs work on the
engine first (`tools/cut_recordings.py` keeps one, and so do the instruments in `ambient/samples.py`). It would do more for the horns and the fiddle than other recordings of them would.

## Genre by genre

| genre | what stands in for something else, or is weak | what it wants | need |
| --- | --- | --- | --- |
| **Tango** | a harmonica for the bandoneon | a bandoneon; a piano, which every *orquesta típica* has; a fiddle that can be harsh and soft, and plucked | high |
| **Bossa nova** | a flute made of sine waves, for a singer; a soft snare for the brushes; modelled vibes | a real flute; brushes; a piano; a shaker; perhaps a voice without words | high |
| **Dub** | a harmonica for the melodica; an acoustic guitar for the skank; a modelled kit | a melodica; the electric guitar and the kit that are here | high |
| **The tunes as written, bluegrass** | a modelled mandolin, in Cedar Point Reel; a modelled kit for brushes | the mandolin; brushes for the country beat | high, and cheap |
| **New Orleans jazz** | modelled press rolls, woodblock and cymbals; a trumpet for the cornet; one loudness for each horn | the kit's own rolls; a woodblock; horns soft and loud, with a mute; a piano | middle |
| **Ambient** | a modelled felt piano; a dobro for the pedal steel | a real piano played softly | middle |
| **Math rock** (left as it is for now) | a synthesized bass; a jazz kit | a picked bass with some grit; strings damped dead; a dry rock kit | middle |
| **Gypsy jazz** | a fiddle with one loudness | a fiddle soft and loud. The clarinet that is here could take a chorus | low |
| **Techno punk** (left as it is) | guitars for the gang's shout; a modelled kit, crash and toms | the recorded kit has a crash and toms | low |
| **Acid techno** | nothing: its instruments are synthesizers | – | none |
| other presets | Jazz club, Lo-fi, Funk: modelled piano, electric piano, vibes | a piano, a Rhodes, vibes | low |

## Where each could come from

| instrument | source | terms | what one gets | mind |
| --- | --- | --- | --- | --- |
| **mandolin** | `mandolin-flatiron.sf2`, the author's own | CC0 | the chop: 4 samples in use, 0.08 MB. Single notes: 4 samples | the single notes are few for a solo |
| **harmonica** | `harmonica-own.sf2`, the author's own chromatic one | CC0 | 12 samples, 26 s | in place of FluidR3's, whose samples are 0.4 s each |
| **piano** | [VSCO 2 CE](https://github.com/sgossner/VSCO-2-CE), "Upright Piano" | CC0 | three loudnesses, a sample to every four keys. 14 soft ones of 5 s: 2.7 MB | soft for Ambient, louder for a tango: two downloads, or one of the middle |
| | [FreePats](https://github.com/freepats), Upright Piano KW | CC0 | two loudnesses, 33 MB as FLAC before cutting | the second choice |
| **flute** | VSCO 2 CE | CC0 | 10 notes with vibrato, C3 to C6; without, up to three loudnesses | needs loops |
| | FluidR3, on this computer | MIT | 9 samples, looped, 0.35 MB | ready now, short samples |
| **brushes** | [Swirly Drums](https://github.com/sfzinstruments/karoryfer.swirly-drums) (Karoryfer) | CC0 | strokes, and 32 of the brush stirring on the skin | an indie kit, not a bossa one. 1.8 GB to choose from |
| | FluidR3's Brush kit | MIT | a stroke and a swirl of 0.6 s | small and quick to try |
| **melodica** | [a pack by urlande on Freesound](https://freesound.org/people/urlande/packs/9578/) | CC0 (read on one sound's page) | 37 sounds, a Hohner, named from G to G over three octaves | about 0.7 s each, so they need loops. Downloading takes a Freesound account |
| **press roll, buzz, flam** | [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums), the kit that is here | CC0 | a continuous roll, single buzzes, flams | the same drum and room as the rest |
| **woodblock, shaker, vibes** | [VCSL](https://github.com/sgossner/VCSL) | CC0 | 10, 24 and 50 samples; the vibes with soft and hard mallets | |
| **horns** | VSCO 2 CE | CC0 | trumpet open, and with a harmon and a straight mute; trombone with falls; clarinet at three loudnesses | orchestral players. More than one loudness needs the engine work above |
| **fiddle** | `iowa-violin.sf2` in Ugly Duckling, from the University of Iowa | "without restrictions" | three loudnesses, and plucked | 24 MB before cutting |
| **picked bass** | [Pastabass](https://github.com/sfzinstruments/karoryfer.pastabass) (Karoryfer) | CC0 | a Squier Bass VI: picked, and picked and muted | the grit is an amplifier's, which the synth has |
| **voice without words** | [legato vocal](https://github.com/sfzinstruments/legato_vocal_tutorial) (Karoryfer) | CC0 | an "a" on 23 notes, C3 to Bb4, with its transitions | easily sounds wrong; try it last |
| **Rhodes** | jRhodes3c by jlearman | its own; "free for use as a musical instrument" | five loudnesses | whether the samples may be passed on is not clear |
| **bandoneon** | none | – | FluidR3's "Bandoneon" is an accordion with a harmonica laid over it. FreePats has a real button accordion (CC0, 17 notes, B3 to G6), which is a cousin | a bandoneon SoundFont is offered on MuseScore's forum; its page could not be opened, so its terms are not known |
| **pedal steel** | none; paid ones only | – | the dobro stays | Freesound's search was refused, so it was not looked through |

FluidR3's "Mandolin" is its steel-string guitar, and its "Fiddle" is its violin: neither is worth cutting.

## An order

1. **The recordings that are here, where they fit:** the kit in dub, New Orleans jazz and bossa nova, the electric guitar in dub. Settings and levels, and the kit's own press roll. No new source.
2. **The mandolin and the harmonica,** the author's own. Small. The mandolin is in Cedar Point Reel as it is written, the harmonica in Perplexity Waltz.
3. **A piano.** For Ambient first, then as another player for tango, New Orleans jazz and bossa nova.
4. **Flute and brushes,** which make bossa nova.
5. **The melodica,** which makes dub.
6. **Recordings at more than one loudness,** in the engine: then the horns, the fiddle and the piano.
7. **A bandoneon,** if someone who plays one can be asked. Until then the button accordion could be tried against the harmonica.
