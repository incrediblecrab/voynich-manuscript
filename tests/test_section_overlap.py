"""The unit of replication is a sheet, never several labels or panels on that same sheet."""

import unittest
from section_overlap import compare, study


def row(page,b,section,h='1',r='A'):
    return {'ivtff_page':page,'quire':'15','bifolium_in_quire':b,'davis_hand':h,'currier':r,'illustration':section}


class SectionOverlapTests(unittest.TestCase):
    def test_pseudoreplication_and_planted_crossed_data(self):
        rows=[row('a','1','H'),row('b','1','H'),row('c','2','P'),row('d','2','P')]
        def get(pp):
            g,_=study(pp,{},None);cells,pairs=compare(g);return {(u,x,y):(n,rep) for u,x,y,n,rep,_ in pairs},cells
        pairs,_=get(rows);self.assertEqual(pairs['quire','H','P'],(1,0));self.assertEqual(pairs['sheet','H','P'],(0,0))
        pairs,_=get(rows+[row('e','3','H'),row('f','3','P')]);self.assertEqual(pairs['sheet','H','P'],(1,0));self.assertEqual(pairs['quire','H','P'],(1,1))

    def test_nonillustrated_and_noneligible_remain_distinct(self):
        rows=[row('a','1','H'),row('b','1','T'),row('c','2','P','@'),row('d','2','H','1',''),row('e','2','P')];audit={q['ivtff_page']:{'shared':int(q['ivtff_page']!='e')} for q in rows}
        g,x=study(rows,audit,'shared');self.assertEqual(sum(x.values()),3);cells,_=compare(g);self.assertEqual([(r[7],r[8]) for r in cells if r[0]=='sheet'],[(2,1)])
