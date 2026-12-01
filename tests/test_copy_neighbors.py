"""Permutation checks use enumeration independent of the analytical code."""

import itertools
import unittest
from statistics import mean

from copy_neighbors import control_lines, distance_class, evaluate, expectation


class CopyTests(unittest.TestCase):
    def test_distance_against_full_dp(self):
        def distance(a,b):
            v=list(range(len(b)+1))
            for i,c in enumerate(a,1):
                w=[i]
                for j,d in enumerate(b,1):w.append(min(v[j]+1,w[-1]+1,v[j-1]+(c!=d)))
                v=w
            return v[-1]
        strings=[''.join(t) for n in range(5) for t in itertools.product('ab',repeat=n)]
        for a,b in itertools.product(strings,repeat=2):self.assertEqual(distance_class(a,b),min(2,distance(a,b)))

    def test_exact_against_exhaustive_with_identity_and_length_ties(self):
        for tokens in [('ab','a','ba','b','a','abc'),('ac','ab','ab','cd','bc','a'),('a','cc','eee','ffff','zzz')]:
            for policy in ('interior','same_length'):
                rows=[(tokens[0],*p,tokens[-1]) for p in itertools.permutations(tokens[1:-1]) if policy=='interior' or all(len(a)==len(b) for a,b in zip(p,tokens[1:-1]))];a,b,m=expectation(tokens,policy)
                for v,k in [(a,0),(b,1)]:self.assertAlmostEqual(v,mean(sum(distance_class(x,y)==k for x,y in zip(r,r[1:])) for r in rows))
                self.assertEqual(m,sum(len({(r[i],r[i+1]) for r in rows})>1 for i in range(len(tokens)-1)))

    def test_no_opportunity_is_not_dropped(self):
        r=evaluate([('a','b','cc','ddd')])['same_length'];self.assertEqual((r['edges'],r['movable_edges'],r['similar_excess_pp']),(3,0,0))

    def test_no_crossing_punctuation_only_token_or_line(self):
        r,raw,n=control_lines('“One” two, three four\none -- three four\nfive\nsix seven eight\n'.encode());self.assertEqual((raw,n),(4,1)); self.assertEqual(r,[['one','two','three','four']])
