# Is the `-y` | `q-` junction a scribe's habit or a rule of the system?

Registered December 1, 2026, 12:50 p.m., before any per-scribe value was computed. Part of the [November 30 run](RUN-2026-11-30.md), third session.

**Why.** The one Currier B property no comparison text reproduced is its concentration of edge-glyph coupling in a single junction ([CoReMA test](COREMA-PROTOCOL.md#result)). A scribe's personal habit should vary between scribes and follow the scribe into whatever they write. A rule of the writing system (a cipher, a grammar, or a fabrication method) should follow the language variety, whoever writes it.

**Data.** ZL paragraph text, **including the lockbox**: the lockbox was reserved to confirm findings made elsewhere, and the junction was found elsewhere. Same-line neighbors at certain spaces, both tokens clean. Scribe = Davis hand from ZL page headers. Available: hand 1 in Currier A (about 2,840 `-y` junctions); hands 2, 3 and 5 in Currier B (about 4,700, 4,000 and 430); and hand 3 also in **Currier A** on two pages (about 200), a natural experiment.

**Statistic.** R = P(next starts with `q` | previous ends in `y`) ÷ P(next starts with `q` | other ending), with a 95% interval from 2,000 page bootstraps, per (Currier, hand) with at least 50 `-y` junctions ([scripts/scribe_junction.py](scripts/scribe_junction.py)).

**Dry run of the rule (before registration).** Splitting hand 2's pages at random into two pseudo-scribes 50 times never produced non-overlapping intervals (0/50), so the rule does not flag differences by chance. A power check with a planted difference is run before the real values are read and is reported with them.

**Decisions.**
- **Hand-dependent within Currier B** if any two B hands with ≥ 300 `-y` junctions have non-overlapping intervals; otherwise consistent across B hands.
- **Language-bound (system)** if hand 3's Currier A interval excludes hand 3's Currier B value and overlaps hand 1's Currier A interval. **Scribe-bound (habit)** if hand 3's A interval overlaps hand 3's B interval and excludes hand 1's A value. Otherwise inconclusive; with two pages, inconclusive is likely and is reported as such.
