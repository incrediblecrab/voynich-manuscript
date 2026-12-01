# Is the `q-` prefix one rule or part of a system? A scan of edge alternations

Registered December 1, 2026, 2:30 p.m., before any scan statistic was computed. Part of the [November 30 run](RUN-2026-11-30.md), fifth session.

**Why.** Holding the stem fixed, Currier B writes `qX` rather than `X` 5.7 times as often after a `-y` word ([mechanism tests](MECHANISMS-PROTOCOL.md#result)). If this is one instance of a system of word-edge alternations (initial mutation, sandhi, or a generating procedure's linking rules), other prefixes and suffixes should be chosen by the neighboring word's edge. If it stands alone, nothing else will survive a full scan.

**Units and junctions.** EVA units `ckh cth cph cfh ch sh` and single letters. Same-line, certain-space junctions, both tokens clean, ZL paragraph text. **Discovery set:** pages outside the lockbox. **Confirmation set:** the 14 lockbox sheets, never used for junction questions.

**Right-side scan (prefixes).** A prefix p is the first one or two units of a right word. Its stems S_p are the strings X with at least 2 units such that both pX and X occur as right words at least 3 times each. A prefix enters if it has at least 5 stems and 100 junctions on stems. For each entered prefix p and each left-ending unit e (the last unit of the left word, entered if it occurs before at least 30 of these junctions and at least 30 do not follow it): the Mantel–Haenszel odds ratio, across stems in S_p, of writing pX rather than X after e versus after any other ending.

**Left-side scan (suffixes).** Symmetric. A suffix s is the last one or two units of a left word; stems L have both Ls and L as left words at least 3 times each. For each suffix and each right-initial unit f: the odds ratio of Ls rather than L before f versus before other initials.

**Error control.** Statistic per cell: |log OR|. Null: shuffle left words among the junctions of each page, which keeps each page's left and right words but breaks their pairing; recompute every cell; record the maximum |log OR| over both scans. 1,000 permutations. A cell is **significant** if its |log OR| exceeds the 95th percentile of the null maxima (family-wise error 5%). Separately for Currier A and B.

**Change before any real value was seen (2:40 p.m.).** With |log OR| as the cell statistic, the registered dry run failed: the planted rule was flagged in 0 of 10 runs, because small, noisy cells set the null maximum near |log OR| ≈ 2.5. The statistic is now the Mantel–Haenszel log odds ratio divided by its Robins–Breslow–Greenland standard error (a z-score). The maximum |z| over all cells sets the family-wise threshold, and nothing else changed. Rerun dry run: planted rule flagged in 10 of 10 runs; any cell flagged without a plant in 1 of 10.

**Confirmation.** Each significant cell other than the known `y`→`q` is retested on the lockbox sheets: confirmed if its odds ratio there has the same direction and a 95% page-bootstrap interval excluding 1.

**Dry run before real values.** In discovery data with the pairing already shuffled, plant a rule: after left words ending in `n`, prefix `o` to the right stem in half the eligible cases. The scan must flag that cell in ≥ 9 of 10 runs and flag no cell in ≥ 9 of 10 runs without the plant.

**Reading fixed now.** If only `y`→`q` survives, the prefix rule stands alone. If further alternations survive and confirm, Currier B has a small system of edge rules, which a theory of its production must reproduce.

**Compute.** Permutations run as a GitHub Actions matrix ([.github/workflows/sandhi-scan.yml](.github/workflows/sandhi-scan.yml)); artifacts only.

## Result

Observed statistics and 1,000 permutations per Currier language ran on GitHub Actions, December 1, 2026, 2:25 p.m. ([run 46726106090](https://github.com/incrediblecrab/voynich-manuscript/actions/runs/46726106090)). The scanner was drafted by a Copilot worker and read in full here before it ran. The family-wise threshold is |z| > 3.55 in Currier A (95 cells) and |z| > 4.08 in Currier B (211 cells). Confirmation on the lockbox ran locally. [All cells](data/index/sandhi-scan.csv) · [confirmation A](data/index/sandhi-confirm-A.csv) · [confirmation B](data/index/sandhi-confirm-B.csv) · [Actions artifacts](experiments/sandhi-scan/).

**The `q-` prefix is not alone.** With stems held fixed and family-wise error at 5%, **10 alternations in Currier A and 54 in Currier B** depend on the neighboring word's edge (B: 50 prefix cells, 4 suffix cells).
- **Confirmed on the lockbox sheets:** 8 of 9 in A and 30 of 53 in B (the known `y`→`q` cell excluded).
- **The rest:** none of the unconfirmed cells reversed direction. Most had too few lockbox junctions for an interval.

Largest Currier B alternations (odds ratio of the prefixed form over the bare stem, after the given ending versus others):

| Prefix | After | Odds ratio | z | Lockbox odds ratio (95% interval) |
|---|---|---:|---:|---|
| `q-` | `-y` | 5.8 | 25.3 | (the known rule) |
| `q-` | `-n` | 0.18 | −16.9 | 0.25 (0.18–0.44) |
| `d-` | `-y` | 13.4 | 16.6 | 23.2 (12.2–60.1) |
| `l-` | `-y` | 4.9 | 14.3 | 4.1 (1.1–11.2) |
| `r-` | `-y` | 21.2 | 13.1 | not estimable |
| `o-` | `-n` | 7.4 | 12.7 | 15.0 (7.0–140) |
| `d-` | `-r` | 0.04 | −12.0 | 0.08 (0.02–0.17) |
| `s-` | `-y` | 27.2 | 11.1 | 29.8 (9.4–∞) |
| `o-` | `-y` | 0.40 | −10.8 | 0.35 (0.18–0.56) |

**Prior work.** quimqu ([voynich.ninja thread 6265](https://www.voynich.ninja/thread-6265.html), November 3, 2026) proposed "liaison" rules from hand-picked stems. Examples include `taiin` → `ytaiin` after `-n`/`-r`/`-d`/`-s`/`-m`, and rules inserting `y`, `o`, `q` and `d`. They were registered in advance but had no statistics. This scan finds the same kind of rule lexicon-wide, with family-wise error control and replication on held-back sheets; for example, `y-` after `-n` has an odds ratio of 9.9 in discovery and 17.3 in the lockbox. Smith and Ponzi (2019) and Currier (1976) described the underlying glyph-pair skews without holding stems fixed.

**A pattern, exploratory.** Classing `o a e y i` as vowel-like and every other unit as consonant-like (classes chosen after seeing the results), an alternation is favored when it makes the junction alternate class and disfavored when it makes both sides alike. This holds for **9 of 10** significant alternations in Currier A and **37 of 54** in Currier B ([table](data/index/sandhi-pattern.csv), [scripts/sandhi_pattern.py](scripts/sandhi_pattern.py)). The exceptions are systematic. Prefixes of the form `o`+consonant (`ok-`, `ot-`, `or-`, `yk-`) behave like consonant starts, and an ending in `-l` behaves like an ending in `-y`. A rule with refined classes would need an independent test; none is claimed here.

**Reading.** Currier B (and, more weakly, Currier A) has a **system** of word-edge alternations. The same stem is written with or without an initial element depending on the preceding word's final sign, approximately so that the junction alternates between two classes of signs. Real languages do this in sandhi and initial mutation: Welsh mutation and Italian elision, as Smith and Ponzi suggested, or French liaison, as quimqu suggested. Any production theory now has to reproduce a whole consistent table of alternations, not one rule. That constrains cipher or generating-procedure explanations in a useful way. Earlier results set this system apart from ordinary speech sandhi:
- it stops at line ends;
- it tightens toward the right margin;
- it follows the Currier variety.

The scan cannot say whether the alternations encode anything.
