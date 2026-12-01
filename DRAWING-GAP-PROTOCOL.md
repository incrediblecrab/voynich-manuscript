# Does the scribe treat a drawing interruption like a line break?

Registered December 1, 2026, 12:50 a.m., before the statistic was computed on real gap tokens. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** The `-y` | `q-` junction [stops at line breaks and, on a small sample, across drawing interruptions](YQ-MECHANISM-PROTOCOL.md#result). If the scribe composed in units of available space, words written just before a plant stem or other drawing should look like line-final words, and words just after it like line-initial words. If the text runs continuously and the drawing merely interrupts it, they should look like any mid-line word. A medieval copyist working from an exemplar fills the available space but does not change the text at an obstacle.

**Data.** ZL paragraph loci outside the lockbox; tokens per the parser in [scripts/yq_mechanism.py](scripts/yq_mechanism.py) (agreement with the shared loader is tested). Roles: **pre-gap** (the clean token before `<->`), **post-gap** (after it), **line-final**, **line-initial** (lines that do not open a paragraph), and **mid-line** (all other clean tokens not next to a drawing gap).

**Statistic.** Features: the last unit, last two units and length of a token (for the end comparison), or the first unit, first two units and length (for the start comparison), with units `ckh cth cph cfh ch sh` and single letters. A logistic regression separates line-final from mid-line tokens (or line-initial from mid-line). The reference means come from two-fold, page-split predictions; the model applied to gap tokens is fitted on all reference tokens. **Index I = (mean probability for gap tokens − mean for mid-line) ÷ (mean for line-edge − mean for mid-line).** I = 0 means gap tokens look mid-line; I = 1 means they look like line edges. 95% interval from 1,000 page bootstraps. Reported for Currier B, A, and both.

**Dry run of the rule (run before registration, on planted data, committed with this file).** Gap tokens replaced by random line-edge tokens gave I = 1.08 / 1.05 (B, end / start), 1.11 / 1.07 (A), 1.07 / 1.07 (both). Replaced by random mid-line tokens, I = 0.02 / 0.08 (B), −0.10 / −0.07 (A), 0.02 / −0.01 (both). Reproduce with `python3 scripts/drawing_gap.py --dry-run`.

**Decision.** For each comparison, in both Currier languages pooled (primary) and separately: "line-like" if the interval's lower bound exceeds 0.5; "mid-line-like" if its upper bound is below 0.5; otherwise intermediate.

**Limits.** Line-edge features include position-in-line effects that drawings may share for other reasons, for example short spaces forcing short words. A line-like result says the scribe responded to the available space, not why.
