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
