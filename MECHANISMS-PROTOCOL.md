# Five mechanisms for the `-y` | `q-` rule, each with a refutation test

Registered December 1, 2026, 2:10 p.m., before any statistic below was computed. Part of the [November 30 run](RUN-2026-11-30.md), fourth session. The mechanisms and their refutation tests were proposed by a Copilot pass that read the full ZL transliteration and a summary of the findings; five that can be checked with data already here were selected. Currier B, ZL, paragraph text outside the lockbox; Y = left word ends in `y`, Q = right word begins with `q`; junctions are same-line, certain-space, both words clean.

| # | Mechanism | Statistic | Refuted if |
|---|---|---|---|
| M1 | **Sandhi insertion:** after `-y`, a `q` is prefixed to the same stem (`okedy` → `qokedy`). | For every `o`-initial string X attested both as X and as qX after some junction: Mantel–Haenszel common odds ratio of choosing qX over X after Y versus after non-Y, with a 95% page-bootstrap interval. | OR ≤ 1, or interval includes 1 |
| M2 | **Cipher sign rotation:** a clerk alternates `qok`-/`qot`- homophones after `y`. | For each page and exact remainder X, the ordered sequence of `qokX`/`qotX` choices after Y; count switches; compare with 10,000 within-sequence shuffles. | observed switches not above the shuffles' 95th percentile |
| M3 | **Fixed two-group code entries:** recurrent word pairs written together. | Share of Y.Q junctions whose exact (left, right) pair also occurs on another folio; null: shuffle right words among Y.Q slots within page and line third, 1,000 times. | observed share not above the null's 95th percentile |
| M4 | **Copying from the line above:** the writer copies a `…y q…` pair from the previous line. | Share of Y.Q junctions with a Y.Q junction on the preceding line of the same paragraph within summed edit distance ≤ 1 (after stripping the boundary `y` and `q`); null: shuffle whole lines within each paragraph, 1,000 times. | observed share not above the null's 95th percentile |
| M5 | **Pen habit:** a deep `y` tail cues the next `q`. | From Ryan Allen's glyph map: depth of a word-final `y` = (its box bottom − median box bottom of `o` letters on that line) ÷ median `o` height. Difference in mean depth, Q-followed minus not, with a within-page label permutation (10,000). | difference ≤ 0, or not above the permutations' 95th percentile |

**Planted checks before real values.** M2: plant strict alternation in half the sequences; must be detected (p < 0.05) in ≥ 9 of 10 runs. M3, M4: plant 10% exact repeats / line-above copies; must be detected in ≥ 9 of 10. Each null must give p ≥ 0.05 in ≥ 9 of 10 runs when labels are shuffled.

**Reading fixed now.** A mechanism that survives is not thereby established. One that is refuted can be dropped as the main explanation of the rule.
