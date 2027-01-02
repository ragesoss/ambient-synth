# Mode Collapse, listening first

**Play** is the entire invitation. It can mean starting the music, playing along, or playing with the music and pictures. The word itself and its amber triangle make one large button. Let the art fill the rest of the screen. Questions about recognition belong in the experiments.

## Try it locally

The normal build serves this player at the root.

```sh
python3 tools/build.py
python3 -m http.server 8128 --bind 127.0.0.1 --directory _site
```

Open [the player](http://127.0.0.1:8128/) for a random artwork or [Aestus Lagoon](http://127.0.0.1:8128/?study=Aestus+Lagoon) to hold the picture constant across visits. For the first visit experience, use a new browser profile. Saved music and explicit links take precedence over the defaults.

1. Press **Play**. The quiet controls return on a tap, mouse movement or keypress. Turn **Evolve** off to stay with a version while the players carry on.
2. Switch to **Wheel** at any time to see the current melody and what the lead has actually played. Choose **Evolution** to change the pace, **Melody** to read or edit the score, or **Harmony** to change the mode. On phones **More** opens the rest of the music controls. **Art** returns to the same canvas.
3. Open **Music**. Pick a tune by its sleeve or title. **Tune notes** opens the placard. Keep **As written** or pick a genre in the row below the tunes. **Done** puts the selection on the opening screen. While playing, **Switch** changes the selection and keeps playback going. Closing Music discards a draft.
4. Try **Gallery** while playing. It fills the screen. Selecting another artwork leaves the band and its history alone.
5. For the mode cue, start with Mode Collapse and turn Evolve off. Choose **Wheel → Harmony → Dorian**. Return to Art. On a phone tap the title for the placard. Try Natural minor to go the other way.

## The first minute

- **At rest.** Choose one supported artwork at random and show a still of it. Keep it until the listener chooses another. The default music is Mode Collapse as written with the melody attached, Evolve on. Play is the only large action. No sound, live input or moving background on arrival.
- **Below Play** the artwork stays clear. Music, Evolve and Gallery share the bottom edge.
- **On Play.** Sound and the picture start together. The invitation gives way to a short description of the low note and two strums, a music credit, and the artwork’s own description and credit. On a large screen these sit beside the picture and can be tucked away. At phone size, the two titles and credits sit above the controls briefly. Tap either for both placards. Leave a clear path to Stop.
- **During playback in Art.** Keep Music, Genre, Stop, Gallery and Evolve together. Let the controls fade after a few seconds. Keep focused controls visible for keyboard users. Genre changes the band as the tune plays. The same choice is at the top of the Music placard. A tap on the picture toggles the controls. The Music placard shows the latest two evolution steps. Hide the placards or use Full screen to see the artwork on its own. Tap a step to open its setting on the Wheel. Steps fade away after about two normal intervals. Stopping or changing arrangements clears this list and leaves the full history in Evolution. Opening a sheet, switching pictures or visiting a tab must preserve the performance, melody and Undo history.
- **Evolve off** keeps the current tune, harmony and settings. The players can still improvise. **Stop** ends playback and keeps the current version ready to play again. **Evolve on** resumes changing that version. Never replace the written line with free improvisation as an automatic step.

The default matches turning on Evolve and melody evolution in the classic player. A rate of 0.45 gives about 38 seconds between opportunities, with a random spread of 30% either way and alignment to a downbeat. Each step has a 35% chance to try a gentle written edit. The fiddle can improvise from the first bar at the usual 75% fidelity. Check the played line on the Wheel to distinguish improvisation from a change to the score.

## Other ways in

| Choice | Result |
| --- | --- |
| Music → Tunes | Tunes come first. Each tune has a sleeve, title and a few words about the original performance. The genre row starts at As written. Tap Genre to see the instruments in each band. Closing Music cancels the draft. A live genre change uses the same arrangement as Tune & genre on the Wheel. It keeps the key and Evolve settings. The new arrangement has its own written melody and can start at the top. Undo restores the previous version. Keep the artwork. |
| Music → Microphone | Explain local listening, no playback and how to stop. Ask only on **Use microphone**. On denial or cancellation leave the previous choice intact. In use show the input and Stop, plus the artwork credit. |
| Music → Your files | A score goes through MusicXML import. Offer melody edits only when the resulting score supports them. Audio drives the picture as recorded, with Play and Pause. Hide Evolve and Wheel for audio and live input. |
| Gallery | Fill the screen with large thumbnails, titles, artists and an obvious current selection. Retain the device’s existing support checks. Wheel has its own switch. Exclude it from the random draw. |
| Wheel | Keep the six music tabs open beside the Wheel on wide screens. Place the key and playback controls above it, and keep Evolve once and Undo available below the tabs. On smaller screens the same panels open in a sheet. Artwork controls live with the artwork placard. |

The Wheel doubles as a map of the controls. Selecting a chord goes to that position in the loop editor, even for repeated chords. The scale, tuning, tempo, instruments, key centre, drum ring and melody labels lead to the corresponding controls. Show a hover or focus cue and highlight the destination. Preserve direct pitch editing, the scale lock, note inspection and phrase navigation. Moving between views and panels keeps the performance running.

On wide screens the tunes sit in a grid. On phones the same sleeves appear in a compact list. Each print stays with its tune across arrangements. The selected record slides out a little, with an outline and a check mark to keep the selection clear without motion. The artwork playing behind the music is an independent choice in Gallery.

[The listening controls](../../web/listening.js) share one document and one performance with [the Wheel](../../web/wheel.js). A shadow root keeps the listening styles and buttons separate from the original panels. The Art canvas keeps its full size behind the placards and Wheel. The melody roll keeps following the lead under Art. The address carries the music, the artwork and its settings, plus `wheel=1` when looking at Wheel. `?classic=1` selects the previous layout for this browser tab and `?classic=0` switches back.

## One sleeve per melody

[Unravel by Stray Signals](https://github.com/ragesoss/stray-signals/blob/v0.20.0/covers/README.md) gives each written melody a print. The tune's contour, timing and intervals shape the image. [The score input](../../tools/sleeves.py) keeps pickups before beat zero and pitches in cents. The band, key chosen for playback and Evolve leave the print alone.

Music and Tune notes share the same [256 × 256 WebP](../../web/covers/). The filenames identify both the Spindle model and the written edition. A new or changed score gets the ring drawing until its print is ready. With Playwright and Chrome as for the browser tests, run `node tools/covers.cjs`. The tool uses the [vendored renderer](../../web/unravel-0.20.0) for missing prints, one at a time. Review the images, remove superseded editions and run `python3 -m pytest tests/test_sleeves.py tests/test_release.py`.

Choose **Unravel** in Gallery for a live print. A [shared link](https://modecollapse.ragesoss.com/golden-land-o-dreams-techno/unravel/) can choose it too. It stays out of random openings and swipes. The [player](../../web/cover.js) loads the worker only for a playing score. The written edition supplies the opening and the score at Play is the comparison for changes. Selecting Unravel mid-tune gives it the previous turn and the part of this turn already heard, including steps through rests, bass and chord attacks. Leaving the picture, Stop, Wheel and reduced motion release the worker. The offline archive includes the entire kit.

### Pictures that remember the last pass

Entropy, Flow and Kaleidoblot remember the tune. It shapes Entropy’s lines, Flow’s currents and Kaleidoblot’s mirrors. At Play the whole written line is there. An extra attack adds a mark, a rest clears one when its time has passed, and playing the written note again can repair a variation. The part of the previous pass still ahead of the player stays in the print. The chord patterns and immediate gestures keep moving over these slower changes.

A written edit reaches the image as the player reaches the edited notes. Stop restores the current score. If the tune is already edited, its original line supplies the reference print. A new tune starts a new picture. Recordings and the microphone supply gestures and chord changes without a written line. The catalogue covers stay fixed.

In [Stray Signals 0.16.1](https://github.com/ragesoss/stray-signals/releases/tag/v0.16.1), Kaleidoblot uses the intervals between notes leaving and joining a chord to steer the folds. The same pair of prints can meet differently on the return trip. They share a rotation throughout the blend. For instance, p5’s seven spokes split into fourteen so both p5 and the eight spokes of p2 repeat after half a turn. After a key change the chord tones and sounding notes still share the opening melody’s pitch reference. Each attack and clock tick carries its own chart speed so a switch between 1× and 2× preserves the previous pass. Art controls let the listener move the centre or hold the zoom without starting the print over.

Harmonium learns from the opening performance. Keep its canvas through repeats. The first forty melody notes and sixty-four beats of accompaniment help shape the curves, colours and empty space that later phrases leave. The playhead supplies a quarter-beat clock through rests. Each bass note carries its sounding duration and repeated chord strikes count as attacks. Stopping leaves the sheet on display until the next performance.

## Tune placards

[The notes](../../web/tune-notes.js) belong to the composition. Use the same entry in **Music → Tune notes**, the desktop sidebar and the phone’s **About the performance** sheet. Put the composer directly below the title. Say “Traditional · Composer unknown” where applicable. Credit the transcriber or arranger separately and retain the catalogue’s source and licence links. Cedar Point Reel keeps the AI melody credit, Marcel Ardans’s role and the explicit notice that no licence was given. A listener’s own score or recording gets no borrowed composition credit.

Each entry has a short shelf description and a story. For a different genre, name the arrangement and mark the original instrumentation as **As written**. A note about evolution or a pairing is optional. In the playing view a suggested picture’s name switches the art in place. The initial examples draw on [the existing artwork placards](../../web/placards.js) and the tunes’ written forms.

For a bluegrass standard, check the [Agpedia index](https://agpedia.org/tool/pages) and read the article about that tune. Write the historical description in our own words and set the entry’s `agpedia` field to its verified URL. The [Big Sciota article](https://agpedia.org/big-sciota) is the source for the story about Burl Hammons. Red Wing and Down Yonder currently have notes about the arrangements here. Revisit their history and add the links once the articles exist.

## Make a mode change a moment someone can hear

> A natural minor → A Dorian
>
> F becomes F♯ in the scale.

Let that line replace the scale label for a little while. Leave the art alone. The listener can still hum the rhythm and hear the same home note. The player uses the reported scale, names a transition only between familiar modes on the same tonic, and shows the specific note when one spelling changes. A transposition, an unusual scale or retuning gets no such announcement. The cue follows the reported scale. Aligning it with the first affected note could be a further refinement.

Today, Evolve can move, add, remove or retune an individual scale tone. That can take the scale into another mode. The global scale alone does not rewrite every written pitch. The cue describes the scale, without claiming that the fiddle played the altered note.

For a future experiment, make **change mode** one reversible edit. Start with two modes sharing a tonic and differing by one degree. Pick a phrase where that degree actually occurs. Keep the rhythm, rests, register, phrase boundaries, metre and chord timing. Map the affected written degrees and corresponding harmony together. Preserve intentional chromatic passing tones where their role is clear. Skip ambiguous or locked cases. Store the exact prior notes, harmony and scale together so reversing the edit recovers them even if notes coincide.

Compare the unchanged passage with three versions, changing the backing alone, the written line alone, and both together. Match the accompaniment pattern, tempo and performance choices. In a listening test, withhold the title and cue until after the response. Ask separately “Do you recognize the tune?” and “Would you keep listening?” A stranger-sounding version can score very differently on those two questions. Compare those judgments to the melody and chord matchers in [Musicianship of Theseus](../../research/melody-walks.md).

## Room for Turn back

Reserve the space beside Evolve for direction. Hide it completely until the feature works. A future phone layout can replace the single switch with one compact control that opens the three choices. Keep Stop in the same place.

| State | Listener sees | What happens at the next change |
| --- | --- | --- |
| Forward | Evolve on · Turn back | Make a new change and keep its previous state. |
| Holding | Evolve off · Turn back if there are changes | Keep playing this version. |
| Returning | Turning back · Hold · Go forward | Restore one prior musical state, with the same gradual pacing. The band plays forward throughout. |
| Home | Back at the start · Evolve off | Keep playing the original until asked to evolve again. |

Once it works, the control can explain “The changes unwind one by one.” Do not show a disabled promise on arrival. A single Undo stays available on Wheel.

Retracing a long performance needs a session record of committed Evolve steps, including their musical timing. The existing Undo list mixes manual and automatic changes and holds only 40 entries. Keep enough information to undo every step back to the starting state. Pause that progression while stopped. Artwork, listening volume and navigation stay independent. A new tune starts a new journey. For manual musical edits, decide whether to start a new baseline or record them too, and explain that choice before clearing any path. Shared links still describe one state. A visitor opening one starts there.

## Checks

Run `node tests/listening.cjs chromium` on a build. The tests cover the opening, selection, the canvas and lead performance across views, shared links, responsive controls, microphone denial and a simulated stream, local audio, MusicXML and missing artwork. The original layout has its own regression suite in `tests/page.cjs`.

Listen for whether the first change arrives too soon. Check touch controls and the credits on a physical phone before settling on the pacing and layout.
