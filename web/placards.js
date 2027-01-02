// What is said of each picture under "About": the placard that Stray Signals has for it (how it is made, and what notes do to it), and then this, which is ours: how our
// music is given to it, as art.js does it. So whoever changes that changes this too. HTML
import { INFO } from "./spectrogram.js";
const SPECTRUM = INFO.choices[0];  // its voices, and their colours
const link = (preset, text) => `<a href="#${preset}">${text}</a>`;
const WAYS = "The tonic's is another each time the music begins, by chance, or the one that you choose under Voices. There you can also stay with one, or have them in random order.";
// What is said first if a recording moves it (recording.js), or the microphone (live)
export const HEARD = (name, live = false) => (name === "Unravel" ? "Choose a written tune in Music to draw a cover." : name === "Spectrogram" ? `<b>Now it is ${live ? "what your microphone hears" : "a recording of yours"}.</b> It is drawn from the sound, as ever. But nobody has told this page who plays what in it, and so it is coloured by how loud it is, and where the bars lie is a guess.`
  : `<b>Now ${live ? "what your microphone hears" : "a recording of yours"} draws it.</b> Nobody has told this page its notes. So they are guessed from the sound: where one begins in the bass, in the middle, or as a drum or a plucked string does, and how high it is; which chord there is, which key, and where the beat may be. It is not known where a bar or a phrase begins. What follows is how it goes with our own music, where all of that is known.`);
export const OURS = {
  Unravel: [
    "Each new note takes the place of the one on the page. Play a phrase differently and the print changes. Play it as written again and the marks of that variation disappear.",
    "The bass and chords colour the ink. A rest can erase a note. Listen for changes that come back in the same place on the next pass.",
    "Unravel loads about 2.6 MB on first playback and uses extra memory. Use Art controls for longer holds or the written cover alone. Reduced motion keeps the cover still."],
  "The painted scroll": [
    "Follow a ridge from the bare paper on the right. The melody picks out details in ink, and a bass note can pull wet colour across a slope.",
    "By phrase listens to all five voices for a turn in the music. By chord gives each new chord one of four palettes in turn. The same chord brings its colours back, even when the band rearranges the notes.",
    "Tap a palette in Art controls to hold it for new paint. The hills already painted keep their colours. Open New scroll to choose a landscape seed and four palettes."],
  "Light & Ink": [
    "Three voices trace the opening chords of Mode Collapse and meet on a single A, the dot at the end of the M. Follow the same music backwards through the intervals between the voices and it draws the S of Stray Signals.",
    "Bass notes travel along the low line. Melody and plucked notes take the high line. A chord can light all three at once. Colour crosses the dot and runs out along the S. When the key changes, the dot takes the new home note’s colour.",
    "Choose either letter or the pair under Art controls. Turn off Hold voice colours to see the colours change hands as the chords move from A minor to E major and back."],
  "Pale Circles": [
    "Every pitch that you hear has a stack of its own, and turns it: each note of a chord too. The twelve columns are the twelve notes, with C in the sixth, and an octave higher is one row up. A note is five rows below the one a semitone under it, so a chord is a few violet stacks far apart that turn together, and a melody that goes by steps leaps about the sheet.",
    "The drums have stacks too, in amber, always the same: the kick has that of middle C, and the snare that of the F♯ above it.",
    "It goes by the notes as they sound, not by what they are in the key: so in another key the same tune is somewhere else. " + link("perplexity-waltz", "Perplexity Waltz") + " leaves room to follow single notes, and in " + link("down-yonder-new-orleans-jazz", "Down Yonder as New Orleans jazz") + " there are all five inks at once."],
  "Rugae": [
    "The chord gives the print its colour. Each of the twelve roots has its own, major or minor, and it stays for as long as the chord does: so you can see a progression come round. The colours go by the root as it sounds, so in another key the same tune has others.",
    "Most notes of our bass are low enough to push up through all of the folds, from the oldest to the white edge. The melody and the arpeggio run along the edge from where the note is: C is at the top, the others follow round with the clock, and a higher octave is farther out. The drums have places there too, the kick at the top and the snare across from it.",
    "For the first few seconds you see it grow. Then the music moves it. The changes are quick in " + link("red-wing", "Red Wing") + ", and in " + link("mode-collapse-dub", "Mode Collapse as dub") + " there is time to watch a bass note go through."],
  "Awaking": [
    "Here it is the melody that opens the drawing. Each of its notes throws out two arms that turn, one from where the note is on a clock with C at the top, and one across from it.",
    "The bass, the chords, the arpeggio and the drums are given to it softly, so that they keep a small star alight between the notes. With all of them in full it would be at its largest all the time. If you take the melody away, under Voices, the others have their full strength.",
    "So a slow tune has the most to show, as " + link("dawn", "Dawn") + " or " + link("perplexity-waltz", "Perplexity Waltz") + ", and in a fast one it hardly closes. When the music stops it goes back to a point, and it is one until you press Play."],
  "Orb2": [
    "Each note acts on a place in the disc: C at the top, the others round with the clock, and a higher octave farther out. A chord is given by its root. The melody rolls the red there, the arpeggio turns the teal against it, and a long note of the bass keeps its swell going for as long as it sounds.",
    "The drums have places as well, always the same: the kick at the top, the snare at the foot, the hi-hats on the left.",
    "It goes by the notes as they sound, so in another key it all happens somewhere else."],
  "Rects Over": [
    "Each of the twelve notes has its own pile of sheets, four across and three up: C to D♯ along the foot, E to G over them, and G♯ to B at the top. A higher octave is a little farther up. Every note of a chord is given at its place, so a chord opens three or four piles at once.",
    "Each kind of drum presses on a place of its own, always the same: the kick at the lower left, the snare in the middle row. So a steady beat has the same corners move again and again."],
  "Autobiography": [
    "The five years are five parts of the music: from the heart outwards the bass is 2022, the chords 2023, the drums 2024, the melody 2025 and the arpeggio 2026. The months are the notes: C is January, C♯ is February, and so on round to B, which is December. From there the light goes on through the year, faster for a higher octave.",
    "Every note of a chord is given, so a chord lights three or four months of 2023. The drums have months too: the kick is in January, the snare in July, across from it, and the hi-hats are in October and November.",
    "A tune with all five parts, such as " + link("mode-collapse-dub", "Mode Collapse as dub") + ", has something in every year. Where nobody plays the drums, 2024 only moves with what is inside it."],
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
    "Each chord brings its own pattern, and the lines and colours remember the tune. A variation stays in the picture until the player comes round to that part again.",
    "With a written melody, the picture begins with the whole line. An extra note leaves a mark, a rest clears one, and playing a passage as written brings back its original lines. To see just the changes the melody leaves behind, choose one pattern in Art controls and turn Drift and Response down to zero.",
    "Each new pattern has fully arrived just as the chord changes. There are two ways, under Voices.",
    "<b>One for each chord:</b> every chord has a pattern of its own, that is there whenever the chord is. So from one chord to another it is always the same change, and you can see a progression come round. The first tonic's is another each time the music begins, by chance, or the one that you choose.",
    "<b>In another key:</b> a pattern belongs to the chord that you hear, not to its place in the key. So if you change the key, at the top, there is another pattern for the tonic; and if the old tonic is a chord of the new key, it still has its own. Go back, and all is as it was.",
    "<b>In random order:</b> a change takes most of the time that a chord has. All 90 changes that there can be, from each pattern to each of the others, are seen once before any is seen again.",
    "<b>A note that is not in the chord</b> pulls the picture towards the chord of the tune that it would belong to: some of that one's pattern comes in, the more the longer the note is, and goes again. So it is seen how far the melody leans away from the chord that is under it, as in <a href=\"#down-yonder\">Down Yonder</a>.",
    "Every note of the melody also sends a bend out to both sides, a higher one from higher up. The bass sends out ripples, the arpeggio combs the lines, and the drums shake the finest rings. Under Voices, Response is how far all of this takes a pattern from how it is at rest, and Melody bend is for the bends of the melody alone."],
  "Harmonium": [
    "The bass lays down broad curves and the melody draws along them in amber. Harmonium remembers the opening, even as later phrases bend the curves and move the bands of colour.",
    "It listens for steps and leaps in the first forty melody notes. In the first sixty-four beats it also listens to how long the bass holds each note and where the chords fall against the beat. Try the same tune with a different band and watch where the paper stays bare.",
    "Each chord root has its own paths. A note on the backbeat crosses them at a right angle, opening a fan of strokes. Listen for a strong snare, clap or rim shot. Without a drummer, listen for the chord between bass notes, as in " + link("red-wing", "Red Wing") + ".",
    "The oldest strokes make room for new ones. Stop leaves the drawing on the page. Play starts a fresh sheet."],
  "Flow": [
    "The tune sets the currents, the colours and where the particles begin. Improvise a turn and the strands follow a different course until the player comes round to that passage again.",
    "The bass lets new particles go, and the melody turns the strands near them. The chord bends the broad currents, by where its root lies above the home note. A note of the arpeggio sweeps across, and a drum splits some of the trails.",
    "Every chord has one of the eight patterns for its own, that is there whenever the chord is. The currents of the two mix under the particles, so the strands bend over from one to the next, and the new pattern has fully arrived just as the chord changes. So from one chord to another it is always the same change, as in " + link("red-wing", "Red Wing") + ".", WAYS],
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
    "Each chord brings back its own print. Watch the mirrors fold one print into the next, then take a different path back.",
    "The notes that leave and enter a chord steer the folds. A passing note can bring in a third print. Even pitches outside the whole chart can call up ink from a spare print.",
    "The mirrors remember the melody note by note. To see what a variation changes inside a single print, choose p3 under Art controls. It’s the amber net from <a href=\"https://ragesoss.github.io/stray-signals/walk/?study=Kaleidoblot\" target=\"_blank\" rel=\"noopener\">Far afield</a>. Moving center lets the melody shift the meeting point of the mirrors. Turn off Zoom to keep the opening scale.", WAYS,
    "The bass sends a crease out through the mirrors, the melody curls the ink, and a drum ruffles its edges. A chord tilts the ink and leaves it so, by where its root lies above the home note. A note of the arpeggio shakes a narrow band, and which one depends on the note."],
  "Fractals": [
    "There are three prints, so here they are not for chords but for what the chords do in the key. One is home: the I, the iii and the vi, and the ♭III. One is the way back to it: the V, the vii° and the ♭II. And one is for the others, away from home, such as the IV and the ii. So you can see a tune go out and come home again, as in " + link("red-wing", "Red Wing") + ".",
    "Which print is home is another each time the music begins, by chance, or the one that you choose under Voices. You can also stay with one, or have them in random order.",
    "The bass sends a slow swell through the buds, and a drum a quick, narrow one. A melody note tips the view, by where it lies in the octave above the home note, and a chord leaves it at a new angle, by where its root lies. A note of the arpeggio lights the bands one after another."],
  "Systems": [
    "Every chord has one of the ten prints for its own, and each has fully arrived just as the chord changes.", WAYS,
    "Notes switch paths that run side by side, so that they trade partners. The bass does it from the foot of the page up. A melody note does it to the paths that begin in one part of the page, from left to right by where the note lies in the octave above the home note. A chord keeps some of them switched until the next one. A note of the arpeggio runs along the paths and catches their bends.",
    "A drum sends a ring out from the centre. They are plain to see in " + link("mode-collapse-dub", "Mode Collapse as dub") + "."],
  "Soundings": [
    "Every tune has an island of its own. It is made from the tune's name, so it is the same one each time, in any genre, and for whoever you send the link to. A score that you bring has one too. When it is gone there is another, and those that follow are always the same ones as well.",
    "<b>It goes by the phrase.</b> An island rises for a phrase, is finished just as the next one begins, and is taken down in the course of that. A phrase here is the half of the tune, or the quarter, or whichever part of it comes nearest to 22 seconds. So most tunes have one island for each time through: see " + link("red-wing", "Red Wing") + " or " + link("cedar-point-reel", "Cedar Point Reel") + ". Pace, under Voices, asks for longer phrases or shorter ones, and at 0 it stands still.",
    "Once the rain is gathered, every note of the melody goes down a river to the sea. The rivers are the notes of the scale, from left to right, up from the home note: so a phrase that comes back goes down the same ones, in any key. On a phone that is held upright they are the rivers in the middle, which you see. The arpeggio runs along the shore, from another place for each note.",
    "The bass pushes the sea inland, and the drums draw it back. The chord on the home note lets the ridges sink, and the further its root is above that the more it raises them, the V more than the IV."],
  "Autumn leaves composite": [
    "<b>All sixteen photographs are there all the time, each as strong as the others,</b> so that you see their colours together and not one of them alone. But each goes a way of its own: it drifts, turns, stretches and ripples while the others do the same in their own time. This is the pattern Equal parts.",
    "Every note gives one of the sixteen a push. The bass has five of them, the melody six and the arpeggio five, and the pitch says which. A chord bends them all, more or less, and chords that are near each other on the circle of fifths do nearly the same. And the more is played, against what there was in the last while, the faster all of them go: so the sheet surges with a bass note, a drum or a chord, and is slow again after it. When nothing is played for a while they go home, to the print of 2008.",
    link("mode-collapse-dub", "Mode Collapse as dub") + " and " + link("red-wing", "Red Wing") + " keep it moving, and in " + link("dawn", "Dawn") + " it follows single notes.",
    "<b>To see the leaves,</b> choose another pattern under Voices, or have them one after another: then the notes bring out photographs, or their colours. One pattern stays for a time through the tune, or for a half of it or so if it is a long one, and the next has arrived just as that ends. Photographs, there too, goes from the colours alone to a photograph for each note."],
  "Spectrogram": [
    "The other pictures are drawn from the notes. This one is drawn from the sound itself, everything that you hear, as it reaches the speakers. So here you also see what no note says: the overtones, the breath and the pick, the echo, and how long a room rings.",
    "<b>Each voice has a line and a colour of its own:</b> " + Object.entries(SPECTRUM.legend).map(([its, name]) => `<b style="color:rgb(${SPECTRUM.colors[its].map((x) => Math.round(255 * x))})">${name}</b>`).join(", ") + ". So you see a voice also where another is louder, as in " + link("red-wing", "Red Wing") + ". What is soft goes into the dark, what is loud is nearly white, and what has no pitch, a drum or a pick, is paler. The voices are told apart before they are mixed. One guitar that plays the bass and the chords, as in a bossa nova, has the colour of the chords.",
    "<b>The lines go by the beat:</b> there is one for each sixteenth note, a brighter one on each beat, and the brightest where a bar begins. You see through them to what was before. On the ground, where it is quiet, lie the bars and, going back into the distance, the home note in each octave. In " + link("mode-collapse-dub", "Mode Collapse as dub") + " the drums stand at the left like white cliffs.",
    "<b>What is as it is, and what is not:</b> it shows the pitches from 37 to 9,400 hertz, eight octaves. The heights are in decibels, against the loudest of the last while, so soft music has its mountains too, as " + link("dawn", "Dawn") + " has. The higher pitches are raised a little, by 2 decibels an octave, as they are softer in nearly all music. Under 80 hertz two notes a whole step apart are one ridge: to tell them from each other takes longer than they last.",
    "Drag it to turn it, and tap twice to put it back. On a phone, hold on as you drag: a quick swipe goes to the next picture. Under View, Colour can also give one line to all the voices, in the colour of the loudest, or colour it by how loud it is. Height goes down to a flat map, Soft sounds is how far down it shows them, and Time how many seconds there are. When the music stops the last of it stays, to be looked at. Before there is any, you see a phrase that nobody played, worked out from four chords."],
};
