"""Token normalization, edge dependence, and line-final singletons."""

import csv
import gzip
import math
import random
import unittest

from scribal_coupling import ROOT, coupling, graphemes, letters_only, mi, orphan_excess, strip_token


class ScribalCouplingTests(unittest.TestCase):
    def test_strip_token_trims_edges_but_preserves_core(self):
        self.assertEqual(strip_token("42(Qu'IL!)"), "qu'il")
        self.assertEqual(strip_token("(A\u0301)"), "a\u0301")
        for sign in ("&", "\u204a"):
            self.assertEqual(strip_token(f"[{sign}]"), sign)
        self.assertIsNone(strip_token("123?!"))
        self.assertIsNone(strip_token("(\u0301)"))

    def test_graphemes_attach_combining_marks(self):
        self.assertEqual(graphemes("a\u0301\u0304bc\u0327"), ["a\u0301\u0304", "b", "c\u0327"])

    def test_letters_only_folds_accents_and_drops_nonletters(self):
        self.assertEqual(letters_only("d'\u00e9j\u00e0&"), "deja")
        self.assertIsNone(letters_only("&\u204a12"))

    def test_mi_distinguishes_dependence_from_independence(self):
        self.assertAlmostEqual(mi([("a", "y"), ("b", "x")] * 4), 1.0)
        self.assertAlmostEqual(mi([(a, b) for a in "ab" for b in "xy"] * 4), 0.0)

    def test_coupling_rejects_1999_within_line_pairs(self):
        lines = [["ab"] * 1001, ["ba"] * 1000]
        self.assertEqual(coupling(lines, list, random.Random(3)), (None, 1999))

    def test_coupling_detects_planted_last_to_first_rule(self):
        rng = random.Random(17)
        following = {"x": "a", "y": "b"}
        lines = []
        for _ in range(60):
            first = rng.choice("ab")
            line = []
            for _ in range(51):
                last = rng.choice("xy")
                line.append(first + rng.choice("mnop") + last)
                first = following[last]
            lines.append(line)
        result, n = coupling(lines, list, random.Random(3))
        self.assertEqual(n, 3000)
        self.assertIsNotNone(result)
        bits, normalized = result
        self.assertGreater(bits, 0.9)
        self.assertGreater(normalized, 0.9)

    def test_orphan_excess_with_unique_line_finals(self):
        lines = [["same", "middle", f"end{i}"] for i in range(320)]
        self.assertEqual(orphan_excess(lines, str, random.Random(5)), (1.0, 0.0))

    def test_catmus_sample_yields_finite_grapheme_coupling(self):
        path = ROOT / "data/controls/catmus/lines.csv.gz"
        if not path.is_file():
            self.skipTest(f"missing {path}")
        lines, edges = [], 0
        with gzip.open(path, "rt", encoding="utf-8") as src:
            for row in csv.DictReader(src):
                tokens = (strip_token(word) for word in row["text"].split())
                line = [word for word in tokens if word is not None]
                if len(line) >= 2:
                    lines.append(line)
                    edges += len(line) - 1
                if edges >= 2000:
                    break
        result, n = coupling(lines, graphemes, random.Random(3))
        self.assertEqual(n, edges)
        self.assertIsNotNone(result)
        self.assertTrue(all(math.isfinite(value) for value in result))
