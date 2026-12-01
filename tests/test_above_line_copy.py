"""Synthetic and exact controls for the optical, not just ordinal, definition of a neighbor."""

import itertools
import unittest
from collections import Counter
from statistics import mean
from above_line_copy import above_neighbors, compared_lines, expected, line_pairs
from copy_neighbors import distance_class
from gap_join import ViewerWord


def line(words,first,num,y):
    return dict(tokens=words,indices=list(range(first,first+len(words))),boxes=[ViewerWord(t,20*i,y,18,12) for i,t in enumerate(words)],key=str(num),num=num,new=False,end=False,opening='+')


class VerticalTests(unittest.TestCase):
    def test_planted_copies_and_null_average(self):
        u=line(['aaaa','bbbb','cccc','dddd','eeee','ffff'],0,1,5);l=line(['aaax','bbbx','cccx','dddx','eeex','fffx'],6,2,22);hits=list(above_neighbors(u,l,set(range(12)),Counter()));self.assertEqual([(i,j) for i,j,_ in hits],[(i,i) for i in range(6)])
        def delta(text):
            return mean((distance_class(text[i],l['tokens'][j])<=1)-sum(expected(text,i,l['tokens'][j],'same_length')[:2]) for i,j,_ in hits)
        self.assertAlmostEqual(delta(u['tokens']),.5);self.assertAlmostEqual(mean(delta([u['tokens'][0],*p,u['tokens'][-1]]) for p in itertools.permutations(u['tokens'][1:-1])),0.)

    def test_repeated_upper_words_and_held_endpoints(self):
        u=['ee','aa','aa','ba','bbb','ff'];position=1;word='bb'
        allowed=[('ee',*p,'ff') for p in itertools.permutations(u[1:-1]) if list(map(len,p))==list(map(len,u[1:-1]))];v=expected(u,position,word,'same_length');self.assertAlmostEqual(v[1],mean(distance_class(x[position],word)==1 for x in allowed));self.assertTrue(v[2]);self.assertEqual(expected(u,0,'ee','interior'),(1,0,False))

    def test_overlap_tie_break_and_no_substitute(self):
        u=line(['a','b','c','d'],0,1,10);l=line(['a','b','c','d'],4,2,23);u['boxes'][1]=ViewerWord('b',2,10,14,12)
        # Both first upper boxes cover x=9 with exactly equal centers; choose index 0. If rejected, no fallback to index 1.
        self.assertEqual(next(above_neighbors(u,l,set(range(8)),Counter()))[:2],(0,0));self.assertNotIn(0,[j for _,j,_ in above_neighbors(u,l,set(range(1,8)),Counter())]);l['boxes'][0]=ViewerWord('a',1000,23,10,12);self.assertNotIn(0,[j for _,j,_ in above_neighbors(u,l,set(range(8)),Counter())]);

    def test_do_not_bridge_missing_or_new_lines(self):
        a=line(['a','b','c','d'],0,1,10);c=line(['e','f','g','h'],4,3,23);self.assertEqual(list(line_pairs({1:a,3:c})),[]);c['new']=True;self.assertEqual(list(line_pairs({1:a,2:c})),[]);c['new']=False;a['end']=True;self.assertEqual(list(line_pairs({1:a,2:c})),[])

    def test_edition_sensitivity_and_multiple_claims(self):
        r=line(['a','b','c','d'],0,1,0);rec=('f1r','P','a.b.c.d');it={'f1r.1,@P0':rec};ls,t=compared_lines('f1r',it,{},r['boxes'],'agreeing');self.assertFalse(ls);ls,t=compared_lines('f1r',it,{},r['boxes'],'IT_only');self.assertEqual(len(ls),1);dup={**it,'f1r.2,+P0':rec};ls,t=compared_lines('f1r',dup,dup,r['boxes'],'agreeing');self.assertEqual((len(ls),t['unique_sequence']),(0,2))
