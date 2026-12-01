"""Check that the ink-free comparator learns only from controls outside each held-out sheet."""

import unittest
from hidden_split_shape import evaluate


def site(id,kind,sheet,width,ref=''):
    return {'site_id':id,'kind':kind,'quire':'1','bifolium':str(sheet),'width':str(width),'height':'10','reference_pct':str(ref)}


class ShapeTests(unittest.TestCase):
    def test_planted_shape_and_sealed_targets(self):
        rows=[site(f'p{i}','positive',i,60,55) for i in range(3)]+[site(f'n{i}','negative',i,20) for i in range(3)]+[site('t','target',1,40)]
        pred,r=evaluate(rows);self.assertEqual(r['balanced_score'],1.);self.assertEqual(len(pred),6);self.assertNotIn('t',{v[0] for v in pred})
        self.assertTrue(all(v[4]==4 for v in pred))

    def test_heldout_positive_does_not_set_its_own_median(self):
        rows=[site('pa','positive',1,60,50),site('na','negative',1,20),site('pb','positive',2,60,80),site('nb','negative',2,20)]
        pred,r=evaluate(rows);out={v[0]:v[7] for v in pred};self.assertEqual(out['pa'],'80');self.assertEqual(out['pb'],'50');self.assertEqual(r['balanced_score'],.5)

    def test_no_training_class_is_missing(self):
        rows=[site('pa','positive',1,60,50),site('nb','negative',2,20)]
        _,r=evaluate(rows);self.assertIsNone(r['balanced_score']);self.assertEqual(r['missing_training_class'],2)
