"""Token policy and lockbox checks for the shared corpus loader."""

import csv
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import make_lockbox
from vms_corpus import EDITIONS, LOCKBOX, PAGES, ROOT, lines, read_ivtff, tokenize


class CorpusTests(unittest.TestCase):
    def test_rfd_changes_only_d_forms_in_rf_payloads(self):
        pages = {"f1r": {"I": "H"}}
        loci = {"first": ("f1r", "P", "{@152;}o.@152;"), "next": ("f1r", "L", "@209;@152;")}
        with patch("vms_corpus.read_edition", return_value=("Eva-", pages, loci)) as read:
            alphabet, meta, decoded = read_ivtff("RFd")
            read.assert_called_once_with(EDITIONS["RF"])
            self.assertEqual((alphabet, meta), ("Eva-", pages))
            self.assertEqual(list(decoded.items()), [("first", ("f1r", "P", "{d}o.d")),
                                                    ("next", ("f1r", "L", "@209;d"))])
            for edition in ("ZL", "IT", "RF"):
                self.assertEqual(read_ivtff(edition)[2]["first"][2], "{@152;}o.@152;")
                read.assert_called_with(EDITIONS[edition])

    def test_tokenize_comments_paragraph_flags_and_drawing_break(self):
        for start in ("", "<%>"):
            for end in ("", "<$>"):
                with self.subTest(start=start, end=end):
                    tokens, info = tokenize(f"{start}da<!ignore.this>in<->ol{end}")
                    self.assertEqual([t["text"] for t in tokens], ["dain", "ol"])
                    self.assertEqual((info["par_start"], info["par_end"], info["drawing_gaps"]),
                                     (bool(start), bool(end), 1))

    def test_tokenize_keeps_first_alternative(self):
        tokens, _ = tokenize("o[ch:sh]ol")
        self.assertEqual([(t["text"], t["alt"]) for t in tokens], [("ochol", True)])

    def test_tokenize_braces_and_unclear_tokens(self):
        tokens, _ = tokenize("{ch}ol.o{@209;h}.q?y")
        self.assertEqual([(t["text"], t["clean"]) for t in tokens],
                         [("chol", True), ("o{@209;h}", False), ("q?y", False)])

    def test_tokenize_uncertain_breaks(self):
        for split, expected in ((True, ["da", "in", "ol"]), (False, ["dain", "ol"])):
            with self.subTest(uncertain_breaks=split):
                tokens, _ = tokenize("da,in.ol", uncertain_breaks=split)
                self.assertEqual([t["text"] for t in tokens], expected)

    def test_zl_defaults_exclude_lockbox_and_nonparagraphs(self):
        for path in (ROOT / "data/ivtff/ZL3b-n.txt", PAGES, LOCKBOX):
            if not path.is_file():
                self.skipTest(f"missing {path}")
        with LOCKBOX.open(newline="") as src:
            locked = {row["ivtff_page"] for row in csv.DictReader(src)}
        self.assertTrue(locked)
        pages, kinds = set(), set()
        for record in lines("ZL"):
            pages.add(record["page"])
            kinds.add(record["kind"])
        self.assertEqual(kinds, {"P"})
        self.assertEqual(pages & locked, set())

    def test_make_lockbox_reproduces_reference_bytes(self):
        for path in (PAGES, LOCKBOX):
            if not path.is_file():
                self.skipTest(f"missing {path}")
        with TemporaryDirectory() as tmp:
            index = Path(tmp) / "data/index"
            index.mkdir(parents=True)
            shutil.copyfile(PAGES, index / PAGES.name)
            with patch.object(make_lockbox, "ROOT", Path(tmp)):
                make_lockbox.main()
            self.assertEqual((index / LOCKBOX.name).read_bytes(), LOCKBOX.read_bytes())
