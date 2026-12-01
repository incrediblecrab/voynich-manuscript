"""The two ZL tokenizers used on November 30 must agree on clean tokens.

scripts/vms_corpus.py (experiments 1-6) and scripts/yq_mechanism.parse (experiments 7-11)
were written separately. On every ZL locus, the clean [a-z]+ tokens they return must be
identical in order when uncertain spaces count as breaks.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_indexes import EDITIONS, read_edition  # noqa: E402
import vms_corpus  # noqa: E402
from yq_mechanism import parse  # noqa: E402

CLEAN = re.compile(r"[a-z]+")


@unittest.skipUnless((ROOT / "data/ivtff/ZL3b-n.txt").exists(), "ZL transliteration missing")
class TokenizerAgreement(unittest.TestCase):
    def test_clean_tokens_identical_on_every_locus(self):
        _, _, loci = read_edition(EDITIONS["ZL"])
        mismatches = []
        for key, (_, _, payload) in loci.items():
            a = [t["text"] for t in vms_corpus.tokenize(payload)[0] if t["clean"]]
            b = [t for t in parse(payload)[0] if CLEAN.fullmatch(t)]
            if a != b:
                mismatches.append((key, a, b))
        self.assertEqual(mismatches[:5], [], f"{len(mismatches)} loci disagree")


if __name__ == "__main__":
    unittest.main()
