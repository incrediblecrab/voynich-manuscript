# What the ink shows at a space one editor marked and another omitted

Where IT marked a space and ZL did not, the photographed gap was usually narrower than a nearby space both editors marked. The reverse disagreement remains **untested**: all 22 ZL-only breaks fell inside single boxes in the viewer used to locate the marks. An apparently symmetric test turned out to observe only one direction. These data describe ink spacing, not which edition has the right words.

## From 110 disputes to 47 measured pairs

| Stage | What survived |
|---|---|
| Two plain-text transliterations, identical EVA letters, different breaks | 110 disputed positions on 103 lines; 88 IT-only, 22 ZL-only |
| Entire line matched to a unique run of complete viewer tokens; a same-line agreed break also available | 88 pairs, all IT-only. No approximate alignments or inferred split inside a box. |
| Set aside quire 4, used during development | 108 candidate offsets remained, including the 22 unlocatable ZL-only positions. |
| Viewer-to-Yale registration and local landmarks | For each role, 29 failed the page registration and one had multiple candidate exposures. One more disputed location lacked local landmarks. That left 55 disputed crops and 56 agreed crops, or 55 complete pairs, outside development. |
| Fixed ink threshold and flanks present in both crops | 47 pairs on 28 physical sheets. Three of the 55 disputed tiles and six of the 56 agreed tiles produced no primary measurement. Failures on the two sides can overlap. |

**Estimate.** Subtract disputed gap from agreed gap within each pair, average within each sheet, then weight sheets equally. The difference was **+10.06 measurement pixels** (1.6 measurement pixels per viewer pixel; not physical units). Twenty-five sheet means were positive and three negative. The descriptive 95% whole-sheet bootstrap interval was **+7.18 to +12.92**; it cannot account for selection, mislocated boxes, or a systematic bias in the estimator. The medians over the 47 individual pairs were 5 pixels at the disputed sites and 16 at the agreed sites. One-sheet-at-a-time omission left the primary difference between +9.47 and +10.77.

| Grayscale threshold offset | Pairs with readings at this setting | Equal-sheet difference, agreed minus disputed | Difference on the same 39 pairs valid at all settings |
|---:|---:|---:|---:|
| −8 | 45 | +10.73 px | +11.08 px |
| 0 (specified primary) | 47 | +10.06 px | +10.33 px |
| +8 | 48 | +9.38 px | +9.76 px |

**What was blind.** The ink estimator received an anonymous, fixed-size window of grayscale Yale pixels, never the transcription, role, or viewer box sizes. Before comparing roles, the coordinator inspected the [first](data/gap-study/plates/plate-01.png) and [second](data/gap-study/plates/plate-02.png) shuffled plates. Of 24 windows, 18 showed a plausible central juncture and six were uncertain; no case was dropped on the basis of that review. The [review notes](data/gap-study/blind-review.csv) include low contrast and interference from the line below. This was an unlabelled technical inspection by a model, not an independent paleographer’s reading. The box coordinates still chose which pixels the estimator saw. The result is not independent of transcription or of editorial ideas about where gaps might lie.

## Blinded reader check

Two model readers compared the same 55 original image pairs, including the eight pairs for which the primary pixel estimator could not measure both gaps. Each saw the plates but not the editions, folio IDs, numeric measurements, or which side both editors marked as a break. That side was on the left 27 times and the right 28. Reader A judged it wider in 50 pairs, tied three, and abstained on two. Reader B judged it wider in all 55. Each favored it on a majority of directional votes on each of the 28 contributing sheets. This is a description of their choices, **not an accuracy score**: no human supplied reference judgments on the real trials.

| Reader | Simple known-width controls correct | Identical-image controls called ties | Consistent judgments on side-swapped repeats |
|---|---:|---:|---:|
| A (Claude wrapper) | 4/4 | 3/4 | 4/6 |
| B (Copilot wrapper) | 4/4 | 4/4 | 6/6 |

Both passed the [predeclared reader gates](data/gap-study/reader/protocol.txt). The numerical estimator instead measured the agreed gap as narrower in four of its 47 complete pairs, so a reader’s uniform choice is not equivalent to independent confirmation at every site. This follow-up was designed after the numerical result, and all methods saw crops chosen by the same potentially biased locator. It does not repair the missing ZL-only stratum. [Reader A’s raw responses](data/gap-study/reader/reader-a.csv) · [Reader B’s raw responses](data/gap-study/reader/reader-b.csv) · [Scoring code](scripts/gap_reader_score.py).

**Relation to prior work.** [Rozanova and Temerev, §2.6 and appendix A.3](https://arxiv.org/abs/2608.17096) compared *certain versus uncertain separators marked in ZL*. Here the letters agree exactly and the break is *absent* in one edition. The same historical manuscript and related viewer data underlie both studies, so this is not a second independent manuscript or a claim of priority. The most useful future sample is one that can locate the reverse disagreement without presupposing which signs make one word.

[Protocol](GAP-PROTOCOL.md) · [Every disputed offset and its match or failure](data/index/gap-joins.csv) · [Yale image and source locations](data/index/gap-key.csv) · [Blinded measurements](data/index/gap-blind-scores.csv) · [All matched differences](data/index/gap-pairs.csv) · [Machine-readable results including exclusions](data/index/gap-summary.json).
