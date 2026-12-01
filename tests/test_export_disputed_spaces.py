"""The review artifact may locate a word but may not turn a letter offset into an ink coordinate."""

import unittest
from xml.etree import ElementTree as ET
from export_disputed_spaces import build, segment, selector, SVG


class DisputeExportTests(unittest.TestCase):
    def test_internal_stop_and_endpoints(self):
        self.assertEqual(segment('<%>ab.cde.fg<$>',1,6),('b.cde.f','no_dot','no_dot'))
        self.assertEqual(segment('ab.cde.fg',2,5),('cde','dot','dot'))
        for p,a,b in [('a,bc',0,2),('ab.cd',2,2),('ab.cd',2,5)]:
            with self.assertRaises(ValueError):segment(p,a,b)

    def test_selector_rejects_out_of_frame_coordinates(self):
        box={f'native_{a}{i}':'30' for a in 'xy' for i in range(4)};box['native_x3']='-1'
        with self.assertRaises(ValueError):selector(box,dict(width_px='50',height_px='50',canvas_url='urn:test:canvas'))

    def test_every_annotation_one_unsplit_geometry_two_equal_letter_streams(self):
        doc,ledger=build();annotations=doc['first']['items'];self.assertEqual(len(annotations),len(ledger));self.assertEqual(doc['total'],14);self.assertEqual(len({a['id'] for a in annotations}),14)
        for a,row in zip(annotations,ledger):
            self.assertEqual(a['id'],row[0]);left,right=[v['value'] for v in a['body']];self.assertNotEqual(left,right);self.assertEqual(left.replace('.',''),right.replace('.',''));self.assertEqual(len(left.replace('.','')),row[7]-row[6]);self.assertEqual(a['target']['source'].rsplit('/',1)[1],row[5]);svg=ET.fromstring(a['target']['selector']['value']);self.assertEqual([c.tag for c in svg],['{'+SVG+'}polygon']);self.assertEqual(len(svg[0].get('points').split()),4)
