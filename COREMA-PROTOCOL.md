# German recipe manuscripts as written: do they match Currier B in size and shape?

Registered December 1, 2026, 11:15 a.m., before any CoReMA text was extracted or measured. Part of the [November 30 run](RUN-2026-11-30.md), second session.

**Why.** The [genre test](GENRE-PROTOCOL.md#result) found English recipe editions matching Currier B's edge-glyph coupling in **size** but not in **shape**. In Currier B one junction, `-y` | `q-`, carries 47% of the coupling; in the recipe editions the top pair carries 12–13%. Those were 19th-century editions with normalized letter forms. A closer test uses recipe manuscripts transcribed as written, from a milieu plausible for MS 408.

**Data.** [CoReMA, Cooking Recipes of the Middle Ages](https://gams.uni-graz.at/context:corema) (Universität Graz; text licensed CC BY 4.0): about 60 German recipe manuscripts of the 14th–16th centuries in hyperdiplomatic TEI, with every abbreviation encoded as its mark (`<am>`) and its expansion (`<ex>`), and long s and r rotunda kept. **Provenance note:** the TEI headers record revisions made by language models in September and October 2026, documented as encoding repairs: empty glyph elements filled from the project's own character declaration, and broken references fixed. They are not changes to readings. They are disclosed here and not otherwise corrected.

**Extraction.** The diplomatic layer: the text as written, abbreviation marks kept, editorial expansions (`<ex>`) dropped, glyph elements as their characters, lines broken at `<lb/>`. Recipe text only, no headers or notes. Tokens and units as in [scripts/scribal_coupling.py](scripts/scribal_coupling.py) (lowercase, edge punctuation stripped, grapheme clusters as units). Ten hash-chosen lines per manuscript are read before any coupling is computed.

**Statistics.** Per manuscript with at least 2,000 within-line edge pairs: raw and normalized coupling at N = 2,000, and the **top-pair share**, the share of raw mutual information carried by the single largest (last unit, first unit) cell.

**Dry run of the rules (run before registration, on texts already in the repository).** Top-pair share: CATMuS graphemic manuscripts at most 0.285 (Paris, BnF, esp. 161); English recipe editions 0.12–0.13; *Pricke of Conscience* 0.19; Currier A 0.18; **Currier B 0.47**. Normalized coupling: *Forme of Cury* 0.089, Harley 4016 0.087; Currier B's registered grid range 0.084–0.112.

**Decisions.**
- **Size:** CoReMA recipe manuscripts reach Currier B if any has normalized coupling ≥ 0.084, the lowest registered Currier B cell.
- **Shape:** they match Currier B's shape if any manuscript has both normalized coupling ≥ 0.084 **and** a top-pair share ≥ 0.30.
- Both are reported with the number of eligible manuscripts and their dates.

**Limits.** German, not Latin or Romance. CoReMA covers cookery, not medical receptaria. The model-made encoding repairs affect only how abbreviation marks are represented, which is part of what this test measures.
