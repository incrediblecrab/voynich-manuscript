"""Manufactured references verify the classifier discriminates ink, counts ties fairly, and cannot use its test sheet."""

import hashlib
import unittest
import numpy as np
from PIL import Image
from itertools import combinations
from minim_recognize import class_score, descriptor, evaluate_group, rank_weights


def samples(same=False,blank=False):
    out=[]
    for sheet in range(4):
        for ci,lab in enumerate(('two','three')):
            for i in range(2):
                bg=190+4*sheet+2*ci+i; pix=np.full((32,64),bg,dtype=np.uint8)
                if not blank:
                    for x in ([13,40] if same or not ci else [13,26,40]):pix[5:28,x:x+3]=bg-105
                id=f'{lab}-{sheet}-{i}';digest=hashlib.sha256(pix.tobytes()).hexdigest()
                out.append(dict(id=id,pixel_id=digest,quire='1',bifolium=str(sheet),label=lab,ink=descriptor(Image.fromarray(pix)),geom=np.log(np.array([40.,20.]))))
    return out


class ImageRetrievalTest(unittest.TestCase):
    def test_planted_stroke_number_on_unseen_sheet(self):
        fs,ps=evaluate_group(samples(),('two','three'));self.assertEqual(len(fs),4);self.assertEqual(len(ps),16)
        for r in fs:self.assertEqual((r['ink_bal'],r['geom_bal'],r['sheets_a'],r['train_b']),(1.,.5,3,6))

    def test_flat_and_indistinguishable_images_not_wins(self):
        for same,blank,expected in [(True,False,.5),(False,True,0.)]:
            fs,_=evaluate_group(samples(same=same,blank=blank),('two','three'))
            self.assertTrue(all(f['ink_bal']==expected for f in fs));self.assertTrue(all(f['geom_bal']==.5 for f in fs))

    def test_duplicate_pixels_across_train_test_refused(self):
        rows=samples();rows[-1]['pixel_id']=rows[0]['pixel_id']
        with self.assertRaisesRegex(ValueError,'leak'):evaluate_group(rows,('two','three'))

    def test_expected_balanced_score_matches_exhaustive_subsets(self):
        x=np.array([.3,-.4,.3,.2,.6,.7,-.3])
        for m in range(3,len(x)+1):
            brute=np.mean([np.mean(sorted(y,reverse=True)[:3]) for y in combinations(x,m)])
            self.assertAlmostEqual(class_score(x,m),brute,places=14)
            self.assertAlmostEqual(sum(rank_weights(len(x),m,3)),1.,places=14)
        self.assertAlmostEqual(class_score(x,len(x)),class_score(x))

    def test_rejects_shared_canvas_even_with_unique_pixels(self):
        rows=samples();rows[-1]['canvas_oid']=rows[0]['canvas_oid']='123'
        with self.assertRaisesRegex(ValueError,'canvas shared'):evaluate_group(rows,('two','three'))

    def test_too_few_sheets_not_filled(self):
        fs,_=evaluate_group([r for r in samples() if r['bifolium'] in ('1','2')],('two','three'));self.assertTrue(all(r['status']!='ok' and r['ink_bal'] is None for r in fs))
