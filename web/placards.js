// What is said of each picture under "About": the placard that Stray Signals has for it (how it is made, and what notes do to it), and then this, which is ours: how our
// music is given to it, as art.js does it. So whoever changes that changes this too. HTML
const link = (preset, text) => `<a href="#${preset}">${text}</a>`;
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
    "In between, the bass sends out ripples, the melody twists the lines, the arpeggio combs them, and the drums shake the finest rings."],
  "Flow": [
    "The bass lets new particles go, and the melody turns the strands near them. The chord bends the broad currents, by where its root lies above the home note. A note of the arpeggio sweeps across, and a drum splits some of the trails.",
    "It goes on to another pattern as a chord sounds, when it has had at least six seconds of the last, unless one is chosen under Voices."],
  "Reflections": [
    "The beat carries the light round. The bass pulls it inwards, the melody nudges it along, and the chord turns it, by where its root lies above the home note.",
    "A note of the arpeggio lights a narrow fan of rays, and which of them depends on where the note lies in the octave above the home note. A drum lights them all, in one broad wave."],
};
