# Mode Collapse player API 1

Use the ordinary built player at `/?display=still` for a silent start showing a gallery still, or `/?display=sound` for black. Both start without animation or an AudioContext. A script in the page or a same-origin parent can use it. Use the default listening layout. Use `?classic=0` if this tab previously selected the classic layout. Still and sound openings always use the listening layout.

## Start and read

Wait for the page's DOMContentLoaded (or check for the object if already loaded). Check `window.modeCollapse.api === 1`. Failure to find this object or a different API number means an incompatible page. Allow for local startup of the WebAssembly worker.

```js
const mc = window.modeCollapse
if (mc?.api !== 1) throw Error("Incompatible Mode Collapse player")
const first = await mc.ready
if (!first.ready) throw Error(first.fault || "Player failed to load")
const menu = mc.menu()
const state = mc.status()
const answer = await mc.command("picture", menu.pictures[0])
if (!answer.ok) console.warn(answer.error)
```

`ready` is a Promise that resolves to a status snapshot on success or initialization failure. Read `status()` and `menu()` synchronously for fresh JSON-compatible snapshots. Poll as needed. Treat a missing page, no response or a fault as unknown when deciding whether an audio device is free. Send any required local activation gesture immediately before calling Play. Shift by itself does nothing.

The API controls the page’s own synthesizer. Commands are unavailable while a local recording or microphone is selected. A Play during the fade or quiet tail continues on the running clock. After a complete Stop, the next Play opens a new clock and keeps the music settings and Undo history.

While playing, the page uses the later of the time it reads from the audio context and the time already rendered by the audio thread. If both stand still across foreground status polls for three seconds while running, or six seconds during an interruption, the player stops, closes the context and reports a fault. A failed audio processor also triggers a stop. Play starts a fresh context with the current settings. A quiet passage still advances the clock.

If the audio clock advances for two seconds without a new score event, the player asks the conductor to resume at the next sixteenth. If score time also stopped, the player uses timestamps from the audio thread for the rest of that audio context. This preserves the tune, Evolve history and place in the form.

## Status

| Field | Meaning |
| --- | --- |
| ready, busy | Booleans. Initialization succeeded, and a command is in progress or the controls are unavailable, respectively. |
| playing, fading | Booleans for the transport and stop fade. Stop acknowledges the request before the audio tail ends. |
| audio | AudioContext state string, including running, suspended, interrupted or closed. Closed also means no context. Wait for closed after Stop before assuming the tail is over. A Play after that uses a fresh context. |
| tune, genre | Current IDs or null if no tune is selected. The empty genre string means As written. |
| key, tempo, volume | Key ID, integer beats per minute and player volume from 0 to 1. |
| picture, display | Selected picture ID or null, and active display ID. The picture stays selected in sound mode. |
| fault | A player error message or null. A rejected command has its own error. |
| dropouts | Cumulative browser-reported audio underruns, or null if unsupported. |
| amount, speed, speeds, undo | Evolve amount and rate in 0 to 1, an array of [rate, label] pairs or null, and a boolean indicating available history. |

## Menu and commands

`menu()` returns arrays of string IDs in `tunes`, `genres`, `keys`, `pictures`, `displays`. Pass IDs unchanged. A still's URL relative to the site root is `"share/" + (picture || "Wheel").toLowerCase().replace(/[^a-z0-9]+/g, "-") + ".jpg"`.

`await mc.command(action, value)` always answers with `{ok: true, error: null, state}` or `{ok: false, error: "message", state}`. The state is a fresh status snapshot. Send one at a time. Overlapping commands fail busy. Unknown actions and invalid values fail. Do not retry commands automatically after loss of contact. Activation and permission to play remain subject to the browser.

| Action | Value and effect |
| --- | --- |
| play, stop | Omit value. Start or request Stop. Already in that state succeeds. |
| tune | ID from tunes. Select the tune with the current genre. |
| genre | ID from genres, including "". Change the band on the current tune. |
| key | ID from keys. Transpose. |
| tempo | Integer from 50 through 150, in bpm. |
| volume | Number from 0 through 1. |
| picture | ID from pictures. Select the artwork. Still and sound remain in their current mode. |
| display | "still" for the selected still, "sound" for black. Both release moving art and preserve transport. Other choices are "art" for animated art, "notes" for the player with placards, "wheel" for the Wheel. Hosts can restrict the menu to still and sound. |
| evolve | Boolean. Turn evolution on or off. |
| speed, amount | Number from 0 through 1. Set evolution rate (zero turns it off) or amount. |
| once, undo | Omit value. Evolve one step or undo one step. Undo requires history. |

## Release

Read [version.json](https://modecollapse.ragesoss.com/version.json) on open. The public JSON has this shape (illustrative values).

```json
{
  "commit": "0123456789abcdef0123456789abcdef01234567",
  "api": 1,
  "archive": {
    "url": "/mode-collapse-0123456789abcdef0123456789abcdef01234567.zip",
    "size": 12345678,
    "sha256": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  }
}
```

Resolve the URL against the manifest URL. The commit is the full Git commit ID. Size is in bytes, SHA-256 is lowercase hex. Verify both before extraction. ZIP entries start at the web root with `index.html` directly inside. Serve locally over loopback HTTP with correct MIME types for modules and WebAssembly. The built site works offline. The ZIP excludes itself and the public manifest. A cached manifest may refer to a previous release. If the download is missing or invalid keep the working version. Only a breaking change increments the integer API number. Ignore unknown fields.
