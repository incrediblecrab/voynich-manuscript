"""Regression tests for the edition comparison; run the suite as documented in DATA.md."""

import csv
import os
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import build_indexes
import compare_boundaries as boundaries


class BoundaryComparisonTests(unittest.TestCase):
    def test_partitions_and_full_locus_matching(self):
        zl = {
            "f1r.1,@P0": ("f1r", "P", "ab.cd"),
            "f1r.2,+P0": ("f1r", "P", "ab.c"),
            "f1r.3,+P0": ("f1r", "P", "ab.d"),
            "f1r.4,+P0": ("f1r", "P", "ab?c"),
            "f1r.5,+P0": ("f1r", "P", "abc"),
            "f1r.6,+P0": ("f1r", "P", "abc"),
            "f1r.7,+P0": ("f1r", "P", "abc"),
            "f1r.8,+L0": ("f1r", "L", "ab.c"),
            "f1r.9,+C0": ("f1r", "C", "ab.c"),
            "f1r.10,+R0": ("f1r", "R", "ab.c"),
        }
        it = {
            "f1r.1,@P0": ("f1r", "P", "<%>ab.cd<$>"),
            "f1r.2,+P0": ("f1r", "P", "a.bc"),
            "f1r.3,+P0": ("f1r", "P", "a.bc"),
            "f1r.4,+P0": ("f1r", "P", "ab?c"),
            "f1r.5,*P0": ("f1r", "P", "abc"),
            "f1r.6,+Pt": ("f1r", "P", "abc"),
            "f1r.8,+L0": ("f1r", "L", "a.bc"),
            "f1r.9,+C0": ("f1r", "C", "a.bc"),
            "f1r.10,+R0": ("f1r", "R", "a.bc"),
            "f1r.99,+P0": ("f1r", "P", "abc"),
        }
        audit, cases = boundaries.compare_boundaries({"f1r": {}}, zl, it)
        self.assertEqual(audit, [("f1r", 7, 4, 3, 1, 1, 1, 1, 1)])
        self.assertEqual(cases, [("f1r", "f1r.2,+P0", "a.bc", "ab.c", "1", "2")])

    def test_both_payloads_must_be_plain(self):
        invalid_payloads = (
            "", "<%><$>", "ab,cd", "ab cd", "Ab.cd", "ab?cd",
            "ab[cd:ef]", "ab{cd}", "ab@123;", "ab<!note>", "ab<->cd",
            ".abcd", "abcd.", "ab..cd", "ab1cd", "ab\ncd", "ab\tcd",
            "ab\u00e9",
        )
        for invalid in invalid_payloads:
            for it_payload, zl_payload in (
                (invalid, "ab.cd"), ("ab.cd", invalid), (invalid, invalid),
            ):
                with self.subTest(it=it_payload, zl=zl_payload):
                    audit, cases = boundaries.compare_boundaries(
                        {"f1r": {}},
                        {"f1r.1,@P0": ("f1r", "P", zl_payload)},
                        {"f1r.1,@P0": ("f1r", "P", it_payload)},
                    )
                    self.assertEqual(audit, [("f1r", 1, 1, 0, 0, 0, 0, 0, 0)])
                    self.assertEqual(cases, [])

    def test_offsets_count_letters_not_dots_or_tags(self):
        pairs = (
            ("a.bcdefghij.k.lmn", "abc.defgh.ijk.lmn", "1;10", "3;8"),
            ("abc", "a.b.c", "", "1;2"),
            ("a.b.c", "abc", "1;2", ""),
        )
        for it_text, zl_text, it_only, zl_only in pairs:
            with self.subTest(it=it_text, zl=zl_text):
                it_payload = "<%>" + it_text + "<$>"
                zl_payload = "<%>" + zl_text + "<$>"
                audit, cases = boundaries.compare_boundaries(
                    {"f1r": {}},
                    {"f1r.1,@P0": ("f1r", "P", zl_payload)},
                    {"f1r.1,@P0": ("f1r", "P", it_payload)},
                )
                self.assertEqual(cases, [
                    ("f1r", "f1r.1,@P0", it_payload, zl_payload, it_only, zl_only),
                ])
                self.assertEqual(audit, [(
                    "f1r", 1, 1, 1, 0, 1, 0,
                    len(it_only.split(";")) if it_only else 0,
                    len(zl_only.split(";")) if zl_only else 0,
                )])

    def test_page_edges_and_zl_order(self):
        pages = {page: {} for page in ("f1r", "f1v", "f2r", "fRos", "f67v2", "f67v1")}
        zl = {
            "f1v.1,+L0": ("f1v", "L", "a.b"),
            "f2r.1,@P0": ("f2r", "P", "a?b"),
            "fRos.1,@P0": ("fRos", "P", "<%>ab.cd<$>"),
            "f67v2.10,+P0": ("f67v2", "P", "ab.c"),
            "f67v2.2,+P0": ("f67v2", "P", "a.bc"),
            "f67v1.10,+P0": ("f67v1", "P", "a"),
        }
        it = {
            "f1v.1,+L0": ("f1v", "L", "ab"),
            "f2r.1,@P0": ("f2r", "P", "a.b"),
            "f67v2.10,+P0": ("f67v2", "P", "a.bc"),
            "f67v2.2,+P0": ("f67v2", "P", "abc"),
            "f67v1.10,+P0": ("f67v1", "P", "a"),
            "f67v1.2,+P0": ("f67v1", "P", "a.bc"),
            "f9r.1,@P0": ("f9r", "P", "a.bc"),
        }
        audit, cases = boundaries.compare_boundaries(pages, zl, it)
        self.assertEqual(audit, [
            ("f1r", 0, 0, 0, 0, 0, 0, 0, 0),
            ("f1v", 0, 0, 0, 0, 0, 0, 0, 0),
            ("f2r", 1, 1, 0, 0, 0, 0, 0, 0),
            ("fRos", 1, 0, 0, 0, 0, 0, 0, 0),
            ("f67v2", 2, 2, 2, 0, 2, 0, 1, 2),
            ("f67v1", 1, 1, 1, 1, 0, 0, 0, 0),
        ])
        self.assertEqual([row[1] for row in cases], ["f67v2.10,+P0", "f67v2.2,+P0"])
        self.assertEqual(boundaries.compare_boundaries({}, {}, {}), ([], []))


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.zl_pages, cls.zl = build_indexes.read_edition(build_indexes.EDITIONS["ZL"])
        _, _, cls.it = build_indexes.read_edition(build_indexes.EDITIONS["IT"])
        cls.audit, cls.cases = boundaries.compare_boundaries(cls.zl_pages, cls.zl, cls.it)

    def test_f32r_6_is_preserved(self):
        rows = [row for row in self.cases if row[1] == "f32r.6,+P0"]
        self.assertEqual(rows, [
            ("f32r", "f32r.6,+P0", "<%>fcho.tchey.chedy", "<%>fcho.tcheychedy", "9", ""),
        ])

    def test_snapshot_partitions_and_case_totals(self):
        self.assertEqual([row[0] for row in self.audit], list(self.zl_pages))
        paragraphs = Counter(page for page, kind, _ in self.zl.values() if kind == "P")
        shared = Counter(
            self.zl[key][0] for key in self.zl.keys() & self.it.keys()
            if self.zl[key][1] == "P"
        )
        spacing = Counter(row[0] for row in self.cases)
        it_positions = Counter()
        zl_positions = Counter()
        for page, key, it_payload, zl_payload, it_only, zl_only in self.cases:
            self.assertEqual(it_payload, self.it[key][2])
            self.assertEqual(zl_payload, self.zl[key][2])
            self.assertTrue(it_only or zl_only)
            it_positions[page] += len(it_only.split(";")) if it_only else 0
            zl_positions[page] += len(zl_only.split(";")) if zl_only else 0
        for row in self.audit:
            page, total, common, retained, equal, spaced, different, it_only, zl_only = row
            with self.subTest(page=page):
                self.assertEqual(total, paragraphs[page])
                self.assertEqual(common, shared[page])
                self.assertGreaterEqual(total, common)
                self.assertGreaterEqual(common, retained)
                self.assertEqual(retained, equal + spaced + different)
                self.assertEqual(spaced, spacing[page])
                self.assertEqual(it_only, it_positions[page])
                self.assertEqual(zl_only, zl_positions[page])
        by_page = {row[0]: row[1:] for row in self.audit}
        self.assertGreater(by_page["fRos"][0], 0)
        self.assertEqual(by_page["fRos"][1:], (0,) * 7)
        self.assertEqual(by_page["f116v"], (0,) * 8)

    def test_main_csv_round_trip(self):
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as directory:
            out = Path(directory) / "index"
            with patch.object(build_indexes, "OUT", out):
                boundaries.main()
            for name, columns, expected in (
                ("boundary-audit.csv", boundaries.AUDIT_COLUMNS, self.audit),
                ("boundary-cases.csv", boundaries.CASE_COLUMNS, self.cases),
            ):
                with self.subTest(file=name):
                    with (out / name).open(newline="", encoding="utf-8") as file:
                        rows = list(csv.reader(file))
                    self.assertEqual(rows[0], list(columns))
                    self.assertEqual(rows[1:], [
                        [str(value) for value in row] for row in expected
                    ])


if __name__ == "__main__":
    unittest.main()
