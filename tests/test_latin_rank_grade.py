"""Fixtures only; test scoring and the seal before the independent predictor returns."""

import tempfile
import unittest
from pathlib import Path
from latin_rank_grade import METHODS,class_name,evaluate,sealed_inputs
from make_latin_lattice import first_printed


class BlindGradeTests(unittest.TestCase):
    def test_default_preserves_printed_order_and_nested_alternatives(self):
        self.assertEqual(first_printed('(zq|ax)'),'zq');self.assertEqual(first_printed('((z|a) (bc|a)*|x qq)'),'zbc');self.assertEqual(first_printed('[?]'),'[?]')

    def test_seal_rejected_without_opening_a_reference(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad';p.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'hash differs'):sealed_inputs(p,'0'*64)

    def test_primary_not_mixed_with_singletons_and_length_changes(self):
        self.assertEqual(class_name(set()),'empty');self.assertEqual(class_name({'a','ab'}),'ambiguous_variable_length')
        lattice={};gold={};pred={}
        for i in range(101):
            k=1,i+1;options='a|b' if i<100 else 'aa';lattice[k]={'displayed':'qq','candidates':options};truth='a' if i<100 else 'c';gold[k]=('qq',truth,None,1);pred[k]={m+'_choice': ('aa' if i==100 else 'a' if m=='forward' or i<95 else 'b') for m in METHODS}
        rows,details,criteria=evaluate(lattice,pred,gold);self.assertEqual(len(details),101);self.assertTrue(all(criteria.values()));res=next(r for r in rows if r[:3]==('aligned','all','forward'));self.assertEqual(res[3:8],(101,1,100,1,100));self.assertFalse(any(r[0]=='rotated' for r in rows));pred[(1,100)]['forward_choice']='b';_,_,c=evaluate(lattice,pred,gold);self.assertFalse(all(c.values()))
