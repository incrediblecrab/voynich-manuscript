import itertools
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import edge_transfer as et  # noqa: E402
from page_transfer import INSUFFICIENT, OK  # noqa: E402


def brute_expected(tokens, gain):
    """Mean observed sum over every permutation of interior *indices* (repeats stay distinct)."""
    head, interior, tail = tokens[0], tokens[1:-1], tokens[-1]
    sums = [et.observed_sum([head, *(interior[i] for i in perm), tail], gain)
            for perm in itertools.permutations(range(len(interior)))]
    return sum(sums) / len(sums)


def all_deltas(tokens, gain):
    head, interior, tail = tokens[0], tokens[1:-1], tokens[-1]
    exp = et.expected_sum(tokens, gain)
    return [et.observed_sum([head, *(interior[i] for i in p), tail], gain) - exp
            for p in itertools.permutations(range(len(interior)))]


# Asymmetric, fitted model: so a constant or symmetric gain cannot pass by accident.
ASYM = et.fit([["qoka", "dy", "chol", "shey"], ["ar", "aiin", "ol", "dar", "y"],
               ["okeey", "qokar", "ry", "dal", "lchedy"], ["sho", "ody", "ykam", "mor"]])

PLANT_CHAIN = ["da", "ak", "ke", "ey", "yo", "or", "rs", "sl"]  # last letter of each = first of next


def planted_line(rng, n):
    start = rng.randrange(len(PLANT_CHAIN) - n + 1)
    return PLANT_CHAIN[start:start + n]


class ClosedForm(unittest.TestCase):
    def check(self, tokens, gain=ASYM.gain):
        self.assertAlmostEqual(et.expected_sum(tokens, gain), brute_expected(tokens, gain), places=10)

    def test_four_tokens(self):
        self.check(["qoka", "dy", "chol", "shey"])

    def test_longer_lines(self):
        self.check(["okeey", "qokar", "ry", "dal", "lchedy", "ar"])
        self.check(["sho", "ody", "ykam", "mor", "dar", "aiin", "y"])
        self.check(["d", "ol", "chedy", "qokain", "s", "r", "ykar", "am"])

    def test_repeated_interior_tokens(self):
        self.check(["dar", "chol", "chol", "dy", "shey"])
        self.check(["ar", "ol", "ol", "dy", "ol", "dy", "y"])

    def test_endpoint_equal_to_interior(self):
        self.check(["dy", "dy", "chol", "dy"])
        self.check(["ol", "ar", "ol", "shey", "ol"])

    def test_identical_interior_is_zero(self):
        for tokens in (["qoka", "chol", "chol", "y"], ["ar", "dy", "dy", "dy", "dy", "or"]):
            exp = et.expected_sum(tokens, ASYM.gain)
            self.assertAlmostEqual(et.observed_sum(tokens, ASYM.gain) - exp, 0.0, places=12)
            self.assertTrue(all(abs(d) < 1e-12 for d in all_deltas(tokens, ASYM.gain)))

    def test_same_edge_letters_are_zero(self):
        # different spellings, same first and last letters -> order invisible to the predictor
        tokens = ["ar", "dy", "dey", "daly", "or"]
        self.assertAlmostEqual(et.observed_sum(tokens, ASYM.gain) - et.expected_sum(tokens, ASYM.gain), 0.0, places=12)

    def test_mean_delta_over_all_orders_is_zero(self):
        for tokens in (["okeey", "qokar", "ry", "dal", "lchedy", "ar"], ["ar", "ol", "ol", "dy", "ol", "y"]):
            self.assertAlmostEqual(sum(all_deltas(tokens, ASYM.gain)), 0.0, places=9)


class PlantedOrder(unittest.TestCase):
    def setUp(self):
        rng = random.Random("planted-train")
        self.model = et.fit([planted_line(rng, rng.randint(4, 8)) for _ in range(200)])
        rng = random.Random("planted-test")
        self.test_lines = [planted_line(rng, rng.randint(4, 8)) for _ in range(200)]

    def delta(self, lines):
        n = sum(len(t) - 1 for t in lines)
        obs = sum(et.observed_sum(t, self.model.gain) for t in lines) / n
        exp = sum(et.expected_sum(t, self.model.gain) for t in lines) / n
        return obs - exp

    def test_planted_positive_random_near_zero(self):
        planted = self.delta(self.test_lines)
        rng = random.Random("word-order-shuffle")
        scrambled = []
        for t in self.test_lines:
            interior = t[1:-1]
            rng.shuffle(interior)
            scrambled.append([t[0], *interior, t[-1]])
        random_delta = self.delta(scrambled)
        self.assertGreater(planted, 1.0)
        self.assertLess(abs(random_delta), 0.1 * planted)
        self.assertGreater(planted, random_delta)

    def test_every_planted_line_positive(self):
        for t in self.test_lines:
            self.assertGreater(et.observed_sum(t, self.model.gain), et.expected_sum(t, self.model.gain))


def rec(split, sheet, tokens, page="p"):
    return {"stratum": "A/hand1", "split": split, "sheet": sheet, "page": f"{page}{sheet}", "locus": "x",
            "tokens": tokens}


class Coverage(unittest.TestCase):
    LINE = ["qoka", "dy", "chol", "shey", "ar"]

    def records(self, far_sheets):
        rows = [rec("train", (1, b), self.LINE) for b in (1, 2)]
        rows += [rec("near", (3, b), self.LINE) for b in (1, 2)]
        rows += [rec("far", (5, b), self.LINE) for b in range(1, far_sheets + 1)]
        return rows

    def test_sufficient(self):
        res = et.analyze_stratum(self.records(2))
        self.assertEqual(res["status"], OK)
        for split in ("near", "far"):
            self.assertIsNotNone(res["bands"][split]["delta"])
            self.assertEqual(res["bands"][split]["sheets_scored"], 2)
        self.assertTrue(all(r["delta"] is None for r in res["sheets"] if r["split"] == "train"))
        self.assertEqual(res["counts"]["train"]["boundaries"], 8)
        self.assertEqual(res["counts"]["train"]["interior_tokens"], 6)

    def test_insufficient_keeps_counts(self):
        res = et.analyze_stratum(self.records(1))
        self.assertEqual(res["status"], INSUFFICIENT)
        self.assertEqual(res["bands"], {})
        self.assertEqual(set(res["counts"]), {"train", "near", "far"})
        self.assertEqual(res["counts"]["far"]["sheets"], 1)
        self.assertEqual(res["counts"]["near"]["lines"], 2)
        self.assertEqual(res["counts"]["far"]["boundaries"], 4)
        self.assertEqual(len(res["sheets"]), 5)
        self.assertTrue(all(r["observed"] is None and r["delta"] is None for r in res["sheets"]))
        self.assertEqual(et.criterion({"ZL": res, "IT": et.analyze_stratum(self.records(2))}), "not_evaluated")

    def test_missing_split_is_insufficient(self):
        res = et.analyze_stratum([r for r in self.records(2) if r["split"] != "train"])
        self.assertEqual(res["status"], INSUFFICIENT)
        self.assertEqual(res["counts"]["train"]["lines"], 0)


class Criterion(unittest.TestCase):
    @staticmethod
    def res(near, far):
        return {"status": OK, "bands": {"near": {"delta": near}, "far": {"delta": far}}}

    def test_directional_criterion(self):
        self.assertEqual(et.criterion({"ZL": self.res(0.1, 0.2), "IT": self.res(0.05, 0.3)}), "met_positive_in_both")
        self.assertEqual(et.criterion({"ZL": self.res(0.1, 0.0), "IT": self.res(0.05, 0.3)}), "not_met")
        self.assertEqual(et.criterion({"ZL": self.res(0.1, 0.2), "IT": self.res(-0.01, 0.3)}), "not_met")


class Selection(unittest.TestCase):
    def editions(self):
        tags = {"I": "H", "L": "A", "H": "1", "Q": "A", "B": "1"}
        z_loci = {"f1v.1,@P0": ("f1v", "P", "qoka.dy.chol.shey"),
                  "f1v.2,+P0": ("f1v", "P", "ar.aiin.ol.dar"),
                  "f1v.3,+P0": ("f1v", "P", "ar.ol.dy.y")}
        i_loci = {"f1v.1,@P0": ("f1v", "P", "qoka.dy.cholshey"),   # 3 tokens here -> drop both
                  "f1v.2,+P0": ("f1v", "P", "ar.aiin.ol.da.r"),
                  "f1v.3,+P0": ("f1v", "P", "ar.ol<->dy.y")}        # fails plain filter -> drop both
        return {"ZL": ("Eva-", {"f1v": tags}, z_loci), "IT": ("EvaT", {"f1v": dict(tags)}, i_loci)}

    def test_min_tokens_in_both_editions(self):
        records, conflicts, tally = et.edge_records(self.editions())
        self.assertEqual(conflicts, [])
        self.assertEqual([r["locus"] for r in records["ZL"]], ["f1v.2,+P0"])
        self.assertEqual([r["locus"] for r in records["IT"]], ["f1v.2,+P0"])
        self.assertEqual(records["ZL"][0]["tokens"], ["ar", "aiin", "ol", "dar"])
        self.assertEqual(records["IT"][0]["tokens"], ["ar", "aiin", "ol", "da", "r"])
        key = ("A/hand1", "train")
        self.assertEqual((tally[key + ("shared_P_loci",)], tally[key + ("retained_P_loci",)],
                          tally[key + ("min4_P_loci",)]), (3, 2, 1))

    def test_boundaries_across_dots_only(self):
        self.assertEqual(et.boundaries(["qoka", "dy", "chol"]), [("a", "d"), ("y", "c")])
        model = et.fit([["qoka", "dy", "chol"]])
        self.assertEqual(model.total, 2)
        self.assertEqual(dict(model.pair_counts), {"a": {"d": 1}, "y": {"c": 1}})


if __name__ == "__main__":
    unittest.main()
