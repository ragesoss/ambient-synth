# Stray Signals brief · Smooth edges on a full screen

[Stray Signals 0.14.0](https://github.com/ragesoss/stray-signals/releases/tag/v0.14.0) now scales six WebGL 2 studies and several Canvas drawings to the display in playback mode. Mode Collapse uses that setting and switches to Canvas on slow graphics hardware. The measurements below describe the earlier version.

In Mode Collapse the picture fills the window from before Play through playback. Some curves and diagonals look like stair steps at desktop size. Aim for a smooth edge in a still and a stable edge as it moves. Preserve the grain, dots, line weights and density that belong to each work.

## Reproduce

1. Mount a single study with Stray Signals 0.13.0 and `quality: "playback"`. Give the canvas the full viewport, with `object-fit: cover`. Mode Collapse uses [this mount](../../web/art.js) and [these styles](../../web/wheel.css).
2. Start with a 1920 × 1080 window at device pixel ratio 1. Then try 2560 × 1440 at 1.5 and a tall phone. Compare the opening still and the same short passage in motion. Look at the same region of each study at its native size and enlarged. Check for stair steps on a single frame separately from flicker or dropped frames.
3. Inspect the backing dimensions in the browser. These are examples from the Mode Collapse player in Chromium with the Canvas fallback. The last column is the magnification needed to cover 3840 × 2160 physical pixels, including the crop.

| Study | Canvas | Magnification |
| --- | ---: | ---: |
| Entropy | 960 × 720 | 4.00× |
| Licium Waves | 1024 × 1024 | 3.75× |
| Flow | 1152 × 648 | 3.33× |
| Harmonium | 1280 × 1280 | 3.00× |
| Aestus Lagoon | 1656 × 1024 | 2.32× |

The table identifies where to look first. Magnification alone cannot tell us which marks should be smoothed. Compare Glider as a study that already responds to the size of its container. Switching to `quality: "full"` changes how work is scheduled and leaves the fixed sizes in place.

## Scope and checks

- In Stray Signals, inspect `surface.js`, `canvas.js` and the individual painters. Separate the coordinates used for the composition from the resolution at which edges are drawn. For thin curves, check the coverage of edge pixels and the spacing of line segments before increasing the resolution of the whole simulation.
- Keep the existing framing, musical clock and pending attacks during resize, rotation and full screen. Compare Canvas and WebGL 2 for Flow and Entropy. Keep a bounded fallback on slow devices.
- Return matching before and after crops, frame times and memory use at both desktop sizes. Verify the live player can keep sending notes on time under load. Check audio underruns where the browser exposes them.
- Release the module and worker together. Mode Collapse can then take the release and pass display dimensions if the interface needs them.
