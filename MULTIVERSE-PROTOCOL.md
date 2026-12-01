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
