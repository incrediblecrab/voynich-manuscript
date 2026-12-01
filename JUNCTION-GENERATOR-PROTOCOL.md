# How many junction rules does Currier B need?

Registered December 1, 2026, 12:50 p.m., before any generated text was measured. Part of the [November 30 run](RUN-2026-11-30.md), third session.

**Question.** Currier B's coupling is about half one junction. Is the rest a handful of further junction rules, or diffuse structure like the recipe books? A generator that adds rules one at a time answers how many are needed to reproduce the size, shape and line-reset of Currier B's coupling, and the same question is asked of a comparison text.

**Generator.** Lines keep Currier B's real line lengths (in tokens) and page structure. Each token is drawn from Currier B's token frequency distribution (separately for line-initial and other positions), except that for each of the top k edge pairs (last glyph, first glyph) of Currier B, ranked by pointwise contribution to raw mutual information, the generator reproduces Currier B's observed conditional probability of that first glyph after that last glyph, by drawing the next token from the matching subset of the vocabulary. k = 0, 1, 2, 3, 5, 10, 20. Edges never cross a line break. The same procedure is applied to Harley 4016 (recipe prose, [genre test](GENRE-PROTOCOL.md)) using its own lines, vocabulary and ranked pairs.

**Statistics.** For each k and 20 seeds: raw and normalized coupling at N = 2,000, top-pair share, and coupling across line breaks.

**Decisions.** Rules needed = the smallest k whose generated normalized coupling reaches 90% of the real text's. Report it for Currier B and Harley 4016. A concentrated text should need few rules; a diffuse one many. Currier B is called **few-rule** if it needs ≤ 3 and Harley 4016 needs more than Currier B.

**Compute.** GitHub Actions matrix over text × k × seed ([.github/workflows/junction-generator.yml](.github/workflows/junction-generator.yml)), artifacts only.
