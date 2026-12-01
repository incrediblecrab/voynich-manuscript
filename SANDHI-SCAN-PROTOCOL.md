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
