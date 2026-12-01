"""Tests for scripts/hidden_split_select.py (stdlib unittest; also runs under pytest)."""

import csv
import random
import sys
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import hidden_split_select as hs  # noqa: E402
from gap_join import ViewerWord  # noqa: E402

DATA = ROOT / "data"


def run_real(out_dir, cases=None):
    offsets, sites, diagnostics = hs.select(cases or DATA / "index/boundary-cases.csv",
                                            DATA / "index/pages.csv",
                                            DATA / "gap-study/registration.json",
                                            DATA / "gap-study/boxes", DATA / "ivtff")
    meta = {ctx.page: ctx for ctx, _ in offsets}
    return hs.write_outputs(Path(out_dir), offsets, sites, meta)


def read(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def grid_checkpoints(step=20, width=636, height=900):
    return [[x, y] for x in range(0, width + 1, step) for y in range(0, height + 1, step)]


def synthetic_registration(matrix=None, pdf_wh=(1272, 1800), checks=None):
    return {"status": "ok", "view_wh": [636, 900], "pdf_wh": list(pdf_wh),
            "view_to_pdf": matrix or [[2.0, 0.0, 0.0], [0.0, 2.0, 0.0]],
            "local_check_xy": grid_checkpoints() if checks is None else checks}


def context(words, registration=None, quire=1, oid="1"):
    return hs.PageContext("f1r", quire, "1", oid, registration or synthetic_registration(), words)


def row_words(texts, top=100, left=50, height=20, letter=10, gap=10):
    words, x = [], left
    for text in texts:
        words.append(ViewerWord(text, x, top, letter * len(text), height))
        x += letter * len(text) + gap
    return words


def case(locus, it, zl, offsets):
    return {"ivtff_page": "f1r", "locus": locus, "IT_payload": it, "ZL_payload": zl,
            "IT_only_after_letter_offsets": "", "ZL_only_after_letter_offsets": offsets}


class RealDataRoundTrip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.offsets, cls.sites = run_real(cls.tmp.name)
        cls.out = Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_one_offset_row_per_reverse_offset(self):
        expected = sorted((r["ivtff_page"], r["locus"], int(v))
                          for r in read(DATA / "index/boundary-cases.csv")
                          if r["ZL_only_after_letter_offsets"]
                          for v in r["ZL_only_after_letter_offsets"].split(";"))
        got = sorted((r["page"], r["locus"], int(r["offset"])) for r in self.offsets)
        self.assertEqual(got, expected)
        self.assertEqual(len(got), 22)
        self.assertTrue(all(r["direction"] == "ZL_only" and r["status"] for r in self.offsets))

    def test_known_exclusions(self):
        status = {r["page"]: r["status"] for r in self.offsets}
        for page in ("f77v", "f83r", "f102r1", "f106v", "f107v"):
            self.assertEqual(status[page], "registration_geometry_check_failed")
        self.assertEqual(status["f85r1"], "ambiguous_exposure")
        self.assertFalse(any(int(r["quire"]) in hs.DEVELOPMENT_QUIRES for r in self.sites))

    def test_offsets_map_to_target_sites_and_counts_round_trip(self):
        sites = {r["site_id"]: r for r in self.sites}
        self.assertEqual(len(sites), len(self.sites), "site ids must be unique")
        per_target = defaultdict(Counter)
        for row in self.sites:
            if row["kind"] != "target":
                self.assertEqual(sites[row["matched_target_id"]]["kind"], "target")
                self.assertEqual(sites[row["matched_target_id"]]["page"], row["page"])
                per_target[row["matched_target_id"]][row["kind"]] += 1
            else:
                self.assertEqual(row["matched_target_id"], "")
        targets_from_offsets = set()
        for row in self.offsets:
            if row["status"] != "ok":
                self.assertEqual(row["target_id"] + row["positive_selected"] + row["positive_shortage"], "")
                continue
            target = sites[row["target_id"]]
            targets_from_offsets.add(row["target_id"])
            self.assertEqual(target["kind"], "target")
            self.assertEqual(target["viewer_indices"], row["target_viewer_index"])
            self.assertIn(str(row["offset"]), row["offsets_in_word"].split(";"))
            for kind in ("positive", "negative"):
                selected = int(row[f"{kind}_selected"])
                self.assertEqual(selected, per_target[row["target_id"]][kind])
                self.assertLessEqual(selected, hs.MAX_PER_CLASS)
                self.assertEqual(int(row[f"{kind}_shortage"]), hs.MAX_PER_CLASS - selected)
        self.assertEqual(targets_from_offsets, {r["site_id"] for r in self.sites if r["kind"] == "target"})

    def test_shared_word_presented_once(self):
        by_target = defaultdict(list)
        for row in self.offsets:
            if row["target_id"]:
                by_target[row["target_id"]].append(int(row["offset"]))
        self.assertIn([41, 42], [sorted(v) for v in by_target.values()])
        self.assertIn([22, 27], [sorted(v) for v in by_target.values()])

    def test_no_index_reused_on_page_and_no_target_overlap(self):
        used = defaultdict(Counter)
        for row in self.sites:
            used[row["page"]].update(int(i) for i in row["viewer_indices"].split(";"))
        for page, counts in used.items():
            self.assertEqual(max(counts.values()), 1, page)

    def test_columns_and_reference_rules(self):
        with open(self.out / "hidden-split-sites.csv", encoding="utf-8") as handle:
            header = handle.readline().strip().split(",")
        self.assertEqual(tuple(header), hs.SITE_FIELDS)
        self.assertFalse(any("offset" in name for name in header))
        for row in self.sites:
            if row["kind"] == "positive":
                self.assertEqual(len(row["viewer_indices"].split(";")), 2)
                self.assertLess(0, float(row["reference_pct"]))
                self.assertLess(float(row["reference_pct"]), 100)
            else:
                self.assertEqual(row["reference_pct"], "")
                self.assertEqual(len(row["viewer_indices"].split(";")), 1)
            self.assertGreater(float(row["width"]), 0)
            self.assertGreater(float(row["height"]), 0)
            self.assertTrue(row["site_id"].startswith(hs.ID_PREFIX))
            self.assertNotIn(row["kind"], row["site_id"])

    def test_byte_identical_rerun_and_order_independence(self):
        with tempfile.TemporaryDirectory() as second, tempfile.TemporaryDirectory() as third:
            run_real(second)
            rows = read(DATA / "index/boundary-cases.csv")
            random.Random(7).shuffle(rows)
            shuffled = Path(third) / "cases.csv"
            with shuffled.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            out3 = Path(third) / "out"
            run_real(out3, cases=shuffled)
            for name in ("hidden-split-sites.csv", "hidden-split-offsets.csv"):
                first = (self.out / name).read_bytes()
                self.assertEqual(first, (Path(second) / name).read_bytes(), name)
                self.assertEqual(first, (out3 / name).read_bytes(), name)

    def test_committed_outputs_match_fresh_run(self):
        for name in ("hidden-split-sites.csv", "hidden-split-offsets.csv"):
            committed = DATA / "index" / name
            self.assertTrue(committed.exists(), f"{committed} missing; run scripts/hidden_split_select.py")
            self.assertEqual(committed.read_bytes(), (self.out / name).read_bytes(), name)

    def test_selected_boxes_pass_gates_again(self):
        import json
        registration = json.loads((DATA / "gap-study/registration.json").read_text())
        for row in self.sites:
            box = hs.Box(float(row["left"]), float(row["top"]), float(row["width"]), float(row["height"]))
            self.assertEqual(hs.spatial_problem([box], registration[row["page"]]), "", row["site_id"])


class SpatialGates(unittest.TestCase):
    def test_accepts_clean_box(self):
        self.assertEqual(hs.spatial_problem([hs.Box(100, 100, 60, 20)], synthetic_registration()), "")

    def test_nonpositive_geometry(self):
        self.assertEqual(hs.spatial_problem([hs.Box(100, 100, 0, 20)], synthetic_registration()),
                         "nonpositive_geometry")
        self.assertEqual(hs.spatial_problem([hs.Box(100, 100, 30, 20), hs.Box(140, 100, 30, -1)],
                                            synthetic_registration()), "nonpositive_geometry")

    def test_box_outside_viewer(self):
        self.assertEqual(hs.spatial_problem([hs.Box(620, 100, 30, 20)], synthetic_registration()),
                         "box_outside_viewer_frame")

    def test_padding_alone_leaves_viewer(self):
        # Box fits; 15% padding of a 100 px width pushes the left edge to -5.
        self.assertEqual(hs.spatial_problem([hs.Box(10, 100, 100, 20)], synthetic_registration()),
                         "crop_outside_viewer_frame")

    def test_padding_alone_leaves_pdf(self):
        registration = synthetic_registration(matrix=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], pdf_wh=(205, 900))
        self.assertEqual(hs.spatial_problem([hs.Box(100, 100, 100, 20)], registration),
                         "crop_outside_pdf_frame")

    def test_single_rotated_corner_fails_only_in_pdf(self):
        # x' = x - y + 200: only the top-right corner (300, 100) exceeds width 280.
        registration = synthetic_registration(matrix=[[1.0, -1.0, 200.0], [0.0, 1.0, 0.0]], pdf_wh=(280, 900))
        box = hs.Box(100, 100, 100, 50)
        mapped = [hs.to_pdf(registration["view_to_pdf"], c) for c in box.corners()]
        diagonal = [mapped[0], mapped[3]]
        self.assertTrue(hs.inside(diagonal, 280, 900), "a two-corner check would miss this")
        self.assertEqual(hs.spatial_problem([box], registration), "box_outside_pdf_frame")

    def test_local_checkpoints_required(self):
        far = synthetic_registration(checks=[[600, 880], [610, 880]])
        self.assertEqual(hs.spatial_problem([hs.Box(100, 100, 60, 20)], far), "insufficient_local_checkpoints")

    def test_positive_component_centres_checked(self):
        # Checkpoints only near the union centre (190,110): both component centres are > 75 px away.
        near_union = synthetic_registration(checks=[[190, 110], [191, 110]])
        left, right = hs.Box(50, 100, 60, 20), hs.Box(270, 100, 60, 20)
        self.assertEqual(hs.spatial_problem([hs.union([left, right])], near_union), "")
        self.assertEqual(hs.spatial_problem([left, right], near_union), "insufficient_local_checkpoints")


class Targets(unittest.TestCase):
    def test_enclosing_word_and_shared_word(self):
        ctx = context(row_words(["ab", "cdef", "gh"]))
        rows = hs.locate_targets(ctx, [case("f1r.1,+P0", "ab.cdef.gh", "ab.cd.e.f.gh", "4;5")])
        self.assertEqual([r.status for r in rows], ["ok", "ok"])
        self.assertEqual({r.viewer_index for r in rows}, {1})

    def test_rejections(self):
        words = row_words(["ab", "cd", "xx", "ab", "cd"])
        checks = [
            (dict(quire=4), case("f1r.1,+P0", "abcd", "ab.cd", "2"), "development_quire"),
            (dict(oid="1;2"), case("f1r.1,+P0", "abcd", "ab.cd", "2"), "ambiguous_exposure"),
            (dict(registration={"status": "geometry_check_failed"}),
             case("f1r.1,+P0", "abcd", "ab.cd", "2"), "registration_geometry_check_failed"),
            ({}, case("f1r.1,+P0", "abcd", "ab.cd", "2"), "ambiguous_line_match"),
            ({}, case("f1r.1,+P0", "abce", "ab.ce", "2"), "line_not_found"),
            ({}, case("f1r.1,+P0", "abcd", "ab.ce", "2"), "letter_sequence_mismatch"),
            ({}, case("f1r.1,+P0", "ab.cd", "ab.cd", "2"), "offset_not_reverse_disputed"),
        ]
        for options, record, status in checks:
            with self.subTest(status=status):
                ctx = context(words, **options)
                self.assertEqual(hs.locate_targets(ctx, [record])[0].status, status)

    def test_offset_on_viewer_boundary(self):
        ctx = context(row_words(["ab", "cd", "zz"]))
        row, = hs.locate_targets(ctx, [case("f1r.1,+P0", "abcdzz", "ab.cdzz", "2")])
        self.assertEqual(row.status, "offset_on_viewer_boundary")

    def test_target_gate_failure(self):
        ctx = context(row_words(["abcd", "zz"], left=600))
        row, = hs.locate_targets(ctx, [case("f1r.1,+P0", "abcd.zz", "ab.cd.zz", "2")])
        self.assertEqual(row.status, "box_outside_viewer_frame")


class Controls(unittest.TestCase):
    def test_letter_match_with_wrong_boundaries_rejected(self):
        ctx = context(row_words(["ab", "cd"]))
        self.assertEqual(hs.find_runs("abcd", ctx.words), [(0, 2)])
        positives, negatives, reasons = hs.control_candidates(ctx, [("f1r.2,+P0", ["a", "bcd"])], set(), [])
        self.assertEqual((positives, negatives), ([], []))
        self.assertEqual(reasons["line_not_found"], 1)

    def test_ambiguous_token_sequence_rejected(self):
        words = row_words(["ab", "cd"]) + row_words(["ab", "cd"], top=200)
        _, _, reasons = hs.control_candidates(context(words), [("f1r.2,+P0", ["ab", "cd"])], set(), [])
        self.assertEqual(reasons["line_ambiguous"], 1)

    def test_candidates_reference_and_exclusions(self):
        words = row_words(["aa", "bbbb", "cc", "dd"])
        positives, negatives, reasons = hs.control_candidates(
            context(words), [("f1r.2,+P0", ["aa", "bbbb", "cc", "dd"])], {3}, [])
        self.assertEqual(sorted(c.indices for c in negatives), [(0,), (1,), (2,)])
        self.assertEqual(sorted(c.indices for c in positives), [(0, 1), (1, 2)])
        self.assertEqual(reasons["positive:target_word_index"], 1)
        first = min(positives, key=lambda c: c.indices)
        # aa: 50..70, bbbb: 80..120; gap centre 75 over union 50..120 -> 25/70.
        self.assertEqual(first.reference_pct, round(100 * 25 / 70, 2))
        self.assertEqual(first.eva_length, 6)

    def test_pair_on_different_rows_rejected(self):
        words = row_words(["aa"]) + row_words(["bb"], top=300, left=200)
        _, _, reasons = hs.control_candidates(context(words), [("f1r.2,+P0", ["aa", "bb"])], set(), [])
        self.assertEqual(reasons["positive:insufficient_vertical_overlap"], 1)

    def test_overlap_with_target_box_rejected(self):
        words = row_words(["aa", "bb"])
        target = hs.word_box(ViewerWord("tt", 55, 110, 10, 30))
        positives, negatives, reasons = hs.control_candidates(
            context(words), [("f1r.2,+P0", ["aa", "bb"])], set(), [target])
        self.assertEqual([c.indices for c in negatives], [(1,)])
        self.assertEqual(positives, [])
        self.assertEqual(reasons["negative:overlaps_target_box"], 1)


class Allocation(unittest.TestCase):
    def make(self, kind, page_index, length=4):
        indices = (page_index, page_index + 1) if kind == "positive" else (page_index,)
        return hs.Site(kind, "f1r", "f1r.9,+P0", indices, hs.Box(0, 0, 10 * length, 20), length,
                       50.0 if kind == "positive" else None)

    def test_round_robin_dedup_and_cap(self):
        targets = [hs.Site("target", "f1r", "f1r.1,+P0", (0,), hs.Box(0, 0, 40, 20), 4),
                   hs.Site("target", "f1r", "f1r.1,+P0", (1,), hs.Box(0, 0, 40, 20), 4)]
        positives = [self.make("positive", i) for i in (10, 11, 20, 30, 40)]
        negatives = [self.make("negative", i) for i in (10, 12, 13, 21, 50, 51, 52, 53)]
        chosen, counts = hs.allocate(targets, positives, negatives, {0, 1})
        used = Counter(i for c in chosen for i in c.indices)
        self.assertEqual(max(used.values()), 1)
        self.assertFalse({0, 1} & set(used))
        for target in targets:
            self.assertLessEqual(counts[target.id]["positive"], hs.MAX_PER_CLASS)
            self.assertLessEqual(counts[target.id]["negative"], hs.MAX_PER_CLASS)
        # With 4 non-conflicting positives at most, the second target must not be starved.
        self.assertGreaterEqual(counts[targets[1].id]["positive"], 1)
        self.assertGreaterEqual(counts[targets[1].id]["negative"], 1)
        self.assertEqual(sum(counts[t.id]["negative"] for t in targets), 6)

    def test_ranking_and_digest_tiebreak_are_order_independent(self):
        target = hs.Site("target", "f1r", "x", (0,), hs.Box(0, 0, 40, 20), 4)
        pool = [self.make("negative", i, length) for i, length in ((5, 4), (6, 4), (7, 3), (8, 9))]
        picks = set()
        for seed in range(5):
            shuffled = pool[:]
            random.Random(seed).shuffle(shuffled)
            chosen, _ = hs.allocate([target], [], shuffled, set())
            picks.add(tuple(c.indices for c in chosen))
        self.assertEqual(len(picks), 1)
        first = next(iter(picks))[:2]
        self.assertEqual(set(first), {(5,), (6,)}, "exact length matches outrank length 3 and 9")

    def test_site_id_stable_and_opaque(self):
        self.assertEqual(hs.site_id("f1r", (3, 4)), hs.site_id("f1r", (3, 4)))
        self.assertNotEqual(hs.site_id("f1r", (3, 4)), hs.site_id("f1r", (3,)))


if __name__ == "__main__":
    unittest.main()
