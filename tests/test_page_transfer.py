"""Analytic and manufactured checks for scripts/page_transfer.py (standard library unittest)."""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import page_transfer as pt  # noqa: E402


def rec(split, sheet, letters, page="p", locus=None):
    return {"split": split, "sheet": sheet, "page": page, "locus": locus or f"{page}.{letters}", "letters": letters}


def cycle_records(near_lines, far_lines, train_line="abcabcabcabc"):
    rows = [rec("train", (1, b), train_line, page=f"t{b}", locus=f"t{b}.{i}") for b in (1, 2) for i in range(5)]
    rows += [rec("near", (3, b), s, page=f"n{b}", locus=f"n{b}.{i}") for b, lines in near_lines.items() for i, s in enumerate(lines)]
    rows += [rec("far", (5, b), s, page=f"f{b}", locus=f"f{b}.{i}") for b, lines in far_lines.items() for i, s in enumerate(lines)]
    return rows


class GainArithmetic(unittest.TestCase):
    def test_hand_computed_gain(self):
        # Train a->b and b->a: P_u(b) = 1.5/15 = 0.1, P_c(b|a) = 1.5/14, gain = log2(15/14).
        model = pt.Model(["ab", "ba"])
        self.assertAlmostEqual(model.gain("a", "b"), 0.0995357, places=6)

    def test_unseen_previous_letter_is_uniform(self):
        # Row z is empty -> P_c = 0.5/13 = 1/26; P_u(a) = 0.1; gain = log2(10/26) = -1.3785116.
        model = pt.Model(["ab", "ba"])
        self.assertAlmostEqual(model.gain("z", "a"), -1.3785116, places=6)

    def test_rejects_non_eva_letter(self):
        with self.assertRaises(ValueError):
            pt.Model(["ab"]).gain("a", "?")


class FilteringAndUnits(unittest.TestCase):
    def test_filter_matches_marker_comparison(self):
        self.assertEqual(pt.letters_of("<%>ab.cd<$>"), "abcd")
        for bad in ("ab,cd", "ab<->cd", "a?b", "a[b:c]", "Ab", "ab..cd", ".ab"):
            self.assertIsNone(pt.letters_of(bad), bad)

    def test_spaces_do_not_change_units(self):
        self.assertEqual(pt.letters_of("ab.cd"), pt.letters_of("abcd"))

    def test_no_transition_across_lines(self):
        self.assertEqual(list(pt.transitions(["ab", "cd", "e"])), [("a", "b"), ("c", "d")])

    def test_quire_splits(self):
        self.assertEqual([pt.split_of(q) for q in range(1, 9)],
                         ["train", "train", "near", None, "far", "far", "far", None])


class Shuffle(unittest.TestCase):
    def test_preserves_counts_and_is_reproducible(self):
        a = pt.shuffles("qokeedy", "ZL|f1r.1,@P0")
        self.assertEqual(len(a), 100)
        self.assertTrue(all(sorted(s) == sorted("qokeedy") for s in a))
        self.assertEqual(a, pt.shuffles("qokeedy", "ZL|f1r.1,@P0"))
        self.assertNotEqual(a, pt.shuffles("qokeedy", "IT|f1r.1,@P0"))
        self.assertGreater(len(set(a)), 1)


class Stratum(unittest.TestCase):
    def test_positive_cycle_beats_shuffle(self):
        line = "abcabcabcabc"
        res = pt.analyze_stratum(cycle_records({1: [line], 2: [line]}, {1: [line], 2: [line]}), "X")
        self.assertEqual(res["status"], pt.OK)
        self.assertGreater(res["bands"]["near"]["gain"], 1.0)
        self.assertGreater(res["bands"]["near"]["corrected_gain"], 1.0)
        # Identical text in both bands: observed contrast is exactly zero (shuffle keys differ by locus).
        self.assertAlmostEqual(res["bands"]["far_minus_near"]["gain"], 0.0, places=12)

    def test_negative_identical_letters_corrected_zero(self):
        res = pt.analyze_stratum(cycle_records({1: ["aaaa"], 2: ["aaa"]}, {1: ["aaaaa"], 2: ["aa"]}), "X")
        for r in res["sheets"]:
            if r["split"] != "train":
                self.assertEqual(r["corrected_gain"], 0.0)

    def test_manufactured_weakening_gives_negative_contrast(self):
        # Far lines break the trained cycle; near lines keep it.
        res = pt.analyze_stratum(cycle_records({1: ["abcabc"], 2: ["bcabca"]}, {1: ["acbacb"], 2: ["cbacba"]}), "X")
        self.assertLess(res["bands"]["far_minus_near"]["gain"], 0.0)
        self.assertLess(res["bands"]["far_minus_near"]["corrected_gain"], 0.0)

    def test_sheets_weighted_equally(self):
        res = pt.analyze_stratum(cycle_records({1: ["ab"], 2: ["acbacbacbacb"]}, {1: ["ab"], 2: ["ab"]}), "X")
        near = [r for r in res["sheets"] if r["split"] == "near"]
        self.assertAlmostEqual(res["bands"]["near"]["gain"], (near[0]["gain"] + near[1]["gain"]) / 2, places=12)
        model = pt.Model(["abcabcabcabc"] * 10)
        pooled = sum(model.gain(p, q) for p, q in pt.transitions(["ab", "acbacbacbacb"])) / 12
        self.assertGreater(abs(res["bands"]["near"]["gain"] - pooled), 0.1)

    def test_one_sheet_split_is_insufficient(self):
        res = pt.analyze_stratum(cycle_records({1: ["abc"]}, {1: ["abc"], 2: ["abc"]}), "X")
        self.assertEqual(res["status"], pt.INSUFFICIENT)
        self.assertEqual(res["bands"], {})
        self.assertTrue(all(r["gain"] is None for r in res["sheets"]))
        self.assertEqual(res["counts"]["near"]["eligible_sheets"], 1)

    def test_sheet_without_transitions_not_eligible(self):
        res = pt.analyze_stratum(cycle_records({1: ["abc"], 2: ["a"]}, {1: ["abc"], 2: ["abc"]}), "X")
        self.assertEqual(res["counts"]["near"]["sheets"], 2)
        self.assertEqual(res["status"], pt.INSUFFICIENT)

    def test_criterion(self):
        neg = {"status": pt.OK, "bands": {"far_minus_near": {"corrected_gain": -0.1}}}
        zero = {"status": pt.OK, "bands": {"far_minus_near": {"corrected_gain": 0.0}}}
        bad = {"status": pt.INSUFFICIENT, "bands": {}}
        self.assertEqual(pt.criterion({"ZL": neg, "IT": neg}), "met_negative_in_both")
        self.assertEqual(pt.criterion({"ZL": neg, "IT": zero}), "not_met")
        self.assertEqual(pt.criterion({"ZL": neg, "IT": bad}), "not_evaluated")


class Selection(unittest.TestCase):
    def editions(self, it_override=None):
        def page(q, b, l, h, i="H"):
            return {"Q": q, "B": b, "I": i, "L": l, "H": h}
        pages = {"f1v": page("A", "1", "A", "1"), "f2v": page("A", "2", "B", "2"),
                 "f3v": page("C", "1", "A", "5"), "f4v": page("D", "1", "A", "1"),
                 "f5v": page("E", "1", "A", "1", i="T")}
        it_pages = {k: dict(v) for k, v in pages.items()}
        it_pages.update(it_override or {})
        loci = {f"{p}.1,@P0": (p, "P", "ab.cd") for p in pages}
        loci["f1v.2,@L0"] = ("f1v", "L", "ab")
        loci["f1v.3,+P0"] = ("f1v", "P", "ab,cd")
        return {"ZL": ("Eva-", pages, loci), "IT": ("EvaT", it_pages, dict(loci))}

    def test_strata_splits_and_filters(self):
        records, conflicts, tally = pt.select_lines(self.editions())
        self.assertEqual(conflicts, [])
        got = [(r["page"], r["stratum"], r["split"], r["letters"]) for r in records["ZL"]]
        # f3v hand 5, f4v quire 4, f5v non-herbal, label locus and comma line are all excluded.
        self.assertEqual(got, [("f1v", "A/hand1", "train", "abcd"), ("f2v", "B/hand2", "train", "abcd")])
        self.assertEqual(tally[("A/hand1", "train", "shared_P_loci")], 2)
        self.assertEqual(tally[("A/hand1", "train", "retained_P_loci")], 1)

    def test_tag_disagreement_excludes_page(self):
        bad = {"Q": "A", "B": "1", "I": "H", "L": "A", "H": "2"}
        records, conflicts, _ = pt.select_lines(self.editions({"f1v": bad}))
        self.assertEqual(conflicts, ["f1v"])
        self.assertNotIn("f1v", {r["page"] for r in records["IT"]})


if __name__ == "__main__":
    unittest.main()
