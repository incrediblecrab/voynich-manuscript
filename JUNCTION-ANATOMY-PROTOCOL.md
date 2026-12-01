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

## Result

Run December 1, 2026, 12:53 p.m. with [scripts/junction_anatomy.py](scripts/junction_anatomy.py), drafted by a Copilot worker and read in full here before it ran. Currier B, 7,066 `-y` junctions at certain spaces, 2,491 of them followed by `q`. [All values](data/index/junction-anatomy.csv).

**1. Lexical or general: a broad rule, not a few word pairs.** The ten most frequent (left word, right word) pairs, such as `chedy`→`qokain` and `shedy`→`qokedy`, carry only **5.8%** of `y`→`q` junctions. R exceeds 2 in 9 of 10 eligible families: left endings `-dy` 4.6, `-ey` 3.9, `-hy` 3.2, `-ty` 2.7, `-ky` **1.98**; right openings `qok` 4.4, `qol` 5.3, `qot` 3.5, `qop` 3.2, other `q` 3.5. Under the registered rule this is "neither general nor lexical, mixed", because `-ky` falls just under 2. In substance the junction is a near-general rule over endings and openings, not a set of fixed phrases.

**2. Position in the line: space-sensitive.** R is 3.76 (3.23–4.51) in the first third of a line's junctions, 3.77 in the middle and **5.52 (4.61–6.83) in the last third**. With one word left after the junction, R is 6.47; with two, three, or four or more, it is 3.8–3.9. The rule tightens as the line runs out.

**3. Distance: neighbor only.** For the word two places after a `-y` word, R = 0.96 (0.88–1.04). The rule reaches the next word and no further.

**4. Line starts.** A line's first word begins with `q` less often than words in general (0.72×). Whether the previous line ended in `-y` makes no clear difference (1.15, interval including 1), matching the [line-break result](YQ-MECHANISM-PROTOCOL.md#result).

**Prior work, found after this result.** Patrick Feaster ([voynich.ninja thread 3640](https://www.voynich.ninja/thread-3640-post-53237.html), December 18, 2022) already counted `y.q` in six line-position bins by four paragraph-position bins: 3,291 observed against 1,940 expected, or 1,976 expected once position is taken into account. He concluded that position explains little of the excess; his per-bin values are in a chart that was not read here. The rise of R toward the right margin reported above is a finer-grained measure of the same question. It is not the first look at junction and line position.

**Reading.** The junction is a strictly local, near-general rule between neighboring words on one line. It applies to most `-y` endings and `q-` openings rather than to stock phrases, and it is strongest close to the right margin. A rule that depends on where the writer is in the line fits a production habit or a layout-sensitive writing system better than a grammatical link. As before, it does not separate a cipher clerk's method from a hoaxer's or a scribe's.
