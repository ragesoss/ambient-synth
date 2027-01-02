# To do

What is open, as of 2027-01-01. How to work here is in [CLAUDE.md](CLAUDE.md).

## For review

- **[Lando’s Wager](https://modecollapse.ragesoss.com/lando-s-wager/)**. The score gives no tempo. Start at 60 in two (120 quarter notes a minute), with straight eighths. Listen for the half-bar rests and compare the return to B minor with another band.
- **Stray Signals 0.20.0.** Try [Golden Land in techno with Unravel](https://ragesoss.github.io/mode-collapse-preview/golden-land-o-dreams-techno/unravel/?evolve=100&perf=1) on a physical iPad. Check the still against the Music shelf, long playback, changes of band and returning from Wheel. Stats covers the music heap. The extra memory used by the Unravel worker is separate.
- **The painted scroll on a physical iPad.** Play [Golden Land o’ Dreams in techno with The painted scroll](https://modecollapse.ragesoss.com/golden-land-o-dreams-techno/the-painted-scroll/) for several passes. Check the paper moves smoothly through rests and the brush follows the melody. Switch to [Kaleidoblot](https://modecollapse.ragesoss.com/golden-land-o-dreams-techno/kaleidoblot/) and back during playback.
- **[The painted scroll](https://modecollapse.ragesoss.com/mode-collapse/the-painted-scroll/)** on a phone. Compare By phrase and By chord. Hold a colour, watch the paint reach the peaks and try a new seed.
- **[Golden Land o' Dreams](https://modecollapse.ragesoss.com/golden-land-o-dreams/)** in C with a fiddle and string band. Listen for the B7 going into the third strain, the long C and the three pickup notes. Compare the two 39-bar passes with other bands.
- **Classic tablet view.** In portrait, open SF12 full screen and swipe right to Spectrogram. It should stay upright from its first frame. Autumn leaves composite should still turn.
- **[Light & Ink](https://modecollapse.ragesoss.com/mode-collapse/light-ink/)** from Stray Signals 0.17.0. Check the still app icon on a phone.

- [Techno](genres.md#variations-within-a-genre). Try Mode Collapse with Evolve off. Hold the blend just before the bass comes in, then cue another style. Check the change of chart speed when dubstep or future bass comes in at the top. Try the same approach to variations with Irish guitar once the strums are settled.

- **Evolve on the musical form.** Compare Once per pass, Every section and Every phrase on Mode Collapse and on Down Yonder with its shorter middle part. Leave only tempo unlocked to hear the difference between a whole-pass transition and a short one. Try Every bar over Techno's changes of chart speed. Listen for mode changes at section starts and key changes at the top. The previous timer is available by turning off Follow musical form in the full Evolution controls.

- [Seven electronic arrangements](genres.md#electronic-arrangements). Check the hat rolls in trap, the chord swells in future bass and the swing of UK garage. Chart speed starts at 1× in dubstep and future bass and 2× in the other five.

- [Em's Dash](https://modecollapse.ragesoss.com/em-s-dash/) opens with a fiddle and Irish guitar. Check how the new triplets lead into four and back to one, the accent on three and the quick change from F to B7. Try Irish traditional on a reel and a waltz too.

- [Player API](player.md). Check the first published offline ZIP on a physical WebKit device. After a long tune and a full Stop, check that the speakers are released and the next Play starts promptly.
- Chatbot Psychosis is ready to hear in the player. Check the fiddle over the two B/G changes at the ends of the second and third parts, and the chromatic run in the third part. The MusicXML export and catalog entry now play through the same arrangement code. Try switching both to bossa nova and dub.
- [Listening first](design/listening/README.md) includes melody memory in Entropy, Flow and Kaleidoblot. The mirrors of Far afield now move across chord changes. The arrow beside Evolve opens Amount and Speed. Silent atmosphere stays off. Gradually retracing evolution and changing mode across the whole score remain proposals.
- [Big Sciota](https://agpedia.org/big-sciota) has an Agpedia source in its placard. When Agpedia has articles for Red Wing and Down Yonder, add the links and use them to write the historical notes in [the placards](web/tune-notes.js).
- **Stray Signals 0.16.1.** Compare Harmonium's opening with the same passage several passes later, then try the same tune with another band. Check [full-screen rendering](design/listening/stray-signals.md) on a physical high-resolution display, especially the symmetry of Kaleidoblot's folds when a third chord interrupts a change. Try Moving center and Zoom independently.

## Next

- Try half-time and double-time feel in bluegrass and jazz. Keep the melody, harmony and tempo steady while the rhythm section changes how it marks the pulse. Explore how the band moves into the new feel and back within a song, and how Evolve could make that choice. Chart speed remains independent.

- **[AI transparency](https://github.com/ragesoss/mode-collapse/issues/1):** a typography that tells a person's words from a robot's, a real introduction to About and a real preamble to the README. Later, quotes of the artists, and of the owner about each work. The introduction, the preamble and the owner's quotes are the owner's to write: ask for them, and do not make them up.

## To try on real devices

Only tried in Chrome on a computer, at a phone's size and with a made-up microphone. Not in Safari, nor on a phone:

- Press Play as soon as it appears on a first visit. Listen for a steady waltz across the first two bars while the recordings load. The conductor now takes the start time once it is ready.
- Switch genres while playing, especially between arrangements in different metres.
- Check that Licium Waves keeps all 56 threads visible at full height when the phone turns. Try the Wheel shortcuts to a chord, instrument and melody control with the glow extending behind them.
- the microphone, with real music in a room
- on a phone: the Art and Wheel switch, the drawers, swiping up for placards, the microphone and the way back out of About

## Faults

- **Silent preview on iPad.** Art ran for about 20 minutes while the preview was inaudible when checked. Production played on that iPad. The two sites serve identical synth code. A saved volume of zero reproduces the symptoms in WebKit. Tap **Stats** by Art and Wheel in the preview and check the volume and synth signal during silence on the device.
- **Long playback on iPad.** With decimal timestamps and a check for impossible jumps, preview be04c5e kept going for about ten minutes on the iPad, past the earlier four-minute freeze. Leave [Golden Land in techno with Harmonium and the performance overlay](https://ragesoss.github.io/mode-collapse-preview/golden-land-o-dreams-techno/harmonium/?evolve=100&perf=1) running longer. Tap the overlay for the memory trend and any issues. The music heap covers the score worker's allocator. Safari's total tab memory is unavailable.
- **Audio under load.** In Chromium with a simulated touch screen, Golden Land in techno had intermittent audio underruns with The painted scroll and in sound-only mode on a busy machine. A later run with one to three painters had none. Compare both displays over a long session on the target device. Where supported, `modeCollapse.status().dropouts` counts underruns since the page opened.
- **Listening preview, unconfirmed.** The fiddle and accompaniment can sound uneven in pitch and rhythm across multiple bars of the first pass of Mode Collapse. The listener heard it only in the preview. The fixed gap on an early Play was a separate problem. With instruments loaded, Aestus Lagoon and the same random choices, the preview and the published player (b2855ab) scheduled the same 451 notes over 32 bars in Chromium. Check on the affected device with the artwork running and paused. Note the bar, audio underruns and whether the recorded instruments have loaded.
- **Dawn:** Stop in its first 10 seconds makes it louder for about 2.5 s before it fades. Probably `lineto` in Csound.
- **genres.md:** the link to Esa Lilja's paper on distortion (`iipc.utu.fi/MHM/Lilja2.pdf`) is dead.
- **The recorded kit's rimshots:** the two microphones are not lined up, so the loudest snare is a little thin. `tools/cut_kit.py`.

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
- **More genres** (old-time, other kinds of techno, punk rock proper) wait until the owner brings them up.
