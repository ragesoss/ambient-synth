"""The original score alone determines the print."""
import json
from pathlib import Path
from unittest import TestCase, main

from tools.sleeves import catalogue, edition, sleeve


class Sleeves(TestCase):
    def test_written_edition(self):
        tune = {"metre": 3, "parts": [4, 8], "pickup": [[-1, 1, 62]], "melody": [[0, 2, 60, "slide"]]}
        self.assertEqual(edition(tune), {"beats": 36, "notes": [[-1, 1, 200], [0, 2, 0]]})

    def test_prints_match_the_catalogue(self):
        root = Path(__file__).resolve().parents[1]
        covers = root / "web" / "covers"
        expected = {file for _, _, file in catalogue(root)}
        self.assertEqual({p.name for p in covers.glob("*.webp")}, expected)
        self.assertEqual(len({(covers / file).read_bytes() for file in expected}), len(expected))

    def test_order_and_performance_marks(self):
        line = [(-1, 1, 62), (0, 2, 60), (2, 1, 67)]
        marked = [(*note, "slide") for note in reversed(line)]
        self.assertEqual(sleeve(line), sleeve(marked))
        self.assertEqual(sleeve(line)["count"], 3)
        self.assertEqual(sleeve(line)["lobes"], 2)

    def test_note_changes_affect_geometry(self):
        line = [(0, 1, 60), (1, 1, 62), (3, 1, 65)]
        original = sleeve(line)["rings"]
        for change in [(1, 1, 63), (1.5, 1, 62), (1, 1.5, 62)]:
            self.assertNotEqual(original, sleeve([line[0], change, line[2]])["rings"])

    def test_catalogue(self):
        seen = set()
        for path in (Path(__file__).resolve().parents[1] / "tunes").glob("*.json"):
            tune = json.loads(path.read_text())
            notes = tune["pickup"] + tune["melody"]
            cover = sleeve(notes)
            self.assertEqual(cover, sleeve(notes))
            self.assertEqual(cover["rings"].count("<g "), len(notes))
            self.assertNotIn(cover["rings"], seen)
            seen.add(cover["rings"])
        self.assertTrue(seen)


if __name__ == "__main__":
    main()
