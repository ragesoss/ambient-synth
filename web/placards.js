// What is said of each picture under "About": the placard that Stray Signals has for it (how it is made, and what notes do to it), and then this, which is ours: how our
// music is given to it, as art.js does it. So whoever changes that changes this too. HTML
const link = (preset, text) => `<a href="#${preset}">${text}</a>`;
const WAYS = "The tonic's is another each time the music begins, by chance, or the one that you choose under Voices. There you can also stay with one, or have them in random order.";
export const OURS = {
  "SF12": [
    "Every note of the bass, the melody and the arpeggio is a collision. The bass throws off the widest forks. A melody note adds a track that curls: the higher it lies in the octave above the home note, the wider the curl, and in a fast run they are all tighter. A bass and a melody note together make the biggest collisions, and a note of the arpeggio only knocks a small curl loose.",
    "Chords and drums leave no tracks."],
  "Glider": [
    "The bass lights one of the two travellers, and the melody the other. Each move lands on a beat, and takes as many beats as come nearest to Protonk's own pace, 1.2 seconds.",
    "<b>What breaks it:</b> a note of the melody that is not in the key, and that falls on a beat. The triangle turns amber, and from the next meeting only one traveller goes on. The next such note makes it two again. Passing notes between the beats only light it, and so does whatever the bass does. Chords, arpeggio and drums do not reach it.",
    "<b>When that happens:</b> mostly where the harmony borrows a chord from outside the key, and the melody goes with it. The commonest is the raised fourth over a II, on its way to the V, as in " + link("down-yonder", "Down Yonder") + ". There is the raised seventh over the V of a minor key, in " + link("mode-collapse", "Mode Collapse") + ", and there are the notes of a ♭VI, in " + link("perplexity-waltz-bossa-nova", "Perplexity Waltz as a bossa nova") + ", which breaks it every ten to thirty seconds.",
    "Where the melody stays in the key on every beat, the two stay together, as in " + link("red-wing-dub", "Red Wing as dub") + "."],
  "In Passing": [
    "The bass lights the round ends of the pencils, and the melody the square ones. Every move lands on a beat.",
    "A note of the melody that is not in the key, and that falls on a beat, pushes one of the seven pencils ahead of the others. Which one it is depends on the note. From then on the seven no longer come home together. It is the same kind of note that breaks Glider; here nothing mends it, until the music is stopped and begun again."],
  "Overtone": [
    "The beat carries the sun round, once in 24 beats. The bass sways the broadest leaves, a long note for longer. A melody note ripples through the middle ones, and begins the further along the higher it lies in the octave above the home note. A note of the arpeggio runs off quickly to the thinnest.",
    "Low drums open a gap that runs up the leaves, and the others one that runs down. The chord bends the light in the disc: one way for the chord on the home note, the other way for one a tritone from it."],
  "Substrate": [
    "Only the melody draws, a line for every note, so a fast passage is seen to fill the sheet. A note on the beat strikes the strongest line, one halfway between two beats a weaker one, and those in between the weakest.",
    "Each of the twelve notes always has the same colour, whatever the octave, and the same lean. They are counted from the home note, so a phrase that comes back has its colours again, and has them in any key. When the music stops the drawing stays, to be looked at."],
  "Aestus Lagoon": [
    "The beat carries the waves along. The bass lifts a ridge that rolls on through the ones beside it, the melody throws up spray, notes of the arpeggio skip along a crest, and drums send ripples out both ways, the hi-hats the finest. The higher a note lies in the octave above the home note, the further to the right it begins.",
    "The chord moves the whole sea: the chord on the home note raises the water, one a tritone from it lowers it, and those in between tilt it to one side or the other."],
  "Entropy": [
    "It goes from one pattern to another with the harmony, and each new pattern has fully arrived just as the chord changes. There are two ways, under Voices.",
    "<b>One for each chord:</b> every chord has a pattern of its own, that is there whenever the chord is. So from one chord to another it is always the same change, and you can see a progression come round. The first tonic's is another each time the music begins, by chance, or the one that you choose.",
    "<b>In another key:</b> a pattern belongs to the chord that you hear, not to its place in the key. So if you change the key, at the top, there is another pattern for the tonic; and if the old tonic is a chord of the new key, it still has its own. Go back, and all is as it was.",
    "<b>In random order:</b> a change takes most of the time that a chord has. All 90 changes that there can be, from each pattern to each of the others, are seen once before any is seen again.",
    "<b>A note that is not in the chord</b> pulls the picture towards the chord of the tune that it would belong to: some of that one's pattern comes in, the more the longer the note is, and goes again. So it is seen how far the melody leans away from the chord that is under it, as in <a href=\"#down-yonder\">Down Yonder</a>.",
    "Every note of the melody also sends a bend out to both sides, a higher one from higher up. The bass sends out ripples, the arpeggio combs the lines, and the drums shake the finest rings. Under Voices, Response is how far all of this takes a pattern from how it is at rest, and Melody bend is for the bends of the melody alone."],
  "Harmonium": [
    "The bass and the melody draw, a stroke for every note. A bass note lays the broad strokes in pale blue. A melody note draws in amber along the last bass stroke, or near the circle if that was over another chord: where, depends on the note, whatever the octave.",
    "The chord bends the paths. Each of the twelve roots has curves of its own, as you hear it: so a chord has the same ones in every key. When it comes back the curves are where they were, but the ink that is there leaves the new strokes less room.",
    "<b>Rings and fans:</b> a stroke goes along the curves, but a note on the backbeat crosses them at a right angle, so the strokes stand out like spokes. The backbeat is a strong snare, clap or rim shot, and where there is no drummer, the chord that the band strikes between the bass notes, as in " + link("red-wing", "Red Wing") + ". The other drums do nothing here, and nor does the arpeggio, which would fill the sheet within seconds.",
    "As the sheet fills, the oldest strokes make room for new ones. When the music stops the drawing stays, to be looked at."],
  "Flow": [
    "The bass lets new particles go, and the melody turns the strands near them. The chord bends the broad currents, by where its root lies above the home note. A note of the arpeggio sweeps across, and a drum splits some of the trails.",
    "It goes on to another pattern as a chord sounds, when it has had at least six seconds of the last, unless one is chosen under Voices."],
  "Reflections": [
    "The beat carries the light round. The bass pulls it inwards, the melody nudges it along, and the chord turns it, by where its root lies above the home note.",
    "A note of the arpeggio lights a narrow fan of rays, and which of them depends on where the note lies in the octave above the home note. A drum lights them all, in one broad wave."],
  "Harmongraph": [
    "Every chord has one of the eight prints for its own, that is there whenever the chord is. The pencils cross from one curve to the next, and the new one is complete just as the chord changes. So from one chord to another it is always the same change. A tune with five chords, such as " + link("perplexity-waltz", "Perplexity Waltz") + ", shows five of the prints.", WAYS,
    "The bass leans the whole drawing to one side and back. A melody note pulls at one group of the pencils, and a note of the arpeggio at a narrower one. Which group it is depends on where the note lies in the octave above the home note. The chord twists the strokes for as long as it lasts, up to five seconds, and a drum sends a short crease along all of them."],
  "Licium Waves": [
    "Each of the 56 threads is one pitch, from two octaves under the home note that is below middle C to more than two above it. At rest they hang straight. Every note that you hear sends a wave along its own thread. The bass and the arpeggio go up from the foot, the melody and the chords come down from the top. A chord is all of its notes at once, and each time the band strikes it again they send smaller waves.",
    "The length of a note shapes its wave: the longer it is, against the beat, the broader the folds. The bass rolls, and the arpeggio ripples. A note that comes back within three beats begins at another place in the swing, by how long it was away.",
    "At the foot the octaves of a note hang side by side, those of the home note at the left and those of the note just under it at the right. So a phrase that comes back runs down the same threads again, and in another key too. In " + link("perplexity-waltz", "Perplexity Waltz") + " there is room to follow single notes.",
    "Drums have no pitch, so they send no waves."],
  "Constraints": [
    "Every chord has one of the eight rules for its own, and with it its colours. The pens take up the new rule as the chord changes. What was drawn before fades slowly underneath. It shows best where chords last, as in " + link("mode-collapse", "Mode Collapse") + ".", WAYS,
    "The bass sends a row of shoots in from one of the walls. A melody note gives a growing branch another heading, that depends on the note, and a note of the arpeggio opens one into a small fan. The chord tilts the mirror that the next forks are made with, and a drum has some of the pens turn at right angles."],
  "Kaleidoblot": [
    "Every chord has one of the six patterns for its own. The next one opens from the centre while the chord before still sounds, and has covered the old one just as the chord changes. In a tune with more than six chords, a new chord takes the pattern that has been away the longest.", WAYS,
    "The bass sends a crease out through the mirrors, the melody curls the ink, and a drum ruffles its edges. A chord tilts the ink and leaves it so, by where its root lies above the home note. A note of the arpeggio shakes a narrow band, and which one depends on the note."],
  "Fractals": [
    "There are three prints, so here they are not for chords but for what the chords do in the key. One is home: the I, the iii and the vi, and the ♭III. One is the way back to it: the V, the vii° and the ♭II. And one is for the others, away from home, such as the IV and the ii. So you can see a tune go out and come home again, as in " + link("red-wing", "Red Wing") + ".",
    "Which print is home is another each time the music begins, by chance, or the one that you choose under Voices. You can also stay with one, or have them in random order.",
    "The bass sends a slow swell through the buds, and a drum a quick, narrow one. A melody note tips the view, by where it lies in the octave above the home note, and a chord leaves it at a new angle, by where its root lies. A note of the arpeggio lights the bands one after another."],
  "Systems": [
    "Every chord has one of the ten prints for its own, and each has fully arrived just as the chord changes.", WAYS,
    "Notes switch paths that run side by side, so that they trade partners. The bass does it from the foot of the page up. A melody note does it to the paths that begin in one part of the page, from left to right by where the note lies in the octave above the home note. A chord keeps some of them switched until the next one. A note of the arpeggio runs along the paths and catches their bends.",
    "A drum sends a ring out from the centre. They are plain to see in " + link("mode-collapse-dub", "Mode Collapse as dub") + "."],
  "Spectrogram": [
    "The other pictures are drawn from the notes. This one is drawn from the sound itself, everything that you hear, as it reaches the speakers. So here you also see what no note says: the overtones, the breath and the pick, the echo, and how long a room rings.",
    "<b>The colour is the chord's.</b> Each has the colour that its root has on the wheel: amber at home, blue-violet for the V, cyan for the IV. So a progression lies in the mountains like layers of rock, and in " + link("red-wing", "Red Wing") + " you can see the tune go out and come home. What has no pitch, a drum or a pick, is paler.",
    "<b>The lines:</b> each bar has one across, that climbs over all that sounds on its first beat. In " + link("techno", "Techno") + " there are four waves of the kick drum from one to the next. Those that go back into the distance are the home note, one in each octave.",
    "<b>What is as it is, and what is not:</b> it shows the pitches from 37 to 9,400 hertz, eight octaves. The heights are in decibels, against the loudest of the last while, so soft music has its mountains too, as " + link("dawn", "Dawn") + " has. The higher pitches are raised a little, by 2 decibels an octave, as they are softer in nearly all music. Under 100 hertz a ridge is broader than its note: to tell two low pitches from each other takes longer than they last.",
    "Drag it to turn it, and tap twice to put it back. On a phone, hold on as you drag: a quick swipe goes to the next picture. Under View, Height goes down to a flat map, Soft sounds is how far down it shows them, and Time how many seconds there are. When the music stops the last of it stays, to be looked at. Before there is any, you see a phrase that nobody played, worked out from four chords."],
};
