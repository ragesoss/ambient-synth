# Mode Collapse, a listening study

**Play** is the entire invitation. It can mean starting the music, playing along, or playing with the music and pictures. The word itself and its amber triangle make one large button. Let the art fill the rest of the screen. Questions about recognition belong in the experiments.

## Try it locally

From the root of this checkout, run these once to prepare and serve the study.

```sh
python3 tools/build.py
python3 design/listening/preview.py
python3 -m http.server 8128 --bind 127.0.0.1 --directory _site
```

Open [the study](http://127.0.0.1:8128/listen/) for a random picture or [Aestus Lagoon](http://127.0.0.1:8128/listen/?art=aestus-lagoon) for the same one each time. Re-run the second command after changing the study or rebuilding the site.

1. Press **Play**. The quiet controls return on a tap, mouse movement or keypress. Turn **Evolve** off to stay with a version while the players carry on.
2. Try **Gallery** during the performance. Switch pictures, then try **Wheel** to see the current tune against what the lead actually played. **Back to listening** returns to the picture. Try the same path with **Full controls**.
3. Open **Music**. Pick a tune by its sleeve or title. **Tune notes** opens the placard without starting playback. Leave the genre **As written** or tap it for another arrangement. **Done** puts the selection on the opening screen. The close button discards a draft.
4. To see the proposed mode cue on demand, start with Mode Collapse, turn Evolve off and choose **Full controls → Harmony → Dorian**. Go back to listening. On a phone, tap the title to read the placard. Try **Natural minor** to go the other way.

This is a local design prototype. An iframe uses the existing build and a separate preview origin. It lets us try the real player, artwork and tabs together. MusicXML and recordings go to the existing file controls. The microphone screen is explanatory only and the frame denies microphone access. The study neither implements Turn back nor changes the music engine. The normal build leaves the study out. When implementing the design, use the app’s own state and controls directly. The preview’s frame, polling and temporary URLs are disposable.

## The first minute

- **At rest.** Choose one supported artwork at random and show a still of it. Keep it until the listener chooses another. The default music is Mode Collapse as written with the melody attached, Evolve on. Play is the only large action. No sound, live input or moving background on arrival.
- **Set expectations.** “A fiddle starts a waltz in A minor. Little by little, the notes, the chords, even the mode change until the tune falls apart.” The Evolve switch explains what happens when it goes off. The copy describes what the music will do and leaves listeners free to explore.
- **On Play.** Sound and the picture start together. The invitation gives way to a short description of the low note and two strums, a music credit, and the artwork’s own description and credit. On a large screen these sit beside the picture and can be tucked away. At phone size, the two titles and credits sit above the controls briefly. Tap either for both placards. Leave a clear path to Stop.
- **During playback.** Keep Music, Stop, Gallery and Evolve together. Let them fade after a few seconds. Keep focused controls visible for keyboard users. A tap on the picture toggles the controls. Opening a sheet, switching pictures or visiting a tab must preserve the performance, melody and Undo history.
- **Evolve off** keeps the current tune, harmony and settings. The players can still improvise. **Stop** ends playback and keeps the current version ready to play again. **Evolve on** resumes changing that version. Never replace the written line with free improvisation as an automatic step.

The study tries a rate of 0.66, roughly 18 seconds between opportunities with variation and downbeat alignment, and a 55% chance of attempting a gentle written edit. These are audition settings. Listen for whether the opening gets enough time to be learned. Try a whole first statement before the first large change as a second condition.

## Other ways in

| Choice | Result |
| --- | --- |
| Music → Tunes | Tunes come first. Each of the eight tunes has a sleeve, title and a few words about the original performance. One optional Genre control starts at As written. Opening it reveals the different bands that can play this tune. Closing Music cancels the draft. Confirming a different pair while playing says **Stop & switch** and returns to Play. Keep the artwork. |
| Music → Microphone | Explain local listening, no playback and how to stop. Ask only on **Use microphone**. On denial or cancellation leave the previous choice intact. In use show the input and Stop, plus the artwork credit. |
| Music → Your files | A score goes through MusicXML import. Offer melody edits only when the resulting score supports them. Audio drives the picture as recorded, with Play and Pause. Hide Evolve and Wheel for audio and live input. |
| Gallery | Fill the screen with large thumbnails, titles, artists and an obvious current selection. Retain the device’s existing support checks. The Wheel is a deliberate choice leading to the full player. Exclude it from the random draw. |
| Full controls | Keep the current tabs, locks, mix, Undo, sharing, wheel, melody comparison and advanced Evolve controls. Keep a visible way back. Reflect changes in both views. |

On wide screens the tunes sit in two rows of four. On phones the same sleeves appear in a compact list. Each print stays with its tune across arrangements. The selected record slides out a little, with an outline and a check mark to keep the selection clear without motion. The artwork playing behind the music is an independent choice in Gallery.

For the eventual app, apply the new defaults on a fresh visit. Honor explicit links to a tune, genre, artwork, wheel or saved state before defaults. Keep a shared snapshot’s settings, including Evolve off. Preserve an existing local session when resuming it. The study starts fresh at its own address on each load.

## One sleeve per melody

[The drawing routine](sleeves.py) takes the original notes, including the pickup, from the tune files at preview build time. It never sees the title, genre, chords, tempo, artist or position in the catalogue. Playback and Evolve leave the print alone.

Time goes around once, starting at the angle of the first pitch on a twelve-note circle. A smaller circle turns inside that movement. Each distinct note length adds a lobe to the path. One ring lands on this path at each onset. Its size follows pitch within the tune’s range, and the fraction filled at its center follows duration relative to the longest note. Later rings overlap earlier ones. The duration-weighted sum of pitches selects a palette. Pitch selects the ink for each ring. A fixed grain gives each sleeve the same paper texture.

Run `python3 design/listening/test_sleeves.py` to check repeatability and the effect of changing a note. The generated rings live only in the preview build.

## Tune placards

[The notes](tune-notes.js) belong to the composition. Use the same entry in **Music → Tune notes**, the desktop sidebar and the phone’s **About the performance** sheet. Put the composer directly below the title. Say “Traditional · Composer unknown” where applicable. Credit the transcriber or arranger separately and retain the catalogue’s source and licence links. Cedar Point Reel keeps the AI melody credit, Marcel Ardans’s role and the explicit notice that no licence was given. A listener’s own score or recording gets no borrowed composition credit.

Each entry has a short shelf description and a story. For a different genre, name the arrangement and mark the original instrumentation as **As written**. A note about evolution or a pairing is optional. In the playing view a suggested picture’s name switches the art in place. The initial examples draw on [the existing artwork placards](../../web/placards.js) and the tunes’ written forms.

For a bluegrass standard, check the [Agpedia index](https://agpedia.org/tool/pages) and read the article about that tune. Write the historical description in our own words and set the entry’s `agpedia` field to its verified URL. The [Big Sciota article](https://agpedia.org/big-sciota) is the source for the story about Burl Hammons. Red Wing and Down Yonder currently have notes about the arrangements here. Revisit their history and add the links once the articles exist.

## Make a mode change a moment someone can hear

> A natural minor → A Dorian
>
> F becomes F♯ in the scale.

Let that line replace the scale label for a little while. Leave the art alone. The listener can still hum the rhythm and hear the same home note. The prototype uses the reported scale, names a transition only between familiar modes on the same tonic, and shows the specific note when one spelling changes. A transposition, an unusual scale or retuning gets no such announcement. In the app, show the cue when the change is heard.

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

Once it works, the control can explain “The changes unwind one by one.” Do not show a disabled promise on arrival. A single Undo stays available in Full controls.

Retracing a long performance needs a session record of committed Evolve steps, including their musical timing. The existing Undo list mixes manual and automatic changes and holds only 40 entries. Keep enough information to undo every step back to the starting state. Pause that progression while stopped. Artwork, listening volume and navigation stay independent. A new tune starts a new journey. For manual musical edits, decide whether to start a new baseline or record them too, and explain that choice before clearing any path. Shared links still describe one state. A visitor opening one starts there.

## Before adopting the design

Check the quiet first visit, an immediate Play during loading, Stop and play again, disabling Evolve before Play, a long evolving run with the line retained, and cancelling a music change. Check linked and returning sessions separately. Exercise a narrow phone, landscape, keyboard navigation and a wide display, including a bright picture and long credits. Confirm that using the wheel and returning preserves the same bar and history. Test recording and score input separately, and simulate microphone denial. Listen for the first modal change before settling on pacing.
