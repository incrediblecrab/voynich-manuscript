"""Tests for scripts/span_transfer.py. Run: python3 -I -m unittest discover -s tests -v

Read-only: nothing here writes into data/index.
"""

import csv
import itertools
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import page_transfer  # noqa: E402
import span_transfer as st  # noqa: E402
from build_indexes import EDITIONS, read_edition  # noqa: E402


def runs(payload):
    return st.parse_payload(payload).runs


class Tokenizer(unittest.TestCase):
    def test_protocol_examples(self):
        self.assertEqual(runs("da[in:iin].chol,dy"), ["da", "chol", "dy"])
        self.assertEqual(runs("ab.?.cd"), ["ab", "cd"])

    def test_certain_dots_join_and_edge_marks_removed(self):
        self.assertEqual(runs("<%>ab.cd.e<$>"), ["abcde"])
        self.assertEqual(st.parse_payload("<%>ab.cd<$>").flags, frozenset())

    def test_inner_paragraph_marks_are_barriers(self):
        self.assertEqual(runs("ab<%>cd"), ["ab", "cd"])
        self.assertEqual(runs("ab<$>cd"), ["ab", "cd"])
        self.assertEqual(runs("<%><%>ab"), ["ab"])
        self.assertIn("inner_paragraph_mark", st.parse_payload("ab<$>cd").flags)

    def test_duplicate_alternative_text_does_not_leak(self):
        self.assertEqual(runs("ab[c:c]de"), ["ab", "de"])
        self.assertEqual(runs("[a:a]"), [])
        self.assertEqual(runs("ot[ee:a:ei]y.cho"), ["ot", "ycho"])

    def test_nested_groups_excluded_whole(self):
        self.assertEqual(runs("dai[{cto}:@194;]y"), ["dai", "y"])
        self.assertEqual(runs("ab[{ch'}:{cs}]y.qo"), ["ab", "yqo"])
        self.assertEqual(runs("ch{cko}m"), ["ch", "m"])

    def test_inline_comments_with_letters_and_stops(self):
        p = st.parse_payload("qo<!bar over o. a,b ?>.ol")
        self.assertEqual(p.runs, ["qo", "ol"])
        self.assertEqual(p.flags, frozenset({"comment"}))
        p = st.parse_payload("ab<!funny o, @246;?>cd")
        self.assertEqual(p.flags, frozenset({"comment"}))

    def test_rare_escape_unreadable_and_other_barriers(self):
        self.assertEqual(runs("chy.@130;tol"), ["chy", "tol"])
        self.assertEqual(runs("d@130;t"), ["d", "t"])
        self.assertEqual(runs("ab@1;"), ["ab"])
        self.assertEqual(runs("qo'ky"), ["qo", "ky"])
        self.assertEqual(runs("ab<->cd<~>ef<@H=2>gh"), ["ab", "cd", "ef", "gh"])
        self.assertEqual(runs("a?b"), ["a", "b"])
        self.assertEqual(runs("ab,cd"), ["ab", "cd"])

    def test_no_fabricated_adjacency_over_removed_mark(self):
        for payload in ("ab?cd", "ab,cd", "ab@12;cd", "ab<!x>cd", "ab[x:y]cd", "ab{x}cd", "ab<->cd", "ab'cd",
                        "ab.?.cd", "ab.,.cd", "ab.[x:y].cd"):
            p = st.parse_payload(payload)
            pairs = {a + b for r in p.scored_runs() for a, b in zip(r, r[1:])}
            self.assertNotIn("bc", pairs, payload)
            self.assertEqual(p.runs, ["ab", "cd"], payload)

    def test_malformed_payloads_rejected_whole(self):
        for payload in ("ab[cd", "ab]cd", "ab{cd", "ab}cd", "ab[c:d}e", "ab{c[d}e]", "ab<!xcd", "ab>cd",
                        "ab<x<y>cd", "ab[]cd", "ab{}cd", "ab<>cd", "ab[cd]ef", "ab@x;cd", "ab@12cd",
                        "abCd", "ab cd", "ab1cd", "ab:cd", "ab;cd", "ab<x>cd", "ab[c:<!d]", "[a:b]]"):
            p = st.parse_payload(payload)
            self.assertTrue(p.rejected, payload)
            self.assertIsNone(p.runs, payload)
            self.assertEqual(p.scored_runs(), [], payload)
            self.assertIsNone(p.plain_letters(), payload)
            self.assertIn("rejected_malformed", p.flags, payload)

    def test_nested_malformed_groups_reject_the_whole_payload(self):
        for text in ("ab[c:{}]de", "ab{c[xyz]}de", "ab[{[]}:d]ef"):
            with self.subTest(text=text):
                self.assertTrue(st.parse_payload(text).rejected)

    def test_one_letter_runs_omitted_from_scoring(self):
        p = st.parse_payload("a,bc,d")
        self.assertEqual(p.runs, ["a", "bc", "d"])
        self.assertEqual(p.scored_runs(), ["bc"])
        self.assertEqual(p.plain_letters(), 4)

    def test_strict_policy_is_the_original_filter(self):
        self.assertEqual(st.strict_runs("<%>ab.cd<$>"), (True, ["abcd"]))
        self.assertEqual(st.strict_runs("a"), (True, []))
        self.assertEqual(st.strict_runs("ab,cd"), (False, []))
        self.assertEqual(st.strict_runs("ab[c:d]"), (False, []))


class ExactShuffle(unittest.TestCase):
    def check(self, run):
        weights = {}

        def gain(a, b):
            key = (a, b)
            if key not in weights:
                weights[key] = Fraction(len(weights) * 7 + 3, 11 + ord(a) - ord(b) % 5)
            return weights[key]

        perms = list(itertools.permutations(run))
        brute = sum(sum(gain(a, b) for a, b in zip(p, p[1:])) for p in perms) / len(perms)
        self.assertEqual(st.expected_run_score(run, gain), brute, run)

    def test_exhaustive_small_runs_with_repeats(self):
        for run in ("ab", "aa", "abc", "aab", "aaa", "abab", "aabb", "aaab", "abcd", "aabbc", "aaaab",
                    "abcabc", "daiin", "chol"):
            self.check(run)

    def test_expected_pair_counts_sum_to_transitions(self):
        self.assertEqual(st.expected_run_score("aabbc", lambda a, b: Fraction(1)), 4)
        self.assertEqual(st.expected_run_score("a", lambda a, b: Fraction(1)), 0)


class RealData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editions = {c: read_edition(EDITIONS[c]) for c in page_transfer.EDITION_CODES}
        cls.records, cls.tally, cls.conflicts, cls.results = st.run(cls.editions)

    def payload(self, code, locus):
        return self.editions[code][2][locus][2]

    def test_spot_checks_against_raw_ivtff(self):
        # Hand-derived from the raw lines quoted here; f1v is training, f17r held-out near (quire 3).
        cases = {
            ("ZL", "f1v.1,@P0"): ("<%>kchsy.chydaiin.ol<->o,l,tchey.char.cfhar,am",
                                  ["kchsychydaiinol", "o", "l", "tcheycharcfhar", "am"]),
            ("IT", "f1v.1,@P0"): ("<%>kchsy.chadaiin.ol<->oltchey.char.cfhar.am",
                                  ["kchsychadaiinol", "oltcheycharcfharam"]),
            ("ZL", "f1v.7,+P0"): ("qo<!bar over o>.ol,choees.cheol.dol.cthey<->ykol.dol.dolo.ykol.do,lchiody<!corr?>",
                                  ["qo", "ol", "choeescheoldolcthey", "ykoldoldoloykoldo", "lchiody"]),
            ("IT", "f1v.7,+P0"): ("qo.ol.choeee.cheol.dol.cthey<->ykol.dol.dolo.ykol.do.lchody",
                                  ["qoolchoeeecheoldolcthey", "ykoldoldoloykoldolchody"]),
            ("ZL", "f1v.9,+P0"): ("shor.okol.chol.dol,ky.dar<->shol.dchor.o,tcho.dar.[sh:{@209;h}]ody",
                                  ["shorokolcholdol", "kydar", "sholdchoro", "tchodar", "ody"]),
            ("ZL", "f17r.4,+P0"): ("<%>tcho@154;.shol.qokol.qor.olaiin.opydg<->som.ypchy.ypaim",
                                   ["tcho", "sholqokolqorolaiinopydg", "somypchyypaim"]),
            ("IT", "f17r.4,+P0"): ("<%>tcho?.shol.qokol.qor.olaiin.opydg<->som.ypchy.ypaim",
                                   ["tcho", "sholqokolqorolaiinopydg", "somypchyypaim"]),
            ("ZL", "f17r.7,+P0"): ("<%>ksheo.qokchy.choldshy.zepchy<->d{c'a}<->opchordy",
                                   ["ksheoqokchycholdshyzepchy", "d", "opchordy"]),
            ("IT", "f17r.7,+P0"): ("<%>ksheo.qokchy.choldshy.zepchy<->dsa<->opchordy",
                                   ["ksheoqokchycholdshyzepchy", "dsa", "opchordy"]),
            ("ZL", "f17r.10,+P0"): ("dar.chear.dcheor.[s:?]ain.y.mol", ["darcheardcheor", "ainymol"]),
            ("IT", "f17r.10,+P0"): ("dar.chear.dsheor.?ain.y.mol", ["darcheardsheor", "ainymol"]),
        }
        for (code, locus), (raw, expected) in cases.items():
            self.assertEqual(self.payload(code, locus), raw, (code, locus))
            self.assertEqual(runs(raw), expected, (code, locus))
        # f17r.10 is in the held-out near band under B in both editions, absent under S.
        b = {r["locus"]: r["runs"] for r in self.records["B"]["ZL"]}
        s = {r["locus"] for r in self.records["S"]["ZL"]}
        self.assertEqual(b["f17r.10,+P0"], ["darcheardcheor", "ainymol"])
        self.assertNotIn("f17r.10,+P0", s)

    def test_strict_selection_matches_page_transfer(self):
        old, _, old_tally = page_transfer.select_lines(self.editions)
        for code in page_transfer.EDITION_CODES:
            mine = [(r["locus"], r["runs"]) for r in self.records["S"][code]]
            theirs = [(r["locus"], [r["letters"]] if len(r["letters"]) >= 2 else []) for r in old[code]]
            self.assertEqual(mine, theirs)
        for (stratum, split, field), v in old_tally.items():
            new_field = "retained_S" if field == "retained_P_loci" else field
            self.assertEqual(self.tally[(stratum, split, new_field)], v)

    def test_strict_observed_gains_match_page_transfer_model(self):
        old, _, _ = page_transfer.select_lines(self.editions)
        for code in page_transfer.EDITION_CODES:
            for stratum in page_transfer.STRATA.values():
                subset = [r for r in old[code] if r["stratum"] == stratum]
                ref = page_transfer.analyze_stratum(subset, code, shuffles_per_line=1)
                mine = self.results[("S", code, stratum)]
                self.assertEqual(ref["status"], mine["status"])
                ref_rows = {(r["split"], r["sheet"]): r for r in ref["sheets"]}
                for r in mine["sheets"]:
                    other = ref_rows[(r["split"], r["sheet"])]
                    self.assertEqual(r["transitions"], other["transitions"])
                    if other["gain"] is None:
                        self.assertIsNone(r["gain"])
                    else:
                        self.assertAlmostEqual(r["gain"], other["gain"], places=12)

    def test_shared_denominators_identical_across_policies(self):
        for (stratum, split, field), v in self.tally.items():
            if field == "shared_P_loci":
                self.assertGreaterEqual(v, self.tally[(stratum, split, "retained_S")])
                self.assertGreaterEqual(v, self.tally[(stratum, split, "retained_B")])
        self.assertEqual(self.tally[("A/hand1", "train", "shared_P_loci")], 346)
        self.assertEqual(self.tally[("A/hand1", "near", "shared_P_loci")], 218)
        self.assertEqual(self.tally[("A/hand1", "far", "shared_P_loci")], 399)

    def test_published_strict_counts_preserved(self):
        with (st.OUT / "transfer-bands.csv").open(newline="", encoding="utf-8") as f:
            pub = {(r["edition"], r["stratum"], r["split"]): r for r in csv.DictReader(f)}
        for (policy, code, stratum), res in self.results.items():
            if policy != "S":
                continue
            for split in page_transfer.SPLIT_ORDER:
                p, c = pub[(code, stratum, split)], res["counts"][split]
                self.assertEqual(c["loci"], int(p["retained_P_loci"]))
                self.assertEqual(c["transitions"], int(p["transitions"]))
                self.assertEqual(c["sheets"], int(p["sheets"]))
                self.assertEqual(c["eligible_sheets"], int(p["eligible_sheets"]))
                self.assertEqual(c["pages"], int(p["pages"]))
                if split != "train" and res["bands"]:
                    self.assertEqual(page_transfer.fmt(res["bands"][split]["gain"]), p["mean_gain_bits"])

    def test_b_runs_never_cross_records(self):
        for code in page_transfer.EDITION_CODES:
            for r in self.records["B"][code]:
                raw = self.payload(code, r["locus"])
                self.assertEqual(r["runs"], st.parse_payload(raw).scored_runs())
                letters = "".join(ch for ch in raw if ch in st.LETTERS)
                for x in r["runs"]:
                    self.assertGreaterEqual(len(x), 2)
                    self.assertLessEqual(len(x), len(letters))


if __name__ == "__main__":
    unittest.main()
