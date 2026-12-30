# The recorded instruments

Each `.flac` file holds one instrument's samples, end to end, in mono. `recordings.json` says where each sample begins and how
long it is, which keys it is for, the frequency it sounds at (`root`), its gain, and its loop if it has one; of a drum kit, which
stroke it is (`stroke`: the drum, and how hard, 0 to 1). The files are marked 48 kHz whatever rate a sample was recorded at, so that a
browser decodes them unaltered; `root` allows for it. `tools/cut_recordings.py` and `tools/cut_mandolin.py` made them from SoundFonts, and the last two were
made from single takes, by `tools/cut_takes.py` and `tools/cut_kit.py`.

| Files | What | Terms |
| --- | --- | --- |
| `dobro.flac`, `banjo.flac`, `guitar.flac`, `upright.flac`, `mandolin.flac`, `harmonica.flac` | recordings of the author's own squareneck resonator guitar, five-string banjo, steel-string guitar, upright bass, mandolin and chromatic harmonica | CC0: free for any use (`CC0-1.0.txt`) |
| `fiddle.flac`, `nylon.flac`, `trumpet.flac`, `clarinet.flac`, `trombone.flac`, `tuba.flac` | from FluidR3 GM, by Frank Wen (2000-2002, 2008) and Toby Smithe (2008), one velocity of each, mixed to mono | MIT (`FluidR3-LICENSE.txt`) |
| `electric.flac` | from FSBS Electric Guitar, direct (2022), by FreePats: a Fender electric guitar, as it comes out of its socket | CC0: free for any use (`CC0-1.0.txt`) |
| `kit.flac` | from Virtuosity Drums (2021), by Versilian Studios and Karoryfer Samples: a jazz drum kit, played by Austin McMahon | CC0: free for any use (`CC0-1.0.txt`) |

## How each was made

Each file was cut out of a SoundFont, or for the electric guitar and the drum kit out of single takes, and these are the commands. The first six of the first
table were run again on 2026-12-28, and the harmonica twice on 2026-12-29 (flac 1.5.0), and gave the same bytes and the same entries in `recordings.json`.

### The dobro, the banjo, the guitar, the upright bass, the fiddle, the nylon-string guitar and the harmonica

`python3 tools/cut_recordings.py SOURCE BANK PROGRAM NAME`, and for the dobro a LONGEST of 6 seconds after that, and for the harmonica `--even --speaks 40`.

| File | Source, bank, program, name | Samples | Seconds in the file | Bytes | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `dobro.flac` | `dobro.sf2`, 0, 25, Dobro (Beard) | 22 | 95.9 | 2,376,395 | `f2a720bfcaee4e6d796a5657e6ec84e512d6e47531d68a7ea020fd71bc858238` |
| `banjo.flac` | `banjo-own.sf2`, 0, 105, Banjo draft 3 | 18 | 25.8 | 834,127 | `ac19da9bbdca21195d4b4ac27ae81c07d63e13f54b47e64a9eae351e111e78be` |
| `guitar.flac` | `guitar-d1.sf2`, 0, 25, Guitar draft 5 | 31 | 81.9 | 4,030,253 | `ebe53cb7f218267ed58733115dd5a25a59340eeb65a0cafbb6decdc93cfcd9f2` |
| `upright.flac` | `upright.sf2`, 0, 32, Upright bass | 8 | 18.3 | 613,206 | `4e106cc768aa7a1f779c4b0ceb27f2256c1728514aba7635d31fbb5fee428ed9` |
| `fiddle.flac` | `FluidR3_GM.sf2`, 0, 110, Fiddle | 14 | 15.9 | 1,095,493 | `d07312dd39b3d424f1983f256368f7574c90f1dd6f3508ae948c86512b6e9b4c` |
| `nylon.flac` | `FluidR3_GM.sf2`, 0, 24, Nylon String Guitar | 10 | 17.5 | 536,174 | `9eb0d2af28ff46c68baec9c4569acd8f1db4ec18c566864546ea90f0f905c6fc` |
| `harmonica.flac` | `harmonica-own.sf2`, 0, 22, Other draft 3 | 12 | 21.6 | 1,631,112 | `8c3e93517a4a814735b3a7718ed42b3c9c98030fdab0724e3a502736b82fb0c2` |

The first four sources, and the harmonica's, are SoundFonts that the author made of recordings of their own instruments. How those were made is not written down here yet, and they
cannot be had from here yet. The files that were cut have these SHA-256 sums:

- `dobro.sf2`: `3b01ac185ff1fae6455734f46ffce9b02d656ddff6ca0739ff05bacf8b41d1c5`
- `banjo-own.sf2`: `d7477a4973a3001f35fdd44474add349f6c6b42a27c36c60acc4e4fd0d4e18fb`
- `guitar-d1.sf2`: `4b83be721334eacf62173ae9a060092ac10f022ab0842939fa0597e94532b5c0`
- `upright.sf2`: `5edd1a7ae47942f5aa33fff6fb49458e1bc2f6d5793e85d5cdad7247f471c2c8`
- `harmonica-own.sf2`: `e5439949a2bc1315baee1006909400948b9e9a6d2006f4bd05059bc8bd77e8da`

`FluidR3_GM.sf2` is the one that the horns are from, below. What was done to the sound is what is said there of the horns, but that the author's four with
strings have no loops: each sample is as long as its string rang, or for the dobro 6 seconds at most, with a fade over the last 0.3.

The harmonica has loops. Two things more were done to it, with the two options:

- `--even`: the `gain` of each sample makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others are on average, so that the keys are even.
- `--speaks 40`: some reeds took longer to speak than others. Of those the beginning is left out, as much as it takes for them to be there within 40 ms.

(Until 2026-12-29 the synth had another harmonica, FluidR3 GM's, bank 0, program 22.)

### The mandolin

**The source** is `mandolin-flatiron.sf2`, a SoundFont that the author made of recordings of their own mandolin, a Flatiron: 1,376,154 bytes, SHA-256
`76d0b9754d6122ade70fdbb76fb6b59026466dc15559fec8b3fa394a8988c1d6`. It cannot be had from here yet either. It has two presets: "Mandolin draft 3" (program 25), which is single
notes, and "Mandolin chucks" (program 27). Each of those is a whole major chord, struck over all its strings and damped at once.

**The command:** `python3 tools/cut_mandolin.py mandolin-flatiron.sf2 mandolin`. It was run twice (Python 3.13, NumPy 2.4.4, flac 1.5.0), with the same bytes and the same entry
both times: `mandolin.flac`, 16 samples, 14.3 seconds, 454,873 bytes, SHA-256 `ebc69efe5f60daa9760a6026e3f68e338a42d2cb6732557e73076f68d666c30f`.

**Which key is what.** Four of the samples are single notes, for the keys from 36 up. The other twelve are the chops: chords on C, E, G and A, each struck in three ways, which
the SoundFont has by velocity (60, 100 and 127 were taken). They lie at the keys 0 to 35, where no mandolin has a note, by the chord's root: a chop on C is key 0, 12 or 24, whichever
of the three, on C sharp 1, 13 or 25, and so on. **So a chop is not to be played for each note of a chord, but once.**

**What was done to the sound** is what is said of the horns, and the `gain` of each sample makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others.

**What the synth adds when it plays them** is in `ambient/samples.py` (`VOICES`, `CHOPS`, `chop` and the instrument at 800 + n): the voice's trims (32.3 dB for a melody, 28.3 for the rhythm part,
29.0 for chords, and 5.2 more for a chop); the three chops of a chord in turn; and the softer a string is struck, the duller. There is no minor chop: minor chords are struck string by
string from the single notes, and as short.

### The trumpet, the clarinet, the trombone and the tuba

**The source** is `/usr/share/sounds/sf2/FluidR3_GM.sf2` from Debian's package fluid-soundfont-gm 3.1-6: 148,398,306 bytes, SHA-256
`74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0`. Inside, it calls itself "Fluid R3 GM", of "Feb 24. 2008".

**The commands,** from the top folder of this repository, with no LONGEST, and with `tools/cut_recordings.py` as it was for the seven others:

```
python3 tools/cut_recordings.py /usr/share/sounds/sf2/FluidR3_GM.sf2 0 56 trumpet
python3 tools/cut_recordings.py /usr/share/sounds/sf2/FluidR3_GM.sf2 0 71 clarinet
python3 tools/cut_recordings.py /usr/share/sounds/sf2/FluidR3_GM.sf2 0 57 trombone
python3 tools/cut_recordings.py /usr/share/sounds/sf2/FluidR3_GM.sf2 0 58 tuba
```

They were run twice (Python 3.13, NumPy 2.4.4, flac 1.5.0), with the same bytes both times. Another version of flac can pack the same samples into other bytes.

| File | Bank, program, name | Samples | Seconds in the file | Bytes | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `trumpet.flac` | 0, 56, Trumpet | 6 | 2.4 | 158,602 | `c06c2522857ee57cb99e615f0e37513b6de936f3858ca81d3627e37712c7cf61` |
| `clarinet.flac` | 0, 71, Clarinet | 14 | 3.1 | 125,081 | `a198ab7bcd0f24b8966ddccae4d344faafedfe674e6f679508827538936a49e8` |
| `trombone.flac` | 0, 57, Trombone | 13 | 4.7 | 213,635 | `8163447c9ede509b44458f11f3d0712e7dc0f603be16f248526552e1d046f6ec` |
| `tuba.flac` | 0, 58, Tuba | 8 | 2.0 | 63,842 | `661fdc64fbe2aea92da83b7b20273371a7a7a86ab7f91df565a1da7f519b8757` |

The seconds are at the 48 kHz that the files are marked with. The samples themselves are at 44.1 kHz.

**Which MIDI keys each sample is for,** low to high, as the SoundFont has them:

- trumpet: 0–66, 67–71, 72–75, 76–83, 84–90, 91–108
- clarinet: 0–53, 54–56, 57–59, 60–62, 63–65, 66–68, 69–70, 71–72, 73–74, 75–76, 77–78, 79–80, 81–82, 83–127
- trombone: 0–43, 44–46, 47–48, 49–51, 52–54, 55–58, 59–60, 61–63, 64–65, 66–67, 68–70, 71–72, 73–96
- tuba: 0–24, 25–29, 30–34, 35–39, 40–44, 45–49, 50–54, 55–72

**What was done to the sound** is only what the tool does:

- The clarinet's samples are pairs, left and right: they are added together. The other three are mono in the SoundFont.
- What sounds at velocity 100 is taken. Nothing is lost by that: these four presets have the same samples at every velocity, and differ in filters and loudness.
- Every sample has a loop. It is kept as it is, and the sample ends 64 frames after it, which repeat its beginning. What the SoundFont has after a loop is left out.
- Each sample is brought to a peak of 0.98, and its `gain` in `recordings.json` takes that back.
- The SoundFont's tuning is in `root`. Its envelopes, filters, vibrato, chorus and reverb are left out.
- There was no shortening, fading, filtering or retuning, and no sample was left out.

**What the synth adds when it plays them** is not in the files. It is in `ambient/samples.py` (`Horn`, `SPEAKS`, `VOICES` and the instrument at 700 + n), and
what a note is told is in `ambient/genres.py` (`Breath`):

- loudness: each voice's trim (trumpet 16, clarinet 11, trombone 13, tuba 11 dB), and a correction for each sample of −3.5 to +8 dB, so that the keys are about even;
- the attack: a note begins sooner by what its recording takes to speak (2 to 88 ms), or part of that beginning is left out; tongued notes fade in over 7 ms and slurred ones over 30;
- a low-pass filter that opens as the note is blown harder; the swell of a long note; a release of 45 ms at most;
- vibrato, which begins late and widens (trumpet 5.7, clarinet 6.1, trombone 5.2 times a second), scoops, slides, falls, a growl, and a slow drift of the pitch.

**Whose recordings they are.** The SoundFont's own information says "Frank Wen 2000-2002, 2008; Toby Smithe 2008" and "Licensed under the MIT License." Its README
says that it "was constructed in part from samples found in the public domain that I edited/cleaned/remixed/programmed and largely from
recordings of my own and in conjunction with the people below who helped along the way": Suren M. Seron, Scott Hanan, Steve Aupperle, Chris
Gillman, Alex Taubr, Chris Prola, Andrew Klenk, Winfried Hubbe, Dylan, Tim, Gort, Uros Katic and Ethan Winer. It does not say which
instrument is whose, or which samples were found. So for these four that is not known. The terms are MIT (`FluidR3-LICENSE.txt`).

### The electric guitar

**The source** is the sound bank "Electric Guitar FSBS (direct)" by FreePats, version 2022-09-11, which has [a page](https://freepats.zenvoid.org/ElectricGuitar/clean-electric-guitar.html)
and [a repository](https://github.com/freepats/electric-guitar-FSBS-direct) of its own. The archive with its takes as FLAC files is
[EGuitarFSBS-direct-SFZ+FLAC-20220911.7z](https://github.com/freepats/electric-guitar-FSBS-direct/releases/download/2022-09-11/EGuitarFSBS-direct-SFZ+FLAC-20220911.7z):
77,076,723 bytes, SHA-256 `7ab2a4551bb8847342d6fd10cc56e0642fcaf43f3be8d665269c4dc9bfbbd599`. The takes are 48 kHz, 24 bits, mono.

**The command,** from the top folder of this repository. SOURCE is the folder `samples/bridge` of the archive (the pickup next to the bridge):

```
python3 -I tools/cut_takes.py SOURCE electric 4 E2_s1_04 A2_s2_03 D3_s3_01 E3_s3_02 G3_s4_04 B3_s5_04 'C#4_s5_02' \
    E4_s6_03 G4_s6_03 C5_s6_02 D5_s6_03 F5_s6_02 'G#5_s6_03' 'C#6_s6_04'
```

It was run twice (Python 3.13, NumPy 2.4.4, flac 1.5.0), with the same bytes and the same entry both times: `electric.flac`, 14 samples, 56.0 seconds, 1,199,186 bytes,
SHA-256 `90ed66eac6367cb963c02628da260c9ead511235c2360c36a1497c9f43900a6a`.

**Which takes.** The bank has 19 notes, each on one string, with four hard strokes of nearly every one, and soft ones of most. A take's name says its note, its string (s1 is the lowest here)
and which of the four it is. These 14 are hard ones. They were chosen by measurement, and not by ear: of each note the take that is most like its neighbours in how bright it is and how it
dies away, with little noise before the pick. They are for these MIDI keys, low to high: 0–42, 43–47, 48–51, 52–53, 54–57, 58–60, 61–62, 63–65, 66–69, 70–73, 74–75, 76–78, 79–82, 83–127.

**What was done to the sound** is only what the tool does:

- Each sample begins 2 ms before the string is let go. The pick's slide on the string before that, up to 31 ms, is left out. It fades in over 1 ms.
- It is 4 seconds long, with a fade over the last 0.3.
- Its `root` is the pitch that it was measured at, within 3 cents of its note.
- Its `gain` makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others: in the bank each take has a peak of its own.
- There was no filtering, retuning or looping, and no amplifier: that is the synth's.

**What the synth adds when it plays them** is not in the files. This is a guitar without an amplifier, and thin by itself:

- a loudspeaker, always: the opcode `Speaker` in `ambient/orc/ambient.orc`. It was fitted to what the makers' own amplifier did to the same guitar, which can be heard in
  their [clean bank](https://github.com/freepats/electric-guitar-FSBS-clean/releases/download/2026-08-07/EGuitarFSBS-clean-bridge-small-SFZ+FLAC-20260807.7z) (2026-08-07, CC0 too):
  13 takes of it were compared with the direct ones in thirds of an octave, and from 60 Hz to 9 kHz the fit is 0.8 dB off (rms). Of its boom near 125 Hz only half was kept. No sample of that bank is here;
- an amplifier, when a band plays it (`instr 7` to `9`, and `Amp` in `ambient/genres.py`): all strings of a part go through one, which breaks up as it is turned up or they are struck harder;
- how hard a string is struck: the softer, the duller (`instr 800 + n` in `ambient/samples.py`); a string that is hammered or tapped has no pick, its first 14 ms,
  and the sample of any key up to two away, so that a note which comes again and again is not each time the same;
- for a band's second guitar the samples of keys three higher, another loudspeaker, and another place, so that the two do not sound like one;
- harmonics, a hand on the strings, slides and vibrato, and the voice's trims (36.2 dB for a melody, 29.2 for the rhythm part, 37.3 for chords).

**Whose recording it is.** The bank's README says: "Sound bank made by direct sampling a Fender electric guitar (basic model) using an audio interface with dedicated instrument inputs",
and "Published under the terms of Creative Commons CC0 public domain dedication". It names no player and asks for no credit.

### The drum kit

**The source** is [Virtuosity Drums](https://github.com/sfzinstruments/virtuosity_drums), at commit `9f04cf9a734527edfbb0a4eee1f674e45bbf71bc` of 2026-04-21. The takes are 48 kHz, 24 bits,
one file to a stroke and a microphone. The 85 that are used here were fetched one at a time from raw.githubusercontent.com at that commit, and have the sums that the repository's own listing has.

**The commands.** A clone of the repository has the same files. It is large (1.2 GB):

```
git clone https://github.com/sfzinstruments/virtuosity_drums && git -C virtuosity_drums checkout 9f04cf9a734527edfbb0a4eee1f674e45bbf71bc
mkdir takes
cp virtuosity_drums/Samples/{kickmic,mid,oh,snaremic}/*/*.flac virtuosity_drums/Samples/{oh,snaremic}/snare/*.wav virtuosity_drums/Samples/perc/oh/woodblock/*.wav takes/
python3 -I tools/cut_kit.py takes kit
```

The last one was run twice (Python 3.13, NumPy 2.4.4, flac 1.5.0), with the same bytes and the same entry both times: `kit.flac`, 58 samples, 34.4 seconds, 1,795,032 bytes, SHA-256
`b4c63ee96da4879f8da7632864a92ba388df82a82bc17f62cee5a7b878b2d7ab`. (The first 46 are as they were before the roll and the woodblock came.) The table `STROKES` in `tools/cut_kit.py` says which takes and which microphones each stroke is from:

| Drum | How hard, and how many takes of it | Microphones | Seconds |
| --- | --- | --- | --- |
| kick, with the snare wires off | 0.5: 2, 0.9: 3 | the kick's own, and one in the middle of the kit | 0.40, 0.45 |
| snare | 0.2, 0.45, 0.65: 3 each, in the middle of the head; 0.9: 3 rimshots | the snare's own, and the overheads | 0.22 to 0.50 |
| rim: a cross-stick | 0.7: 2 | the same | 0.20 |
| hi-hat, closed | 0.2, 0.4, 0.8: 3 each | the overheads | 0.16 to 0.26 |
| hi-hat, half open | 0.5, 0.9: 2 each | the overheads | 0.60, 0.80 |
| ride | 0.4, 0.8: 2 each | the overheads | 0.80, 0.90 |
| crash | 0.9: 2 | the overheads | 2.20 |
| high tom, low tom | 0.5, 0.9: 2 each | the middle one, and the overheads | 0.40 to 0.65 |
| press roll | 0.35, 0.6, 1.0: 2 each, from 2 and from 7 s on in one long roll | the snare's own, and the overheads | 1.60 |
| woodblock, the low one | 0.35, 0.55, 0.95: 2 each | its own | 0.25 |

How hard a stroke is, 0 to 1, is what the synth goes by. It says about where the take stands among the strengths that the library has, and was not measured. The takes were chosen by
measurement, not by ear: alike in loudness and colour, so that taking turns is not heard as an accent.

**What was done to the sound** is only what the tool does:

- The two channels of a pair of microphones are added together, and so are the near microphone and the farther one, as loud as they are. The farther one is moved by up to 8 ms to where it is
  most like the near one, for sound takes a while to get there.
- Each sample begins 1 ms before the stick is there and is as long as the table says, with a fade over the last third. (The cymbals rang for longer than that.) A roll begins at the
  quietest moment between two of its strokes, and fades over its last 0.1 s.
- Its `gain` makes its loudest 0.4 s as loud (ITU-R BS.1770) as those of the others. How loud the drums are beside each other is therefore not in the files, but in `DRUMS` in `ambient/samples.py`.
- There was no filtering, compression, retuning or reverberation. What room there is was in the microphones.

**What the synth adds when it plays them** is not in the files. It is in `ambient/samples.py` (`stroke`, `DRUMS`, `TOMS` and the instrument at 900 + n):

- which sample: the one that was struck about as hard, and of those the next in turn;
- loudness: the voice's trim (16.5 dB), a level for each drum, and how hard it is struck. In dub, New Orleans jazz and bossa nova that is another mix (`MIXED`), where each drum is as loud
  as the modelled one that the genre was made with, and not brightened;
- a roll that grows until it stops, for as long as the band wants it;
- a parade's bass drum: the kick, read at 0.6 of its speed;
- brightness, as whoever mixes a rock band adds it: 12 dB above 3 kHz for the kick, 3 for the snare and the toms;
- toms at other pitches: a sample is read faster or slower, 183 Hz being the high one's own and 117 the low one's;
- a place for each, a little reverberation, and the hand or the foot that stops a cymbal.

**Whose recording it is.** The repository calls it an "entry by Versilian Studios and Karoryfer Samples" for a contest in 2021. Its README says that it was "recorded at Virtuosity Musical
Instruments in Boston, MA" and "features performances by drummer Austin McMahon on the shop's 'house kit'". Its licence is CC0 1.0, word for word the text in `CC0-1.0.txt`. It asks for no credit.

### Sounds that came with them and are no recordings

These are made by `ambient/orc/ambient.orc`, from nothing but oscillators, noise and filters. No recording was measured for them: they were made after how
the instruments work, and by ear nobody has compared them yet.

- `instr 38`, trumpet and trombone until their recordings are in: a sawtooth behind a low-pass filter that opens at the attack, and a resonance at 1300 Hz for the bell.
- `instr 39`, the clarinet until its recording is in: a square wave, for a clarinet's strong odd partials, and a little sawtooth, behind a low-pass filter.
- `instr 40`, the tuba until its recording is in: a sawtooth behind a filter that opens for a moment, and a sine at its pitch.
- Until the drum kit's recording is in, and on the other kits, these three too. `instr 93`, a press roll: noise from 1500 to 7500 Hz for the snare wires and a sine at 215 Hz for the head, struck 29.3 and 25.1 times a second by two sticks that bounce.
- `instr 95`, a woodblock: two sines, at its pitch and 1.72 times that, gone in 55 and 25 ms, and a click of noise.
- `instr 97`, a cymbal, choked or left to ring: noise, and three products of square waves whose pitches have nothing to do with each other.
- The big bass drum is the acoustic kit's kick (`instr 91`), at 47 Hz and longer, until the recording is in.
- In bossa nova the snare drum that stands in for the brushes (`instr 92`), always: the recorded kit was played with sticks.
- The mandolin until its recording is in: a plucked string like the others.
- `instr 89` and `instr 90`, the electric guitar until its recording is in: a plucked string (Csound's `pluck`) through the loudspeaker above, and for a band through its amplifier too.
- The drum kit has the acoustic kit (`instr 91` to `97`) in its place until its recording is in.
