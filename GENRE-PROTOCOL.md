# Does a medieval recipe genre reach Currier B's coupling?

Registered December 1, 2026, 9:40 a.m., before any coupling was computed on the three new texts below. Part of the [November 30 run](RUN-2026-11-30.md), second session.

**Why.** The one Currier B result that survived every edition, spacing rule and sample size is its **entropy-normalized** edge-glyph coupling: 0.098–0.112 in the strict EVA cells of the [robustness grid](COUPLING-GRID-PROTOCOL.md#result), above every CATMuS manuscript (maximum 0.069). CATMuS has no recipe collections. [Schwartz (2026)](https://bootloops.ai/voynich.pdf) and [Rozanova and Temerev (2026)](https://arxiv.org/abs/2608.17096) found recipe collections and a catalog among their highest raw couplings. Many readers take parts of MS 408, especially the starred section, to be recipes.

**Disclosed before registration.** One recipe text was measured exploratorily first, the same morning: *The Forme of Cury* (c. 1390, [Pegge's 1780 edition](https://archive.org/download/theformeofcury08102gut/7cury10.txt)) gave 0.30–0.34 raw bits and 0.084–0.093 normalized at 1,000–4,000 pairs. That result prompted this test and is not counted as evidence for its decision.

**New texts** (public-domain editions, [archive.org](https://archive.org) OCR, hashes in `data/SHA256SUMS`):
- Harley MS 279 (c. 1430) and Harley MS 4016 (c. 1450), from Austin, *Two Fifteenth-Century Cookery-Books* (EETS 91, 1888), as two separate texts. Prose recipes.
- *Liber cure cocorum* (c. 1440), Morris (1862). Recipes in rhymed verse.
- **Non-recipe control in the same edition style:** *The Pricke of Conscience* (14th century), Morris (1863). Religious verse.

**Extraction.** Only the medieval text: no titles, running heads, page numbers, footnotes, editor's notes, glossary or tables. Line breaks as printed (editorial lines; recipes in the Austin edition are prose paragraphs). OCR repair, fixed now: a free-standing `f` or `p` followed by a lowercase token, the usual OCR splitting of thorn (*þe* read as `f e`), is joined into one token beginning with `þ`; nothing else is corrected. Tokens are lowercased and stripped of punctuation as in [scripts/scribal_coupling.py](scripts/scribal_coupling.py). A sample of 30 extracted lines per text, chosen by hash, is read and recorded before any coupling is computed.

**Statistic.** Edge-glyph coupling with the same estimator, at N = 2,000 pairs (primary), 1,000 and 4,000, characters as units, raw and normalized.

**Decision.** The recipe-genre explanation is **viable** if any recipe text's normalized coupling at N = 2,000 reaches 0.098, the lowest Currier B value in the strict EVA grid cells. It is **not supported** if all recipe texts stay below the CATMuS maximum, 0.069. In between, recipes are reported as raising coupling without reaching Currier B. The Pricke of Conscience control must stay below 0.069. Otherwise the OCR or edition style, not the genre, is suspected and the comparison is withheld.

**Limits.** Editions normalize some letter forms and expand some abbreviations. OCR noise remains. English recipes are not the Latin or Romance recipe books a 15th-century Central European reader might have used.

## Result

Run December 1, 2026, 10:18 a.m. Extraction by [scripts/recipe_texts.py](scripts/recipe_texts.py), drafted by a Copilot worker that read the full OCR files and reviewed here; coupling by [scripts/genre_coupling.py](scripts/genre_coupling.py). Kept spans: Harley 279 from after the heading *Potage dyvers* to its closing *Amen*, excluding the feast menus; Harley 4016 from *Here begynneth a Boke of Kokery* to the Ashmole extracts; *Liber cure cocorum*'s verse, without its table; the whole *Pricke of Conscience* poem. Sample audit, read before any coupling was computed: all 120 hash-chosen lines (30 per text) are medieval text, with no titles, notes or page furniture. OCR noise remains. Thorn is represented inconsistently in the Harley texts (`þer-to` repaired, `fan` for *þan* not), and as `p` throughout Morris's editions. [Extracted texts](data/controls/recipes/extracted/) · [values](data/index/genre-coupling.csv).

| Text | Edge pairs | Raw bits (N = 1,000 / 2,000 / 4,000) | Normalized, N = 2,000 |
|---|---:|---|---:|
| Harley 279, recipes, prose, c. 1430 | 21,871 | 0.243 / 0.265 / 0.270 | 0.080 |
| Harley 4016, recipes, prose, c. 1450 | 16,072 | 0.281 / 0.296 / 0.296 | 0.087 |
| *Liber cure cocorum*, recipes, verse, c. 1440 | 9,002 | 0.151 / 0.167 / 0.175 | 0.048 |
| *Pricke of Conscience*, religious verse (control) | 58,030 | 0.061 / 0.064 / 0.064 | 0.018 |
| *Forme of Cury* (measured before registration) | 9,515 | 0.303 / 0.322 / 0.336 | 0.089 |
| MS 408 Currier B, strict EVA grid cells | | 0.21–0.26 | 0.098–0.112 |
| CATMuS graphemic maximum | | | 0.069 |

**Decision: in between.** The control stayed low, so the comparison stands. No recipe text reaches 0.098 normalized, so the recipe genre does not account for all of Currier B's coupling. The two prose recipe books, however, exceed every CATMuS manuscript (0.080 and 0.087 against 0.069). On **raw** bits they exceed Currier B outright.

**Reading.** Fifteenth-century English recipe prose, written in formulae such as *take… and caste þer-to… and serue it forth*, couples the end of one word to the start of the next as strongly as Currier B does, and more. Per bit of available uncertainty, Currier B stays about 10–30% above the strongest recipe book measured (0.098–0.112 against 0.087–0.089). The genre explanation is therefore partly supported. A formulaic, list-like technical text gets most of the way to Currier B's coupling, verse recipes do not, and a gap remains that these four texts do not close. These are English editions with normalized letter forms; Latin and Romance receptaria transcribed as written would test the idea more directly.
