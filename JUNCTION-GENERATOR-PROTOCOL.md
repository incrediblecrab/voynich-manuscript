# How many junction rules does Currier B need?

Registered December 1, 2026, 12:50 p.m., before any generated text was measured. Part of the [November 30 run](RUN-2026-11-30.md), third session.

**Question.** Currier B's coupling is about half one junction. Is the rest a handful of further junction rules, or diffuse structure like the recipe books? A generator that adds rules one at a time answers how many are needed to reproduce the size, shape and line-reset of Currier B's coupling, and the same question is asked of a comparison text.

**Generator.** Lines keep Currier B's real line lengths (in tokens) and page structure. Each token is drawn from Currier B's token frequency distribution (separately for line-initial and other positions), except that for each of the top k edge pairs (last glyph, first glyph) of Currier B, ranked by pointwise contribution to raw mutual information, the generator reproduces Currier B's observed conditional probability of that first glyph after that last glyph, by drawing the next token from the matching subset of the vocabulary. k = 0, 1, 2, 3, 5, 10, 20. Edges never cross a line break. The same procedure is applied to Harley 4016 (recipe prose, [genre test](GENRE-PROTOCOL.md)) using its own lines, vocabulary and ranked pairs.

**Correction before any registered run (1:00 p.m.).** A local check of the first implementation showed that matching P(b | a) only for ruled a leaves b at its average rate after every other ending, so one rule produced 0.018 bits against the real junction's much larger share. The generator now matches the real joint distribution coarsened to the rule cells: left classes are each ruled last unit plus "other", right classes each ruled first unit plus "other", and for every left class the next token's class is drawn from the real conditional distribution. With k = 1 on Currier B this gives 0.077 bits, exactly the information in the two-by-two y/q table. Only those local sanity values (Currier B k = 0 and 1, Harley 4016 k = 3, seed 0) were seen before dispatch.

**Statistics.** For each k and 20 seeds: raw and normalized coupling at N = 2,000, top-pair share, and coupling across line breaks.

**Decisions.** Rules needed = the smallest k whose generated normalized coupling reaches 90% of the real text's. Report it for Currier B and Harley 4016. A concentrated text should need few rules; a diffuse one many. Currier B is called **few-rule** if it needs ≤ 3 and Harley 4016 needs more than Currier B.

**Compute.** GitHub Actions matrix over text × k × seed ([.github/workflows/junction-generator.yml](.github/workflows/junction-generator.yml)), artifacts only.

## Result

Run locally, December 1, 2026, 1:05 p.m. The Actions dispatch was refused by GitHub's API rate limit (exhausted by this session's status polling); the identical workflow is committed and can be rerun. 280 generated texts and 2 real-text baselines. [Summary](experiments/junction-generator/junction-generator.csv) · [every run](experiments/junction-generator/).

| Rules k | Currier B normalized (share of real) | Harley 4016 normalized (share of real) |
|---:|---:|---:|
| 0 | 0.000 (0%) | 0.000 (0%) |
| 1 | 0.035 (32%) | 0.006 (7%) |
| 2 | 0.054 (48%) | 0.011 (13%) |
| 3 | 0.058 (52%) | 0.015 (18%) |
| 5 | 0.074 (67%) | 0.023 (28%) |
| 10 | 0.095 (86%) | 0.046 (55%) |
| 20 | 0.103 (93%) | 0.070 (83%) |
| real text | 0.111 | 0.084 |

**Registered decision: Currier B is not "few-rule".** It needs k = 20 rules to reach 90% of its real normalized coupling; Harley 4016 does not reach 90% within 20.

**What the curve shows.** Currier B's coupling is far more concentrated than the recipe book's. One rule, the coarsened `y`/`q` table, reproduces a third of it, against 7% for Harley's best rule, and three rules reproduce half, a level Harley needs 10 or more to reach. Beyond the first few rules, though, Currier B's remaining coupling is spread over many smaller pairs, as in ordinary text. Currier B is one strong junction rule on top of a diffuse background of weaker edge preferences, not a single rule plus noise.

**Line breaks, a side result.** Coupling across line breaks is 0.027 bits in real Currier B and 0.259 in Harley 4016, whose line breaks are the editor's and fall inside running prose. The generator, which never couples across lines, gives about 0 for both. The contrast restates in a recipe text that [MS 408's coupling stops at the line end](YQ-MECHANISM-PROTOCOL.md#result) while continuous prose carries on.
