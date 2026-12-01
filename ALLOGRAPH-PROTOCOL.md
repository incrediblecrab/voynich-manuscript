# Do ink shapes of one EVA letter depend on its position?

Registered November 30, 2026, before any glyph image was analyzed. Part of the [November 30 run](RUN-2026-11-30.md).

**Medieval premise.** Scribes of the period wrote positional variants of the same letter: long and round *s*, *r* rotunda after a bowl, final *-m* and *-s* with closing strokes. Transliteration alphabets such as EVA record one symbol per shape class and may merge variants that the scribe kept apart. If shape within one EVA letter depends on position in the word, either the alphabet merges distinct signs or the scribe had positional habits; both matter for every statistic computed from EVA. A [literature check](RUN-2026-11-30.md) found per-glyph maps and hand-classification studies, but no image-based test of positional variation within a letter.

**Data.** [Ryan Allen's Voynich glyph map](https://ryanallen.com/voynich/glyph-map.html) (CC BY 4.0; credit "Ryan Allen, Voynich glyph map, ryanallen.com/voynich"), release of November 22, 2026: per-letter boxes and traced pixel masks tied to ZL 3b. Most letters were placed by machine and are unchecked. Pages outside the [lockbox](data/index/lockbox-2026-11-30.csv) only. The download is cached locally and not redistributed.

**Shape features.** Each letter's traced mask, cropped to its box, scaled by the height of its word box and padded to 32×32, plus mask width and ink count in word-height units. PCA to 20 components fitted on training sheets only.

**Primary test.** For each EVA letter with at least 300 word-final and 300 word-medial instances: logistic regression predicting final versus medial from shape, leave-one-sheet-out cross-validation, AUC. Null: 200 permutations of position labels **within page**, rerunning the whole cross-validation. Separately in Currier A and B pages. Secondary: initial versus medial, and line-final word versus other final positions.

**Calibration.** Resolution check: the same pipeline must separate EVA `a` from `o`, which differ by one stroke, with AUC ≥ 0.85. Placement check: before any position result is read, a visual audit of 30 hash-chosen letters per tested class (half final, half medial) on rendered SVG overlays, recording whether the mask covers exactly that letter. A class whose audit falls below 25/30 is excluded.

**Pass gate per letter.** AUC ≥ 0.65 and above every permuted value (p < 0.005), in A and in B separately. A letter passing in only one is reported as unreplicated.

**Interpretation limits.** A word-final shape can differ because the pen lifts before a space rather than joining the next letter; that is a writing habit, not a different letter. Mean shape images for final and medial instances will be shown so readers can see which strokes differ. Machine placement errors correlated with position could mimic an effect; the audit and the owner-checked subset (as a sensitivity analysis) address this only partly.
