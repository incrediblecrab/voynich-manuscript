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

## Results

**Prior work (literature check returned during this session).** Feaster ([2021](https://griffonagedotcom.wordpress.com/2021/08/18/rightward-and-downward-in-the-voynich-manuscript/)) found `aiiin` further right in its line on average than `aiin` or `ain` (0.586 against 0.487 and 0.489), counting position by word order. Part A measures the physical space left in the line instead. Feaster ([forum, 2022](https://www.voynich.ninja/thread-3640-post-53237.html)) binned `y.q` by line and paragraph position, overlapping part C. A forum analysis by quimqu ([thread 6265](https://www.voynich.ninja/thread-6265.html), November 2026) reports `q` after a word-edge "clash" 82% of the time when the words sit close and 34% when the space is wide, which bears on the [ink-gap test](YQ-GAP-PROTOCOL.md#result). No prior study of the ink at the junction (part B) was found.

### A. Spelling and space: not detected

Run December 1, 2026, 1:32 p.m. with [scripts/justify.py](scripts/justify.py), drafted by a Copilot worker and read in full here before it ran. Planted check, run first: the planted rise was detected in 10 of 10 runs, and shuffled labels in 0 of 10. [Values](data/index/justify.csv).

| Family | Remaining space (pixels) | Least | Middle | Most |
|---|---|---:|---:|---:|
| `e`/`ee` (1,462 tokens) | P(long) | 0.459 (0.383–0.531) | 0.472 | 0.489 (0.415–0.558) |
| `ain`/`aiin` (992 tokens) | P(long) | 0.628 (0.499–0.735) | 0.619 | 0.697 (0.573–0.804) |

Counting remaining space in EVA letters instead (all Currier B lines, 3,092 and 1,843 tokens) gives the same picture: `e`/`ee` 0.420 → 0.496, `ain`/`aiin` 0.578 → 0.655, with overlapping intervals.

**Decision: spelling tracks space not detected.** Long variants are slightly more common where more of the line remains, the direction the hypothesis predicts. The differences (0.03–0.08) are far smaller than the planted effect (0.30 → 0.60) and inside the uncertainty. A small effect cannot be excluded. The data do not show the writer fitting lines by choosing `ee` or `aiin`. Feaster's finding that `aiiin` sits further right than `aiin` concerns the rarer triple form and word order, not this comparison.

### B. Ink at the junction: below the registered bar

Run December 1, 2026, 1:35 p.m. with [scripts/junction_ink.py](scripts/junction_ink.py), drafted by a Copilot worker and read in full here before it ran. Calibration passed (`a` vs `o`: 0.945 in B, 0.967 in A). The glyph map's "next word" can fall across a drawing interruption; that small contamination is not removed. [Values](experiments/junction-ink/results.csv) · [mean shapes](experiments/junction-ink/mean_shapes/).

| Test | Currier | Positive / negative | AUC | Largest of 200 permuted | p |
|---|---|---:|---:|---:|---:|
| word-final `y` before a `q`-word | B | 1,936 / 3,560 | **0.552** | 0.535 | 0.005 |
| word-initial `q` after a `-y` word | B | 1,936 / 598 | 0.499 | 0.571 | 0.86 |
| word-final `y` before a `q`-word | A | 177 / 1,120 | 0.479 | 0.565 | 0.74 |
| word-initial `q` after a `-y` word | A | 177 / 187 | 0.548 | 0.601 | 0.18 |

**Decision: not visible by the registered rule** (AUC ≥ 0.60 needed). In Currier B, a `y` that ends a word before a `q`-word differs slightly but reliably in shape from other word-final `y`: AUC 0.55, above every permuted value. The `q` that follows looks like any other `q`. A small difference in how `y` is finished before `q` fits a pen movement anticipating the next word. It is too weak to call the pair a ligature.

### C. Position within the paragraph and the page: not position-dependent

Run December 1, 2026, 1:26 p.m. with [scripts/junction_position.py](scripts/junction_position.py). Planted check, run first: halving the junction on first lines was detected in 10 of 10 runs. [Values](data/index/junction-position.csv).

| Lines | Junctions | R | 95% interval |
|---|---:|---:|---|
| first line of a paragraph | 3,127 | 3.23 | 2.75–4.03 |
| middle lines | 9,938 | 4.40 | 3.83–5.07 |
| last line of a paragraph | 1,936 | 3.80 | 3.00–4.93 |
| top half of the page | 8,009 | 3.96 | 3.43–4.65 |
| bottom half of the page | 6,992 | 4.17 | 3.51–4.91 |

All intervals overlap. The rule does not change between a paragraph's first and last lines or between the top and bottom of a page, though first lines lean lower. Within a line, by contrast, it [rises toward the right margin](JUNCTION-ANATOMY-PROTOCOL.md#result). The rule depends on position in the line, not on position in the text.
