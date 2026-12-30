# Musicianship of Theseus

## A plan for reversible melody evolution

**For review, 2026-12-30.** This is a proposed implementation brief for Mode Collapse. Wait for the owner's approval before implementing it.

**How much of a tune can change, one small edit at a time, before we hear a different tune?** Make that a musical way to play with Evolve even if we never run a recognition experiment.

Imagine a fiddler holding a note for two beats. On the next pass the fiddler strikes it twice. Later the second strike moves up a scale step. Later still it comes an eighth early. The next time through, the fiddler starts from the new version. The fiddler can ornament it differently every time. We can go back through those three edits, exactly, or take a different path from any of them.

### Decisions proposed for approval

- Add **Evolve the melody** to Flow, off initially. With it on, mix small edits to the written line into ordinary Evolve steps. Give the player a way to try just one melody edit immediately.
- Keep the tune through chord changes that fit its form. While the melody is attached, leave out automatic changes that would throw it away. A user can still choose to play freely.
- Start with reversible changes to pitch, timing, silence and note count, including a small figure and its repetitions. Protect phrase arrivals by default. Let experiments vary what is protected.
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

Build the following small set first. Each operation should be individually selectable and testable in both directions. For a random step, first choose a move family by weight, then a legal place for it. Otherwise a family with many possible sites can dominate the music. A request for one particular edit must never silently substitute another.

| Family | Musical choices in the first implementation | Limit of one edit |
| --- | --- | --- |
| Pitch | Step up or down in the scale, move by a semitone, substitute a nearby chord tone, exchange two pitches | One attack or two neighbours, same timing |
| Placement | Anticipate or delay an attack, turn an even pair into long–short or short–long and back | Move one interior boundary, keeping the outside span fixed |
| Silence | Shorten a note to leave air, extend it into available silence | Change the release alone, keeping both attacks in place |
| Repetition | Split a held note into repeated attacks, join repeated notes | Keep the first attack and the end of the span |
| Passing and neighbouring notes | Fill a leap by step, slip away from a pitch and return, simplify either figure | Borrow time within the figure and give it back on removal |
| Route to a landing | Change the intervening notes between two fixed pitches, for instance a stepwise approach becoming a turn | A short figure within one phrase, both endpoints and their times fixed |

Use the tune's own beats and subdivisions. Prefer its existing rhythmic vocabulary, and allow small displacements. Start with nearby pitches, favour singable motion and give chord tones more weight on strong beats. Allow passing dissonance. A pitch edit can change contour and chord membership at the same time. Report the changes that actually occurred.

**Preservation is independent of the move.** Offer hard protections for phrase arrivals, phrase openings, strong beats, pitches, attack times and note count. For a rhythm-only walk, preserve the ordered pitch sequence. For a pitch-only walk, preserve every onset, release and rest. Protecting note count alone still permits retiming and pitch changes. A protected arrival keeps its pitch and onset and cannot be deleted or cut short. Protect the last remaining lead note of a nonempty phrase. Reject a move that would violate a protection, including through a neighbour's duration.

For AABB tunes, support changing one occurrence or matching occurrences together. Use the original phrase relationships and corresponding note identities. In linked mode change compatible copies as a single transaction. Skip a group if a member has diverged in a way that makes the edit invalid. Default to linked repeats on the page. A single occurrence is useful for watching the two As grow apart.

**Further vocabulary once the first set works.** Widen or narrow intervals, displace an octave, sequence, invert or reverse a motif, borrow the rhythm of another figure, change subdivisions, stretch or compress a figure, add pickups, change cadences, and let a variation spread to later repetitions. Keep these as extensions of the same editor. Moving phrase boundaries and changing the form deserve their own experiment.

## Implementation order

### 1. Record each edit and its inverse

Start with [the tune format](../tunes.md), [material.py](../ambient/material.py), [alter.py](../ambient/alter.py) and [breaks.py](../ambient/breaks.py). Reuse the existing reader, phrase analysis, scale steps, chord lookup and ornament checks. Keep `alter` for controlled doses from a reference. It preserves the number of notes and can change pitches far from the requested site. The new operations need a bounded musical span.

Build a pure Python module with no browser or audio dependency. The following names describe the proposed contract. Use plain JSON for inputs and results. Treat inputs as immutable. Pass the original explicitly when a rule needs it, so two branches never share hidden state.

| Call | Result |
| --- | --- |
| `mutate(tune, options)` | The next tune and one edit. Accept a seed, move weights, size, protections, repeat policy, optional original and attachment strength, or a specific move and location. |
| `applyEdit(tune, edit)` | The result of applying the recorded change without consulting the dice. |
| `invertEdit(edit)` | The exact reverse change, usable by the same apply function. |

- Normalise once with `material.inspect`. Use stable note IDs through moves and retiming. Give insertions deterministic fresh IDs compatible with the reader, including pickups and double stops. Record ancestry for splits and joins. Keep unaffected IDs and notes untouched.
- Record a version, move, affected occurrences, stable neighbours, before and after fragments, and any changed metadata needed to undo the edit. Include duration, rests implied by gaps, ornaments, bends, added voices, phrase information and credit changes. Keep seed and options for explanation. Never try to recover lost information by rerunning a random choice.
- Validate the expected input at every affected site before writing any of them. Fail cleanly on a stale or malformed edit. Return the unchanged tune and a reason when no legal random move exists. Bound retries. A failed attempt consumes no generation or Undo entry.
- Respect metre, actual bar lengths, pickups, triplets, minimum durations, range, rests, playable articulations and the end of the loop. Keep existing legitimate overlaps. Avoid accumulating timing error. Never leave a double stop or legato instruction without its parent.
- After serialising and reloading the edit, applying it to the parent must reproduce the child. Applying its inverse to the child must recover the canonical parent exactly, metadata included. Test a whole chain in reverse and a fork from its middle. Keep the experimental history outside the score so undoing a long walk never requires an ever-growing tune.

### 2. Make it possible to conduct an experiment

Expose the editor through [calls.py](../ambient/calls.py) and [tunes-1.js](../web/tunes.js). Fit it alongside `inspect`, `alter` and `likeness`. Make the same seed, options and input yield the same result in native Python and the worker. Keep the APIs additive.

Provide a small script and a runnable example in `tunes.md`. Start from a built-in tune or a supplied score. Take N accepted steps with an attempt limit, save checkpoints and edits, fork from a chosen generation, then walk the inverses back to zero. Report attempted and accepted moves, reasons for skips and actual changes in pitches, onsets, releases, additions and removals. Keep the selection of edits independent of the performance seed. A caller can play a checkpoint with `perform(state, tune=current, fidelity=1, moves={}, ...)` or let the players vary it.

Use the same input and seeds for paired comparisons. Run pitch only, rhythm only, changes to note count and a mixture. Compare protected and unprotected arrivals, linked and independent repeats, and fixed versus changing chords. Include a path where the melody stays fixed and only the harmony changes. Measure against both the parent and the original. Check for runaway density, steadily shrinking range, repeated stalls and drift into silence.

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

In [Flow](../web/index.html) and [page.js](../web/page.js), try a compact set of controls.

- **Evolve the melody** adds the melody to the mix. The existing rate controls when Evolve steps. A melody weight controls how often a step goes to the tune. Step size controls how far a legal move goes. Make a melody-only walk possible. A target on the energy and brightness map should not silently starve melody edits.
- **Change one thing in the tune** requests one legal edit without starting playback. Honour the melody lock. Explain an unavailable action, including a missing tune or a lock.
- **Keep close to the original** favours edits that preserve or recover original details. At zero, use only local musical preferences and explicit protections. At higher values prefer local candidates that restore the starting pitches, timing or missing notes. Compare against the same span of the original using IDs and recorded ancestry. An old inverse may no longer fit after several edits, so validate each restoration as a fresh move. Keep this independent of performance fidelity. Demonstrate the difference with paired walks.
- **Return to the original melody** restores the starting line in one undoable action, keeping the present harmony and sound. Pausing mutation holds the current score. Undo reverses the last change, including every occurrence it touched.

Use the existing Melody part lock and make the current line separately lockable. Keep detailed per-operation switches in the experiment API. Verify the controls and history on a phone-sized and a wide screen.

## How to review the result

1. **A worked example.** Show the three edits from the opening, exact reversal and an alternate third step. Show both repeat policies. Demonstrate that a changed chord leaves the written melody audible at full fidelity.
2. **Musical checks.** Exercise every built-in tune, a waltz, a tune felt in two, odd metre, a genre arrangement and a supplied score with a pickup and uneven bars. Run a repeatable stress test of at least 100 accepted edits per built-in tune, with a finite attempt limit and every failure reported. Reverse each walk and verify every intermediate score. Report outcomes by operation, any impossible cases and the worst musical degeneration found. Give the owner a local preview that starts silent. Let them compare the original, intermediate and distant versions with the same band, tempo and performance seed.
3. **Regression checks.** Add focused tests alongside the tune, composer, performance, conductor, app and link tests. Cover invalid edits, locks, exact replay, two independent sessions, save, reload, Undo, old links and privacy. Verify that leaving the feature unused consumes no extra random draws. Measure worker time and state size over long walks. Run the Python suite, build and run the affected muted browser suites as described in [CLAUDE.md](../CLAUDE.md).
4. **Handoff.** Update `README.md`, `tunes.md` and `todo.md`. Describe the supported moves, control meanings, limitations and reproducible commands. Preserve [credits and terms](../README.md#the-tunes) for originals and derivatives. Work on a branch in a separate worktree. Keep the review local until the owner has tried the result and explicitly approved publication.
