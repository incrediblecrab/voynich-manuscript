# Lockbox confirmation: do word-initial ink forms differ from medial ones?

Registered December 1, 2026, 12:30 a.m., before any lockbox glyph was scored. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** In the [positional ink test](ALLOGRAPH-PROTOCOL.md#result), word-initial `c`, `d` and `o` differed in shape from word-medial ones in both Currier A and B (exploratory AUC 0.62–0.82). That was found on the same pages it was measured on. This test fixes the model on the 139 non-lockbox pages and scores it, unchanged, on the [lockbox](data/index/lockbox-2026-11-30.csv): 14 sheets that no test in this run has read.

**Data.** Ryan Allen's glyph map (release of November 22, 2026; CC BY 4.0), same filters and features as [scripts/allograph.py](scripts/allograph.py). Lockbox counts available (initial / medial): `c` 817/554 (A), 449/474 (B); `d` 548/399, 239/915; `o` 699/1,944, 873/1,080, on 8 A and 5 B sheets. Counts only; no shapes were examined.

**Model.** For each letter and Currier class: standardize, PCA(20) and logistic regression (C = 1, balanced classes), fitted on **all** non-lockbox instances (initial vs medial). Then score the lockbox instances of the same letter and class.

**Statistic.** Lockbox AUC. Null: 1,000 permutations of the lockbox labels within page, model fixed. Three letters × two classes = six tests.

**Gate.** A letter is confirmed if its lockbox AUC is ≥ 0.65 with permutation p ≤ 0.001 (1 / 1,001, the smallest attainable; Bonferroni over three letters at 0.01 would need p < 0.0033) **in both A and B**.

**Audit first.** Before scores are read: render 30 hash-chosen word-initial instances per letter from lockbox pages (lowest SHA-256 of `word_id:letter`, 15 from A, 15 from B where available) and record per letter whether the mask covers exactly that letter. A letter below 25/30 is excluded.

**Reading fixed now.** Confirmation would establish that the ink carries word-position information EVA does not record, consistent with an initial form or a missing joining stroke. It would not show that EVA merges distinct letters. Failure in the lockbox means the exploratory effect did not generalize across sheets.

## Result

**Confirmed for all three letters in both Currier languages.** Run December 1, 2026, 12:31 a.m. with [scripts/lockbox_ink.py](scripts/lockbox_ink.py). The initial-letter audit was judged before any score was read: `c` 27/30, `d` 29/30, `o` 27/30, all above the bar ([sample](experiments/lockbox-ink/audit_initial.csv)). Failures were masks on the wrong glyph or on a rotated rosette label.

| Currier | Letter | Trained on (initial / medial) | Lockbox (initial / medial) | Lockbox pages | Lockbox AUC | Permutation p |
|---|---|---:|---:|---:|---:|---:|
| A | `c` | 1,538 / 1,168 | 817 / 554 | 34 | 0.710 | 0.001 |
| A | `d` | 844 / 640 | 544 / 399 | 34 | 0.747 | 0.001 |
| A | `o` | 784 / 3,089 | 694 / 1,944 | 34 | 0.654 | 0.001 |
| B | `c` | 2,312 / 2,481 | 449 / 474 | 22 | 0.723 | 0.001 |
| B | `d` | 988 / 4,663 | 239 / 915 | 22 | 0.771 | 0.001 |
| B | `o` | 3,481 / 6,040 | 871 / 1,080 | 22 | 0.652 | 0.001 |

p = 0.001 is the smallest value 1,000 permutations can give. `o` clears the 0.65 bar by a margin of 0.002–0.004, so its confirmation is marginal. Lockbox "pages" are page and panel identifiers (foldouts have several). Single-letter words were excluded from both classes.

**Robustness checks, exploratory, added after review** ([scripts/ink_robustness.py](scripts/ink_robustness.py), [values](experiments/lockbox-ink/robustness.csv)). A word-initial letter has a free left edge that the machine segmenter never has to cut, and most masks are unchecked machine work. Two checks address that:

| Currier | Letter | Lockbox AUC, right half of crop only | Person-checked letters (initial / medial) | AUC on person-checked letters |
|---|---|---:|---:|---:|
| A | `c` | 0.709 | 22 / 15 | 0.791 |
| A | `d` | 0.733 | 13 / 16 | 0.914 |
| A | `o` | 0.596 | 12 / 69 | 0.540 |
| B | `c` | 0.722 | 41 / 49 | 0.822 |
| B | `d` | 0.778 | 16 / 103 | 0.794 |
| B | `o` | 0.617 | 101 / 127 | 0.600 |

`c` and `d` survive both checks, though the person-checked samples are small. `o` does not: its narrow lockbox pass is not robust.

**Reading, as fixed in advance, narrowed by the checks.** Word-initial `c` and `d` look systematically different from their word-medial forms; `o` is not established. The model learned this on 139 pages, and for `c` and `d` it holds on sheets it never saw, in both Currier languages. The ink therefore carries word-position information that EVA does not record. The likeliest cause is ordinary: a sign that starts a word has no incoming joining stroke, and EVA `c` inside a word is often half of the `ch` bench. This does not show that EVA merges distinct letters. Glyph data: Ryan Allen, Voynich glyph map, ryanallen.com/voynich (CC BY 4.0). [Results](experiments/lockbox-ink/results.csv).
