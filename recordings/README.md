# The recorded instruments

Each `.flac` file holds one instrument's samples, end to end, in mono. `recordings.json` says where each sample begins and how
long it is, which keys it is for, the frequency it sounds at (`root`), its gain, and its loop if it has one. The files are
marked 48 kHz whatever rate a sample was recorded at, so that a browser decodes them unaltered; `root` allows for it.
`tools/cut_recordings.py` made them from SoundFonts.

| Files | What | Terms |
| --- | --- | --- |
| `dobro.flac`, `banjo.flac`, `guitar.flac`, `upright.flac` | recordings of the author's own squareneck resonator guitar, five-string banjo, steel-string guitar and upright bass | CC0: free for any use (`CC0-1.0.txt`) |
| `fiddle.flac`, `nylon.flac`, `harmonica.flac` | from FluidR3 GM, by Frank Wen (2000-2002, 2008) and Toby Smithe (2008), one velocity of each, mixed to mono | MIT (`FluidR3-LICENSE.txt`) |
