"""Synthetic checks for scripts/third_reader.py (stdlib unittest only).

Run:  python3 -I -m unittest discover -s tests -v   (from the project root)
All fixtures are manufactured; the real-data test only checks accounting and
determinism, never a specific GC outcome.
"""

import csv
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_indexes  # noqa: E402
import compare_boundaries  # noqa: E402
import third_reader as tr  # noqa: E402

# Synthetic third alphabet: a bijective, case-mixing letter/digit cipher.
CIPHER = str.maketrans("abcdefghijklmnopqrstuvwxyz", "1A2b3C4d5E6f7G8h9I0jKlMnOp")
VOCAB = ["dal", "kor", "shy", "qok", "chee", "ol", "sar", "ain", "teo", "pydy", "lor", "cham"]


def cipher(eva_line):
    return eva_line.translate(CIPHER)


def ivtff(alphabet, pages, field):
    lines = [f"#=IVTFF {alphabet} 2.0 M 1", "# synthetic", "#"]
    for page, quire, bifolium, loci in pages:
        lines.append(f"<{page}>      <! $Q={quire} $B={bifolium} $I=H $L=A>")
        for n, locus in enumerate(loci, 1):
            payload = locus.get(field, locus.get("eva"))
            if payload is not None:
                lines.append(f"<{page}.{n},+P0>      {payload}")
    return "\n".join(lines) + "\n"


def write_corpus(base, pages):
    """pages: [(page, Q, B, [ {eva|it,zl, gc} ... ])]; gc=None omits the record."""
    ivt = Path(base) / "data" / "ivtff"
    idx = Path(base) / "data" / "index"
    ivt.mkdir(parents=True)
    idx.mkdir(parents=True)
    for code, alphabet, field in (("IT", "EvaT", "it"), ("ZL", "Eva-", "zl"), ("GC", "v101", "gc")):
        pages_gc = pages
        if code == "GC":
            # Default GC = cipher of the shared EVA line, or of IT's reading for a target.
            pages_gc = [(p, q, b, [{"gc": l["gc"] if "gc" in l else cipher(l.get("eva", l.get("it")))}
                                   for l in loci]) for p, q, b, loci in pages]
        (ivt / (tr.EDITION_FILES[code] + ".txt")).write_bytes(
            ivtff(alphabet, pages_gc, field).encode("latin-1"))
    _, zl_pages, zl = build_indexes.read_edition(tr.EDITION_FILES["ZL"], ivt)
    _, _, it = build_indexes.read_edition(tr.EDITION_FILES["IT"], ivt)
    _, cases = compare_boundaries.compare_boundaries(zl_pages, zl, it)
    with (idx / "boundary-cases.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(compare_boundaries.CASE_COLUMNS)
        w.writerows(cases)
    return Path(base) / "data"


def agreed(*words):
    return {"eva": ".".join(words)}


def filler(seed, n=5):
    return agreed(*[VOCAB[(seed + k) % len(VOCAB)] for k in range(n)])


def base_pages(target, extra_target_page=()):
    """Sheet A.1 holds the target; sheets A.2 and A.3 train the dictionary."""
    return [
        ("f1r", "A", "1", [target, filler(0), filler(3), *extra_target_page]),
        ("f1v", "A", "1", [filler(6), filler(9)]),
        ("f2r", "A", "2", [filler(k) for k in range(0, 12, 2)]),
        ("f3r", "A", "3", [filler(k) for k in range(1, 12, 2)]),
    ]


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run_corpus(pages):
    tmp = tempfile.TemporaryDirectory()
    data = write_corpus(tmp.name, pages)
    out = Path(tmp.name) / "out"
    out.mkdir()
    tr.run(data, out)
    result = {name: read_csv(out / f"third-reader-{name}.csv")
              for name in ("targets", "controls", "summary", "anchors")}
    result["dir"] = out
    result["tmp"] = tmp
    return result


# IT splits "korshy" as "kor.shy"; flanks dal / qok.
TARGET = {"it": "dal.kor.shy.qok", "zl": "dal.korshy.qok"}


def target_row(pages):
    r = run_corpus(pages)
    rows = [t for t in r["targets"] if t["locus"] == "f1r.1,+P0"]
    r["tmp"].cleanup()
    assert len(rows) == 1
    return rows[0]


class GcPlainRule(unittest.TestCase):
    def test_accepts_case_sensitive_alphanumeric(self):
        self.assertEqual(tr.gc_tokens("<%>K9.k9.8am<$>"), ["K9", "k9", "8am"])

    def test_rejects_ambiguous_or_marked_forms(self):
        for payload in ("1o,8am", "8am.?", "8am.@253;", "8am..9", "", "8am.", ".8am",
                        "[a:b]", "8am{note}", "8am<->", "8am!9", "s\xe9", "8am 9",
                        "+o8", "Ko&9", "ho(", "8a*", "<!x>8am", "8am<~>", "8am-9"):
            self.assertIsNone(tr.gc_tokens(payload), payload)

    def test_eva_rule_is_unchanged_lowercase(self):
        self.assertIsNone(tr.eva_tokens("Dal.kor"))
        self.assertEqual(tr.eva_tokens("<%>dal.kor<$>"), ["dal", "kor"])


class DictionaryRules(unittest.TestCase):
    @staticmethod
    def rows(spec):
        """spec: [(sheet, eva, gc, n)] -> training rows."""
        out = []
        for sheet, e, g, n in spec:
            out += [(sheet, f"{sheet}-{e}-{g}-{i}", i, e, g) for i in range(n)]
        return out

    def test_thresholds(self):
        d = tr.Dictionary(self.rows([
            ("S2", "ok", "X1", 2), ("S3", "ok", "X1", 1),              # 3 on 2 sheets: usable
            ("S2", "few", "F", 1), ("S3", "few", "F", 1),             # 2 < 3
            ("S2", "one", "O", 5),                                     # single sheet
            ("S2", "tie", "T1", 2), ("S3", "tie", "T2", 2),            # tied top form
            ("S2", "lo", "L", 4), ("S3", "lo", "L", 4), ("S3", "lo", "M", 2),  # 8/10 share
            ("S2", "nine", "N", 5), ("S3", "nine", "N", 4), ("S3", "nine", "Q", 1),  # 9/10
            ("S2", "pur", "P", 3), ("S3", "pur", "P", 1), ("S3", "oth", "P", 1),  # 4/5 purity
        ]), held_out_sheet="S1")
        self.assertEqual(d.get("ok"), "X1")
        self.assertEqual(d.evaluate("few")["reason"], "pair_count_lt_3")
        self.assertEqual(d.evaluate("one")["reason"], "pair_sheets_lt_2")
        self.assertEqual(d.evaluate("tie")["reason"], "tied_top_gc_form")
        self.assertEqual(d.evaluate("lo")["reason"], "eva_share_lt_90pct")
        self.assertEqual(d.get("nine"), "N")
        self.assertEqual(d.evaluate("pur")["reason"], "gc_purity_lt_90pct")
        self.assertEqual(d.evaluate("never")["reason"], "absent")

    def test_mixed_case_forms_are_distinct(self):
        d = tr.Dictionary(self.rows([("S2", "kor", "K9", 3), ("S3", "kor", "K9", 3),
                                     ("S2", "dal", "k9", 3), ("S3", "dal", "k9", 3)]), "S1")
        self.assertEqual((d.get("kor"), d.get("dal")), ("K9", "k9"))
        out, _ = tr.judge("k9.x.y", "kor", None, ("a",), ("a", "b"), d)
        self.assertEqual(out["status"], "left_anchor_missing")

    def test_held_out_sheet_cannot_leak(self):
        clean = self.rows([("S2", "ok", "X1", 3), ("S3", "ok", "X1", 3)])
        poison = self.rows([("S1", "ok", "ZZ", 50), ("S1", "only", "Y", 9)])
        a, b = tr.Dictionary(clean, "S1"), tr.Dictionary(clean + poison, "S1")
        self.assertEqual((a.pair, a.eva_total, a.gc_total), (b.pair, b.eva_total, b.gc_total))
        self.assertEqual(b.get("ok"), "X1")
        self.assertIsNone(b.get("only"))
        self.assertEqual(b.evaluate("only")["reason"], "absent")
        # The same poison does affect a dictionary fitted for another sheet.
        self.assertNotEqual(tr.Dictionary(clean + poison, "S2").evaluate("ok")["gc"], "X1")


class TargetJudgment(unittest.TestCase):
    def test_synthetic_third_alphabet_two_groups_with_identity(self):
        t = target_row(base_pages(TARGET))
        self.assertEqual((t["direction"], t["split_offset"], t["local_span"]), ("IT-split", "6", "korshy"))
        self.assertEqual((t["left_flank"], t["right_flank"]), ("dal", "qok"))
        self.assertEqual((t["call"], t["call_agrees_with"], t["identity_support"]), ("two", "IT", "yes"))
        self.assertEqual(t["between_groups"], cipher("kor.shy"))

    def test_one_group_without_identity_is_count_only(self):
        t = target_row(base_pages(dict(TARGET, gc=cipher("dal.korshy.qok"))))
        self.assertEqual((t["call"], t["call_agrees_with"]), ("one", "ZL"))
        self.assertEqual(t["identity_support"], "no")  # "korshy" never trained
        self.assertEqual(t["status"], "anchored_one")

    def test_two_groups_that_are_not_the_eva_pieces(self):
        t = target_row(base_pages(dict(TARGET, gc=cipher("dal.ol.sar.qok"))))
        self.assertEqual((t["call"], t["identity_support"]), ("two", "no"))

    def test_divergent_total_count_outside_flanks(self):
        # Extra groups outside the flanks: whole-line count 6 matches neither edition.
        t = target_row(base_pages(dict(TARGET, gc=cipher("ol.sar.dal.korshy.qok.ain"))))
        self.assertEqual((t["call"], t["gc_token_count"]), ("one", "6"))
        # Whole-line count equals IT's (4) but the local interval is a single group.
        t = target_row(base_pages(dict(TARGET, gc=cipher("dal.korshy.qok.ain"))))
        self.assertEqual((t["EVA_split_count"], t["gc_token_count"], t["call"]), ("4", "4", "one"))

    def test_wrong_missing_duplicated_or_reversed_anchor(self):
        cases = {
            "dal.kor.shy.lor": "right_anchor_missing",           # wrong right anchor
            "kor.shy.qok": "left_anchor_missing",                # missing left anchor
            "dal.kor.dal.shy.qok": "left_anchor_duplicated",     # duplicated
            "qok.kor.shy.dal": "anchor_order",                   # reversed
            "dal.kor.shy.ol.qok": "anchored_neither",            # three groups
            "dal.qok": "anchored_neither",                       # zero groups
        }
        for eva_gc, status in cases.items():
            t = target_row(base_pages(dict(TARGET, gc=cipher(eva_gc))))
            self.assertEqual(t["status"], status, eva_gc)
            self.assertIn(t["call"], ("", "neither"))
            self.assertEqual(t["identity_support"], "")

    def test_unmapped_flank_abstains_instead_of_using_edge(self):
        t = target_row(base_pages({"it": "zzq.kor.shy.qok", "zl": "zzq.korshy.qok"}))
        self.assertEqual((t["status"], t["call"]), ("left_anchor_unmapped", ""))

    def test_mixed_case_anchor_mismatch(self):
        gc = cipher("dal.kor.shy.qok")
        flipped = gc[0].swapcase() + gc[1:]
        self.assertNotEqual(gc, flipped)
        t = target_row(base_pages(dict(TARGET, gc=flipped)))
        self.assertEqual(t["status"], "left_anchor_missing")

    def test_ambiguous_marks_exclude_whole_locus(self):
        for gc in (cipher("dal.kor,shy.qok"), cipher("dal.kor.shy.qok") + ".@161;",
                   cipher("dal") + ".!" + cipher("kor.shy.qok"), "[" + cipher("dal") + "]"):
            t = target_row(base_pages(dict(TARGET, gc=gc)))
            self.assertEqual((t["status"], t["gc_plain"], t["call"]), ("gc_not_plain", "no", ""))

    def test_missing_gc_record(self):
        t = target_row(base_pages(dict(TARGET, gc=None)))
        self.assertEqual((t["status"], t["gc_present"]), ("gc_missing", "no"))

    def test_edge_flank_and_no_flank(self):
        t = target_row(base_pages({"it": "kor.shy.qok", "zl": "korshy.qok"}))
        self.assertEqual((t["left_flank"], t["call"], t["call_agrees_with"]), (tr.EDGE, "two", "IT"))
        t = target_row(base_pages({"it": "korshy", "zl": "kor.shy"}))
        self.assertEqual((t["direction"], t["status"]), ("ZL-split", "excluded_no_flank"))

    def test_multiple_offsets_excluded_not_trials(self):
        t = target_row(base_pages({"it": "dal.kor.shy.qok", "zl": "dalkor.shyqok"}))
        self.assertEqual((t["status"], t["offset_count"], t["call"]), ("excluded_multiple_offsets", "2", ""))

    def test_held_out_sheet_poison_does_not_change_target(self):
        clean = target_row(base_pages(TARGET))
        # Same-sheet (f1r, f1v) training loci now say dal->ZZ, qok->ZZ; would break anchors.
        poison = [{"eva": "dal.kor.shy.qok", "gc": "ZZ.ZZ.ZZ.ZZ"}] * 1
        pages = base_pages(TARGET, extra_target_page=poison * 6)
        pages[1] = ("f1v", "A", "1", [{"eva": f["eva"], "gc": "ZZ.YY.WW.VV.UU"}
                                      for f in (filler(6), filler(9))])
        leaked = target_row(pages)
        self.assertEqual({k: clean[k] for k in ("status", "call", "left_anchor", "identity_support")},
                         {k: leaked[k] for k in ("status", "call", "left_anchor", "identity_support")})

    def test_mapping_supported_only_on_held_out_sheet_is_unavailable(self):
        # "zzq" only occurs on the target's own sheet (f1r and f1v), never elsewhere.
        only_here = [{"eva": "zzq.ol", "gc": "Q.L"}] * 4
        pages = base_pages({"it": "zzq.kor.shy.qok", "zl": "zzq.korshy.qok"}, extra_target_page=only_here)
        pages[1] = ("f1v", "A", "1", [*pages[1][3], *only_here])
        r = run_corpus(pages)
        t = [x for x in r["targets"] if x["locus"] == "f1r.1,+P0"][0]
        self.assertEqual(t["status"], "left_anchor_unmapped")
        ev = [a for a in r["anchors"] if a["record_id"] == "f1r.1,+P0" and a["EVA_form"] == "zzq"]
        self.assertEqual((ev[0]["reason"], ev[0]["train_pair_count"]), ("absent", "0"))
        r["tmp"].cleanup()


class Controls(unittest.TestCase):
    def setUp(self):
        self.pages = base_pages(TARGET)
        self.tmp = tempfile.TemporaryDirectory()
        data = write_corpus(self.tmp.name, self.pages)
        ivt = data / "ivtff"
        _, zl_pages, self.zl = build_indexes.read_edition(tr.EDITION_FILES["ZL"], ivt)
        _, _, self.it = build_indexes.read_edition(tr.EDITION_FILES["IT"], ivt)
        self.sheets = tr.sheet_map(zl_pages)
        cases = read_csv(data / "index" / "boundary-cases.csv")
        self.targets = tr.locate_targets(cases, self.it, self.zl, self.sheets)

    def tearDown(self):
        self.tmp.cleanup()

    def test_selection_rules_and_hash(self):
        rows = tr.select_controls(self.targets, self.it, self.zl, self.sheets)
        self.assertEqual([r["kind"] for r in rows], [tr.INTACT, tr.TWO])
        for r in rows:
            self.assertEqual(r["selection"], "selected")
            self.assertEqual(r["flanks"], "LR")
            self.assertIsNotNone(r["left_flank"])
            self.assertIsNotNone(r["right_flank"])
            self.assertEqual(self.sheets[r["control_page"]][1], "Q01.B1")
            expect = hashlib.sha256(
                f"gc-control-v1/f1r.1,+P0/{r['kind']}/{r['control_locus']}/{r['token_index']}"
                .encode()).hexdigest()
            self.assertEqual(r["sha256"], expect)
        self.assertNotEqual(rows[0]["control_locus"], rows[1]["control_locus"])
        intact = rows[0]
        word = intact["shared_reading"]
        self.assertEqual(intact["two_reading"], (word[:len(word) // 2], word[len(word) // 2:]))
        two = rows[1]
        self.assertEqual(two["one_reading"], (two["shared_reading"].replace(".", ""),))

    def test_brute_force_minimum(self):
        rows = tr.select_controls(self.targets, self.it, self.zl, self.sheets)
        cands = tr.control_candidates(self.it, self.zl, self.sheets)["Q01.B1"]
        best = min((abs(len(toks[i]) - 6), tr.control_hash("f1r.1,+P0", tr.INTACT, loc, i), loc, i)
                   for loc, toks in cands for i in range(1, len(toks) - 1) if len(toks[i]) >= 2)
        self.assertEqual((rows[0]["control_locus"], rows[0]["token_index"]), (best[2], best[3]))

    def test_shortage_and_no_reuse(self):
        # Only one agreed locus on the sheet: one class is selected, the other is short.
        pages = [("f1r", "A", "1", [TARGET, filler(0)])] + base_pages(TARGET)[2:]
        r = run_corpus(pages)
        sel = [c["selection"] for c in r["controls"]]
        self.assertEqual(sel, ["selected", "short"])
        short = r["controls"][1]
        self.assertEqual((short["control_locus"], short["call"]), ("", ""))
        r["tmp"].cleanup()

    def test_selection_ignores_gc(self):
        a = run_corpus(self.pages)
        poisoned = [(p, q, b, [dict(l, gc="!?,") for l in loci]) for p, q, b, loci in self.pages]
        b = run_corpus(poisoned)
        keys = ("target_locus", "kind", "selection", "control_locus", "token_index", "sha256")
        self.assertEqual([{k: c[k] for k in keys} for c in a["controls"]],
                         [{k: c[k] for k in keys} for c in b["controls"]])
        self.assertTrue(all(c["status"] == "gc_not_plain" for c in b["controls"]))
        a["tmp"].cleanup()
        b["tmp"].cleanup()

    def test_development_quire_gets_no_controls(self):
        pages = base_pages(TARGET)
        pages[0] = ("f1r", "D", "1", pages[0][3])
        pages[1] = ("f1v", "D", "1", pages[1][3])
        r = run_corpus(pages)
        self.assertEqual(r["targets"][0]["sample"], "development")
        self.assertEqual(r["controls"], [])
        r["tmp"].cleanup()


def fake_control(kind, sheet, call):
    expected = "one" if kind == tr.INTACT else "two"
    return {"target_locus": "x", "target_direction": "IT-split", "sheet": sheet, "kind": kind,
            "selection": "selected", "call": call, "status": "s",
            "recovered": "yes" if call == expected else "no"}


class Calibration(unittest.TestCase):
    @staticmethod
    def verdict(summary):
        return {g: v for s, _, g, m, v in summary if s == "calibration" and m == "pass"}

    def controls(self, match, called=10, selected=20, sheets=5):
        rows = []
        for kind in tr.KINDS:
            good, bad = ("one", "two") if kind == tr.INTACT else ("two", "one")
            for n in range(selected):
                call = good if n < match else bad if n < called else "neither"
                rows.append(fake_control(kind, f"S{n % sheets}", call))
        return rows

    def test_ninety_percent_boundary(self):
        self.assertEqual(self.verdict(tr.summarize([], self.controls(9), [], 0))["both_classes"], "yes")
        self.assertEqual(self.verdict(tr.summarize([], self.controls(8), [], 0))["both_classes"], "no")

    def test_count_and_sheet_minimums(self):
        for kwargs in ({"selected": 19, "called": 10, "match": 10},
                       {"called": 9, "match": 9},
                       {"sheets": 4, "match": 10}):
            s = tr.summarize([], self.controls(**kwargs), [], 0)
            self.assertEqual(self.verdict(s)["both_classes"], "no", kwargs)
            outcome = [v for sec, _, g, m, v in s if m == "outcome"][0]
            self.assertIn("diagnostic only", outcome)

    def test_one_class_failing_fails_both(self):
        rows = [c for c in self.controls(10) if c["kind"] == tr.INTACT]
        rows += [c for c in self.controls(5) if c["kind"] == tr.TWO]
        self.assertEqual(self.verdict(tr.summarize([], rows, [], 0)),
                         {tr.INTACT: "yes", tr.TWO: "no", "both_classes": "no"})

    def test_small_synthetic_run_fails_calibration(self):
        r = run_corpus(base_pages(TARGET))
        outcome = [x for x in r["summary"] if x["measure"] == "outcome"][0]["value"]
        self.assertIn("diagnostic only", outcome)
        r["tmp"].cleanup()


class EndToEnd(unittest.TestCase):
    def test_deterministic_rerun_and_no_rf(self):
        pages = base_pages(TARGET)
        a, b = run_corpus(pages), run_corpus(pages)
        for name in ("targets", "controls", "summary", "anchors"):
            fa = (a["dir"] / f"third-reader-{name}.csv").read_bytes()
            fb = (b["dir"] / f"third-reader-{name}.csv").read_bytes()
            self.assertEqual(hashlib.sha256(fa).digest(), hashlib.sha256(fb).digest(), name)
        # Fixture directory contains only IT, ZL and GC files: no RF input is possible.
        files = sorted(p.name for p in (Path(a["tmp"].name) / "data" / "ivtff").iterdir())
        self.assertEqual(files, ["GC2a-n.txt", "IT2a-n.txt", "ZL3b-n.txt"])
        a["tmp"].cleanup()
        b["tmp"].cleanup()

    def test_source_reads_no_rf_or_network(self):
        src = (ROOT / "scripts" / "third_reader.py").read_text()
        for forbidden in ("RF1b", '"RF"', "urllib", "socket", "http"):
            self.assertNotIn(forbidden, src)

    def test_stale_boundary_cases_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        data = write_corpus(tmp.name, base_pages(TARGET))
        path = data / "index" / "boundary-cases.csv"
        rows = path.read_text().splitlines()
        path.write_text("\n".join(rows[:1]) + "\n")   # drop the recorded locus
        with self.assertRaises(ValueError):
            tr.run(data, Path(tmp.name))
        tmp.cleanup()


@unittest.skipUnless((ROOT / "data" / "ivtff" / "GC2a-n.txt").exists(), "real data absent")
class RealDataAccounting(unittest.TestCase):
    def test_every_recorded_locus_accounted(self):
        with tempfile.TemporaryDirectory() as out1, tempfile.TemporaryDirectory() as out2:
            targets, controls, _ = tr.run(ROOT / "data", Path(out1))
            again = tr.run(ROOT / "data", Path(out2))
            for name in ("targets", "controls", "summary", "anchors"):
                f = f"third-reader-{name}.csv"
                self.assertEqual((Path(out1) / f).read_bytes(), (Path(out2) / f).read_bytes(), name)
                written = ROOT / "data" / "index" / f
                if written.exists():  # the shipped table must equal a fresh rerun
                    self.assertEqual(hashlib.sha256(written.read_bytes()).hexdigest(),
                                     hashlib.sha256((Path(out1) / f).read_bytes()).hexdigest(), f)
        cases = read_csv(ROOT / "data" / "index" / "boundary-cases.csv")
        self.assertEqual([t["locus"] for t in targets], [c["locus"] for c in cases])
        self.assertEqual(len(targets), 103)
        self.assertTrue(all(t["status"] and t["status"] != "pending" for t in targets))
        eligible = [t for t in targets if t["sample"] == "primary" and t["offset_count"] == 1
                    and t["status"] != "excluded_no_flank"]
        self.assertEqual(len(controls), 2 * len(eligible))
        self.assertEqual(targets, again[0])


if __name__ == "__main__":
    unittest.main()
