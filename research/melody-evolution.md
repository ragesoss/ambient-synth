# Musicianship of Theseus

## A plan for reversible melody evolution

**For review, 2026-12-30.** This is a proposed implementation brief for Mode Collapse. Wait for the owner's approval before implementing it.

**How much of a tune can change, one small edit at a time, before we hear a different tune?** Make that a musical way to play with Evolve even if we never run a recognition experiment.

Imagine a fiddler holding a note for two beats. On the next pass the fiddler strikes it twice. Later the second strike moves up a scale step. Later still it comes an eighth early. The next time through, the fiddler starts from the new version. The fiddler can ornament it differently every time. We can go back through those three edits, exactly, or take a different path from any of them.

### Decisions proposed for approval

- **Build the full [catalogue of 40 musical choices](#musical-vocabulary) in one implementation.** Make every choice directly selectable, eligible for random walks and covered by a test. Several can share a function. The catalogue covers pitch, rhythm, note count, motifs and phrasing.
- Add **Evolve the melody** to Flow, off initially. Start with a gentle mix of small edits. Let the player open up the whole vocabulary, or try just one melody edit immediately.
- Keep the tune through chord changes that fit its form. While the melody is attached, leave out automatic changes that would throw it away. A user can still choose to play freely.
- Protect phrase arrivals and link matching repeats by default. Let experiments vary both, including the way a change spreads from one repetition to the next.
- Use one editor for the page, Python experiments and the browser composer. Deliver a reproducible walk out and back. The recognition models, listening study and Ugly Duckling demo are separate projects.

## What changes and what stays

Keep three things distinct throughout playback, saving and comparison.

| Layer | What it means | What changes it |
| --- | --- | --- |
| Original | The source melody in the chosen arrangement and metre, with its form, credit and terms | Choosing a new source |
| Current | The version the musicians have learned, initially identical to the original | Accepted edits, their inverses or an explicit return to the original |
| Performance | What the musicians play on this pass | The current score, instrument, genre, fidelity, density, ornaments and performance dice |

Every forward edit starts from the **current melody**. A performance never becomes the next score by accident. The existing **The tune** slider controls fidelity to the current melody. Even at zero, the score survives. Raising fidelity brings the evolved line back. Changing key or instrument moves the performance without writing a new melody.

Two meanings of reversible matter. A musician can choose to simplify a run as readily as to fill a leap. A researcher can also recover the exact earlier version, even if several different runs could have led to the same simplification. Support both.

## Musical vocabulary

All four tables belong in the first delivery. The numbers are a checklist for review. Give each row a stable name in the API. A direction or a mode can distinguish two choices that use the same calculation, such as stretching and compressing time. A caller must be able to request either one specifically, give it a weight or leave it out entirely.

An **attack** is the start of a lead note. A **figure** is a short consecutive group of lead notes the caller or the dice select. A **motif** is a figure used as a model elsewhere. Start with explicit spans and the tune's known repeats. This lets us try developing a motif before we have a program that can hear one.

### Pitch

Keep every attack, release and rest in place. A caller can work on one note, a pair or a figure as indicated.

| # | Choice | What to change and what to check |
| --- | --- | --- |
| 1 | Diatonic drift | Move one note to the next scale pitch above or below it. |
| 2 | Chromatic drift | Raise or lower one note by a semitone, even if that takes it outside the scale. |
| 3 | Chord tone substitution | Choose a different nearby member of the chord sounding at the attack. Leave the chord alone. |
| 4 | Expand or contract an interval | Hold the first pitch. Change the size of the step to the second, preserving its direction. |
| 5 | Turn an interval | Keep its size and reverse its direction. Allow a single turn in a longer contour. |
| 6 | Octave displacement | Move one note or a whole figure up or down an octave. Preserve pitch classes. |
| 7 | Transpose a figure | Shift by scale degrees or semitones. Preserve the internal intervals in the chosen units. Leave the rest of the tune in its key. |
| 8 | Invert a figure | Reflect its pitches about a chosen pivot in scale steps or semitones. The pivot stays put. |
| 9 | Exchange pitches | Swap the pitches of two selected notes, retaining their respective time slots. |
| 10 | Repeat or break a repetition | Make consecutive attacks the same pitch, or introduce movement between equal pitches. Keep both attacks. |

### Rhythm and silence

Keep the pitches in order and the number of attacks constant. A figure has a time allowance. Stretching or displacing it can use adjacent space. Name any surrounding hold or rest that gives or receives time. Leave the next fixed landmark where it was.

| # | Choice | What to change and what to check |
| --- | --- | --- |
| 11 | Anticipate | Bring one attack forward, possibly across a beat or bar line. Allow it to sound through its old position. |
| 12 | Delay | Bring one attack in later. Choose whether the preceding sound continues or a gap opens. |
| 13 | Redistribute a pair | Change even notes to long–short or short–long, or even them out. Keep the pair's outer boundaries. |
| 14 | Displace a figure | Shift all its attacks and releases by the same amount. Preserve internal spacing. |
| 15 | Augment | Stretch the figure by a factor greater than one around a fixed start or end. Require enough room. |
| 16 | Diminish | Compress by a factor below one. Leave the freed time as a rest or a longer adjacent hold. |
| 17 | Regroup | Move the audible breaks between groups, for example from two groups of three to three groups of two. Change the gaps or lengths at group ends. |
| 18 | Change subdivision | Move a figure between straight and triplet timing within the same span. Use the same attacks, for example three attacks on a binary grid becoming three even triplets. |
| 19 | Insert a rest | Release a note sooner. Keep the following attack fixed. |
| 20 | Remove a rest | Extend a note into some or all of a gap without moving the following attack. |
| 21 | Borrow or exchange rhythm | Give one figure another's spacing and rests, or swap them. Start with equal attack counts and scale the pattern to fit each destination. |

### Number of notes

These edits change the written line's density. Keep the time budget of the edited passage. Each inserted note needs somewhere to get its time, and each removal must say where that time went.

| # | Choice | What to change and what to check |
| --- | --- | --- |
| 22 | Split | Replace a held note with repeated attacks of its pitch over the same span. |
| 23 | Merge | Join adjacent repetitions into one sustained note. |
| 24 | Fill a leap | Insert passing notes moving by step toward a fixed destination. |
| 25 | Simplify a run | Remove selected interior steps, leaving both ends and the arrival time intact. |
| 26 | Decorate or simplify | Move to an upper or lower neighbour and back within a hold, or remove such a turn. |
| 27 | Add or remove a pickup | Lead into a fixed attack using available time. At the top of the tune check the first entrance and the return around the loop. |
| 28 | Elide a note | Give its time to the preceding note or bring the next one forward. Allow the reverse operation to carve a note out of a hold. |
| 29 | Arpeggiate or sustain | Turn a held chord tone into a figure drawn from its chord, or reduce an arpeggio to a hold. |
| 30 | Leave space or fill it | Replace several lead notes with silence while the band continues. Fill a gap from a selected figure that fits. Preserve the surrounding entries. |

### Figures and phrases

These are bounded edits to existing music. Give the caller control over the source and destination. A borrowed figure comes from the current tune. Preserve the donor unless an exchange is requested.

| # | Choice | What to change and what to check |
| --- | --- | --- |
| 31 | Find another route | Replace the interior of a figure between two fixed pitches and times. Offer steps, a turn or a chordal route. |
| 32 | Sequence a motif | Repeat a figure in the next available span at a new pitch level, retaining its rhythm and interval pattern in the chosen units. |
| 33 | Borrow a motif | Bring a figure from elsewhere in the tune to a selected destination. Allow its pitches, its rhythm or both to travel. |
| 34 | Extend a motif | Continue a short interval or rhythm pattern into an adjacent hold or gap. Keep the next landmark fixed. |
| 35 | Truncate a motif | Cut its tail and let the last retained note ring or leave silence. |
| 36 | Change the cadence | Keep the approach and choose a different landing over the same harmony. This requires permission to move the arrival. |
| 37 | Change the approach | Approach the same landing from another direction or with a different run. Keep the landing's pitch, time and duration. |
| 38 | Bring phrases closer or further apart | Select corresponding figures. Copy one difference across, or vary a shared detail in just one occurrence. Verify the chosen difference shrinks or grows. |
| 39 | Move a phrase boundary | Within a part, shift a shared phrase division to a neighbouring legal bar line and move the musical handoff with it, for example by extending the answer or moving its pickup. Keep both phrases viable and the part length fixed. |
| 40 | Reverse a figure | Reverse pitches alone, the rhythm including gaps alone, or both. Test each mode on an asymmetric figure. |

Keep the number and lengths of bars, the order of parts and the total loop duration stable throughout. For 39, update phrase membership, arrivals and repeat references together. Existing tune data can describe unequal phrases. Make the changed division survive a round trip and reach the players. A changed label alone is insufficient. Reordering whole sections or changing metre is outside this brief.

### What to preserve

Offer hard protections independent of the move. A pitch-only walk fixes onsets, releases and rests. A rhythm-only walk fixes the ordered pitch sequence. A fixed note count still permits retiming and pitch changes. Allow the caller to protect phrase openings, arrivals, strong beats, long notes, register limits, selected notes, intervals and motif spans, or require a note to retain its membership in the chord. An arrival under protection keeps its pitch and onset and cannot be deleted or cut short. Reject indirect violations through a neighbouring edit. Keep at least one lead note in every previously sounding phrase.

Use softer preferences for singable motion, the tune's own subdivisions and chord tones on strong beats. Allow passing dissonance. A single change can affect contour, register and chord membership together. Record what actually changed, including the effects on adjacent intervals.

### What happens the second time through

Support four repeat policies. Use the original phrase relationships and stable note identities to locate counterparts. A variation may gradually alter the resemblance that originally connected two phrases.

| Policy | Example in AABB |
| --- | --- |
| One occurrence | Change only the first A. |
| Linked | Make the same relative edit in both As. If either fails, change neither. |
| Related | Make the same kind of edit at corresponding sites with independently chosen legal details. Record both in one transaction. |
| Spread later | Change the first A now. Let the experiment request a corresponding edit in the second A after a chosen number of generations. Recheck the site and report a conflict if it has diverged. |

For the last policy, keep the schedule in the experiment script. The later change is a separate reversible step. For a move that deliberately differentiates two repeats, target one occurrence explicitly. Never silently override a linked policy or a protection.

## Implementation order

### 1. Build one editor for the whole catalogue

Start with [the tune format](../tunes.md), [material.py](../ambient/material.py), [alter.py](../ambient/alter.py) and [breaks.py](../ambient/breaks.py). Reuse the existing reader, phrase analysis, scale steps, chord lookup and ornament checks. Keep `alter` for controlled doses from a reference. It preserves the number of notes and can change pitches far from the requested site. The new operations need a bounded musical span.

Share the work across the catalogue. Select a span, propose a replacement, check the result against the musical rules, then record and apply one edit. Pitch maps serve steps, transposition and inversion. Moving attack and release times serves displacement, scaling, regrouping and borrowed rhythms. Replacing a span serves insertions, removals and motif development. For example, sequencing a motif uses the same copy and transpose operations as borrowing one. Record the sequence as one undoable act, including any adjustments at the edges.

Build a pure Python module with no browser or audio dependency. The following names describe the proposed contract. Use plain JSON for inputs and results. Treat inputs as immutable. Pass the original explicitly when a rule needs it, so two branches never share hidden state.

| Call | Result |
| --- | --- |
| `mutations()` | The catalogue with names, families, parameters, modes and defaults. Use this same list for selection, documentation and checking test coverage. |
| `mutate(tune, options)` | The next tune and one edit. Take a seed, size, protections, repeat policy, optional original and attachment strength. Accept a specific choice with parameters and sites, or weights for a random step. |
| `applyEdit(tune, edit)` | The result of applying the recorded change without consulting the dice. |
| `invertEdit(edit)` | The exact reverse change, usable by the same apply function. |

**Direct selection.** Accept stable note IDs, a span in beats or a phrase and occurrence. Take a donor span and a destination where needed. For instance, let a caller take the same four notes and reverse their pitches, reverse their rhythm, or do both. Specify a pivot, direction, amount or scale factor where applicable. Honour every supplied parameter. Use the seed only for choices left open. Explain an impossible request without substituting a different operation.

**Random selection.** Choose a family by weight, then a choice and a legal site. This prevents common sites from crowding out rare operations. Allow a single enabled choice, explicit exclusions and reproducible mixtures. Bound the search for compatible figures on long tunes. Distinguish an ineligible move from exhausting the search budget. Count a step only if it changes the score musically.

**Exact reversal**

- Normalise once with `material.inspect`. Use stable note IDs through moves and retiming. Give insertions deterministic fresh IDs compatible with the reader, including pickups and double stops. Record ancestry for splits and joins. Keep unaffected IDs and notes untouched.
- Record a version, move, affected occurrences, stable neighbours, before and after fragments, and any changed metadata needed to undo the edit. Include duration, rests implied by gaps, ornaments, bends, added voices, phrase information and credit changes. Keep seed and options for explanation. Never try to recover lost information by rerunning a random choice.
- Validate the expected input at every affected site before writing any of them. Fail cleanly on a stale or malformed edit. Return the unchanged tune and a reason when no legal random move exists. Bound retries. A failed attempt consumes no generation or Undo entry.
- Respect metre, actual bar lengths, pickups, triplets, minimum durations, range, rests, playable articulations and the end of the loop. Keep existing legitimate overlaps. Avoid accumulating timing error. Never leave a double stop or legato instruction without its parent.
- After serialising and reloading the edit, applying it to the parent must reproduce the child. Applying its inverse to the child must recover the canonical parent exactly, metadata included. Test a whole chain in reverse and a fork from its middle. Keep the experimental history outside the score so undoing a long walk never requires an ever-growing tune.

### 2. Make it possible to conduct an experiment

Expose the editor through [calls.py](../ambient/calls.py) and [tunes-1.js](../web/tunes.js). Fit it alongside `inspect`, `alter` and `likeness`. Make the same seed, options and input yield the same result in native Python and the worker. Keep the APIs additive.

Provide a small script and a runnable example in `tunes.md`. Start from a built-in tune or a supplied score. Take N accepted steps with an attempt limit, save checkpoints and edits, fork from a chosen generation, then walk the inverses back to zero. Report attempted and accepted moves, reasons for skips and actual changes in pitches, onsets, releases, additions and removals. Keep the selection of edits independent of the performance seed. A caller can play a checkpoint with `perform(state, tune=current, fidelity=1, moves={}, ...)` or let the players vary it.

Use the same input and seeds for paired comparisons. Run pitch only, rhythm only, changes to note count and a mixture. Compare protected and unprotected arrivals, the four repeat policies, and fixed versus changing chords. Include a path where the melody stays fixed and only the harmony changes. Measure against both the parent and the original. For each step report the number of affected attacks, beats and occurrences. A single altered pickup and a reversed phrase each count as one edit but change very different amounts of music. Check for runaway density, steadily shrinking range, repeated stalls and drift into silence.

`likeness` follows known note IDs and counts from the reference side. Count insertions separately. For later blind recognition, export a separate anonymous observation containing only lead attacks, durations, pitches and optionally the chord timeline. Keep titles, IDs, provenance, seeds, edit counts and the answer key out of that observation. Preserve attribution with the experiment and any presentation. The walk measures how the score changes. Recognisability remains a question for a listener or matcher.

### 3. Keep the score alive when Evolve changes the band

The key dependency is [tunes.playing](../ambient/tunes.py). Today it recognises a tune by its loop and metre. Changing one chord can break that match. [The conductor](../ambient/conductor.py) can then fall back to Phrases. A link can still bear the tune's name. Test what the lead actually plays.

- When enabled, explicitly bind the source and current melody to the state. Use the selected arrangement's written beats before instrument fitting. Do not mutate the shared tune registry or genre caches. Resolve the same current score for `compose.tune`, `compose.phrase`, `perform` and the live conductor. Keep ordinary states on the existing path.
- Allow substitutions, splits and joins of chords that preserve the total loop duration and meet the band's timing requirements. Refresh the chord and scale at each beat, accounting for two written bars to a band bar where applicable. Keep the melody intact unless a separate melodic edit is chosen. The original melody can also be restored over the new chords.
- Keep the score attached when pausing edits or locking the melody. While attached, exclude automatic switches away from Tune or Loop and incompatible loop lengths. Check the final state of a multi-change step. A deliberate switch to another source, metre or incompatible form should clearly signal what will happen and be undoable. Never silently fit old edits to a different score.
- Invalidate the relevant caches in `sync_break` and `sync_band` when the score changes. Genre bands plan a pass ahead. Preserve the playhead and already scheduled sound. Introduce the new version at a safe musical boundary, showing when it will be heard. Test edits and Undo while playing, including edits just before a repeat.
- Keep the current version in validated, bounded state, separate from the mutation controls. [Room.undo](../ambient/room.py) retains evolution settings when restoring the previous state. Ensure it restores the score too. Save and reload the current version. Share a compact difference for built-in tunes, with a source version check. If it cannot be restored accurately, explain why sharing is unavailable. Imported material and its edits stay local.

### 4. Put it into Flow

Use [evolve.py](../ambient/evolve.py) and [compose.evolve](../ambient/compose.py) for the same choices on the page and through the API. Include the new change in history with a musical description such as “First and second A, bar 3, split a held note into two.” One linked edit counts as one change. Include the score change in the composer’s `changes` list with enough information to restore either state, even in a step that also edits the chords. Keep the existing change budget, locks, direction controls and Undo. With the feature unused, the same seeds must produce the old walks.

In [Flow](../web/index.html) and [page.js](../web/page.js), try a compact set of controls. Offer **Gentle** and **Full** as two sets of weights for the same editor.

- **Gentle** starts with small scale steps, chord tones, anticipation and delay, paired rhythms, rests, splitting and joining, passing notes and neighbours. Link repeats and protect arrivals.
- **Full** enables every choice that fits the music and current protections, including edits to entire figures. Give larger moves less weight at small step sizes. Offer arrival protection and repeat linking separately so the player can allow a new cadence or a different second A. Keep the delayed spread schedule in the experiment script.

The player should be able to make the following choices.

- **Evolve the melody** adds the melody to the mix. The existing rate controls when Evolve steps. A separate weight controls how often a step edits the melody. Step size controls how far a legal move goes. Make a melody-only walk possible. A target on the energy and brightness map should not silently starve melody edits.
- **Change one thing in the tune** requests one legal edit without starting playback. Honour the melody lock. Explain an unavailable action, including a missing tune or a lock.
- **Keep close to the original** favours edits that preserve or recover original details. At zero, use only local musical preferences and explicit protections. At higher values prefer local candidates that restore the starting pitches, timing or missing notes. Compare against the same span of the original using IDs and recorded ancestry. An old inverse may no longer fit after several edits, so validate each restoration as a fresh move. Keep this independent of performance fidelity. Demonstrate the difference with paired walks.
- **Return to the original melody** restores the starting line in one undoable action, keeping the present harmony and sound. Pausing mutation holds the current score. Undo reverses the last change, including every occurrence it touched.

Use the existing Melody part lock and make the current line separately lockable. Keep detailed per-operation switches in the experiment API. Verify the controls and history on a phone-sized and a wide screen.

## How to review the result

**Check every row.** Deliver a table mapping 1–40 to the actual API choices and tests. For each, provide a small constructed example with an expected musical result and a case where the move must decline. Verify exactly what changed, what stayed fixed, replay after serialisation and restoration by inverse. Exercise the listed directions and modes. A successful round trip alone could hide a move that does nothing. Check that each choice can also be reached by giving it all the weight on a suitable example. Run the same examples through Python and the browser worker.

1. **Worked examples.** Show the three edits from the opening, exact reversal and an alternate third step. Then take one motif through sequencing, rhythmic borrowing and a changed approach to a fixed landing. Demonstrate all four repeat policies, including a delayed change that no longer fits. Demonstrate that a changed chord leaves the written melody audible at full fidelity.
2. **Musical checks.** Exercise every built-in tune, a waltz, a tune felt in two, odd metre, a genre arrangement and a supplied score with a pickup and uneven bars. Run both Gentle and Full for at least 100 accepted edits per built-in tune with fixed seeds. Set a finite attempt limit and report any shortfalls. Reverse each walk and verify every intermediate score. Report outcomes by operation, any impossible cases and the worst musical degeneration found. Give the owner a local preview that starts silent. Let them compare the original, intermediate and distant versions with the same band, tempo and performance seed.
3. **Regression checks.** Add focused tests alongside the tune, composer, performance, conductor, app and link tests. Cover invalid edits, locks, exact replay, two independent sessions, save, reload, Undo, old links and privacy. Verify that leaving the feature unused consumes no extra random draws. Measure worker time and state size over long walks. Run the Python suite, build and run the affected muted browser suites as described in [CLAUDE.md](../CLAUDE.md).
4. **Handoff.** Update `README.md`, `tunes.md` and `todo.md`. Describe the supported moves, control meanings, limitations and reproducible commands. Preserve [credits and terms](../README.md#the-tunes) for originals and derivatives. Work on a branch in a separate worktree. Keep the review local until the owner has tried the result and explicitly approved publication.
