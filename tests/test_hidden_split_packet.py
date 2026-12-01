"""Manufactured hidden-cut baselines: known off-center cuts, narrower distractors, uniform patches."""

import unittest
import numpy as np
from PIL import Image
from hidden_split_packet import geometry_tile, widest_gap


class HiddenSplitPacketTests(unittest.TestCase):
    def test_picks_offcenter_gap_not_midpoint(self):
        image=np.full((40,100),45,dtype=np.uint8);image[:,30:50]=200;image[:,65:70]=200
        self.assertAlmostEqual(widest_gap(Image.fromarray(image),(0,0,100,40)),40)

    def test_short_gap_and_border_whitespace_do_not_qualify(self):
        image=np.full((40,100),45,dtype=np.uint8);image[:,:25]=190;image[:,50:57]=190
        self.assertIsNone(widest_gap(Image.fromarray(image),(0,0,100,40)))
        self.assertIsNone(widest_gap(Image.new('L',(100,40),220),(0,0,100,40)))

    def test_translated_crop_preserves_geometry_and_refuses_extrapolation(self):
        photo=np.full((180,220),50,dtype=np.uint8);photo[:,97:117]=206
        tile,box=geometry_tile(photo,[[1,0,17],[0,1,7]],(50,50,100,30));self.assertAlmostEqual(widest_gap(tile,box),40,delta=2)
        with self.assertRaisesRegex(ValueError,'border'):
            geometry_tile(photo,[[1,0,0],[0,1,0]],(0,0,20,20))
