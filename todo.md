# To do

What is open, as of 2026-12-30. The melody work is in local review. How to work here is in [CLAUDE.md](CLAUDE.md).

## Next

- **[AI transparency](https://github.com/ragesoss/mode-collapse/issues/1):** a typography that tells a person's words from a robot's, a real introduction to About and a real preamble to the README. Later, quotes of the artists, and of the owner about each work. The introduction, the preamble and the owner's quotes are the owner's to write: ask for them, and do not make them up.

## For review

- **[Musicianship of Theseus](research/melody-walks.md)** is ready to try locally. Compare the three versions, watch the lead play against the current score on the wheel, try the written score and Undo in Melody and Flow, and decide whether to publish. Listener and matcher experiments, including a combined tune and chord recognizer, are still ahead.

## To try on real devices

Only tried in Chrome on a computer, at a phone's size and with a made-up microphone. Not in Safari, nor on a phone:

- the microphone, with real music in a room
- on a phone: the swipe up for a picture's placard, the microphone's button, and the way back out of About

## Faults

- **Dawn:** Stop in its first 10 seconds makes it louder for about 2.5 s before it fades. Probably `lineto` in Csound.
- **genres.md:** the link to Esa Lilja's paper on distortion (`iipc.utu.fi/MHM/Lilja2.pdf`) is dead.
- **The recorded kit's rimshots:** the two microphones are not lined up, so the loudest snare is a little thin. `tools/cut_kit.py`.
- **`tests/page.cjs`, "on a tablet a tap on the picture has it fill the screen":** failed once on 2026-12-30, with four suites running at once, and never again. The cause is not known. A failure now prints the whole difference.

## Later, when the owner asks

- **Instruments,** from step 3 of [the survey](research/instrument-survey.md#an-order): a soft piano (VSCO 2 CE), flute and brushes, a melodica (needs a Freesound account), then recordings at several loudnesses. No free bandoneon or pedal steel was found.
- **Three beats to the bar** for gypsy jazz, tango, dub, bossa nova, acid techno and New Orleans jazz, whose bands play everything in four (`ambient/metres.py`).
- **The author's own SoundFonts:** how they were made from the takes, and a place to get them. `recordings/README.md` has the rest.
- **Ambient:** an octave-up shimmer, a longer swell.
- **Reviews of the other genres** by somebody who did not write them. Math rock has had one.
- **Stray Signals:** its packaged audio adapter does not export `detector` and `roomDetector`, so `web/stray-signals-audio.js` comes from the tag's source. It could be asked to.

## Backlog: ask before starting

- MuseScore's own files (`.mscz`) as scores
- iReal Pro's shares
- Strum Machine's PDF exports

The last two have chords and no melody, so what the lead plays has to be decided.

## Decided

- **Math rock and techno punk stay as they are** for now.
- **More genres** (old-time, Irish traditional, other kinds of techno, punk rock proper) wait until the owner brings them up.
