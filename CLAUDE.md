# Mode Collapse: working in this repository

Music that is made as you listen, in the browser, and pictures that it moves. Live at https://modecollapse.ragesoss.com/.

- **What is left to do:** [todo.md](todo.md). Bring it up to date when you finish something or find a fault.
- **How it works:** [README.md](README.md#how-it-works). Start there before changing anything.
- If there is a `CLAUDE.local.md` in the main checkout, read that too. It has what is true only of that computer.

## Rules

- **A push to `main` publishes the site.** Nothing goes there until the owner has seen or heard it in a local preview and has said yes. If only documents changed, put `[skip ci]` in the commit message.
- **Fetch first.** Several sessions can be at work at once: look at `origin/main`, the branches and the worktrees before you start, and work on a branch in a worktree of your own. Leave changes that are not yours.
- **Make no sound.** Start browsers only with `browser()` of `tests/site.cjs`, which silences them, or Chrome with `--mute-audio`. To judge a sound, make a file and measure it (`tools/hear.py`).
- **Never open a real microphone.** Give the page a made-up `getUserMedia`, or use Chrome's fake device (`--use-fake-device-for-media-stream`, `--use-file-for-fake-audio-capture`).
- **This repository is public.** Nothing private goes in it: no names, addresses or paths of the computer it is worked on.
- **Credit everything.** A tune, recording or picture needs its author, terms and source where the others have theirs: `recordings/README.md`, `licences/index.html`, `web/about.html`. Cedar Point Reel may be used in any genre or experiment, but always with its credit and the statement that no licence was given.

## Build and test

```sh
python3 tools/build.py                                             # makes _site/
python3 -m http.server 8127 --bind 127.0.0.1 --directory _site     # a preview
python3 -m pytest -q -n 4 tests                                    # the music: about a minute
node tests/listening.cjs chromium                                  # the default player
node tests/page.cjs chromium                                       # the classic layout and engine, about 5 minutes
node tests/notes.cjs chromium                                      # and compose, ensemble, perform, which are shorter
```

- The browser tests need Playwright: set `PLAYWRIGHT_NODE_PATH` to a `node_modules` that has it, and `CHROME_CHANNEL=chrome` to use the Chrome that is installed. They test `_site/`, so build first.
- `ONLY="it loads, silent|microphone" node tests/page.cjs chromium` runs only the tests whose names match. Keep "it loads, silent" in it, as the others go on from there.
- Each page test has 15 seconds. The machine that publishes has few cores, so try a new one with `taskset -c 0,1` as well.
- A preset is opened by its path: `/mode-collapse-dub/`, or with a picture `/red-wing/sf12/`.
- WebKit on Linux sometimes crashes when the site is opened again, in published versions too. After one "Page crashed" all later tests fail. Run them one by one, and on the published version, before blaming a change.

## Where things are

| | |
| --- | --- |
| `ambient/` | the music, in Python: tunes, genres, players, Evolve |
| `ambient/orc/ambient.orc` | the instruments, for Csound |
| `web/page.js`, `web/index.html` | the player and the controls shared with the classic layout |
| `web/listening.*`, `web/wheel.*` | the default interface, gallery, music chooser and Wheel panels |
| `tools/sleeves.py`, `web/tune-notes.js` | melody prints and the composition placards |
| `web/art.js`, `web/placards.js` | which signal moves what in each picture, and what is said of it |
| `web/recording.js`, `web/microphone.js` | your own audio, which moves only the pictures |
| `web/stray-signals*.js` | [Stray Signals](https://github.com/ragesoss/stray-signals), as released. Do not edit them; how to take a newer one is in the README |
| `recordings/README.md` | how each recorded instrument was made |
| `genres.md`, `tunes.md`, `ensemble.md`, `performances.md` | the genres, and what other programs can use |
| `ecosystem.md`, `research/` | what others have made, and research done before building |

## How new things are made

- **A genre:** one at a time, tried on several tunes and not only on Mode Collapse. A review of one goes to somebody who did not write it.
- **A picture:** a line in `web/about.html` and `licences/index.html`, a text in `web/placards.js`, and previews (README, "How it works" and "Links").
- **A recorded instrument:** `tools/cut_*.py`, then its source, checksum, command and terms in `recordings/README.md`.
