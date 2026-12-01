"""Tests for scripts/representation_transfer.py (standard-library unittest).

Run from the repository root:  python3 -I -B -m unittest discover -s tests
Nothing here writes into data/index; the pinned snapshots are only read.
"""

import itertools
import ast
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import representation_transfer as rt  # noqa: E402
from build_indexes import EDITIONS, read_edition  # noqa: E402
from page_transfer import ALPHABET, EDITION_CODES, OK, STRATA, Model, transitions  # noqa: E402
from span_transfer import expected_run_score  # noqa: E402

R6 = rt.REPRESENTATIONS["R6"]
R9 = rt.REPRESENTATIONS["R9"]


def syms(text, subs=R9):
    return rt.symbols(rt.convert_line(text, subs)[1])


class Definitions(unittest.TestCase):
    def test_embedded_mapping_equals_published_file(self):
        tree = ast.parse((ROOT / 'data/controls/rozanova/reproduce_headlines.py').read_text(encoding='utf-8'))
        field, = [node for node in tree.body if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'SUBSTITUTIONS']
        self.assertEqual(list(rt.PUBLISHED_SUBSTITUTIONS), ast.literal_eval(field.value))

    def test_representations_and_alphabets(self):
        self.assertEqual(rt.REPRESENTATIONS["R0"], ())
        self.assertEqual([r for r, _ in R6], ["cth", "ckh", "cph", "cfh", "ch", "sh"])
        self.assertEqual([r for r, _ in R9], ["cth", "ckh", "cph", "cfh", "ch", "sh", "iin", "in", "ee"])
        sizes = {rep: len(set(rt.alphabet_of(rep))) for rep in rt.REP_ORDER}
        self.assertEqual(sizes, {"R0": 26, "R6": 32, "R9": 35})
        self.assertTrue(all(len(sym) == 1 and sym not in ALPHABET for _, sym in R9))

    def test_source_cited_and_no_data_path_in_script(self):
        text = (ROOT / "scripts" / "representation_transfer.py").read_text(encoding="utf-8")
        self.assertIn("956a7c4fc39981f4d116fa3f4edfccce6d065571", text)
        self.assertNotIn("open(\"published-substitutions", text)
        self.assertNotIn("urllib", text)


class Conversion(unittest.TestCase):
    def test_dot_is_hard_barrier_but_transition_kept(self):
        self.assertEqual(syms("c.h"), "ch")              # two raw units, no composite
        self.assertEqual(syms("ch"), "C")
        self.assertEqual(syms("s.h.e.e"), "shee")
        self.assertEqual(syms("i.in"), "iI")
        self.assertEqual(syms("ii.n"), "iin")
        letters, units = rt.convert_line("c.h", R9)
        self.assertEqual(letters, "ch")
        self.assertEqual(list(transitions([rt.symbols(units)])), [("c", "h")])

    def test_line_boundary_never_joins(self):
        """Adjacent lines whose join would form ch / ee / in stay apart in every respect."""
        recs = rt.encode([
            {"split": s, "sheet": (q, 1), "page": "p", "locus": f"{s}{k}", "text": t}
            for s, q in (("train", 1), ("near", 3), ("far", 5))
            for k, t in enumerate(("qoc", "hol", "che", "edy", "dai", "nol"))
        ])
        self.assertTrue(all(not set(r["symbols"]["R9"]) & set("EI") for r in recs))
        self.assertEqual([r["symbols"]["R9"] for r in recs[:6]], ["qoc", "hol", "Ce", "edy", "dai", "nol"])
        res = rt.analyze(recs, "R9")
        self.assertEqual(res["counts"]["near"]["transitions"], sum(len(r["symbols"]["R9"]) - 1 for r in recs[6:12]))
        m = rt.RepModel([r["symbols"]["R0"] for r in recs[:6]], rt.alphabet_of("R0"))
        self.assertEqual(m.pair_counts["c"]["h"], 1)               # only inside "che", never "qoc"|"hol"
        self.assertEqual(m.pair_counts["e"]["e"], 0)                # "che"|"edy" not joined
        self.assertEqual(m.pair_counts["i"]["n"], 0)                # "dai"|"nol" not joined
        self.assertEqual(sum(len(r["letters"]) - 1 for r in recs[:6]), m.total)

    def test_precedence_and_alignment(self):
        self.assertEqual(syms("cth"), "T")
        self.assertEqual(syms("ckhcphcfh"), "KPF")
        self.assertEqual(syms("ccth"), "cT")
        self.assertEqual(syms("cthh"), "Th")
        self.assertEqual(syms("iin"), "N")
        self.assertEqual(syms("iiin"), "iN")              # leftmost scan, as str.replace
        self.assertEqual(syms("iiiin"), "iiN")
        self.assertEqual(syms("in"), "I")
        self.assertEqual(syms("inin"), "II")
        self.assertEqual(syms("ee"), "E")
        self.assertEqual(syms("eee"), "Ee")               # successive ee: left alignment
        self.assertEqual(syms("eeee"), "EE")
        self.assertEqual(syms("eeeee"), "EEe")
        self.assertEqual(syms("cheey"), "CEy")
        self.assertEqual(syms("chh"), "Ch")
        self.assertEqual(syms("shsh"), "SS")
        self.assertEqual(syms("dd"), "dd")                # repeated letters untouched
        self.assertEqual(syms("qokeeedy"), "qokEedy")
        self.assertEqual(syms("eee", R6), "eee")          # R6 has no ee
        self.assertEqual(syms("daiin", R6), "daiin")

    def test_spans(self):
        letters, units = rt.convert_line("qo.kcheey.daiin", R9)
        self.assertEqual(letters, "qokcheeydaiin")
        self.assertEqual([(u.symbol, u.start, u.end, u.token) for u in units],
                         [("q", 0, 1, 0), ("o", 1, 2, 0), ("k", 2, 3, 1), ("C", 3, 5, 1), ("E", 5, 7, 1),
                          ("y", 7, 8, 1), ("d", 8, 9, 2), ("a", 9, 10, 2), ("N", 10, 13, 2)])
        for u in units:
            self.assertEqual(letters[u.start:u.end], u.raw)

    def test_rejects_non_plain(self):
        for bad in ("", "a,b", "C", "a?"):
            with self.assertRaises(ValueError):
                rt.convert_token(bad, R9)

    def test_exhaustive_small_strings(self):
        """Every string up to length 5 over the composite letters (plus a filler and dots)."""
        n = 0
        for alphabet, max_len in (("chtsien.", 5), ("ckpfhs.", 4)):
            for k in range(1, max_len + 1):
                for chars in itertools.product(alphabet, repeat=k):
                    text = "".join(chars)
                    if text.startswith(".") or text.endswith(".") or ".." in text:
                        continue
                    for rep in rt.REP_ORDER:
                        self.assertEqual(rt.line_failures(text, rep), [], text)
                    n += 1
        self.assertGreater(n, 20000)


class ModelAndShuffle(unittest.TestCase):
    def test_r0_model_identical_to_original(self):
        lines = ["qokeedy", "chedy", "daiin", "shol"]
        a, b = rt.RepModel(lines, rt.alphabet_of("R0")), Model(lines)
        for p in ALPHABET:
            for q in ALPHABET:
                self.assertEqual(a.gain(p, q), b.gain(p, q))

    def test_normalization_uses_representation_alphabet(self):
        lines = [syms(t) for t in ("qokcheedy", "shedy.daiin", "cthor.chol")]
        for rep, size in (("R0", 26), ("R6", 32), ("R9", 35)):
            m = rt.RepModel([syms(t, rt.REPRESENTATIONS[rep]) for t in ("qokcheedy", "shedy.daiin")],
                            rt.alphabet_of(rep))
            self.assertEqual(m.smoothing, 0.5 * size)
            self.assertAlmostEqual(sum(m.p_unconditional(u) for u in m.alphabet), 1.0, places=12)
            for prev in m.alphabet:
                self.assertAlmostEqual(sum(m.p_conditional(prev, u) for u in m.alphabet), 1.0, places=12)
        with self.assertRaises(ValueError):
            rt.RepModel(lines, rt.alphabet_of("R0"))       # composite symbols outside 26-way alphabet
        m0 = rt.RepModel(["chol"], rt.alphabet_of("R0"))
        with self.assertRaises(ValueError):
            m0.gain("C", "o")

    def test_exact_shuffle_equals_exhaustive_permutations(self):
        m = rt.RepModel([syms(t) for t in ("qokcheedy", "daiin", "chol.shol", "oteeeey")], rt.alphabet_of("R9"))
        for line in ("CEy", "aNNa", "ToTo", "EEe", "qokCEdy", "SSSo"):
            perms = list(itertools.permutations(line))
            brute = sum(sum(m.gain(p, q) for p, q in zip(x, x[1:])) for x in perms) / len(perms)
            self.assertAlmostEqual(expected_run_score(line, m.gain), brute, places=12)


class Edges(unittest.TestCase):
    def record(self, text):
        return rt.encode([{"text": text, "locus": "t"}])[0]

    def test_internal_between_and_dot(self):
        edges = rt.line_edges(self.record("qo.kcheey.daiin"))
        kinds = [(a + b, kind, dot) for a, b, kind, dot in edges]
        self.assertEqual(kinds, [
            ("qo", "between", False), ("ok", "between", True), ("kc", "between", False),
            ("ch", "internal", False), ("he", "between", False), ("ee", "internal", False),
            ("ey", "between", False), ("yd", "between", True), ("da", "between", False),
            ("ai", "between", False), ("ii", "internal", False), ("in", "internal", False),
        ])

    def test_cth_iin_two_internal_and_dot_split_none(self):
        self.assertEqual([k for *_, k, _ in rt.line_edges(self.record("cth"))], ["internal", "internal"])
        self.assertEqual([k for *_, k, _ in rt.line_edges(self.record("c.t.h"))], ["between", "between"])
        self.assertEqual([k for *_, k, _ in rt.line_edges(self.record("eee"))], ["internal", "between"])
        self.assertEqual(rt.line_edges(self.record("a")), [])


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls = rt.run_controls()

    def test_independent_codewords_expose_encoding_artifact(self):
        res, edges = self.controls["independent_codewords"]
        for band in rt.BANDS:
            raw = res["R0"]["bands"][band]
            self.assertGreater(raw["gain"], 0.5)
            self.assertGreater(raw["corrected"], 4.0)
            for rep in rt.COARSENINGS:
                b = res[rep]["bands"][band]
                # Permutation-closed sheets: observed equals the exact shuffle expectation.
                self.assertAlmostEqual(b["corrected"], 0.0, places=12)
                self.assertLessEqual(b["gain"], 0.0)          # only smoothing bias remains
                self.assertLess(b["gain"], raw["gain"] - 0.9)
            e = edges["bands"][band]
            self.assertGreater(e["mean_internal"], 0.5)
            self.assertAlmostEqual(e["contrib_internal"] + e["contrib_between"], raw["gain"], places=12)
            # Caveat: raw between edges still gain under independent codeword order.
            self.assertGreater(e["mean_between"], 0.5)

    def test_ordered_codewords_survive_collapse(self):
        res, _ = self.controls["ordered_codewords"]
        for band in rt.BANDS:
            for rep in rt.COARSENINGS:
                self.assertGreater(res[rep]["bands"][band]["corrected"], 1.0)
                self.assertGreater(res[rep]["bands"][band]["gain"], 0.4)

    def test_dot_split_codewords_never_collapse(self):
        recs = rt.control_records("dot_split_codewords")
        self.assertTrue(all(r["symbols"]["R9"] == r["symbols"]["R0"] == r["letters"] for r in recs))
        _, edges = self.controls["dot_split_codewords"]
        self.assertTrue(all(s["internal_n"] == 0 for s in edges["sheets"]))

    def test_controls_deterministic(self):
        again = rt.control_rows(rt.run_controls())
        self.assertEqual(again, rt.control_rows(self.controls))


class PinnedData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editions = {code: read_edition(EDITIONS[code]) for code in EDITION_CODES}
        cls.records, cls.tally, cls.conflicts, cls.results, cls.edges = rt.run(cls.editions)

    def test_r0_matches_span_bands_exactly(self):
        parity = rt.parity_rows(self.results, self.tally, rt.read_span_bands())
        self.assertEqual(len(parity), 2 * 2 * 4 * 11)
        self.assertEqual([r for r in parity if r[-1] != "match"], [])

    def test_all_checks_pass(self):
        rows = rt.check_rows(self.editions, self.records, self.results, self.edges)
        self.assertEqual([r for r in rows if r[-1]], [])
        self.assertTrue(any(r[0].startswith("R9_matches_literal") and r[2] > 10000 for r in rows))

    def test_every_raw_adjacency_accounted(self):
        for code in EDITION_CODES:
            for r in self.records[code]:
                edges = rt.line_edges(r)
                self.assertEqual(len(edges), max(len(r["letters"]) - 1, 0))
                self.assertTrue(all(kind == "between" for *_, kind, dot in edges if dot))
                self.assertEqual(sum(k == "between" for *_, k, _ in edges), max(len(r["symbols"]["R9"]) - 1, 0))

    def test_edge_contributions_sum_and_units_differ(self):
        for (code, stratum), e in self.edges.items():
            if e["status"] != OK:
                self.assertTrue(all(s["observed"] is None for s in e["sheets"]))
                continue
            for band in rt.BANDS:
                b = e["bands"][band]
                self.assertAlmostEqual(b["contrib_internal"] + b["contrib_between"], b["observed"], places=12)
                self.assertEqual(b["observed"], self.results[("R0", code, stratum)]["bands"][band]["gain"])
                self.assertAlmostEqual(b["gain_share_internal"] + b["gain_share_between"], 1.0, places=12)
                # Conditional means are per subset transition, not per raw transition.
                self.assertGreater(b["mean_internal"], b["contrib_internal"])

    def test_coverage_and_robustness_labels(self):
        self.assertEqual(rt.robustness(self.results, "B/hand2"), "not_evaluated")
        for code in EDITION_CODES:
            for rep in rt.REP_ORDER:
                res = self.results[(rep, code, "B/hand2")]
                self.assertEqual(res["status"], "insufficient_coverage")
                self.assertEqual(res["counts"]["train"]["eligible_sheets"], 0)
                self.assertEqual(res["bands"], {})
        label = rt.robustness(self.results, "A/hand1")
        positive = all(self.results[(rep, c, "A/hand1")]["bands"][b]["gain"] > 0
                       for rep in rt.COARSENINGS for c in EDITION_CODES for b in rt.BANDS)
        self.assertEqual(label == "positive_in_all_8_cells", positive)

    def test_sheet_means_are_equal_weight(self):
        for key, res in self.results.items():
            if res["status"] != OK:
                continue
            for band in rt.BANDS:
                scored = [s["gain"] for s in res["sheets"] if s["split"] == band and s["gain"] is not None]
                self.assertTrue(math.isclose(res["bands"][band]["gain"], sum(scored) / len(scored), rel_tol=0,
                                             abs_tol=1e-15))


class Deliverables(unittest.TestCase):
    def test_no_scratch_or_home_paths(self):
        files = [ROOT / "scripts" / "representation_transfer.py", Path(__file__)]
        files += sorted((ROOT / "data" / "index").glob("representation-*.csv"))
        for path in files:
            text = path.read_text(encoding="utf-8")
            for needle in ("/" + d + "/" for d in ("private", "tmp", "Users", "home")):
                self.assertNotIn(needle, text, f"{path.name} contains {needle}")


if __name__ == "__main__":
    unittest.main()
