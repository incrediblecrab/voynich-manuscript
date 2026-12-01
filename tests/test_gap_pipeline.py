"""Independent checks of image registration, crop conventions, and paired-sheet scoring."""

import unittest
from collections import Counter

import cv2
import numpy as np

from gap_packet import box_center, sample, tile_id
from gap_register import local_support, register
from gap_score import describe


class GeometryTests(unittest.TestCase):
    def test_translation_recovered_and_wrong_image_rejected(self):
        def make(seed):
            rng=np.random.default_rng(seed);image=np.full((900,636),215,np.uint8)
            for i in range(430):
                x,y=rng.integers([20,20],[590,860]);cv2.putText(image,hex(i)[2:],(int(x),int(y)),cv2.FONT_HERSHEY_SIMPLEX,float(rng.uniform(.25,.55)),int(rng.integers(30,120)),1,cv2.LINE_AA)
            return image
        view=make(32);photo=cv2.copyMakeBorder(view,17,26,34,41,cv2.BORDER_CONSTANT,value=215)
        reg=register(view,photo)
        self.assertEqual(reg['status'],'ok')
        np.testing.assert_allclose(np.asarray(reg['view_to_pdf'])@[135,574,1],[169,591],atol=1.5)
        self.assertNotEqual(register(view,make(203))['status'],'ok')

    def test_crop_and_local_gate(self):
        a={'local_check_xy':[[5,5],[6,6],[150,150]]};self.assertEqual(local_support(a,np.array([5,6])),2)
        self.assertIsNone(sample(np.zeros((10,20),np.uint8),[[1,0,0],[0,1,0]],np.array([4,8])))
        pix=np.zeros((201,201),np.uint8);pix[100,100]=255
        tile=sample(pix,[[1,0,0],[0,1,0]],np.array([100,100]));self.assertEqual(tile.getpixel((40,20)),255)
        self.assertEqual(tile.size,(81,41))

    def test_locator_midpoint_and_invalid_pair(self):
        words=[[1,10,20,20,20],[0,40,25,11,15]]
        np.testing.assert_allclose(box_center(words,0,1),[35,36.25]);words[1][2]=60
        with self.assertRaises(ValueError):box_center(words,0,1)
        self.assertNotEqual(tile_id('f1r.1,+P0',4),tile_id('f1r.1,+P0',5))


class EstimateTests(unittest.TestCase):
    def test_clusters_not_pooled(self):
        result=describe([('a',4,8),('a',8,12),('b',14,8)])
        self.assertEqual(result['mean_agreed_minus_disputed_px'],-1)
        self.assertNotIn('cluster_percentile_95',result)
        self.assertEqual(result['leave_one_sheet_out_range'],[-6,4])

    def test_synthetic_null(self):
        result=describe([(str(i),4,4) for i in range(10)])
        self.assertEqual(result['cluster_percentile_95'],[0,0]);self.assertEqual(result['sheets_zero'],10)
