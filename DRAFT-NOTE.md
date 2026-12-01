> **Draft for expert review, not posted.** Written December 1, 2026 from this repository's result files by a Copilot worker and edited by Claude; every number was checked against the files cited. It has not been reviewed by a Voynich specialist. Posting anywhere is the repository owner's decision.

# Edge-glyph coupling in Currier A and B: size and concentration

Currier A’s word-edge coupling falls within the range of medieval manuscripts transcribed as written. Currier B exceeds every eligible CATMuS manuscript after normalization for edge entropy, although English recipe prose reaches the lower end of B’s normalized range. The distinction is concentration: in B, a word ending in `y` followed by a word beginning with `q` accounts for about half the raw mutual information. No recipe text tested matches both the strength of the coupling and its concentration in one junction.

## What is new

The CATMuS comparison retains scribal signs and word division. On draws of 2,000 within-line pairs, shuffle-corrected mutual information between one word’s last unit and the next word’s first was 0.114 bits in ZL Currier A and 0.251 bits in B. Of 109 eligible manuscripts spanning seven languages, 24.8% reached A’s raw value and 1.8% reached B’s. After division by the smaller edge entropy, B exceeded every eligible CATMuS manuscript in all 24 grid cells, on all ten seeds. The raw ranking depended on edition, spacing, and draw size: B failed to exceed the 14th–15th-century maximum in 13 of 18 registered EVA cells.

In the two CATMuS manuscripts that reached B’s raw value, the largest edge pair contributed 5% and 6% of raw mutual information, against 47% for `-y`/`q-` in ZL B. Among 39 eligible CoReMA German recipe manuscripts transcribed as written, raw coupling reached 0.252 bits, but normalized coupling reached only 0.065, and the largest single-pair share was 0.164. The English recipe edition of Harley 4016 reached 0.085 normalized after OCR repairs; its largest pair contributed 13%.

At certain spaces in ZL B, a `q`-initial word was 4.07 times as likely after `-y` as after other endings. Across line breaks the ratio was 1.18 (95% page-bootstrap interval 0.97–1.42); the corresponding ratios in A were 2.00 and 0.87. At uncertain spaces in B the ratio rose to 8.84 because `q` was rare after other endings, not because `-y`/`q-` clustered there. Only 30 of 2,521 same-line `-y`/`q-` pairs (1.2%) occurred at uncertain spaces, versus 8.1% of all same-line junctions. At certain spaces, mean ink gaps before `q` were nearly identical after `y` and after other endings (0.358 and 0.360 word heights). Neither result favors hidden joins as the main explanation.

In the ZL comparison by Davis hand, the certain-space ratios in B were 4.72 for hand 2, 3.58 for hand 3, and 2.97 for hand 5; their page-bootstrap intervals overlapped. Hand 3 gave 1.71 in A (junction-level 95% interval 1.18–2.49), compared with 2.13 for hand 1 in A and 3.58 for hand 3's own B pages. By the registered criterion, the junction’s strength followed Currier variety rather than hand.

The junction is close to a general rule rather than a set of phrases: the ten most frequent word pairs carry 5.8% of `-y`/`q-` junctions, and the ratio exceeds 2 in nine of ten ending and opening families. It reaches only the next word (ratio 0.96 for the word after next) and strengthens toward the right margin (3.8 in the first third of a line's junctions, 5.5 in the last third). In a generator that reproduces only the top-ranked edge cells, the coarsened `y`/`q` table alone yields 32% of B's normalized coupling, against 7% for the best single cell of Harley 4016. Reaching 90% of B's value still takes about 20 cells, so B is one strong junction over a diffuse background, not a single rule.

## What is not new

[Currier (1976)](https://www.voynich.nu/extra/curr_main.html) described the preference for `-y` before `qo-`, chiefly in B and strongest in quire 13. [Smith & Ponzi (2019)](https://doi.org/10.1080/01611194.2019.1596998) counted `y.q` at 177% of expectation and proposed mutation or elision. [Rozanova & Temerev (2026)](https://arxiv.org/abs/2608.17096) reported that `y` followed by `q` accounts for nearly half the coupling. [Zhang & Sheng (2026)](https://arxiv.org/abs/2610.34499) found that the overall edge-glyph link stops at line breaks in ZL but persists in their plaintext controls at 0.68 to 1.30 times its within-line strength. [Schwartz (2026)](https://bootloops.ai/voynich.pdf) reported per-scribe coupling of 0.122 and 0.215 bits and found recipe collections and a catalog reaching 0.31 bits.

## Limits

These statistics provide no reading of MS 408. This draft has not undergone human expert review. CATMuS transcription conventions vary; Voynich editions differ in glyph coding and spacing, and IT marks no uncertain spaces. The English recipe editions normalize some forms and expand abbreviations; OCR errors remain. Davis’s hand attributions are disputed, and hand 3’s A sample consists of one leaf, f58r and f58v, with 199 `-y` junctions. A page bootstrap cannot capture uncertainty from that contrast, and content could account for it. The comparisons above incorporate corrections already recorded for the raw ranking, the uncertain-space ratio and ink-gap interpretation, the recipe comparison threshold, and OCR word splits.

## Data and code

Protocols, scripts, and per-text results: <https://github.com/incrediblecrab/voynich-manuscript>.
