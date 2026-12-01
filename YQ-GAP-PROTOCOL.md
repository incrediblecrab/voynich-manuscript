# Is the space at `y.q` physically narrower? An ink-gap test of word division

Registered December 1, 2026, 12:36 a.m., before any gap was measured. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** The [junction test](YQ-MECHANISM-PROTOCOL.md#result) found the `-y` | `q-` association confined to same-line neighbors and strongest at spaces ZL marks uncertain, which supports a word-division explanation. If many `y.q` "spaces" are really joins inside a longer unit, the ink gap there should be narrower than at other confident spaces. Letter shapes alone change gaps (`y` has a tail; `q` has a leftward stroke), so the test uses a 2×2 design and looks for an interaction.

**Data.** Ryan Allen's glyph map (November 22, 2026; CC BY 4.0): traced ink bounding boxes per word (`ink_x0`, `ink_x1`) and word-box heights. A locus is used only if its Allen word readings equal, in order, the clean tokens of the same ZL locus parsed with [scripts/yq_mechanism.py](scripts/yq_mechanism.py)'s `parse`. That guarantees word *i* is the same word in both. Paragraph text outside the lockbox; both words of a junction clean; certain-space junctions for the main test.

**Gap.** (`ink_x0` of the right word − `ink_x1` of the left word) ÷ the mean word-box height of the two words.

**Primary statistic.** Among certain-space junctions in Currier B, the interaction in mean gap: (y→q − y→other) − (other→q − other→other). 95% interval from 1,000 page bootstraps. Secondary: the same in Currier A; and the median version.

**Positive control, read first.** Uncertain spaces must be narrower than certain spaces (mean gap difference with an interval excluding 0, any letters), as [Rozanova and Temerev](https://arxiv.org/abs/2608.17096) found with word boxes. If this fails, the ink boxes are too noisy and no conclusion is drawn.

**Decision.** Word division is supported if the Currier B interaction is negative with an interval excluding 0. It is contradicted if the interval excludes 0 on the positive side. Otherwise inconclusive at this resolution.

**Limits.** Most glyph-map placements are unchecked machine work. Ink boxes include tails and flourishes, so gaps can be negative. A narrower gap fits word division but also any habit of writing `q` close after `y`.
