import contextlib
import copy
import csv
import gzip
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import word_atlas as atlas


def registration(**changes):
    reg = {
        "status": "ok", "canvas_oid": "1", "pdf_wh": [200, 100], "view_wh": [200, 100],
        "view_to_pdf": [[1, 0, 0], [0, 1, 0]], "local_check_xy": [[20, 20], [22, 20]],
    }
    reg.update(changes)
    return reg


def canvas(**changes):
    row = {
        "image_oid": "1", "pdf_page": "1", "width_px": "1000", "height_px": "500",
        "yale_label": "1r and 1v", "canvas_url": "https://collections.library.yale.edu/canvas/1",
        "viewer_url": "https://collections.library.yale.edu/catalog/2002046?child_oid=1",
    }
    row.update(changes)
    return row


class GeometryTests(unittest.TestCase):
    def test_four_affine_corners_and_independent_native_scales(self):
        reg = registration(view_to_pdf=[[1, -.5, 40], [.25, 1, 2]])
        status, points, count = atlas.project_box([20, 10, 30, 20], reg, canvas(height_px="1000"))
        self.assertEqual(status, "accepted")
        self.assertEqual(points, ((275, 170), (425, 245), (375, 445), (225, 370)))
        self.assertEqual(count, 2)

    def test_other_two_corners_can_be_outside_when_diagonal_is_inside(self):
        reg = registration(pdf_wh=[100, 100], view_to_pdf=[[1, -1, 50], [0, 1, 0]])
        status, points, _ = atlas.project_box([0, 20, 100, 50], reg, canvas())
        self.assertEqual(status, "out_of_frame")
        self.assertIsNone(points)

    def test_frame_edges_are_inclusive_but_never_clamped(self):
        reg = registration()
        self.assertEqual(atlas.project_box([0, 0, 200, 100], reg, canvas())[0], "insufficient_local_support")
        reg["local_check_xy"] = [[100, 50], [102, 50]]
        self.assertEqual(atlas.project_box([0, 0, 200, 100], reg, canvas())[0], "accepted")
        for rect in ([-1e-9, 0, 10, 10], [190, 0, 10.000000001, 10], [0, 99, 10, 2]):
            with self.subTest(rect=rect):
                status, points, _ = atlas.project_box(rect, reg, canvas())
                self.assertEqual(status, "out_of_frame")
                self.assertIsNone(points)

    def test_local_support_is_at_viewer_center_not_any_corner(self):
        reg = registration(pdf_wh=[200, 200], view_wh=[200, 200],
                           local_check_xy=[[90, 90], [91, 90]])
        rect = [10, 10, 160, 160]
        self.assertEqual(atlas.project_box(rect, reg, canvas())[0], "accepted")
        reg["local_check_xy"] = [[10, 10], [11, 10]]
        status, points, count = atlas.project_box(rect, reg, canvas())
        self.assertEqual((status, points, count), ("insufficient_local_support", None, 0))
        reg["local_check_xy"] = [[90, 90]]
        self.assertEqual(atlas.project_box(rect, reg, canvas()), ("insufficient_local_support", None, 1))

    def test_invalid_and_nonpositive_geometry_is_retained_without_points(self):
        for rect in ([0, 0, 0, 10], [0, 0, 10, 0], [0, 0, -1, -1], [0, 0, 1, -1]):
            with self.subTest(rect=rect):
                self.assertEqual(atlas.project_box(rect, registration(), canvas()),
                                 ("nonpositive_area", None, None))
        for rect in ([0, 0, 1], [False, 0, 1, 1], ["0", 0, 1, 1],
                     [float("nan"), 0, 1, 1], [0, 0, float("inf"), 1],
                     [10**400, 0, 1, 1], [1e308, 1e308, 1e308, 1e308]):
            with self.subTest(rect=rect):
                self.assertEqual(atlas.project_box(rect, registration(), canvas()),
                                 ("invalid_box", None, None))

    def test_bad_accepted_registrations_are_explicitly_rejected(self):
        changes = (
            {"view_to_pdf": [[1, 0, 0], [0, 0, 0]]},
            {"view_to_pdf": [[-1, 0, 0], [0, 1, 0]]},
            {"view_to_pdf": [[1, 0], [0, 1]]},
            {"view_to_pdf": [[float("nan"), 0, 0], [0, 1, 0]]},
            {"pdf_wh": [0, 100]}, {"view_wh": [200, -100]},
            {"local_check_xy": [[1]]}, {"local_check_xy": [[1, float("inf")]]},
            {"canvas_oid": "2"},
        )
        for change in changes:
            with self.subTest(change=change):
                self.assertTrue(atlas.registration_problem(registration(**change), canvas(), ["1"]))
        self.assertEqual(atlas.registration_problem(registration(local_check_xy=[]), canvas(), ["1"]), "")


class Links(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.elements = []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        self.elements.append((tag, dict(attributes)))


class AtlasTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="word-atlas-test-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.study = self.root / "gap-study"
        self.index = self.root / "index"
        self.pdf = self.root / "facsimile.pdf"
        (self.study / "boxes").mkdir(parents=True)
        self.index.mkdir()
        self.pages = ["f1r", "f1v", "f2r", "f2v", "f3r", "f3v"]
        self.write_table(self.index / "pages.csv",
                         [{"ivtff_page": page, "candidate_image_oids": "1"} for page in self.pages])
        self.write_table(self.index / "canvases.csv", [canvas()])
        Image.new("RGB", (200, 100), (208, 188, 150)).save(self.pdf, "PDF")
        self.base = {
            "f1r": registration(), "f2r": {"status": "geometry_check_failed", "canvas_oid": "1"},
            "f3r": registration(),
        }
        self.extra = {
            "f1v": registration(), "f3v": registration(view_to_pdf=[[1, 0, 0], [0, 0, 0]]),
        }
        self.write_registrations()
        self.text = '</title><script>alert("x")</script><img src="https://example.org/x"> & "label"\n'
        self.write_boxes("f1r", [
            [0, 10, 10, 0, 10], [0, 10, 10, 20, 10], [0, 180, 80, 10, 10],
            [0, 40, 20, 10, 20], [0, 1, 1, 10], [0, -1, 10, 5, 5], [99, 20, 20, 5, 5],
        ])
        for page in ("f1v", "f2r", "f2v", "f3v"):
            self.write_boxes(page, [[0, 10, 10, 20, 10]])
        for name, value in (("STUDY", self.study), ("OUT", self.index), ("PDF", self.pdf)):
            manager = patch.object(atlas, name, value)
            manager.start()
            self.addCleanup(manager.stop)

    @staticmethod
    def write_table(path, rows):
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def write_boxes(self, page, boxes):
        (self.study / "boxes" / f"{page}.js").write_text(
            json.dumps([[[self.text, 1, 1, [page]]], boxes]), encoding="utf-8")

    def write_registrations(self):
        for name, entries in (("registration.json", self.base), ("atlas-registration-extra.json", self.extra)):
            (self.study / name).write_text(json.dumps(entries), encoding="utf-8")

    def read_words(self, output):
        with gzip.open(output / "words.csv.gz", "rt", encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def test_registration_union_optional_extra_and_overlap_failure(self):
        self.assertEqual(set(atlas.load_registrations()), set(self.base) | set(self.extra))
        self.extra["f1r"] = copy.deepcopy(self.base["f1r"])
        self.write_registrations()
        with self.assertRaisesRegex(ValueError, "overlapping registration pages: f1r"):
            atlas.build_atlas(self.root / "overlap")
        self.assertFalse((self.root / "overlap").exists())
        (self.study / "atlas-registration-extra.json").unlink()
        self.assertEqual(atlas.load_registrations(), self.base)

    def test_complete_coverage_and_all_original_records_survive(self):
        output = self.root / "atlas"
        coverage = atlas.build_atlas(output)
        self.assertEqual([row["ivtff_page"] for row in coverage], self.pages)
        with (output / "coverage.csv").open(encoding="utf-8") as stream:
            saved = {row["ivtff_page"]: row for row in csv.DictReader(stream)}
        self.assertEqual({page: row["status"] for page, row in saved.items()}, {
            "f1r": "partial", "f1v": "accepted", "f2r": "registration_failed",
            "f2v": "missing_registration", "f3r": "missing_box_source", "f3v": "invalid_registration",
        })
        self.assertEqual(saved["f2r"]["registration_status"], "geometry_check_failed")
        self.assertTrue(saved["f3v"]["detail"])
        self.assertEqual((saved["f1r"]["source_records"], saved["f1r"]["accepted"], saved["f1r"]["skipped"]),
                         ("7", "2", "5"))
        words = self.read_words(output)
        self.assertEqual(len(words), 11)
        self.assertEqual([r["viewer_index"] for r in words if r["ivtff_page"] == "f1r"],
                         [str(i) for i in range(7)])
        self.assertEqual([r["viewer_index"] for r in words
                          if r["ivtff_page"] == "f1r" and r["status"] == "accepted"], ["1", "3"])
        for row in words:
            self.assertEqual(row["canvas_oid"], "1")
            self.assertEqual(row["canvas_url"], canvas()["canvas_url"])
            if row["status"] != "invalid_word_reference":
                self.assertEqual(row["text"], self.text)
            self.assertEqual(all(row[key] != "" for key in atlas.NATIVE_COLUMNS), row["status"] == "accepted")
            if row["status"] != "accepted":
                self.assertTrue(all(row[key] == "" for key in atlas.NATIVE_COLUMNS))
        self.assertEqual([r["status"] for r in words[:7]], [
            "nonpositive_area", "accepted", "insufficient_local_support", "accepted",
            "invalid_box", "out_of_frame", "invalid_word_reference",
        ])
        self.assertEqual(json.loads(words[4]["raw_box"]), [0, 1, 1, 10])
        self.assertFalse((output / "pages/f2r.svg").exists())

    def test_offline_svg_shared_pdf_image_click_targets_and_inert_labels(self):
        output = self.root / "atlas"
        atlas.build_atlas(output)
        self.assertEqual([p.name for p in (output / "images").iterdir()], ["1.jpg"])
        with Image.open(output / "images/1.jpg") as image:
            self.assertEqual(image.size, (200, 100))
            self.assertTrue(all(abs(a - b) < 5 for a, b in zip(image.getpixel((100, 50)), (208, 188, 150))))
        ns = "{http://www.w3.org/2000/svg}"
        svg_path = output / "pages/f1r.svg"
        svg = ET.parse(svg_path).getroot()
        self.assertEqual(svg.attrib["viewBox"], "0 0 1000 500")
        image = svg.find(ns + "image")
        self.assertEqual((image.attrib["width"], image.attrib["height"]), ("1000", "500"))
        self.assertEqual((svg_path.parent / image.attrib["href"]).resolve(), (output / "images/1.jpg").resolve())
        self.assertEqual({node.attrib["id"] for node in svg.iter(ns + "polygon")}, {"box-1", "box-3"})
        self.assertEqual(svg.find(f".//{ns}polygon").attrib["points"],
                         "50.000000,50.000000 150.000000,50.000000 150.000000,100.000000 50.000000,100.000000")
        self.assertIn(self.text, svg.find(f".//{ns}polygon/{ns}title").text)
        self.assertFalse(any(node.tag in {ns + "script", ns + "foreignObject", ns + "img"} for node in svg.iter()))
        html_path = output / "pages/f1r.html"
        html = html_path.read_text(encoding="utf-8")
        ids = {attrs["id"] for _, attrs in Links(html).elements if "id" in attrs}
        for link in svg.iter(ns + "a"):
            target = urlsplit(link.attrib["href"])
            self.assertEqual(target.path, "f1r.html")
            self.assertIn(target.fragment, ids)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn(atlas.SNAPSHOT, (output / "index.html").read_text())
        for path in output.rglob("*.html"):
            for tag, attributes in Links(path.read_text(encoding="utf-8")).elements:
                self.assertNotIn(tag, ("script", "iframe"))
                self.assertFalse(any(name.startswith("on") for name in attributes))
                for name in ("src", "data", "href"):
                    if name not in attributes:
                        continue
                    target = urlsplit(attributes[name])
                    if tag == "a" and target.scheme == "https":
                        continue
                    self.assertFalse(target.scheme or target.netloc)
                    self.assertTrue((path.parent / target.path).exists(), (path, attributes[name]))

    def test_output_option_and_bytes_are_deterministic(self):
        first, second = self.root / "first", self.root / "second"
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["word_atlas.py", "--output", str(first)]), contextlib.redirect_stdout(stdout):
            atlas.main()
        self.assertIn("3/11 boxes accepted", stdout.getvalue())
        self.assertIn(str(first / "index.html"), stdout.getvalue())
        atlas.build_atlas(second)
        files = sorted(path.relative_to(first) for path in first.rglob("*") if path.is_file())
        self.assertEqual(files, sorted(path.relative_to(second) for path in second.rglob("*") if path.is_file()))
        for path in files:
            self.assertEqual((first / path).read_bytes(), (second / path).read_bytes(), path)
        compressed = (first / "words.csv.gz").read_bytes()
        self.assertEqual(compressed[4:8], b"\x00" * 4)
        self.assertEqual(compressed[3] & 8, 0)

    def test_rejected_rerun_removes_only_obsolete_generated_artifacts(self):
        output = self.root / "atlas"
        atlas.build_atlas(output)
        unrelated = output / "images/keep.txt"
        unrelated.write_text("keep", encoding="utf-8")
        self.extra["f1v"] = {"status": "geometry_check_failed", "canvas_oid": "1"}
        self.write_registrations()
        atlas.build_atlas(output)
        self.assertFalse((output / "pages/f1v.svg").exists())
        self.assertFalse((output / "pages/f1v.html").exists())
        self.assertTrue((output / "images/1.jpg").exists())
        self.base["f1r"] = {"status": "geometry_check_failed", "canvas_oid": "1"}
        self.write_registrations()
        atlas.build_atlas(output)
        self.assertFalse((output / "images/1.jpg").exists())
        self.assertTrue(unrelated.exists())

    def test_malformed_runtime_and_unindexed_pages_fail_explicitly(self):
        path = self.study / "boxes/f1r.js"
        for data in ('window.boxes = [[], []];', '{"boxes": []}', '[[], {}]'):
            with self.subTest(data=data):
                path.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    atlas.build_atlas(self.root / "invalid")
        self.write_boxes("f1r", [[0, 10, 10, 20, 10]])
        self.write_boxes("f999r", [[0, 10, 10, 20, 10]])
        with self.assertRaisesRegex(ValueError, "pages absent from the IVTFF index: f999r"):
            atlas.build_atlas(self.root / "unknown")

    def test_registration_must_match_actual_pinned_pdf_dimensions(self):
        self.base["f1r"]["pdf_wh"] = [201, 100]
        self.write_registrations()
        with self.assertRaisesRegex(ValueError, "registration pdf_wh differs from the pinned PDF"):
            atlas.build_atlas(self.root / "mismatched")


if __name__ == "__main__":
    unittest.main()
