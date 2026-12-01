# Where is Currier B's edge-glyph coupling? Sections, hands and pairs

Registered December 1, 2026, 12:30 a.m., before any section-level coupling was computed. Part of the [November 30 run](RUN-2026-11-30.md).

**Why.** Against manuscripts as written, [Currier B's coupling (0.251 bits) exceeds every 14th- and 15th-century book tested](SCRIBAL-COUPLING-PROTOCOL.md#result), while Currier A's is ordinary. [Schwartz (2026)](https://bootloops.ai/voynich.pdf) reports recipe collections and a catalog reaching 0.31 bits. If the excess is a list-like genre effect, it should be strongest where the text looks most like a list of entries.

**Data.** ZL paragraph lines, Currier B, outside the lockbox, clean tokens; same statistic as the scribal protocol (2,000 within-line edge pairs per draw, 20 draws, shuffle-corrected, EVA letters).

**Strata.** Quire 13 (bathing, `B` illustration); quire 20 (starred, `S`, list-like short paragraphs); all other Currier B pages pooled. Also each Davis hand with at least 2,000 pairs. Each stratum gets a 95% interval from 200 bootstrap resamples **of pages**, each recomputing the statistic on one 2,000-pair draw.

**Registered prediction (genre hypothesis).** Quire 20 coupling exceeds quire 13 coupling, with non-overlapping 95% intervals. Equal or reversed is evidence against a list-genre explanation, at least between these two sections.

**Decomposition (descriptive).** For all Currier B pairs and for each stratum: the pointwise contributions p(a,b)·log₂[p(a,b)/(p(a)p(b))] of every (last letter, first letter) pair, the ten largest with counts, and the share of the raw mutual information carried by the top one and top five pairs. The same decomposition for Currier A and for the two CATMuS manuscripts that reach Currier B's value (Paris, BnF, lat. 16204 and esp. 480) in their graphemic version.

**Limits.** Sections are confounded with hand, layout and line length. A genre match would make the coupling less surprising; it would not identify what the text says.
