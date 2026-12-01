# The foldout test fell one known exposure short

The registration found a plausible exposure for 13 of the 19 ambiguous panels, but it recovered only **14 of 22 known controls**. The rule fixed before scoring required at least 15. None of the 41 wrong-quire comparisons passed. Those wrong-image trials used 22 distinct foil images, some repeatedly; they do not establish a zero false-match rate. **No placement was added to the atlas.**

| Known controls | Sources recovered / tried | Why the remaining true sources did not qualify |
|---|---:|---|
| Landscape | 6 / 10 | Three failed the held-out geometry check; one had too few feature matches. |
| Other shapes | 8 / 12 | Four failed the held-out geometry check. |
| Total | 14 / 22 | All 22 known candidates were actually tested. One more recovery would have passed the two-thirds gate. |

All 19 ambiguous panels had two candidate Yale image IDs. We ran both, plus one wrong-quire foil for every panel and for every control: 101 completed comparisons, with no missing backend or missing photograph in the reported run. For 13 panels exactly one listed exposure met the word-support and geometry thresholds; for six neither passed; none passed on both. This is diagnostic, not validation of 13 new pages. In particular, a rejected photograph need not lack the panel. Poor registration can reject a correct scan, as happened on eight known controls. There was no qualifying supplement to visually inspect. The original atlas remains at 167 panels.

[Protocol fixed before scoring](FOLDOUT-PROTOCOL.md) · [Every exposure, negative control, and rejection](data/index/foldout-comparisons.csv) · [Panel-level alternatives](data/index/foldout-panels.csv) · [Hashes, foil reuse, and calibration decision](data/index/foldout-calibration.json). Reproduce with `python3 scripts/foldout_exposures.py`. The first scratch run lacked OpenCV and attempted **zero** registrations; it is not the source of these results. The complete run used the existing local image environment with the frozen geometry settings. No failed fit was retried with looser thresholds.