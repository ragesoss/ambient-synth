# To do

What is open, as of 2026-12-30. How to work here is in [CLAUDE.md](CLAUDE.md).

## For review

- Try the full sidebar in the Wheel preview. Click a repeated chord to edit that occurrence, a voice to find its instrument, or Variation to adjust how closely the lead follows the score. On a phone the same shortcuts open a sheet.
- In the preview, try a genre directly below the tunes in Music, then use Genre during playback to change bands. Check the transition between arrangements in different metres.
- Recent Evolve steps now appear in the Music placard in the preview. Tap a step for its control on the Wheel. Full screen opens with the placards tucked away.
- Check the framed prints in the preview. Licium Waves should show all 56 threads, Pale Circles all twelve columns, and Orb2 the entire disc. Look at Aestus Lagoon for a picture that still fills the screen.
- Kaleidoblot opens on Far afield in the preview. When Stray Signals adds support, combine its drifting mirrors with a different print for each chord.
- [Listening first](design/listening/README.md) and Entropy's melody memory are live. Gradually retracing evolution and changing mode across the whole score remain proposals.
- [Big Sciota](https://agpedia.org/big-sciota) has an Agpedia source in its placard. When Agpedia has articles for Red Wing and Down Yonder, add the links and use them to write the historical notes in [the placards](web/tune-notes.js).
- [Full-screen rendering brief for Stray Signals](design/listening/stray-signals.md). Compare fine lines at desktop size with the same studies at their native resolution.

## Next

- **[AI transparency](https://github.com/ragesoss/mode-collapse/issues/1):** a typography that tells a person's words from a robot's, a real introduction to About and a real preamble to the README. Later, quotes of the artists, and of the owner about each work. The introduction, the preamble and the owner's quotes are the owner's to write: ask for them, and do not make them up.

## To try on real devices

Only tried in Chrome on a computer, at a phone's size and with a made-up microphone. Not in Safari, nor on a phone:

- Press Play as soon as it appears on a first visit. Listen for a steady waltz across the first two bars while the recordings load. The conductor now takes the start time once it is ready.
- the microphone, with real music in a room
- on a phone: the Art and Wheel switch, the drawers, swiping up for placards, the microphone and the way back out of About

## Faults

- **Listening preview, unconfirmed.** The fiddle and accompaniment can sound uneven in pitch and rhythm across multiple bars of the first pass of Mode Collapse. The listener heard it only in the preview. The fixed gap on an early Play was a separate problem. With instruments loaded, Aestus Lagoon and the same random choices, the preview and the published player (b2855ab) scheduled the same 451 notes over 32 bars in Chromium. Check on the affected device with the artwork running and paused. Note the bar, audio underruns and whether the recorded instruments have loaded.
- **Dawn:** Stop in its first 10 seconds makes it louder for about 2.5 s before it fades. Probably `lineto` in Csound.
- **genres.md:** the link to Esa Lilja's paper on distortion (`iipc.utu.fi/MHM/Lilja2.pdf`) is dead.
- **The recorded kit's rimshots:** the two microphones are not lined up, so the loudest snare is a little thin. `tools/cut_kit.py`.
- **`tests/page.cjs`, "on a tablet a tap on the picture has it fill the screen":** failed once on 2026-12-30, with four suites running at once, and never again. The cause is not known. A failure now prints the whole difference.

## Later, when the owner asks

- In **[Musicianship of Theseus](research/melody-walks.md)**, use reversible melody edits to test when listeners and matchers stop recognising a tune. Try a melody matcher, then combine it with chord progression matching.
- **Instruments,** from step 3 of [the survey](research/instrument-survey.md#an-order): a soft piano (VSCO 2 CE), flute and brushes, a melodica (needs a Freesound account), then recordings at several loudnesses. No free bandoneon or pedal steel was found.
- **Three beats to the bar** for gypsy jazz, tango, dub, bossa nova, acid techno and New Orleans jazz, whose bands play everything in four (`ambient/metres.py`).
- **The author's own SoundFonts:** how they were made from the takes, and a place to get them. `recordings/README.md` has the rest.
- **Ambient:** an octave-up shimmer, a longer swell.
- **Reviews of the other genres** by somebody who did not write them. Math rock has had one.
- **Stray Signals:** its packaged audio adapter does not export `detector` and `roomDetector`, so `web/stray-signals-audio.js` comes from the kit's source archive. It could be asked to.

## Backlog: ask before starting

- MuseScore's own files (`.mscz`) as scores
- iReal Pro's shares
- Strum Machine's PDF exports

The last two have chords and no melody, so what the lead plays has to be decided.

## Decided

- **Math rock and techno punk stay as they are** for now.
- **More genres** (old-time, Irish traditional, other kinds of techno, punk rock proper) wait until the owner brings them up.
