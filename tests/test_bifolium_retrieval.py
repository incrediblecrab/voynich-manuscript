"""Validate overlap expectations against exhaustive physical draws and exact one-to-one assignment controls."""

import itertools
import math
import unittest
from collections import Counter
from statistics import mean

from bifolium_retrieval import overlap, retrieval, survival


class ConjointTests(unittest.TestCase):
    def test_population_draws(self):
        a='aaaabbc';b='aacddd';k=3
        scores=[sum((Counter(x)&Counter(y)).values())/k for x in itertools.combinations(a,k) for y in itertools.combinations(b,k)]
        self.assertAlmostEqual(overlap(Counter(a),Counter(b),k),mean(scores),places=14)
        self.assertEqual(survival(8,8,4),(1,1,1,1));self.assertEqual(survival(8,0,4),())
        with self.assertRaises(ValueError):overlap(Counter(a),Counter(b),20)

    def test_planted_sheet_and_identical_null(self):
        vocabulary=[Counter({chr(97+i):60}) for i in range(5)]
        result=retrieval([[overlap(a,b) for b in vocabulary] for a in vocabulary]);self.assertEqual(result['true_top_credit'],5.);self.assertEqual(result['assignments_at_least_physical'],1);self.assertEqual(result['assignments'],math.factorial(5));self.assertEqual(result['excess'],1)
        result=retrieval([[.7]*5 for _ in range(5)]);self.assertEqual(result['tail'],1);self.assertAlmostEqual(result['true_top_credit'],1);self.assertEqual(result['excess'],0)

    def test_missing_and_reversed_labels(self):
        self.assertEqual(retrieval([[1]])['status'],'insufficient_pairs')
        matrix=[[int(i==(j+1)%5) for j in range(5)] for i in range(5)];result=retrieval(matrix);self.assertEqual(result['excess'],-.25);self.assertEqual(result['tail'],1)
