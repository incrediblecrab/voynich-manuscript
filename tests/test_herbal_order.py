"""Herbal first-glyph keys and their paired-leaf permutation control."""

import random
import unittest

import herbal_order
from vms_corpus import LOCKBOX, PAGES, ROOT


class HerbalOrderTests(unittest.TestCase):
    def test_units_keep_compound_glyphs(self):
        self.assertEqual(herbal_order.units("ckhcthcphcfhchsha"),
                         ["ckh", "cth", "cph", "cfh", "ch", "sh", "a"])

    def test_s2_skips_only_a_leading_gallows(self):
        for gallows in ("k", "t", "p", "f", "ckh", "cth", "cph", "cfh"):
            with self.subTest(gallows=gallows):
                units = herbal_order.units(gallows + "chol")
                self.assertEqual((herbal_order.s1(units), herbal_order.s2(units)), (gallows, "ch"))
                self.assertEqual(herbal_order.s2([gallows]), gallows)
        self.assertEqual(herbal_order.s2(herbal_order.units("chko")), "ch")

    def test_alphabetical_pairs_are_significant_but_shuffled_pairs_are_not(self):
        initials = list("aabbccddee")
        pairs = [(i, i + 1) for i in range(0, len(initials), 2)]
        observed, total, _, p = herbal_order.test(dict(enumerate(initials)), pairs, random.Random(7))
        self.assertEqual((observed, total), (5, 5))
        self.assertLess(p, 0.05)

        random.Random(42).shuffle(initials)
        _, _, _, p = herbal_order.test(dict(enumerate(initials)), pairs, random.Random(7))
        self.assertGreaterEqual(p, 0.05)

    def test_zl_herbal_leaves_have_clean_paired_openers(self):
        for path in (ROOT / "data/ivtff/ZL3b-n.txt", PAGES, LOCKBOX):
            if not path.is_file():
                self.skipTest(f"missing {path}")
        first = herbal_order.page_first_tokens()
        pairs = herbal_order.leaf_pairs(first)
        self.assertTrue(pairs)
        for recto, verso in pairs:
            self.assertRegex(recto, r"^f[0-9]+r$")
            self.assertEqual(verso, recto[:-1] + "v")
            for page in (recto, verso):
                self.assertRegex(first[page], r"^[a-z]+$")
