# Where is Currier B's edge-glyph coupling? Sections, hands and pairs

Registered December 1, 2026, 12:30 a.m., before any section-level coupling was computed. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** Against manuscripts as written, [Currier B's coupling (0.251 bits) exceeds every 14th- and 15th-century book tested](SCRIBAL-COUPLING-PROTOCOL.md#result), while Currier A's is ordinary. [Schwartz (2026)](https://bootloops.ai/voynich.pdf) reports recipe collections and a catalog reaching 0.31 bits. If the excess is a list-like genre effect, it should be strongest where the text looks most like a list of entries.

**Data.** ZL paragraph lines, Currier B, outside the lockbox, clean tokens; same statistic as the scribal protocol (2,000 within-line edge pairs per draw, 20 draws, shuffle-corrected, EVA letters).

**Strata.** Quire 13 (bathing, `B` illustration); quire 20 (starred, `S`, list-like short paragraphs); all other Currier B pages pooled. Also each Davis hand with at least 2,000 pairs. Each stratum gets a 95% interval from 200 bootstrap resamples **of pages**, each recomputing the statistic on one 2,000-pair draw.

**Registered prediction (genre hypothesis).** Quire 20 coupling exceeds quire 13 coupling, with non-overlapping 95% intervals. Equal or reversed is evidence against a list-genre explanation, at least between these two sections.

**Decomposition (descriptive).** For all Currier B pairs and for each stratum: the pointwise contributions p(a,b)·log₂[p(a,b)/(p(a)p(b))] of every (last letter, first letter) pair, the ten largest with counts, and the share of the raw mutual information carried by the top one and top five pairs. The same decomposition for Currier A and for the two CATMuS manuscripts that reach Currier B's value (Paris, BnF, lat. 16204 and esp. 480) in their graphemic version.

**Limits.** Sections are confounded with hand, layout and line length. A genre match would make the coupling less surprising; it would not identify what the text says.

## Result

Run December 1, 2026, 12:29 a.m. with [scripts/b_coupling.py](scripts/b_coupling.py).

| Stratum | Pages | Edge pairs | Coupling, bits | 95% page-bootstrap interval |
|---|---:|---:|---:|---|
| Currier B, quire 13 (bathing) | 20 | 6,003 | 0.270 | 0.237–0.326 |
| Currier B, quire 20 (starred) | 20 | 8,381 | 0.254 | 0.224–0.298 |
| Currier B, other quires | 21 | 2,140 | 0.217 | not estimable (too few pairs per resample) |
| Currier B, hand 2 | 32 | 7,233 | 0.266 | 0.229–0.323 |
| Currier B, hand 3 | 25 | 8,437 | 0.245 | 0.218–0.287 |
| Currier B, all | 61 | 16,524 | 0.247 | 0.215–0.293 |
| Currier A, all | 80 | 5,841 | 0.113 | 0.097–0.162 |

**The registered prediction fails.** Quire 20, the list-like starred section, does not exceed quire 13; the point estimates run the other way and the intervals overlap. Both Davis hands in Currier B are high. Between these sections, a list-like genre does not explain Currier B's coupling.

**One letter pair carries about half of it, as already known.** Currier described the rule in 1976 ([transcript](https://www.voynich.nu/extra/curr_main.html)): words before a `qo-` word end mostly in `y`, chiefly in Language B and most strongly in quire 13. [Smith and Ponzi (2019)](https://doi.org/10.1080/01611194.2019.1596998) counted `y.q` at 177% of expectation. [Rozanova and Temerev (2026)](https://arxiv.org/abs/2608.17096), §3 and appendix A.8, write that "nearly half of it is a single pair, y followed by q". Our numbers repeat theirs. In Currier B, a word ending in `y` followed by a word beginning with `q` (2,528 of 16,524 pairs) contributes 0.123 of the 0.260 bits of raw mutual information, **47%**. It is the largest term in both sections (52% in quire 13, 41% in quire 20). In Currier A the largest term (`y` then `k`) carries 18%. In the two CATMuS manuscripts that reach Currier B's level, the largest term carries 5% (lat. 16204, `ꝰ` then `t`) and 6% (esp. 480, `e` then `t`). Their coupling is spread over many pairs; Currier B's is concentrated in one. [Top ten pairs per text](data/index/b-coupling-pairs.csv) · [Strata](data/index/b-coupling-strata.csv).

**Without that pair (exploratory, after the result).** Dropping every `q`-initial word, 19% of Currier B tokens, lowers Currier B's coupling from 0.244 to 0.168. Stripping only the leading `q` leaves 0.188. Either way, what remains is reached by 12% (0.168) or 9% (0.188) of the 109 graphemic manuscripts, against under 2% before. It is still above Currier A, which falls from 0.117 to 0.104 with its own `q`-words dropped. So the `-y` | `q-` junction accounts for most of what makes Currier B exceptional, and the rest is high but inside the upper tail of scribal practice.

**Reading.** A rule that a word after `-y` tends to start with `q` is the kind of thing a scribe's habit, a clitic or prefix, or a cipher's spacing convention could produce. This test cannot tell which. What this test adds to the known rule is the comparison with manuscripts as written: their coupling is spread over many pairs, and without the one junction Currier B moves into their upper tail. The open question is therefore Currier's own: why `qo-` follows `-y`. Explanations proposed so far, such as a mutation or elision rule (Smith and Ponzi) or a code-like constraint (Currier and D'Imperio), have not been tested against each other.

**Independent replication (December 1, 2026, 1:05 a.m.).** A separate Claude agent reimplemented this test from the protocol text alone, without seeing this repository's code or results, and ran it on the same inputs. It found Currier B coupling 0.246 (quire 13: 0.267, quire 20: 0.255; Currier A: 0.118), a `y`→`q` share of 47.1% of raw mutual information (52% in quire 13, 41% in quire 20, 17% in Currier A), and the same failure of the genre prediction. Its code and outputs were kept outside the repository; the numbers above were checked against its output files.
