"""Boundary cases, abstentions, population gates, missing submissions and reference isolation."""

import unittest
from decimal import Decimal
from hidden_split_score import correct, gate, pick, predictions, score


class HiddenScoreTests(unittest.TestCase):
    def test_radius_is_inclusive(self):
        s={'kind':'positive','reference_pct':'48.31'}
        self.assertTrue(correct(s,pick('58.31')));self.assertFalse(correct(s,pick('58.3101')))
        self.assertFalse(correct(s,pick('none')));self.assertFalse(correct(s,pick('uncertain')))
        self.assertFalse(correct({'kind':'negative'},pick('uncertain')))
        with self.assertRaises(ValueError):correct({'kind':'target'},Decimal(50))

    def test_bad_answers_are_not_turning_into_abstentions(self):
        for v in ('inf','NaN','-1','101','','33 or 40'):
            with self.assertRaises(ValueError):pick(v)
        row={'id':'a','choice':'none'}
        for rows,ids in (([row,row],{'a'}),([row],{'a','b'}),([row],{'b'})):
            with self.assertRaises(ValueError):predictions(rows,'choice',ids)

    def test_gates_margin_exactly_tenth_and_no_location_on_targets(self):
        sites=[{'site_id':f'{c}{i}', 'kind':c, 'quire':'1','bifolium':str(i%5),'reference_pct':'40' if c=='positive' else ''} for c in ('positive','negative','target') for i in range(20)]
        def predictor(n):
            return {r['site_id']:(pick('40') if r['kind']=='positive' else 'none') if int(r['site_id'].removeprefix(r['kind']))<n else 'uncertain' for r in sites}
        comparator=score(sites,predictor(12));fixed={m:comparator for m in ['midpoint','no_cut','pixel']};reader=score(sites,predictor(14))
        self.assertEqual(reader['classes']['negative']['total'],20); self.assertTrue(gate(reader,fixed)['passes']); self.assertFalse(gate(score(sites,predictor(13)),fixed)['passes'])
        self.assertFalse(gate(reader,{**fixed,'pixel':reader})['passes'])
        report={**reader,'sheets_per_class':{'negative':4,'positive':6}};self.assertFalse(gate(report,fixed)['passes'])
