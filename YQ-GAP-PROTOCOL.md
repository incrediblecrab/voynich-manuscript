# Is the space at `y.q` physically narrower? An ink-gap test of word division

Registered December 1, 2026, 12:36 a.m., before any gap was measured. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** The [junction test](YQ-MECHANISM-PROTOCOL.md#result) found the `-y` | `q-` association confined to same-line neighbors and strongest at spaces ZL marks uncertain, which supports a word-division explanation. If many `y.q` "spaces" are really joins inside a longer unit, the ink gap there should be narrower than at other confident spaces. Letter shapes alone change gaps (`y` has a tail; `q` has a leftward stroke), so the test uses a 2×2 design and looks for an interaction.

**Data.** Ryan Allen's glyph map (November 22, 2026; CC BY 4.0): traced ink bounding boxes per word (`ink_x0`, `ink_x1`) and word-box heights. A locus is used only if its Allen word readings equal, in order, the clean tokens of the same ZL locus parsed with [scripts/yq_mechanism.py](scripts/yq_mechanism.py)'s `parse`. That guarantees word *i* is the same word in both. Paragraph text outside the lockbox; both words of a junction clean; certain-space junctions for the main test.

**Gap.** (`ink_x0` of the right word − `ink_x1` of the left word) ÷ the mean word-box height of the two words.

**Primary statistic.** Among certain-space junctions in Currier B, the interaction in mean gap: (y→q − y→other) − (other→q − other→other). 95% interval from 1,000 page bootstraps. Secondary: the same in Currier A; and the median version.

**Positive control, read first.** Uncertain spaces must be narrower than certain spaces (mean gap difference with an interval excluding 0, any letters), as [Rozanova and Temerev](https://arxiv.org/abs/2608.17096) found with word boxes. If this fails, the ink boxes are too noisy and no conclusion is drawn.

**Decision.** Word division is supported if the Currier B interaction is negative with an interval excluding 0. It is contradicted if the interval excludes 0 on the positive side. Otherwise inconclusive at this resolution.

**Implementation change before any gap was seen (12:40 a.m.).** The glyph map splits words only at certain spaces and drawings and keeps uncertain ones inside its words, so word-level ink boxes cannot measure uncertain spaces or the positive control. The first run stopped with an error before printing any gap. All gaps are therefore measured between **letter** ink boxes: the first traced letter of the right word minus the last traced letter of the left word, over the same height. A locus is used when the glyph map's words equal the ZL tokens rejoined at uncertain spaces.

**Limits.** Most glyph-map placements are unchecked machine work. Ink boxes include tails and flourishes, so gaps can be negative. A narrower gap fits word division but also any habit of writing `q` close after `y`.

## Result

Run December 1, 2026, 12:41 a.m. with [scripts/yq_gap.py](scripts/yq_gap.py). 1,651 of 3,020 non-lockbox paragraph loci matched the glyph map exactly; they give 12,073 clean junctions. Gaps are in units of word height.

**Positive control passes.** Uncertain spaces are narrower than certain ones by 0.276 (95% interval 0.266–0.288) in Currier B (776 uncertain, 8,854 certain) and 0.252 (0.231–0.277) in Currier A. The letter ink boxes resolve spacing well.

| Currier B, certain spaces | Junctions | Mean gap |
|---|---:|---:|
| `y` → `q` | 1,355 | 0.358 |
| `y` → other | 2,572 | 0.422 |
| other → `q` | 458 | 0.360 |
| other → other | 4,469 | 0.389 |

**Interaction:** −0.035 (95% interval −0.055 to −0.014); with medians −0.033 (−0.060 to −0.012). Under the registered rule, **word division is supported in Currier B**: the space at `y.q` is narrower than the shapes of `y` and `q` predict. In Currier A the interaction is −0.009 (−0.061 to 0.031), inconclusive with 112 `y.q` junctions. [Values](data/index/yq-gap.csv).

**Related prior work (found December 1).** quimqu ([voynich.ninja thread 6265](https://www.voynich.ninja/thread-6265.html), November 3, 2026) measured gap sizes on the scans and reports `q` after a word-edge "clash" in 82% of close junctions against 34% of wide ones. That is a gap-size effect on `q` in general, consistent with the correction below.

**Correction, added after review.** The interaction is negative mainly because `y`→other gaps are wide (0.422), not because `y`→`q` gaps are unusually narrow. Other→`q` gaps (0.360) are as narrow as `y`→`q` gaps (0.358). Words beginning with `q` sit closer to whatever precedes them; a `y` before them merely loses its usual extra space. That fits `q`'s leftward stroke, or a habit of starting `q`-words close to the previous word, as well as it fits hidden joins at `y`. Combined with the [junction shares](YQ-MECHANISM-PROTOCOL.md#result), which show `y.q` under-represented among uncertain spaces, the evidence for word division is weak.

**How much it can explain.** The narrowing is about one eighth of the difference between uncertain and certain spaces (0.035 against 0.276). Even if it came entirely from a minority of `y.q` junctions that are really joins inside a word, written with uncertain-sized gaps, that minority would be roughly 13% of them. Removing 13% of Currier B's certain-space `y.q` pairs would lower R from 4.07 to about 3.7. Word division therefore explains part of the `-y` | `q-` association: the part that ZL already marks as uncertain and a small slice of the confident spaces. It does not explain the bulk, which sits at ordinary, full-width spaces between neighbors on the same line and stops at the line's end.

**Independent replication (December 1, 2026, 1:05 a.m.).** A separate Claude agent reimplemented this test from the protocol text alone, without seeing this repository's code or results, and ran it on the same inputs. On 1,669 matched loci it found an interaction of −0.033 (−0.055 to −0.012), the positive control at −0.276, and, independently, that `y`→`q` gaps (0.359) are no narrower than other→`q` gaps (0.360). Its code and outputs were kept outside the repository; the numbers above were checked against its output files.
