# A Middle French craft and recipe manuscript as written: size and shape

Registered December 1, 2026, 1:10 p.m., before the text was measured. Part of the [November 30 run](RUN-2026-11-30.md), third session.

**Text.** BnF Ms. Fr. 640, the Making and Knowing Project's diplomatic ("tc") transcription ([repository](https://github.com/cu-mkp/m-k-manuscript-data), file `allFolios/txt/tc/all_tc.txt`). Middle French technical and recipe writing that keeps the manuscript's spelling. Licence unclear: the repository has no licence file, Zenodo record 4724101 says "other-open", and the project's code mentions CC BY-NC-SA 4.0. The text is therefore used **locally only** (`experiments/making-knowing/cache/`, gitignored); only derived statistics are published. Braced editorial expansions (`gra{n}deur`) are dropped, so abbreviation marks are lost. That makes this a spelling-as-written control, not an abbreviation-as-written one.

**Statistics and decisions.** Exactly as in the [CoReMA test](COREMA-PROTOCOL.md): raw and normalized coupling at N = 2,000 and the top-pair share. **Size** reached if normalized ≥ 0.084; **shape** matched if normalized ≥ 0.084 and top-pair share ≥ 0.30. Extraction by a Copilot-written script, checked by 30 hash-chosen sample lines read before measurement.

## Result

Run December 1, 2026, 1:15 p.m. Extraction by [scripts/mk_extract.py](scripts/mk_extract.py), drafted by a Copilot worker and run here. It drops editorial bracketed headings and `[illegible]`, keeps struck-through letters as written, and drops braced expansions. The export does not separate the manuscript's line breaks from export wraps, so input lines are kept as given. All 30 sample lines read before measurement were manuscript text. 21,791 lines, 101,780 within-line edge pairs. [Values](data/index/making-knowing-coupling.json).

| | Raw bits (N = 1,000 / 2,000 / 4,000) | Normalized, N = 2,000 | Top-pair share |
|---|---|---:|---:|
| BnF Ms. Fr. 640 | 0.088 / 0.101 / 0.106 | 0.031 | 0.141 (`r`→`l`) |

**Size: not reached** (0.031 against 0.084). **Shape: not matched** (14%). This late-16th-century French craft and recipe book couples adjacent words about as strongly as an ordinary CATMuS manuscript. Its loss of abbreviation marks and its uncertain line breaks may both lower the figure somewhat; neither would bring it near Currier B.
