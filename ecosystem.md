# Ecosystem

Other projects that do what the ambient synth does, or a part of it: what each one does, and the ideas it is based on.
Taken from their own pages, papers, manuals and code, 2026-12-26.

## Endless generated music

Like the synth's own page: music made while you listen, not a recording.

### [Generative.fm](https://play.generative.fm)

By Alex Bainter. In the browser, free; [the pieces' code](https://github.com/generativefm/generators) is MIT.

**What it does.** More than 50 ambient pieces, each a small program that plays recorded samples for as long as you listen.
You choose a piece rather than adjust one.

**Ideas.** Brian Eno's generative music: build a system and let it make the music, so that no repetition can be heard.
Bainter's [introduction to the subject](https://medium.com/@alexbainter/introduction-to-generative-music-91e00e4dba11)
starts from the track "2/1" on Eno's *Music for Airports*: tape loops of one note each, all of different lengths, which keep
meeting in new ways. [Eno Machine](https://github.com/generativefm/generators/blob/master/packages/piece-eno-machine/src/piece.js)
does the same with a piano, each note of a chord coming back at its own interval of 20 to 60 seconds. Another piece uses a
Markov chain, where each step is drawn from what followed the last one in some existing music:
[the remix of Aphex Twin's "aisatsana"](https://github.com/generativefm/generators/blob/master/packages/piece-aisatsana/src/piece.js)
makes new phrases out of the original's.

### [musicbox](https://github.com/benaskins/musicbox)

By Ben Askins. A program for the command line, with [a player for the browser](https://bazz123.github.io/musicbox-web/) by
bazz123; CC BY-SA 4.0.

**What it does.** Layered drones, or ambient techno, from an engine written in Rust. The browser player runs the same engine
and adds a choice of key, scale and tuning, and a mixer.

**Ideas.** All of the sound is synthesised, from parts with a long history: Karplus-Strong plucked strings, a bucket-brigade
delay, drums after the TR-808, and Dattorro's plate reverb, taken from the Clouds module by Mutable Instruments. In the
browser player a piece grows from a seed: the same seed always plays the same piece.

### [cloud-5](https://github.com/gogins/cloud-5)

By Michael Gogins. In the browser; the software is LGPL 2.1, the music CC BY-NC-SA 4.0.

**What it does.** A toolkit for writing music that lives on a web page, and [the pieces](https://gogins.github.io/) made
with it. Some end, some play for ever, and some have controls for the listener. It plays through Csound, as the synth does.

**Ideas.** What the [paper](https://gogins.github.io/cloud-5.pdf) calls cloud music: the piece is a program that runs in the
listener's browser, as an alternative to a recording, a download or a stream. Algorithms write the notes.
[Cloud Music No. 1](https://gogins.github.io/cloud_music_no_1.html) reads them off a moving picture, and
[No. 2](https://gogins.github.io/cloud_music_no_2.html) turns the orbit of a chaotic system into a flow of chords. The
handling of chords and voice-leading follows Dmitri Tymoczko's music theory. For writing patterns while they play, it
includes Strudel, a version for the browser of the TidalCycles language.

### [PyChimes](https://pychimes.pages.dev)

By PeaceDrone. In the browser.

**What it does.** Wind chimes that play themselves, with sliders for the wind, its gusts, the overtones and the reverb, and a
choice of scale. Python runs in the browser through Pyodide, as it does here, but in PyChimes it makes the sound as well as
choosing the notes.

**Ideas.** [A model of the wind](https://pychimes.pages.dev/readme.html), not of a musician: the harder it blows, the more
often and the harder the chimes are struck, at random moments. One slider runs from chance to notes that agree and move
smoothly. Wind chimes were also Eno's
[example, in 1996](https://intermorphic.com/archive/sseyo/koan/generativemusic1/), of generative music that had long existed.

### [Wotja](https://wotja.com)

By Tim and Pete Cole (Intermorphic). For Apple's systems, Windows and Android; free, with a paid Pro mode.

**What it does.** A studio for generative music: hundreds of templates to combine and edit, each with generators that write the
notes and a synthesiser that plays them. It can also send its notes to other instruments, as MIDI.

**Ideas.** Chance held within rules. [Each generator](https://wotja.com/guide/) follows rules for the scale, the harmony, the
rhythm and which note may come next, and a pattern can be made from a text. Wotja continues Koan, which the Coles began in
1990 and with which Eno made *Generative Music 1* in 1996. By [their account](https://wotja.com/about/), Eno coined the term
"generative music" while working with it.

## Fiddle tunes and bluegrass

Like the presets that play a tune: a melody varied as a player would vary it, or a band to play it with.

### [LOERIC](https://github.com/amerotz/loeric)

By Marco Amerotti, with Bob L. T. Sturm, Steve Benford and Craig Vear. A Python program that plays through a MIDI
instrument; GPL-3.0.

**What it does.** Performs Irish dance tunes. From a plain tune, in MIDI or ABC, it makes a performance with ornaments, swing,
and changes of loudness and speed. It can be set to respond to a musician who plays along, such as by playing softly when
they do.

**Ideas.** A written tune holds only its most important notes; the player supplies ornament and variation. The
[first paper](https://zenodo.org/records/10113020) puts what players know into rules instead of training a model on
recordings. Each note is scored for how much it matters: how often it occurs, whether it falls on a strong beat or after a
leap, how long it is. The scores, inspired by the Irish musician and theorist Tomás Ó Canainn, decide how likely the note is
to get a cut, a roll or a slide. An earlier example of the approach is the KTH rule system for expressive performance.

### [banjo-grammar](https://github.com/rrherr/banjo-grammar)

By Ryan Herr, for [a talk in 2018](https://www.deconstructconf.com/2018/ryan-herr-lets-program-a-banjo-grammar). A Python
notebook; MIT.

**What it does.** Turns a plain melody into bluegrass banjo style, as sheet music and sound.

**Ideas.** Music is a language, so a grammar can describe it. This one is context-free, a kind used for the structure of
sentences: its rules expand each note of the melody, according to its length, into a phrase for the banjo, such as a forward
roll or the note and a pinch. Where several rules fit, one is picked at random, which gives "Happy Birthday" over 9 billion
arrangements. The rules began as Herr's own way of learning to arrange a melody, years before they were code.

### [Band-in-a-Box](https://www.pgmusic.com)

By PG Music. For Windows and Mac; paid.

**What it does.** Type in a song's chords and choose a style, and it arranges and plays the song with a whole band. It can add
a solo: its [bluegrass soloists](https://www.pgmusic.com/addons.soloists.php) play banjo, guitar, mandolin, fiddle and piano.

**Ideas.** Chord symbols and a style are enough to make an accompaniment. Its
[RealTracks](https://www.pgmusic.com/manuals/bbw2026full/chapter7.htm) are recordings of studio musicians, several bars at a
time, that follow the song's chords. Its [Embellisher](https://www.pgmusic.com/manuals/bbw2026full/chapter6.htm) starts from
the fact that musicians almost never play a melody exactly as written: it changes the timing and adds grace notes, slurs and
extra notes, differently every time. And as a player's solo draws on the melody as well as the chords, so
[can its own](https://www.pgmusic.com/manuals/bbw2026full/chapter9.htm).

### [Strum Machine](https://strummachine.com)

By Luke Abbott. In the browser, and for iOS and Android; paid, by subscription.

**What it does.** Backing tracks for practising bluegrass and old-time music, on guitar, upright bass and mandolin. It has over
1,000 songs, plays them in any key at any speed, and takes new ones as typed chords.

**Ideas.** Single notes, chords and strums, recorded on real instruments, are joined together as it plays. So the sound is
that of real players, yet any chords will do. It stands in for the people you would otherwise need to practise with.

### [Jam Trainer](https://jamtrainer.com)

By Mark Rocka. In the browser; eight songs free, the rest paid.

**What it does.** The same kind of practice band, with banjo and spoons as well as guitar, bass and mandolin. It can also play
a tab along with the band, and show everyone in a jam the same chart at the same time.

**Ideas.** Recorded samples joined to follow a chart, as in Strum Machine. Its maker, a banjo player,
[built it](https://jamtrainer.com/about) to practise for jams with a full band, and holds that what matters is to learn to
hear a melody and play around it, more than to learn set arrangements.

## Notes from your own page

Like `notes-1.js`: sounds that another web page can play.

### [smplr](https://github.com/danigb/smplr)

By danigb. A JavaScript library; MIT.

**What it does.** Sampled instruments for web pages: pianos, mallets, drum machines, a Mellotron, and the General MIDI set. A
note can be set to begin at a time on the browser's audio clock, and a score can be rendered to a file.

**Ideas.** No setup: the samples are online already, so a page needs no server of its own. They are open collections made by
others, such as Benjamin Gleitzman's sound fonts for the web and the Versilian Community Sample Library.

### [SuperSonic](https://github.com/samaaron/supersonic)

By Sam Aaron, the author of Sonic Pi. For web pages, and as a program of its own; AGPL-3.0; in alpha.

**What it does.** Runs a version of scsynth, SuperCollider's sound engine, in a web page. The page defines the instruments and
sends timed messages, which are played to the sample.

**Ideas.** SuperCollider's third version separated the language that writes the music from the engine that makes the sound. The
two exchange only messages (OSC), so any program can drive the engine. The ambient synth divides the work in a similar way:
Python chooses the notes, and Csound plays them.
