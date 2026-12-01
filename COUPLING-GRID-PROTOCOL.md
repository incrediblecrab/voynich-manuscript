# Does the coupling result survive other transliterations, sample sizes and spacing rules?

Registered December 1, 2026, 9:20 a.m., before any cell of the grid was computed. Part of the [November 30 run](RUN-2026-11-30.md), second session.

**Why.** The run's main finding rests on one transliteration (ZL), one draw size (2,000 edge pairs) and one rule for uncertain spaces (treated as breaks): [Currier A's edge-glyph coupling is within the range of medieval manuscripts as written, and Currier B's exceeds every 14th- and 15th-century one](SCRIBAL-COUPLING-PROTOCOL.md#result). Plug-in mutual information depends on sample size and alphabet, and the editions disagree on many spaces. This grid asks whether the finding depends on those choices.

**Grid.** Statistic, permutation correction, 20 draws and 20 permutations exactly as in [scripts/scribal_coupling.py](scripts/scribal_coupling.py).
- **Editions:** ZL, IT, RF (EVA alphabets; units are single letters) and GC (Claston's v101 alphabet; units are single characters).
- **Uncertain spaces:** treated as word breaks, or joined.
- **Draw size N:** 1,000, 2,000 and 4,000 edge pairs. A text with fewer pairs than N is excluded at that N.
- **Currier A and B** separately, paragraph text outside the lockbox.
- **Reference:** the 13th–16th-century CATMuS graphemic (G) and letters-only (L) versions, recomputed at each N.

**Tokens.** EVA editions use the shared token policy ([scripts/vms_corpus.py](scripts/vms_corpus.py)): clean tokens are `[a-z]+`. In GC a token is clean when it consists only of letters, digits, `(` and `+`, the v101 glyph codes that make up the bulk of the text; tokens with `?`, `*`, `!`, `@` codes, brackets or any other mark are unclear.

**Decision rules, fixed now.**
- **"Currier B exceeds every 14th- and 15th-century manuscript as written" is robust** if, in every EVA-edition cell (3 editions × 2 spacing rules × 3 sizes = 18), Currier B's raw coupling exceeds the largest raw coupling among eligible 14th–15th-century G manuscripts at the same N, **and** in every cell of all four editions (24) its normalized coupling exceeds the largest normalized coupling of all eligible G manuscripts at that N.
- **"Currier A is within scribal range" is robust** if, in every EVA-edition cell, at least 5% of eligible G manuscripts at that N reach Currier A's raw coupling.
- Any failing cell is listed with its values. A claim that fails in some cells is reported as dependent on those choices.

**Compute.** The grid runs as a GitHub Actions matrix on this public repository ([.github/workflows/coupling-grid.yml](.github/workflows/coupling-grid.yml)). Each job uploads a JSON artifact; nothing is committed by the workflow. Results are downloaded, checked against a local rerun of at least one cell, and only then written here.

## Exploratory variants added before dispatch (9:25 a.m.)

Three local cells were run to check the runner (break spacing, N = 2,000): ZL gave Currier A 0.114 and B 0.245, matching the earlier result; GC gave 0.148 and 0.288; **RF gave B only 0.197**. Inspection showed why. RF writes a variant of `d` as `@152;` (2,714 times; where ZL reads `d`, as in `che@152;y` for `chedy`), so the registered token rule drops many of Currier B's commonest words. Because dropped tokens let their neighbors pair as if adjacent, the registered statistic also counts false junctions. Having seen these values, any change is exploratory, so the registered grid runs unchanged and two labeled variants run beside it:

- **strict:** lines are split at every unclear token, so only words that were truly adjacent pair. All four editions.
- **rf152d:** RF with `@152;` read as `d`, then strict splitting.

Locally, strict ZL gave B 0.251 and strict RF 0.258; rf152d RF gave 0.247. The registered decisions are judged on the registered variant only; the variants are reported beside them.

## Result

Run on GitHub Actions, December 1, 2026, 9:22 a.m. ([run 46666506410](https://github.com/incrediblecrab/voynich-manuscript/actions/runs/46666506410), 58 jobs, all succeeded). The Actions cell ZL/break/2000 reproduced the local run to every digit (Currier B 0.24538). [Registered grid](experiments/coupling-grid/coupling-grid.csv) · [strict variant](experiments/coupling-grid/coupling-grid-strict.csv) · [RFd variant](experiments/coupling-grid/coupling-grid-rf152d.csv) · [all cell outputs](experiments/coupling-grid/json/).

**Currier A within scribal range: robust.** In all 18 EVA cells, 21–54% of eligible graphemic manuscripts reach Currier A's coupling.

**Currier B above all medieval manuscripts as written: robust only on the normalized measure.**
- **Normalized:** in all 24 cells, all four editions included, Currier B (0.084–0.110) exceeds every eligible graphemic manuscript (maximum 0.060–0.072).
- **Raw bits against the 14th- and 15th-century maximum:** the claim fails in 13 of the 18 EVA cells, for three separate reasons.
  - **Draw size.** At 1,000 pairs, 127 fourteenth- and fifteenth-century manuscripts are eligible instead of 71. Two short ones, Paris, BnF, esp. 285 (0.287, 1,138 pairs) and a Laurenziana Latin manuscript (0.272, 1,065 pairs), exceed Currier B in every edition.
  - **Spacing rule.** Joining ZL's uncertain spaces lowers Currier B from about 0.25 to 0.21, below the 2,000- and 4,000-pair maxima (0.228 and 0.218).
  - **Edition.** IT's Currier B (0.226 at 2,000 pairs, breaking spaces) falls just short of 0.228. RF falls short in every cell, because RF codes a common `d`-form as `@152;`; in the strict and RFd variants RF matches ZL (0.247–0.259 at 2,000 and 4,000 pairs).

**What changes.** The earlier wording, that Currier B's coupling "exceeds every 14th- and 15th-century book tested", holds for ZL with uncertain spaces counted as breaks and draws of 2,000 or more. It does not survive other reasonable choices. The finding that survives every choice tested is the normalized one: per bit of available edge uncertainty, Currier B's edge glyphs are more tightly coupled than in any of the 109–181 eligible CATMuS manuscripts. The raw difference sits close to the upper end of what real scribes produced. GC, whose alphabet is finer, gives raw values of 0.22–0.30 and the same normalized ordering.

## Seed extension (registered December 1, 2026, 10:25 a.m., before it ran)

The registered grid used one random seed per cell, and some pass/fail calls turned on margins of 0.002–0.003 bits. Note also that IT has no uncertain-space marks, so its break and join cells are the same text drawn with different seeds; the grid therefore holds 21 distinct texts, not 24. The seed extension reruns every registered cell and every CATMuS reference with ten seeds (seed 0 is the original) on GitHub Actions ([.github/workflows/coupling-grid-seeds.yml](.github/workflows/coupling-grid-seeds.yml)). For each cell it reports the range of Currier B's raw and normalized coupling, the number of seeds in which B exceeds that seed's reference maxima, and the range of Currier A's share. **Decision:** a claim is seed-stable in a cell if it holds in at least 9 of 10 seeds. This adds intervals to the registered result; it does not replace it.

### Seed extension result

Run on GitHub Actions, December 1, 2026, 10:24 a.m. ([run 46678627170](https://github.com/incrediblecrab/voynich-manuscript/actions/runs/46678627170)): all 54 compute jobs succeeded and produced 270 cell files. The summary job failed on a command-line bug in the new `seeds` subcommand (fixed in the same commit as this text); the summary was then run locally on the downloaded artifacts. Seed 0 of each cell equals the registered grid's value. [Per-cell ranges](experiments/coupling-grid/coupling-grid-seeds.csv).

- **Currier B above every eligible CATMuS manuscript, normalized:** 10 of 10 seeds in all 24 cells. Seed-stable everywhere. Currier B ranges from 0.083 (GC, joined, 1,000 pairs) to 0.112 (ZL, breaks).
- **Currier A within scribal range:** seed-stable everywhere. The lowest share of manuscripts at or above Currier A in any seed and cell is 12%.
- **Currier B above the 14th–15th-century maximum in raw bits:**
  - **Seed-stable pass (≥ 9/10):** ZL with breaks at 2,000 and 4,000 pairs; GC at 2,000 and 4,000 under both spacing rules; IT at 4,000.
  - **Stable fail (0/10):** every cell at 1,000 pairs; every RF cell; ZL with joined spaces.
  - **Seed-dependent:** IT at 2,000 (4/10 and 6/10).

The seed extension confirms the registered reading. The normalized comparison is the robust finding; the raw one depends on edition, spacing rule and sample size.
