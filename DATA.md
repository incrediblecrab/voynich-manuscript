# Using the local collection

The [source catalogue](sources.tsv) records the creator, date or edition, evidence type, URL, local path where available, and what each item is good for. A blank local path means **linked, not downloaded**. The initial collection is a November 27, 2026 snapshot; the original word-box release, native f32r image and f102r2 jar crop were added on November 28. The [SHA-256 inventory](data/SHA256SUMS) pins the raw files; the indexes are derived and can be rebuilt offline.

| Resource | Use |
|---|---|
| [Yale reading copy](https://collections.library.yale.edu/pdfs/2002046.pdf) and [IIIF manifest](data/yale/ms408-manifest.json) | Complete normal-light digitization of the surviving object, not the 2016 commercial facsimile book. The PDF has one catalogue page before the images. Use the manifest’s full-size images for details that are indistinct in the PDF. |
| [Marci letter](data/yale/marci-letter.pdf) and [its manifest](data/yale/marci-manifest.json) | Separate Yale object **2041454**, not a missing or unnumbered folio of the codex. The letter PDF has a catalogue sheet and two image pages. |
| [Laboratory reports](#files-not-in-the-public-repository) | The Arizona report is Hodgins’s signed letter as made public by Zandbergen; see figure 7, not a popular summary. The Yale-hosted McCrone document is a scan of the six-page letter and two-page sample table; the numerous photomicrographs referenced in the text are not in this copy. |
| [Six transliterations and the IVTFF 2.0 specification](data/ivtff/) | Original file bytes, comments, alternate readings, page headers and locus identifiers intact. Do not concatenate the editions or treat their agreement as six independent observations. |
| [Historic cryptology](#files-not-in-the-public-repository) | D’Imperio’s 1978 monograph and the Guy–Reeds edition of the main text of Currier’s two 1976 contributions. The latter is not the whole seminar; the separate tables are linked from [the editor’s page](https://www.voynich.nu/extra/curr_pdfs.html). |
| [VOY 2022 papers](data/voy2022/) | The two keynotes and all 16 contributed papers. The [publisher’s contents](https://ceur-ws.org/Vol-3313/) and [local catalogue](sources.tsv) identify them by author and title. |
| [Multispectral release](https://drive.google.com/drive/folders/1mNQGKQDSCR4M_c2M2JrsU5soghvYwMig?usp=sharing) | External, not mirrored. Distinguish the very large raw spectral bands, processed images, and true-color derivatives. The [release notes](https://manuscriptroadtrip.wordpress.com/2024/09/08/multispectral-imaging-and-the-voynich-manuscript/) give the method and requested credit. This is a selected ten-page study, not a multispectral scan of all 213 Yale canvases. |

[Parchment measurements as CSV](data/parchment-measurements.csv) transcribes table 2 of the Arizona letter. Four leaves gave five determinations because leaf 68 was run with and without solvent extraction. BP means uncalibrated radiocarbon years before 1950; the uncertainties here are one standard deviation. There is a wording inconsistency on p. 3 about which determination was excluded. Table 2 and figure 6 identify **550 ± 35 BP** as the treated measurement plotted for leaf 68, and the weighted mean in figure 7 is consistent with that row, not the untreated **488 ± 35 BP**. The CSV preserves both. The calendar intervals reported in the dossier are the lab's original IntCal04/OxCal calibration, not a new calibration.

## Files not in the public repository

The public repository does not redistribute the Yale facsimile PDF (113 MB, over GitHub's file limit), the two laboratory reports, the two historical cryptology PDFs, or the comparison texts and third-party code in `data/controls/` whose terms are not recorded as open. Their manifests and notices are tracked. Run `python3 scripts/fetch_sources.py` to download every file with a direct URL and verify all present files against [data/SHA256SUMS](data/SHA256SUMS); it lists the rest with the page to obtain them from. Tracked third-party material: the IVTFF transliterations (CC0), the VOY 2022 papers (CC BY 4.0), the Voynichese word boxes (Apache 2.0), the Gaskell-Bowern nonsense archive (modified MIT, notice included), and images of the public-domain manuscript from Yale (*Cipher manuscript*, Beinecke MS 408, Yale University, Beinecke Rare Book and Manuscript Library). Yale's [Open Access policy of May 10, 2011](https://news.yale.edu/2011/05/10/digital-images-yale-s-vast-cultural-collections-now-available-free) makes images of public-domain collection items freely available: "no license will be required for the transmission of the images and no limitations will be imposed on their use." The item's IIIF manifest carries only a generic copyright notice.

## November 30, 2026 additions

- [CATMuS Medieval](data/controls/catmus/NOTICE.txt), text only: 194,808 lines from 346 parquet files, extracted by `python3 scripts/catmus_lines.py` (needs `huggingface_hub` and `pyarrow`; reads only the text columns over HTTP). CC BY 4.0, tracked.
- [Ryan Allen's glyph map](https://ryanallen.com/voynich/glyph-map.html), release of November 22, 2026: `scripts/fetch_sources.py` downloads it to `experiments/allograph/cache/` (gitignored); unzip it there before running `scripts/allograph.py`.
- [scripts/vms_corpus.py](scripts/vms_corpus.py) is the shared line loader for the November 30 experiments; its docstring fixes the token policy. Every runner excludes the [lockbox](data/index/lockbox-2026-11-30.csv) unless told otherwise.

## Which transliteration?

Start with **ZL** if you need spatial and scribal metadata, and **IT** if you want to check sensitivity to a different human reading in a related alphabet. **GC** is a useful further comparison because its `v101` alphabet groups signs differently. **RF** is a convenient reference, not an independent arbiter. The precise source filenames matter more than the shorthand “an EVA text.”

| Code | Local edition | Origin | Page/panel headers | Loci |
|---|---|---|---:|---:|
| FG | [FG2a-n](data/ivtff/FG2a-n.txt) | Friedman’s First Study Group, via Reeds and Guy; deliberately concentrated on running text | 202 | 4,060 |
| CD | [CD2a-n](data/ivtff/CD2a-n.txt) | Currier and D’Imperio; partial coverage, Currier alphabet | 131 | 2,196 |
| IT | [IT2a-n](data/ivtff/IT2a-n.txt) | Takahashi’s reading as transmitted in the Landini–Stolfi interlinear file; **not** all later changes to his own edition | 225 | 5,215 |
| ZL | [ZL3b-n](data/ivtff/ZL3b-n.txt) | Zandbergen’s edition from the EVMT project with Gabriel Landini; extended EVA | 227 | 5,385 |
| GC | [GC2a-n](data/ivtff/GC2a-n.txt) | Glen Claston, `v101`; do not compare raw character counts one-to-one with EVA | 226 | 5,367 |
| RF | [RF1b-e](data/ivtff/RF1b-e.txt) | Combined ZL/GC reference transliteration, version 1b in extended EVA | 227 | 5,385 |

Counts are local record counts, not percentages of the physical book or words. A *locus* is one editorially identified unit of writing, often a line, sometimes a label. For example, `<f1r.2,+P0>` locates the second locus on f1r, a line of paragraph text. `P`, `L`, `C`, `R` distinguish paragraph text, labels, circumferential and radial writing. A period is a confident space; a comma is an uncertain one. `<->` marks interruption by a drawing; `[a:b]` represents alternative readings, not an instruction to append both. Read [specification §§5–6](data/ivtff/IVTFF_format.pdf) before tokenizing. The editor records cases where a shine-through label and later marginal additions were removed from some editions but survive in others. [Version notes](https://www.voynich.nu/transcr.html#links)

## Finding a passage

1. Use [pages.csv](data/index/pages.csv) for the IVTFF name, historical quire number, bifolium number **within that quire**, illustration class, Currier class, Davis hand tag and number of loci per edition. Page metadata are from the ZL headers, not fresh scholarly assignments. Blank Currier means unassigned; `@` as a hand means consult the inline tags. A blank edition cell means the page header is absent.
2. Resolve `candidate_image_oids` in [canvases.csv](data/index/canvases.csv). It supplies the verbatim Yale label, dimensions, **1-based PDF page**, Yale viewer URL, full JPEG URL and IIIF Image API endpoint. PDF page numbers refer to the specific local download. The image ID is more durable than a PDF page number.
3. Multiple candidate IDs are intentional. The index matches the named **side**, not the individual folded panel, and does not infer a crop. For instance, `f70v1` and `f70v2` both point to Yale’s two exposures labelled `70v (part)`. Inspect them before pairing text with a picture. `fRos` is the documented special case, Yale `85v and 86r (foldout)`, image **1006231**.

Illustration codes in the editor’s metadata are `H` herbal, `A` astronomical, `Z` zodiac, `B` biological, `C` cosmological, `P` pharmaceutical, `S` marginal stars and `T` text only. These describe individual pages/panels; they are more useful for sampling than assigning every folio in a large range the same class. The same letter can mean different things in different fields.

## Reproducing the first measurement

From the workspace root, using Python 3 and the standard library:

```sh
shasum -a 256 -c data/SHA256SUMS
python3 scripts/build_indexes.py
```

The script rebuilds [the scan index](data/index/canvases.csv), [the page index](data/index/pages.csv), [coverage by edition and locus type](data/index/editions.csv) and [the herbal comparison](data/index/herbal-markers.csv). It reads these snapshots, not arbitrary future IVTFF dialects. For the comparison it matches **the complete locus identifier** between IT and ZL, restricts to `P` on `H` pages of the same Currier class, removes only `<%>` and `<$>`, then requires the entire payload in both editions to match `[a-z]+(?:\.[a-z]+)*`. Only then does it split on periods and count the exact forms `chedy` and `daiin`. It never chooses an alternative reading or guesses a word boundary. The cost is substantial exclusion of difficult lines; this is a sensitivity check, not a full-manuscript frequency estimate.

## Reproducing the spatial and page-transfer work

From the workspace root, verify `data/SHA256SUMS` and build the original indexes as above. Then run:

```sh
python3 scripts/compare_boundaries.py
python3 scripts/page_transfer.py
python3 scripts/spatial_pilot.py
PYTHONPATH=scripts python3 -m unittest discover -s tests
```

The first two commands use only the standard library. The SVG builder uses Pillow to embed a PNG crop of the pinned Yale JPEG. Everything runs offline. Open [f32r-line6.svg](data/spatial/f32r-line6.svg) directly in a browser. Its [annotation JSON](data/spatial/f32r-line6.json) records approximate boxes in **native Yale pixels**, top-left origin, `x,y,width,height`. One box can cover more than one EVA letter; some boxes overlap in horizontal extent. No OCR engine or independent paleographer certified the eleven proposed sign groups. The image bytes, not the boxes, are the evidence.

[Spatial coverage](data/index/spatial-coverage.csv) inventories the [original Voynichese Project XML](data/spatial/voynichese_data.zip), retaining its **own** coordinate frame. The project releases the XML under Apache 2.0; preserve the notices in the archive. For example, its f32r frame is 1,165 × 1,500, while the Yale canvas is 2,734 × 3,731. Their aspect ratios differ. No mapping between these frames is asserted. The ZL/IT [case list](data/index/boundary-cases.csv) uses one-based **EVA-letter offsets after which a dot occurs**, not pixel values or glyph indices. [The page audit](data/index/boundary-audit.csv) includes zero-count pages and the shared-locus denominator.

For the [gathering comparison](TRANSFER.md), the [band](data/index/transfer-bands.csv) and [sheet](data/index/transfer-sheets.csv) outputs report bits per adjacent EVA-letter transition. Empty scores mean not evaluated, never zero. The [upstream patch and replication commands](CONTRIBUTIONS.md) concern a separate published data snapshot, not the input to these commands.

## Reproducing the disputed-space measurement

The public viewer’s runtime boxes and 636 × 900 color images are a different edition from the 2014 XML. [Pilot input hashes and origins](data/gap-study/assets.csv) cover the 70 pages with disputes; the [disjoint extension](data/gap-study/atlas-assets-extra.csv) covers the other 153 runtime pages. Third-party viewer thumbnails and transcriptions retain their source attribution and terms. The measured pixels come from the Yale PDF, not the viewer thumbnails. Run these from the root with Pillow, NumPy, OpenCV, and pypdf available; no further downloads are needed with the checked inputs:

```sh
python3 scripts/gap_assets.py
python3 scripts/gap_register.py
python3 scripts/gap_join.py
python3 scripts/gap_packet.py
python3 scripts/gap_score.py measure
python3 scripts/gap_score.py analyze
python3 scripts/gap_reader_packet.py
```

`gap_register.py` fits a two-dimensional affine transform to reciprocal image-feature matches in alternating 80-pixel viewer squares; the other squares supply the residual check. Fewer than 16 fitting inliers or 16 check landmarks, a median residual over 1.5 viewer pixels, a 90th percentile over four, or an implausible transform preclude placement. Each proposed juncture needs two check landmarks within 75 viewer pixels with residual at most three. PDF-to-native scaling uses the photograph’s actual dimensions and the Yale manifest. `gap_assets.py --restore` can restore missing assets only if their published bytes still match the recorded hash; `--atlas` verifies the separate extension. The [blinded reader plates](data/gap-study/reader/plates/) contain no editor labels. Do not give readers the neighboring key file. Raw crop and overlay reuse remains subject to Yale’s terms; do not assume that the repository code license covers the scans.

## Recognizable word images

[Example plate](data/minim/word-examples.svg) · [Selection and results](MINIM-PROTOCOL.md#results). `scripts/minim_samples.py` rebuilds the 64 × 32 Yale word crops; `scripts/minim_recognize.py` scores the fixed held-out-sheet tests and `--balanced-pool` writes separate exploratory results. `scripts/minim_plate.py` selects examples without reading predictions and links each one to the atlas. To include the population extractor’s pytest fixtures as well as the unittest suites, run `PYTHONPATH=scripts python3 -m pytest -p no:cacheprovider -q tests`.

## Browsing and rebuilding the word atlas

Open [the atlas](data/atlas/index.html) directly in a browser. To rebuild after the pilot registration above, run `python3 scripts/gap_assets.py --atlas`, `python3 scripts/gap_register.py --atlas`, and `python3 scripts/word_atlas.py`. The [word table](data/atlas/words.csv.gz) keeps every original zero-based viewer index. An accepted row has the four corners in clockwise order in Yale native pixels; an unplaced row has a status and blank native coordinates. Runtime and 2014 XML counts differ because these are different editions. A passed image alignment corroborates a location, not the editor’s reading or the completeness of the transcription.

The [test of immediately adjacent spellings](COPY-PROTOCOL.md) uses [Gaskell and Bowern’s released materials](https://github.com/danielgaskell/voynich/tree/d076a7d081f35098fa405928239595afd2e75927). `data/controls/` contains their unmodified nonsense archive and notice, the two selected comparison texts (`kjv.txt` and `leechbook.txt`), and the accompanying provenance for the meaningful texts. Those two comparison texts are byte-for-byte copies of the `Historical - English - Literary - NT (KJV)` and `Historical - Anglo-Saxon - Technical - Leechbook` members. For the [known-origin calibration](KNOWN-ORIGIN-PROTOCOL.md#results), the [member manifest](data/controls/historical-works/members.csv) references those same two files and seven additional historical technical-text members, not duplicate copies; the original `meaningful.zip` at the cited revision had SHA-256 `684edcf2a4e6abe08ce85b147c38d0e0dc5d48bd4d56cf81276c1251444342bd`. Nested input hashes are verified by the runner. Their [source notice](data/controls/meaningful-sources.txt) is distinct from the [modified MIT notice for the nonsense archive](data/controls/gaskell-bowern-notice.txt).

## Known-key cipher control

`data/controls/naibbe/` contains the exact [published Greshko files](https://github.com/greshko/naibbe-cipher/tree/5145f526b52741a6dca14201147f687e62c7162e) used in the [known-plaintext experiment](NAIBBE-CONTROL.md). `inputs.csv` lists per-file hashes, source URLs and paths; its own digest is in `data/SHA256SUMS`. The upstream README was retained byte-for-byte under `author-notice.txt`. Run `python3 scripts/naibbe_control.py` to check the hashes and regenerate the corpus ledger, exact candidate sets, and summaries. The `nathist_pre_encryption_respaced_plaintext.txt` file is the normalized Latin group reference, not the output of the decoder being tested and not evidence for a translation of the Voynich manuscript.

**Attribution and reuse.** Cite the scans as *Cipher manuscript (Voynich manuscript), General Collection, Beinecke Rare Book and Manuscript Library, Yale University*, with shelfmark, folio and image ID. Retain the [Yale use terms](https://guides.library.yale.edu/about/policies/access); no blanket licence is asserted here. Zandbergen explicitly releases the **transliteration files** under [CC0](https://www.voynich.nu/roadmap.html#cop); that does not relicense fonts, articles or third-party scans. The 2022 conference papers retain their authors’ [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) terms and credits. The lab reports and historical PDFs retain their own notices. For multispectral material credit *The Lazarus Project and The Chester F. Carlson Center for Imaging Science at Rochester Institute of Technology*, plus Beinecke MS 408 and the folio.
