# Mode Collapse on a TV

Run one copy of the website on the computer connected to the TV. Its browser plays the music and draws the art or Wheel from the same clock. A phone or tablet chooses what it does. The phone can sleep or reconnect during a tune.

## Preview and release

In the MC checkout, `python3 tv/bundle.py` makes a fresh copy of the site with the same pinned dependencies as `tools/build.py`. It prints a SHA-256 and a file under `.cache/`. The archive includes `tv/version.json` with the full commit, its first twelve characters as the version and contract `collapse/1`. A build with uncommitted changes has a `-local` suffix. Use a clean commit for installation. No settings, addresses or credentials belong in the archive. A normal web release does not install the app.

Extract into a new empty folder. Keep `_site/` and `tv/` together. From that folder run `python3 tv/server.py --port 8130` with Python 3.10 or later. No package install or Internet connection is needed on the unit. For a development preview the same command works in the source checkout after `python3 tools/build.py`.

- The screen opens **http://127.0.0.1:8130/?tv=1** locally, once. Use a dedicated browser profile. The server marks this page as a screen. It opens on Still image without starting an animation or opening an audio context. The regular website ignores the TV parameter.
- The remote opens **http://127.0.0.1:8130/remote/** on the same computer. For another device, the room serves just the remote through its own trusted front door as described below. The phone has no synth or microphone.
- Press Play on the remote to start. Pick the tune and genre at the top. Use Art only for an uninterrupted picture, Placards for the website's notes or Wheel for the live melody and harmony. Artwork selection returns from Wheel to art. The volume control changes MC's volume only.
- Still image shows the chosen artwork's gallery preview. Sound only leaves a black screen. Both release the animation and keep the music going. Changing the artwork keeps the selected display mode in either case.
- The remote uses the TV's tune catalog, genres, keys and supported pictures. It can change tempo, turn Evolve on or off, move Amount and Speed, evolve once and undo. It does not offer sound inputs, file transfers or the detailed Wheel controls.

## For ROOM

ROOM owns installation, the TV selector, the browser, access to speakers, listening and synchronization. The app does not claim audio hardware, wake the TV or change an input. Select the room output before starting the browser. Reserve the speakers before letting this app play. Block conflicting playback, recordings and releases. Tear down the screen when leaving this TV mode. The local server reports activity but does not arbitrate it.

The kiosk needs a secure context (loopback), Web Audio with AudioWorklet, WebAssembly, module workers and canvas. Test these in the actual TV browser. If embedding, give the frame permission for audio. An interaction on the phone cannot unlock a separate browser. The dedicated kiosk must allow Play from the remote, or obtain a local user gesture first. Keep the main player in the foreground. Check sound through the selected room output and compare the Wheel to the heard beat before relying on it. The browser's latency estimate cannot include every delay downstream. Check frame rate and memory at the unit's chosen resolution. No changes to the system browser's global settings are required by this app.

On the tested WPE WebKit kiosk, ROOM sends left Shift to the foreground screen immediately before forwarding each Play. Shift has no action in MC. If the browser refuses playback, the remote reports the failure and the still or black screen offers a local Play button.

After Stop, the fade and quiet tail finish before MC closes the audio context. A quick Play during that time keeps the running clock. The next Play from idle creates a new context and reloads its instrument recordings. This avoids a stall on WPE WebKit where resuming a suspended context left its clock frozen for the duration of the previous performance. The page, remote connection, settings, evolved melody and Undo stay in place. The status field `audio` is `closed` while there is no context.

The trial unit overheated with moving pictures. On that unit, allow only `still` and `sound`. The room proxy can limit `menu.displays` to those values in status and command responses and reject other display commands. The remote shows only the buttons in that list.

The server binds only to IPv4 loopback. Keep the player, `/screen` and `/screen.js` there. A trusted room proxy can mount `/remote/` under a prefix. Preserve its trailing slash, relative paths, HTTP methods and `X-MC` header. Set the upstream Host to `127.0.0.1:PORT`. Keep the same access controls as the room's other playback controls. The remote itself provides no user authentication. Do not expose the server on a public interface.

| Request | Result |
| --- | --- |
| `GET /api/status` | Local check. `ready` means a screen is reporting. `playing` is the transport. `state` is idle, preparing, playing (including fade and audio tail) or unknown after lost contact during playback. Treat unknown or no answer as busy until checked. |
| `GET /remote/`, `/remote/remote.js`, `/remote/share/*.jpg` | Controller and gallery previews. |
| `GET /remote/status` | Current settings, menu, screen identifier, availability and any player fault. |
| `POST /remote/command` | JSON with `screen`, `action` and optional `value`. Requires `X-MC: 1`. Allow at least 13 seconds for the response. The screen acknowledges the change. A 409 means the screen changed, is busy or went away. After a timeout read status again. Never retry Play or a change automatically. |

The local status includes the three version fields, the display, the audio context state and `dropouts`. This counts [audio underrun events reported by the browser](https://developer.mozilla.org/en-US/docs/Web/API/AudioPlaybackStats/underrunEvents) over the life of the screen. A null means the count is unavailable. Use the room output's own measurements to check for gaps downstream.

The screen holds a local request open for up to 750 ms, woken by a command. A report expires after four seconds. The server retains just the latest report and one outstanding command in memory. If the local service stays unreachable the player asks for Stop. Closing the phone has no effect on playback.

For updates, verify the archive checksum against the approved build. Stage a fresh directory. Switch when idle, restart the local service and reload the screen. Keep the prior directory available for rollback. The release and rollback mechanism belongs to ROOM.

## Checks

In the MC checkout after building the site, run `node tests/tv.cjs chromium` with the browser test environment from CLAUDE.md. Set `TV_ROOT` to an extracted app directory to exercise that bundle. The test uses muted Chromium with kiosk audio permission. Run it again with `TV_GESTURE=1` to check a browser that requires local interaction. Also run `node tests/tv.cjs webkit` for muted desktop WebKit. The tests check for a new clock and audio samples after a complete Stop. On the actual unit, check playback permission, the time to first sound after repeated stops and physical sync separately.
