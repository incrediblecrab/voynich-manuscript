# Multiverse rerun: do the registered decisions hold in other transliterations?

Registered December 1, 2026, 9:30 a.m., before any experiment below was run on IT or RF. Part of the [November 30 run](RUN-2026-11-30.md), second session.

**Why.** Every decision in this run so far was reached on one transliteration, ZL. A reading that holds only in one editor's choices of letters and spaces is a property of that edition. This rerun repeats four experiments, unchanged except for the input edition and the random seed, and asks whether each registered decision comes out the same.

**Editions.** ZL (the original), IT (Takahashi via the Landini–Stolfi file), and RFd: RF with its `@152;` d-form read as `d`, as found during the [coupling grid](COUPLING-GRID-PROTOCOL.md). GC is left out because its alphabet has no `y` or `q` to test. Page metadata (Currier language, illustration, quire) come from each edition's own page headers where the scripts already read them, and from `data/index/pages.csv` otherwise.

**Experiments and decisions compared.**
1. [Herbal leaf adjacency](HERBAL-ORDER-PROTOCOL.md): S1 and S2 significant at the Bonferroni level or not.
6. [Currier B by section](B-COUPLING-PROTOCOL.md): quire 20 above quire 13 with non-overlapping intervals or not; the `y`→`q` share of raw mutual information in Currier B.
7. [Why `qo-` follows `-y`](YQ-MECHANISM-PROTOCOL.md): the H1, H2 and H3 decisions and the five R values; also the corrected-reading statistic, the share of `y`→`q` pairs at uncertain spaces against the share of all junctions there.
12. [Drawing interruptions](DRAWING-GAP-PROTOCOL.md): the pre-gap and post-gap decisions (line-like, intermediate, mid-line-like).

**Seeds.** Each experiment runs with five seeds (the original and four more). A decision counts for an edition if it is the same in at least four of five seeds.

**Decision.** A decision is **edition-robust** if it is the same in ZL, IT and RFd. Otherwise it is reported as edition-dependent, with the values.

**Compute.** A GitHub Actions matrix (edition × experiment × seed), artifacts only, as for the coupling grid. One ZL cell per experiment is rerun locally and must reproduce the committed ZL result before any other cell is read.

## Result

Run on GitHub Actions, December 1, 2026, 9:35 a.m. ([run 46669122840](https://github.com/incrediblecrab/voynich-manuscript/actions/runs/46669122840), 61 jobs, all succeeded). All four ZL seed-0 cells reproduced the committed results locally and again inside the workflow. [Decisions by edition and seed](experiments/multiverse/multiverse.csv) · [cell outputs](experiments/multiverse/json/).

| Experiment | Decision | ZL | IT | RFd | Verdict |
|---|---|---|---|---|---|
| 1 Herbal leaf adjacency | S1 significant | no (5/5) | no | no | **edition-robust** |
| | S2 significant | no | no | no | **edition-robust** |
| 6 Currier B by section | quire 20 above quire 13 | no | no | no | **edition-robust** |
| 7 `-y` / `qo-` | H1 word division | yes (5/5) | not computable | not computable | edition-dependent |
| | H2 neighbor rule | no | no | no | **edition-robust** |
| | H3 rejected | yes | yes | yes | **edition-robust** |
| 12 Drawing gaps | before a drawing | line-like | line-like | line-like | **edition-robust** |
| | after a drawing | intermediate | intermediate | intermediate | **edition-robust** |

**H1 is not computable outside ZL, and that matters for its reading.** IT marks no uncertain spaces at all. RFd has 312 uncertain junctions in Currier B and not one `y`→`q` among them, so R is undefined. There, `y.q` pairs are 0.2% of uncertain junctions against 2.1% of all junctions, the same under-representation that [undercuts word division in ZL](YQ-MECHANISM-PROTOCOL.md#result).

**Values, seed 0.**
- **`y`→`q` share of Currier B's raw mutual information:** 0.472 (ZL), 0.505 (IT), 0.499 (RFd).
- **R at certain spaces:** 4.07, 4.37, 4.34.
- **R across line breaks:** 1.18, 1.21, 1.20, each interval touching 1.
- **Drawing-gap index before a drawing:** 0.79, 0.82, 0.76. After a drawing: 0.52, 0.48, 0.43.
- **Herbal same-leaf first-sign matches:** 11/36, 13/43, 9/34.

RFd has no paragraph-start or paragraph-end marks, so in RFd every line break counts as inside a paragraph and every line-initial token as a line opening; RFd's paragraph-break junctions are empty. Every registered decision that the three editions can all compute comes out the same in each of them and in every seed.
