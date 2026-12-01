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

## Result

Run December 1, 2026, 12:33 a.m. with [scripts/yq_mechanism.py](scripts/yq_mechanism.py). R is the enrichment of `q`-initial next words after `-y` relative to after any other ending; intervals come from 1,000 page bootstraps.

| Currier B junction | Pairs | `y`→`q` | R | 95% interval |
|---|---:|---:|---:|---|
| Same line, certain space | 15,001 | 2,491 | 4.07 | 3.59–4.63 |
| Same line, uncertain space | 1,317 | 30 | 8.84 | 5.34–17.99 |
| Across a drawing interruption | 165 | 7 | 1.13 | 0.29–2.32 |
| Across a line break | 1,591 | 116 | 1.18 | 0.97–1.42 |
| Across a paragraph break | 314 | 5 | 1.37 | 0.29–6.47 |

In Currier A, R is 2.00 (1.68–2.39) at certain spaces and 0.87 (0.58–1.30) across line breaks; the other junction types are too small to read. [All counts](data/index/yq-junctions.csv).

**Decisions, as registered.**
- **H1 (word division) is supported.** R at uncertain spaces exceeds R at certain spaces with non-overlapping intervals, and R across drawing interruptions and line breaks is compatible with 1. The rejection rule (certain at least 80% of uncertain) is not met: 46%.
- **H2 (a rule between neighboring words) is not supported.** R across a drawing interruption is 1.13 with an interval that includes 1. That sample is small: 165 junctions, 7 of them `y`→`q`. The test could miss an effect smaller than about 2.3×.
- **H3 (`q` as a conditioned variant of `o`-words) is rejected.** Over the 21 stems with at least 20 tokens of both forms, the share of next words that are `qoX` or `oX` is 30.1% after `-y` against 17.0% after other endings, a ratio of 1.77 (rejection threshold 1.5). The `o`-forms are depleted after `-y` (8.7% against 12.5%), but far less than the `qo`-forms are enriched (21.4% against 4.5%). [Stem table](data/index/yq-complement.csv).

**Correction, added December 1, 2026 after review: the H1 rule measured the wrong thing.** R is a ratio of two conditional rates. At uncertain spaces it rises because `q`-initial words are rare after *every* ending there: 1.4% after non-`y` endings against 8.7% at certain spaces. It does not rise because `y.q` pairs gather at uncertain spaces. They do the opposite: only 30 of the 2,521 same-line `y`→`q` pairs (1.2%) sit at uncertain spaces, which make up 8.1% of all same-line junctions. `y`→`q` is 2.3% of uncertain junctions against 16.6% of certain ones. If many `y.q` "spaces" were hidden joins, `y.q` would be over-represented among the spaces transcribers doubted; it is under-represented about sevenfold. H1 passed its registered rule, but these shares count against it.

**Reading.** The `-y` | `q-` association exists only between neighbors written on the same line with nothing drawn between them, and the transcribers rarely doubted the space between them. It does not continue from the end of one line to the start of the next, in either Currier language. [Zhang and Sheng (2026)](https://arxiv.org/abs/2610.34499), §4.5, already found that the edge-glyph link as a whole ends at the line break in ZL, while in each of their plaintext controls it carries on into the next line at 0.68 to 1.30 times its in-line strength. The `y`→`q` junction behaves the same way. What this test adds is the breakdown by junction type, and the finding that the `qo`/`o` alternation is not a simple conditioned variant. The evidence favors a habit tied to writing a line over a grammatical rule between words that would carry across line breaks. Given the shares above, hidden word joins are an unlikely main cause.

**What would settle it.** Measure the physical gap at `y.q` junctions against other certain spaces in the image, using the [word boxes](data/atlas/words.csv.gz) or Ryan Allen's glyph map. H1 predicts narrower gaps at `y.q`.

**Independent replication (December 1, 2026, 1:05 a.m.).** A separate Claude agent reimplemented this test from the protocol text alone, without seeing this repository's code or results, and ran it on the same inputs. It found R = 4.07 (certain), 8.84 (uncertain), 1.13 (drawing) and 1.20 (line break, interval 0.99–1.45) in Currier B, and a combined `qoX` + `oX` share after `-y` 1.85 times that elsewhere (22 stems, counted over all Currier B tokens). Its decisions match: H1 passes its rule, H2 is not supported, H3 is rejected. It noted that the line-break interval's lower bound (0.993) makes that H1 condition borderline. Its code and outputs were kept outside the repository; the numbers above were checked against its output files.
