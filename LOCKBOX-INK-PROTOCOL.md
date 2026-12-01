# Lockbox confirmation: do word-initial ink forms differ from medial ones?

Registered December 1, 2026, 12:30 a.m., before any lockbox glyph was scored. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** In the [positional ink test](ALLOGRAPH-PROTOCOL.md#result), word-initial `c`, `d` and `o` differed in shape from word-medial ones in both Currier A and B (exploratory AUC 0.62–0.82). That was found on the same pages it was measured on. This test fixes the model on the 139 non-lockbox pages and scores it, unchanged, on the [lockbox](data/index/lockbox-2026-11-30.csv): 14 sheets that no test in this run has read.

**Data.** Ryan Allen's glyph map (release of November 22, 2026; CC BY 4.0), same filters and features as [scripts/allograph.py](scripts/allograph.py). Lockbox counts available (initial / medial): `c` 817/554 (A), 449/474 (B); `d` 548/399, 239/915; `o` 699/1,944, 873/1,080, on 8 A and 5 B sheets. Counts only; no shapes were examined.

**Model.** For each letter and Currier class: standardize, PCA(20) and logistic regression (C = 1, balanced classes), fitted on **all** non-lockbox instances (initial vs medial). Then score the lockbox instances of the same letter and class.

**Statistic.** Lockbox AUC. Null: 1,000 permutations of the lockbox labels within page, model fixed. Three letters × two classes = six tests.

**Gate.** A letter is confirmed if its lockbox AUC is ≥ 0.65 with permutation p ≤ 0.001 (1 / 1,001, the smallest attainable; Bonferroni over three letters at 0.01 would need p < 0.0033) **in both A and B**.

**Audit first.** Before scores are read: render 30 hash-chosen word-initial instances per letter from lockbox pages (lowest SHA-256 of `word_id:letter`, 15 from A, 15 from B where available) and record per letter whether the mask covers exactly that letter. A letter below 25/30 is excluded.

**Reading fixed now.** Confirmation would establish that the ink carries word-position information EVA does not record, consistent with an initial form or a missing joining stroke. It would not show that EVA merges distinct letters. Failure in the lockbox means the exploratory effect did not generalize across sheets.
