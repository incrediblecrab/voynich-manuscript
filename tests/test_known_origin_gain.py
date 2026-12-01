"""Validate disjoint, direction-preserving test windows and a training-only alphabet."""

import itertools
import math
import unittest
from statistics import mean
from known_origin_gain import evaluate, fixed_windows, paired_windows, runs, select_budget


class KnownOriginTests(unittest.TestCase):
    def test_runs_preserve_spaces_but_never_cross_marks(self):
        self.assertEqual(runs(' AB cd! xy_za 2 bc '), ['abcd','xy','za','bc'])
        self.assertEqual(runs('áb,c'),['áb']);self.assertEqual(runs('x : y'),[])

    def test_exact_budget_backwards_preserves_reading_direction(self):
        src=[['abc','defg'], [], ['hijk'],['lmnop','qrst']]
        self.assertEqual(select_budget(src,4),([(1,'abc'),(1,'def')],True));self.assertEqual(select_budget(src,5,True),([(4,'nop'),(4,'qrst')],True));self.assertEqual(select_budget(src,3,min_line=2),([(3,'hijk')],True));

    def test_short_and_single_long_line_are_not_leakage(self):
        r=list(fixed_windows('test','tiny',[['abc']]));self.assertTrue(all(v['status']=='too_short_train' for v in r));r=list(fixed_windows('test','long_line',[['ab'*600]]));self.assertEqual(r[0]['status'],'overlapping_source_lines');self.assertNotEqual(r[1]['status'],'ok')

    def test_unknowns_no_test_leakage_and_no_crossline_edges(self):
        r=evaluate([(1,'ab'),(2,'ba')],[(3,'aΩ'),(4,'Ωb')]);self.assertEqual((r['train_transitions'],r['test_transitions'],r['train_symbols'],r['test_unseen_next'],r['test_unseen_prev']),(2,2,2,1,1)); self.assertAlmostEqual(r['conditional_loss_bits'],(-math.log2(.5/2.5)-math.log2(.5/1.5))/2)

    def test_exact_shuffle_with_repeated_and_unknowns(self):
        tr=[(1,'abacabc'),(2,'cbaa')];s='abaZ';actual=evaluate(tr,[(3,s)])
        ref=mean(evaluate(tr,[(3,''.join(p))])['gain_bits'] for p in itertools.permutations(s));self.assertAlmostEqual(actual['expected_shuffled_gain_bits'],ref,places=13)

    def test_paired_line_ids(self):
        a=[['ab'],[]]*20;b=[['ababab'],['yxyx']]*20;rows=list(paired_windows({'a':a,'b':b}));self.assertEqual(rows[0]['train_lines'],rows[1]['train_lines']);self.assertEqual(rows[0]['test_lines'],rows[1]['test_lines']);self.assertEqual(rows[0]['test_transitions']*5,rows[1]['test_transitions']);self.assertTrue(set(rows[0]['train_lines'].split(';')).isdisjoint(rows[0]['test_lines'].split(';')))
