# How is the `-y` | `q-` rule produced? Spelling and space, ink, and position

Registered December 1, 2026, 1:30 p.m., before any statistic below was computed. Part of the [November 30 run](RUN-2026-11-30.md), fourth session. Currier B unless stated; ZL; paragraph text outside the lockbox.

## A. Is spelling chosen to fit the line?

**Premise.** The junction [strengthens toward the right margin](JUNCTION-ANATOMY-PROTOCOL.md#result). Scribes of the period fitted lines by abbreviating near the margin. If MS 408's variant spellings (`e`/`ee`, `ain`/`aiin`) are interchangeable, a writer could also fit lines by choosing among them. That would bear on whether the variants carry information.

**Variants.** Skeleton = token with every run of `e` collapsed to one `e` and every run of `i` to one `i`. E-family: tokens with an `e`; long if the longest `e` run is ≥ 2. I-family: tokens containing `ai` followed by `n` or `r` after the `i` run; long if that `i` run is ≥ 2. Only skeletons with at least 10 short and 10 long tokens enter.

**Space.** From Ryan Allen's glyph map, matched to ZL loci as in the [ink-gap test](YQ-GAP-PROTOCOL.md): remaining space = (right ink edge of the line's last word − right ink edge of this word) ÷ word-box height. Line-final words are excluded, since line ends have their own forms. Tertiles of remaining space over all eligible tokens.

**Statistic and decision.** P(long) per tertile, per family, with 97.5% page-bootstrap intervals (Bonferroni over two families). **Spelling tracks space** if, in either family, P(long) in the least-space tertile is below P(long) in the most-space tertile with non-overlapping intervals. Secondary: the same with remaining space counted in EVA letters instead of pixels (no image needed). **Planted check before real values:** relabel long/short at random with P(long) rising linearly from 0.3 to 0.6 across tertiles; the rule must detect it in ≥ 9 of 10 runs and report no effect in ≥ 9 of 10 runs with labels shuffled within skeleton.

## B. Is the junction visible in the ink?

**Premise.** If `y` and a following `q` were written as one movement, word-final `y` before `q` (and word-initial `q` after `y`) may differ in shape from other cases.

**Data and method.** As in the [positional ink test](ALLOGRAPH-PROTOCOL.md) (glyph-map masks, height-scaled 32×32 crops, PCA(20), logistic regression, leave-one-sheet-out AUC, 200 within-page label permutations). Tests: (1) word-final `y` followed on the same line by a `q`-word vs followed by another word; (2) word-initial `q` preceded by a `-y` word vs by another word. Currier B (primary) and A.

**Decision.** **Junction visible in the ink** if a test reaches AUC ≥ 0.60 with permutation p ≤ 0.01 in Currier B. The calibration (`a` vs `o`, AUC ≥ 0.85) must pass first.

## C. Does the rule change within the paragraph or the page?

**Statistic.** R (as in the [junction test](YQ-MECHANISM-PROTOCOL.md)) for junctions on the first line of a paragraph, its last line, and lines in between; and for the top half and bottom half of a page (by line number relative to the page's line count). 1,000-page-bootstrap 95% intervals.

**Decision.** **Position-dependent** if any two categories have non-overlapping intervals. Planted check before real values: halving the junction on one category's lines must be detected in ≥ 9 of 10 runs.
