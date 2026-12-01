# Why does `qo-` follow `-y`? Three explanations against each other

Registered December 1, 2026, 12:35 a.m., before any of the counts below were made. Part of the [November 30 run](RUN-2026-11-30.md).

**Background.** In Currier B, a word ending in `y` is followed by a word beginning with `q` far more often than chance (Currier 1976; [Smith and Ponzi 2019](https://doi.org/10.1080/01611194.2019.1596998); [Rozanova and Temerev 2026](https://arxiv.org/abs/2608.17096)). This one junction carries [about half of Currier B's edge-glyph coupling](B-COUPLING-PROTOCOL.md#result). A literature check found the rule described and measured, but its proposed explanations never tested against each other.

**Explanations and what each predicts.**
- **H1, word-division artifact.** Some `y.q` junctions are not word breaks at all; the transcriber saw a space inside a word. Predicts a much larger enrichment at spaces ZL marks uncertain (`,`) than at certain ones (`.`), and none across drawing interruptions or line breaks.
- **H2, a rule between neighboring words** (sandhi, elision, mutation, as Smith and Ponzi suggest, or a scribe's habit of looking at the previous word). Predicts enrichment at certain spaces as large as at uncertain ones, still present across a drawing interruption inside a line, and weaker or absent across a paragraph break.
- **H3, `q` is a conditioned variant of `o`-initial words** (an idea raised on the voynich.ninja forum). If `qoX` is what `oX` becomes after `-y`, then after `-y` the `o`-forms should be depleted as much as the `qo`-forms are enriched, and the combined share of `qoX` + `oX` words after `-y` should be close to its share elsewhere.

**Data.** ZL paragraph lines outside the lockbox, Currier B (primary) and A (secondary). Tokens per [scripts/vms_corpus.py](scripts/vms_corpus.py); only clean tokens count, and a junction is used only when both its words are clean.

**Statistic S1, enrichment by junction type.** R = P(next word starts with `q` | previous ends in `y`) ÷ P(next word starts with `q` | previous ends in anything else), with a 95% interval from 1,000 bootstrap resamples of pages, in five junction types:
1. adjacent in a line, certain space;
2. adjacent in a line, uncertain space (`,`);
3. across a drawing interruption `<->` inside a line;
4. across a line break inside a paragraph (last word of a line, first word of the next);
5. across a paragraph break.

**Statistic S2, complementary distribution.** For every stem X with at least 20 `qoX` tokens and at least 20 `oX` tokens, and in pooled form: the share of `qo`-forms among (`qoX` + `oX`) after `-y` and after other endings, and the share of all next words that are `qoX` or `oX` after `-y` and after other endings.

**Decision rules fixed now.**
- H1 is supported if R at uncertain spaces exceeds R at certain spaces with non-overlapping intervals **and** R across drawing interruptions and line breaks is compatible with 1. H1 is rejected if R at certain spaces is at least 80% of R at uncertain spaces.
- H2 is supported if R at certain spaces and R across drawing interruptions both exceed 1.5 with intervals excluding 1.
- H3 is supported if the pooled (`qoX` + `oX`) share after `-y` is within ±20% (relative) of its share after other endings, while the `qo` share within the pair is much higher after `-y` (ratio ≥ 2). H3 is rejected if the combined share after `-y` is more than 1.5 times its share elsewhere.

**Limits.** These are distributional tests on one transliteration. A positive H2 or H3 says how the rule behaves, not what the signs mean. Junction types 3–5 may be small; their sizes are reported.
