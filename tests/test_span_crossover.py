"""Check drop-one-sheet limits independently of corpus scoring."""

import unittest
from span_crossover import omit_range


class SheetLeverageTest(unittest.TestCase):
    def test_equal_weighted_leverage(self):
        rows = [dict(split=s, sheet=(q,i), corrected=x) for s,q,values in [('near',3,[1.,9.]),('far',5,[4.,8.,12.])] for i,x in enumerate(values)]
        # Full far - near is 3. Removing the low near sheet leaves 8 - 9 = -1;
        # removing the high near sheet leaves 8 - 1 = 7. Other omissions fall inside.
        self.assertEqual(omit_range(rows),(-1.,7.,5))

    def test_no_invented_scores(self):
        self.assertEqual(omit_range([]),(None,None,None))
