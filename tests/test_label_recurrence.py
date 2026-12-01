"""Local labels must not enter the prose bag; equal-area comparison must represent physical sheets."""

import itertools
import unittest
from collections import Counter
from statistics import mean
from label_recurrence import analyze,score
from label_within_sheet import evaluate as within


def pages(mixed=False, absent=False):
    return [dict(page=f'f{i}',sheet=str(i),labels={'never'} if absent else {chr(97+i)},bags={'ZL':Counter('abcd' if mixed else chr(97+i)*4)}) for i in range(4)]


class LabelTests(unittest.TestCase):
    def test_exact_expectation(self):
        tokens='aabcc';queries={'a','c','z'};ref=mean(len(set(p)&queries)/len(queries) for p in itertools.combinations(tokens,2));self.assertAlmostEqual(score(queries,Counter(tokens),2),ref)
        with self.assertRaises(ValueError):score(queries,Counter(tokens),6)

    def test_planted_names(self):
        summary,*_=analyze(pages(),'ZL',2);self.assertEqual(summary[8],100);self.assertEqual(summary[9],4);self.assertEqual(summary[11:13],(1,24));self.assertTrue(summary[-1])

    def test_none_or_uniform_never_counts_as_evidence(self):
        for p in [pages(absent=True),pages(mixed=True)]:
            summary,*_=analyze(p,'ZL',2);self.assertEqual(summary[8],0);self.assertEqual(summary[11:13],(24,24));self.assertFalse(summary[-1])

    def test_within_sheet_case_keeps_only_informative_assignments(self):
        data=[dict(query_page=p,prose_page=q,query_sheet=s,prose_sheet=t,expected_fraction_found=float(p==q)) for p,s in [('a','1'),('b','1'),('c','2')] for q,t in [('a','1'),('b','1'),('c','2')]]
        _,result=within(data);self.assertEqual((result['eligible_sheets'],result['panels'],result['excess_pp'],result['assignments_at_least_observed'],result['assignments']),(1,2,100.,1,2))
        _,result=within([r for r in data if r['query_page']==r['prose_page']=='c']);self.assertEqual(result['status'],'no_multipanel_sheets')

    def test_many_views_of_one_sheet_do_not_supply_replication(self):
        p=pages();p[-1]['sheet']=p[0]['sheet'];self.assertIsNone(analyze(p,'ZL',2))

    def test_other_sheet_twice_the_number_of_panels_gets_equal_sheet_weight(self):
        p=pages();p[1]['bags']['ZL']=Counter('aaaa');p.append(dict(page='f1b',sheet='1',labels={'a'},bags={'ZL':Counter('aaaa')}));_,details,*_=analyze(p,'ZL',2);r=next(r for r in details if r['page']=='f0');self.assertAlmostEqual(r['other'],1/3)
