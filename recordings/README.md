# The recorded instruments

Each `.flac` file holds one instrument's samples, end to end, in mono. `recordings.json` says where each sample begins and how
long it is, which keys it is for, the frequency it sounds at (`root`), its gain, and its loop if it has one. The files are
marked 48 kHz whatever rate a sample was recorded at, so that a browser decodes them unaltered; `root` allows for it.
`tools/cut_recordings.py` made them from SoundFonts.

| Files | What | Terms |
| --- | --- | --- |
| `dobro.flac`, `banjo.flac`, `guitar.flac`, `upright.flac` | recordings of the author's own squareneck resonator guitar, five-string banjo, steel-string guitar and upright bass | CC0: free for any use (`CC0-1.0.txt`) |
| `fiddle.flac`, `nylon.flac`, `harmonica.flac`, `trumpet.flac`, `clarinet.flac`, `trombone.flac`, `tuba.flac` | from FluidR3 GM, by Frank Wen (2000-2002, 2008) and Toby Smithe (2008), one velocity of each, mixed to mono | MIT (`FluidR3-LICENSE.txt`) |

## How each was made

Each file was cut out of a SoundFont, and these are the commands. All seven of the first table were run again on 2026-12-28 (flac 1.5.0) and gave the
same bytes and the same entries in `recordings.json`.

### The dobro, the banjo, the guitar, the upright bass, the fiddle, the nylon-string guitar and the harmonica

`python3 tools/cut_recordings.py SOURCE BANK PROGRAM NAME`, and for the dobro a LONGEST of 6 seconds after that.

| File | Source, bank, program, name | Samples | Seconds in the file | Bytes | SHA-256 |
| --- | --- | --- | --- | --- | --- |
| `dobro.flac` | `dobro.sf2`, 0, 25, Dobro (Beard) | 22 | 95.9 | 2,376,395 | `f2a720bfcaee4e6d796a5657e6ec84e512d6e47531d68a7ea020fd71bc858238` |
| `banjo.flac` | `banjo-own.sf2`, 0, 105, Banjo draft 3 | 18 | 25.8 | 834,127 | `ac19da9bbdca21195d4b4ac27ae81c07d63e13f54b47e64a9eae351e111e78be` |
| `guitar.flac` | `guitar-d1.sf2`, 0, 25, Guitar draft 5 | 31 | 81.9 | 4,030,253 | `ebe53cb7f218267ed58733115dd5a25a59340eeb65a0cafbb6decdc93cfcd9f2` |
| `upright.flac` | `upright.sf2`, 0, 32, Upright bass | 8 | 18.3 | 613,206 | `4e106cc768aa7a1f779c4b0ceb27f2256c1728514aba7635d31fbb5fee428ed9` |
| `fiddle.flac` | `FluidR3_GM.sf2`, 0, 110, Fiddle | 14 | 15.9 | 1,095,493 | `d07312dd39b3d424f1983f256368f7574c90f1dd6f3508ae948c86512b6e9b4c` |
| `nylon.flac` | `FluidR3_GM.sf2`, 0, 24, Nylon String Guitar | 10 | 17.5 | 536,174 | `9eb0d2af28ff46c68baec9c4569acd8f1db4ec18c566864546ea90f0f905c6fc` |
| `harmonica.flac` | `FluidR3_GM.sf2`, 0, 22, Harmonica | 8 | 2.8 | 192,212 | `6c24205de8c25f44676ec3f01cfb5d2d9c8ef92c827a05f9e1cf713e32711892` |

The first four sources are SoundFonts that the author made of recordings of their own instruments. How those were made is not written down here yet, and they
cannot be had from here yet. The files that were cut have these SHA-256 sums:

- `dobro.sf2`: `3b01ac185ff1fae6455734f46ffce9b02d656ddff6ca0739ff05bacf8b41d1c5`
- `banjo-own.sf2`: `d7477a4973a3001f35fdd44474add349f6c6b42a27c36c60acc4e4fd0d4e18fb`
- `guitar-d1.sf2`: `4b83be721334eacf62173ae9a060092ac10f022ab0842939fa0597e94532b5c0`
- `upright.sf2`: `5edd1a7ae47942f5aa33fff6fb49458e1bc2f6d5793e85d5cdad7247f471c2c8`

`FluidR3_GM.sf2` is the one that the horns are from, below. What was done to the sound is what is said there of the horns, but that the four of the author's
have no loops: each sample is as long as its string rang, or for the dobro 6 seconds at most, with a fade over the last 0.3.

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

### Sounds that came with them and are no recordings

These are made by `ambient/orc/ambient.orc`, from nothing but oscillators, noise and filters. No recording was measured for them: they were made after how
the instruments work, and by ear nobody has compared them yet.

- `instr 38`, trumpet and trombone until their recordings are in: a sawtooth behind a low-pass filter that opens at the attack, and a resonance at 1300 Hz for the bell.
- `instr 39`, the clarinet until its recording is in: a square wave, for a clarinet's strong odd partials, and a little sawtooth, behind a low-pass filter.
- `instr 40`, the tuba until its recording is in: a sawtooth behind a filter that opens for a moment, and a sine at its pitch.
- `instr 93`, a press roll: noise from 1500 to 7500 Hz for the snare wires and a sine at 215 Hz for the head, struck 29.3 and 25.1 times a second by two sticks that bounce.
- `instr 95`, a woodblock: two sines, at its pitch and 1.72 times that, gone in 55 and 25 ms, and a click of noise.
- `instr 97`, a cymbal, choked or left to ring: noise, and three products of square waves whose pitches have nothing to do with each other.
- The big bass drum is the acoustic kit's kick (`instr 91`), at 47 Hz and longer.
