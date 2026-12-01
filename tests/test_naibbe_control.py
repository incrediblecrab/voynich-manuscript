"""Independent forward encodings for small tables, plus cases where dropping a space remains syntactically valid."""

import itertools
import unittest
from collections import defaultdict
from naibbe_control import Codebook, align, classify


def entries():
    return [dict(code=k,glyphs=v) for k,v in [('unigram_one_a','o'),('unigram_two_a','o'),('unigram_one_b','oo'),('prefix_one_a','p'),('prefix_two_c','p'),('prefix_one_d','pq'),('suffix_one_b','q'),('suffix_two_f','qr'),('suffix_one_e','r')]]


class HistoricalCipherControls(unittest.TestCase):
    def test_reverse_matches_full_forward_dictionary_and_pairs(self):
        rows=entries();book=Codebook(rows);forward=defaultdict(set)
        for r in rows:
            if r['code'].startswith('unigram_'):forward[r['glyphs']].add(r['code'][-1])
        uni=set(forward)
        for a,b in itertools.product(rows,repeat=2):
            v=a['glyphs']+b['glyphs']
            if a['code'].startswith('prefix_') and b['code'].startswith('suffix_') and v not in uni:forward[v].add(a['code'][-1]+b['code'][-1])
        pairs=defaultdict(set,{k:set(v) for k,v in forward.items()})
        for (x,a),(y,b) in itertools.product(forward.items(),repeat=2):pairs[x+y].update(m+n for m in a for n in b)
        for k in set(forward)|set(pairs)|{'zzz','r','pppppp'}:
            self.assertEqual(book.atomic(k),forward.get(k,set()));self.assertEqual(book.at_most_two(k),pairs.get(k,set()))
        self.assertEqual(book.atomic('o'),{'a'});self.assertEqual(book.atomic('oo'),{'b'});self.assertEqual(book.at_most_two('oo'),{'b','aa'});self.assertGreater(len(book.atomic('pqr')),1)

    def test_both_pieces_can_be_generated_words_not_component_strings(self):
        book=Codebook([dict(code='prefix_alpha_a',glyphs='pq'),dict(code='suffix_alpha_b',glyphs='rs')]);self.assertEqual(book.at_most_two('pqrspqrs'),{'abab'});self.assertEqual(book.atomic('pqrspqrs'),set())

    def test_deletion_only_alignment(self):
        self.assertEqual(align(['ab','c','d','ef'],['abc','def']),[(0,2),(2,4)]);self.assertEqual(align([],[]),[])
        for raw,shown in [(['ab','c'],['a','bc']),(['a'],['b'])]:
            with self.assertRaises(ValueError):align(raw,shown)

    def test_do_not_count_containment_as_unique_recovery(self):
        for opts,expected in [(set(),'empty'),({'a'},'unique_correct'),({'a','b'},'ambiguous_contains_truth'),({'b'},'wrong_singleton'),({'b','c'},'ambiguous_missing_truth')]:self.assertEqual(classify(opts,'a'),expected)
