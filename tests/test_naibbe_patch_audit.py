"""Printed alternatives can be nested: the preferred split is not a guarantee of correct letters."""

import unittest
from check_naibbe_patch import readings


class PublishedOutputTests(unittest.TestCase):
    def test_read_nonrecursive_nested_alternatives(self):
        r,s=readings('((a|b) (cd|e)*|x yz)');self.assertEqual(r,{'acd','ae','bcd','be','xyz'});self.assertEqual(s,{'acd','ae','bcd','be'})

    def test_do_not_collapse_unknown_to_empty_latin(self):
        self.assertEqual(readings('[?]'),(set(),set()));self.assertEqual(readings('ab'),({'ab'},set()));self.assertEqual(readings('(ed mq*|l er)'),({'edmq','ler'},{'edmq'}))
        for bad in ('(a|b','()','([?]|e)','a||b'):
            with self.assertRaises(ValueError):readings(bad)
