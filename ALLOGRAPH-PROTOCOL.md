# Do ink shapes of one EVA letter depend on its position?

Registered November 30, 2026, before any glyph image was analyzed. Part of the [November 30 run](RUN-2026-11-30.md).

**Medieval premise.** Scribes of the period wrote positional variants of the same letter: long and round *s*, *r* rotunda after a bowl, final *-m* and *-s* with closing strokes. Transliteration alphabets such as EVA record one symbol per shape class and may merge variants that the scribe kept apart. If shape within one EVA letter depends on position in the word, either the alphabet merges distinct signs or the scribe had positional habits; both matter for every statistic computed from EVA. A [literature check](RUN-2026-11-30.md) found per-glyph maps and hand-classification studies, but no image-based test of positional variation within a letter.

**Data.** [Ryan Allen's Voynich glyph map](https://ryanallen.com/voynich/glyph-map.html) (CC BY 4.0; credit "Ryan Allen, Voynich glyph map, ryanallen.com/voynich"), release of November 22, 2026: per-letter boxes and traced pixel masks tied to ZL 3b. Most letters were placed by machine and are unchecked. Pages outside the [lockbox](data/index/lockbox-2026-11-30.csv) only. The download is cached locally and not redistributed.

**Shape features.** Each letter's traced mask, cropped to its box, scaled by the height of its word box and padded to 32×32, plus mask width and ink count in word-height units. PCA to 20 components fitted on training sheets only.

**Primary test.** For each EVA letter with at least 300 word-final and 300 word-medial instances: logistic regression predicting final versus medial from shape, leave-one-sheet-out cross-validation, AUC. Null: 200 permutations of position labels **within page**, rerunning the whole cross-validation. Separately in Currier A and B pages. Secondary: initial versus medial, and line-final word versus other final positions.

**Calibration.** Resolution check: the same pipeline must separate EVA `a` from `o`, which differ by one stroke, with AUC ≥ 0.85. Placement check: before any position result is read, a visual audit of 30 hash-chosen letters per tested class (half final, half medial) on rendered SVG overlays, recording whether the mask covers exactly that letter. A class whose audit falls below 25/30 is excluded.

**Pass gate per letter.** AUC ≥ 0.65 and above every permuted value (p < 0.005), in A and in B separately. A letter passing in only one is reported as unreplicated.

**Interpretation limits.** A word-final shape can differ because the pen lifts before a space rather than joining the next letter; that is a writing habit, not a different letter. Mean shape images for final and medial instances will be shown so readers can see which strokes differ. Machine placement errors correlated with position could mimic an effect; the audit and the owner-checked subset (as a sensitivity analysis) address this only partly.

## Result

Run December 1, 2026, 12:05 a.m. with [scripts/allograph.py](scripts/allograph.py), drafted by a Copilot worker from a fixed brief, reviewed against this protocol and run locally. One fix was needed before it ran: 1,259 letters with missing box geometry are now excluded and counted in the log. 108,035 letters on 139 non-lockbox pages (26,575 Currier A, 81,460 B) entered the analysis. 200 within-page permutations per test.

**Placement audit (read before any result).** Each tested class was judged on rendered overlays of its 30 hash-chosen letters: does the traced mask cover that letter? a 28/30, d 29, k 27, l 28, o 30, r 29, s 28, t 30, y 28. These nine classes passed the 25/30 bar. `c` scored 14/17: only 17 instances could be sampled, so it could not meet the bar as registered and its results stand unaudited. Failures were mostly masks missing from the word crop. **The audit sampled only final and medial letters, as registered; no word-initial letter was audited, so the initial-versus-medial effects below rest on unaudited initial placements.** The judgments are visual, from 120-pixel tiles, by one non-specialist reviewer. **Calibration:** `a` versus `o` separated at AUC 0.967 (A) and 0.945 (B), above the 0.85 requirement.

**Primary test: the gate is not met for any letter.** No letter in Currier A reached 300 word-final and 300 word-medial instances, so no primary test could run in A and nothing could replicate.

| Currier B letter | Final / medial | AUC | Largest of 200 permuted AUCs | Passes the B half of the gate |
|---|---:|---:|---:|---|
| `s` | 307 / 646 | 0.902 | 0.616 | yes, but see below |
| `r` | 2,069 / 707 | 0.672 | 0.554 | yes |
| `l` | 2,114 / 1,506 | 0.616 | 0.532 | no (AUC below 0.65) |

The `s` result is a known EVA convention, not a discovery. In EVA, the plume over a `c` that makes `sh` is transcribed as `s`, so most "medial s" are that plume, while a word-final `s` is the free-standing sign. The mean images show exactly this. It shows the method can detect a real case where one EVA letter covers two pen forms. Final `r` is on average a slightly larger, fuller form than medial `r`, which may simply reflect the pen ending a word rather than joining the next sign.

**Secondary tests (exploratory, no gate).** Word-initial and word-medial forms differ for several letters in **both** Currier A and B: `d` (AUC 0.79 A, 0.82 B), `c` (0.70, 0.76), `o` (0.62, 0.67); also `a`, `k`, `l`, `s`, `t` in B (0.66–0.73). Every one exceeds all 200 permuted values. A sign that starts a word has no incoming joining stroke, and EVA `c` inside a word is usually half of the `ch` bench. Both are ordinary reasons for shape to depend on position, so these effects say the ink carries positional information that EVA does not record, not that EVA hides extra letters. The final `y` of a line's last word differs only marginally from other final `y` (AUC 0.545 A, 0.547 B).

**Reading.** Positional form variation exists in the ink and is of the size medieval scribes produce with joining strokes and initial forms. Nothing here passes the registered replication gate, and the one strong effect is an EVA convention. Repeating the primary test in Currier A needs more A pages traced, or a lower count threshold registered in advance. [Results](experiments/allograph/out/results.csv) · [Run log](experiments/allograph/out/run.log) · [Mean shapes](experiments/allograph/out/mean_shapes/) · [Audit sample](experiments/allograph/out/audit.csv). Glyph data: Ryan Allen, Voynich glyph map, ryanallen.com/voynich (CC BY 4.0), not redistributed here.
