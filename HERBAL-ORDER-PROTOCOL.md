# Is the herbal alphabetical? A leaf-adjacency test

Registered November 30, 2026, before any page-initial word was tabulated for this purpose. Part of the [November 30 run](RUN-2026-11-30.md).

**Medieval premise.** The most copied herbal of the period, *Circa instans*, and its derivatives such as the *Tractatus de herbis*, arrange one plant per entry in alphabetical order of the Latin name, so consecutive entries usually share an initial letter. If the herbal pages of MS 408 copy such a book, and each page's first word names or begins its entry, the two sides of **one leaf** (`r` then `v`) are consecutive entries whatever later rebinding did to leaf order. Their first words should then share an initial sign far more often than two herbal pages chosen at random. A [literature check](RUN-2026-11-30.md) found no prior test of herbal ordering.

**Data.** ZL, herbal (`H`) pages outside the [lockbox](data/index/lockbox-2026-11-30.csv). The first token of the first paragraph-text locus of each page, after the shared token policy in [scripts/vms_corpus.py](scripts/vms_corpus.py); a page is skipped if that token is unclear. Units: the alignment units `ckh cth cph cfh ch sh` and single EVA letters.

**Statistics.** S1: same first unit. S2: same first unit after skipping one leading gallows (`k t p f` or a benched gallows), because page-initial gallows may be decorative initials; when there is no leading gallows, the first unit. For each, the observed rate among same-leaf r/v pairs, against the rate in all other pairs of eligible herbal pages (exact permutation: 10,000 random pairings of the same pages into the same number of pairs). One-sided p-values; Bonferroni over S1 and S2.

**Positive and negative calibration.** Positive: the order of entries in a printed alphabetical herbal list of 250 headwords (a–z), assigned two per leaf; the same statistic must reach p < 0.001. Negative: a non-alphabetical order of the same list (random), which must not.

**Prediction for an alphabetical herbal.** S1 or S2 same-leaf rate well above the background rate, with p < 0.025 after correction. Anything else is a null result: it argues against a one-to-one alphabetical arrangement of page-initial words, not against a herbal source in general.

**Limits.** First words may be titles, colophons or not names at all; a cipher could disturb initial letters; the r/v pairs are few.

## Result

**Null.** Run December 1, 2026, 12:00 a.m., with [scripts/herbal_order.py](scripts/herbal_order.py); 36 recto–verso leaf pairs of herbal pages outside the lockbox had a clean first token on both sides.

| Statistic | Same-leaf pairs sharing the sign | Expected under random pairing | One-sided p |
|---|---:|---:|---:|
| S1, first sign | 11 / 36 | 10.4 | 0.48 |
| S2, first sign after a leading gallows | 6 / 36 | 8.7 | 0.92 |
| Positive control, alphabetical list, first letter | 115 / 125 | 7.7 | < 0.0001 |
| Negative control, same list shuffled | 10 / 125 | 7.7 | 0.24 |

The test detects alphabetical order easily, and the two sides of one herbal leaf share their opening sign no more often than two random herbal pages. Page-initial words therefore do not run in an alphabetical sequence of the *Circa instans* kind, at least not in any form that keeps the first or second sign. This does not exclude a herbal source arranged differently, a cipher that scrambles initials, or first words that are not plant names.

**Deviation from the protocol.** The positive control used 250 Latin words of at least four letters, sampled from 14th–15th-century CATMuS Latin lines and sorted, not a printed herbal list, because no openly licensed herbal headword list was at hand. Its only role is to show that the statistic detects alphabetical order. [Results](data/index/herbal-order.csv) · [First tokens of every pair](data/index/herbal-order-pages.csv).
