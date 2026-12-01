# Is the `-y` | `q-` junction a scribe's habit or a rule of the system?

Registered December 1, 2026, 12:50 p.m., before any per-scribe value was computed. Part of the [November 30 run](RUN-2026-11-30.md), third session.

**Why.** The one Currier B property no comparison text reproduced is its concentration of edge-glyph coupling in a single junction ([CoReMA test](COREMA-PROTOCOL.md#result)). A scribe's personal habit should vary between scribes and follow the scribe into whatever they write. A rule of the writing system (a cipher, a grammar, or a fabrication method) should follow the language variety, whoever writes it.

**Data.** ZL paragraph text, **including the lockbox**: the lockbox was reserved to confirm findings made elsewhere, and the junction was found elsewhere. Same-line neighbors at certain spaces, both tokens clean. Scribe = Davis hand from ZL page headers. Available: hand 1 in Currier A (about 2,840 `-y` junctions); hands 2, 3 and 5 in Currier B (about 4,700, 4,000 and 430); and hand 3 also in **Currier A** on two pages (about 200), a natural experiment.

**Statistic.** R = P(next starts with `q` | previous ends in `y`) ÷ P(next starts with `q` | other ending), with a 95% interval from 2,000 page bootstraps, per (Currier, hand) with at least 50 `-y` junctions ([scripts/scribe_junction.py](scripts/scribe_junction.py)).

**Dry run of the rule (before registration).** Splitting hand 2's pages at random into two pseudo-scribes 50 times never produced non-overlapping intervals (0/50), so the rule does not flag differences by chance. A power check with a planted difference is run before the real values are read and is reported with them.

**Decisions.**
- **Hand-dependent within Currier B** if any two B hands with ≥ 300 `-y` junctions have non-overlapping intervals; otherwise consistent across B hands.
- **Language-bound (system)** if hand 3's Currier A interval excludes hand 3's Currier B value and overlaps hand 1's Currier A interval. **Scribe-bound (habit)** if hand 3's A interval overlaps hand 3's B interval and excludes hand 1's A value. Otherwise inconclusive; with two pages, inconclusive is likely and is reported as such.

## Result

Run December 1, 2026, 12:50 p.m. **Power check, run before the real values:** halving the junction in a random half of hand 2's pages was detected in 19 of 20 splits; false alarms were 0 of 50. [Values](data/index/scribe-junction.csv).

| Currier | Hand | Pages | `-y` junctions | R | 95% page-bootstrap interval |
|---|---|---:|---:|---:|---|
| B | 2 | 46 | 4,456 | 4.72 | 3.98–5.49 |
| B | 3 | 28 | 3,903 | 3.58 | 3.14–4.11 |
| B | 5 | 7 | 392 | 2.97 | 2.06–5.37 |
| A | 1 | 112 | 2,476 | 2.13 | 1.83–2.48 |
| **A** | **3** | **2 (f58r, f58v)** | **199** | **1.71** | **1.71–1.85 (degenerate, see below)** |

**Within Currier B: consistent across hands, as registered.** The intervals overlap, though only narrowly between hands 2 and 3 (3.98–4.11), and the point estimates differ (4.7 against 3.6).

**Hand 3 across languages: "language-bound", as registered.** Hand 3's Currier A interval excludes its Currier B value and overlaps hand 1's Currier A interval. A page bootstrap over two pages cannot express the uncertainty, so its interval is nearly a point. An exploratory junction-level bootstrap gives a more honest interval: R = 1.71 (1.18–2.49) for hand 3 in Currier A, against 3.58 (3.25–3.97) for hand 3 in Currier B and 2.13 (1.87–2.44) for hand 1 in Currier A. The conclusion is the same: when the scribe Davis calls hand 3 writes Currier A, the junction is as weak as in hand 1's Currier A; when the same hand writes Currier B, it is strong.

**Reading.** The junction's strength follows the language variety rather than the scribe. That fits a rule built into how Currier B is written, whether a spelling system, a cipher or a fabrication method, better than one scribe's personal habit. The caveats are heavy:
- The cross-language contrast rests on one leaf, f58.
- Its 199 junctions might differ for reasons of content.
- The hand attributions are themselves disputed: [Timm (2026)](https://zenodo.org/records/19169450) argues for a single evolving hand.
- If there is only one hand, this becomes a statement about the two languages, which is already Currier's observation.
