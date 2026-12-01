"""Checks for rejecting incompatible annotations rather than repairing them silently."""

import json
import unittest
from xml.etree import ElementTree as ET

import spatial_pilot as spatial


class AlignmentTest(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((spatial.SPATIAL / "f32r-line6.json").read_bytes())

    def test_incompatible_glyph_split_rejected(self):
        with self.assertRaisesRegex(ValueError, "cuts through"):
            spatial.words("c.h", [{"eva": "ch"}])

    def test_shifted_box_rejected(self):
        self.spec["units"][0]["xywh"][0] += 500
        with self.assertRaisesRegex(ValueError, "outside crop"):
            spatial.render(self.spec)

    def test_render_preserves_source_boxes_and_both_groupings(self):
        drawing = ET.parse(spatial.SPATIAL / "f32r-line6.svg")
        ns = {"s": spatial.SVG}
        boxes = drawing.findall(".//s:rect[@id]", ns)
        self.assertEqual([[int(box.get(k)) for k in ("x", "y", "width", "height")] for box in boxes], [u["xywh"] for u in self.spec["units"]])
        labels = [node.text for node in drawing.findall(".//s:text[@font-family='monospace']", ns)]
        self.assertEqual(labels, ["fcho", "tchey", "chedy", "fcho", "tcheychedy"])
