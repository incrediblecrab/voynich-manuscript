# Anatomy of the `-y` | `q-` junction: which words, where in the line, how far

Registered December 1, 2026, 12:50 p.m., before any of these breakdowns was computed. Part of the [November 30 run](RUN-2026-11-30.md), third session. Currier B, ZL, paragraph text outside the lockbox, same-line certain-space junctions unless stated.

**Questions and statistics.**
1. **Lexical or general?** Share of `y`→`q` junction tokens accounted for by the 10 most frequent (left word, right word) type pairs; R per left-word ending family (`-dy`, `-ey`, `-hy`, `-ky`, `-ty`, `-ly`, `-ry`, `-oy`, other `-y`) and per right-word family (`qok`, `qot`, `qol`, `qod`, `qop`, other `q`), each with ≥ 100 junctions.
2. **Position in the line.** R by junction position: first, middle and last third of the line's junctions; and R by the number of tokens remaining after the junction (1, 2, 3, 4+).
3. **Distance.** R for the word two places after a `-y` word (skipping one), against the same for non-`y` words, within lines.
4. **Line-initial behaviour.** P(line's first word starts with `q`) against P(any word starts with `q`), and against the previous line's last word ending in `y` (already ≈ 1 by the line-break result; reported for completeness).

**Decisions.**
- **General rule** if R > 2 in every left family and every right family with ≥ 100 junctions; **lexical** if the top 10 type pairs carry more than 50% of `y`→`q` tokens; both, neither, or mixed are reported as such.
- **Space-sensitive** if R in the last third differs from the first third with non-overlapping 1,000-page-bootstrap intervals.
- **Reaches past the neighbour** if the skip-one R has an interval excluding 1.

Implementation: [scripts/junction_anatomy.py](scripts/junction_anatomy.py).
