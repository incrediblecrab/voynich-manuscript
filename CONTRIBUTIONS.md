# Local contributions for maintainer review

Status on November 28, 2026: local drafts. No issue, comment, fork, lease, or pull request was created. A public repository is not necessarily maintained; an open issue is not an invitation to replace an editor’s reading without evidence.

## 1. A tested fix for the spacing study

**Suggested PR title: Skip nonadjacent pairs when transferring ZL separators to image boxes.** Target: [Rozanova and Temerev’s `voynich-units` reproduction package](https://github.com/lrozanova/voynich-units), [source revision](https://github.com/lrozanova/voynich-units/blob/956a7c4fc39981f4d116fa3f4edfccce6d065571/analysis/reproduce_headlines.py#L322-L348). MIT-licensed code; the third-party data have separate terms. The repository has an issue tracker and is not archived. The scientific result this concerns is §3.4 of [the preprint](https://arxiv.org/abs/2608.17096); this check covers its primary coordinate comparisons, not all figures or the separate direct-ink audit.

`zl_folio_tokens()` filters unreadable tokens before returning a separator for each retained token. In `a.x?x,b,c`, the original code retains `a,b,c` and reports the dot after `a` as the separator between `a` and `b`. They are not neighbors. Holding the retained token sequence fixed preserves the existing word alignment; the [patch and regression test](contributions/voynich-units-skip-nonadjacent.patch) mark only such a jump ineligible for a gap measurement.

On the checked-out data the change removed two measurements, both marked certain. These are the affected original spans, not readings reconstructed from a model:

| ZL locus | Original span | Which two tokens were treated as adjacent |
|---|---|---|
| `f103r.5,+P0` | `shedy.yt???.rkar` | `shedy` and `rkar` |
| `f111v.15,+P0` | `otain.?.l` | `otain` and `l` |

| Coordinate comparison | Original code | Patched code |
|---|---:|---:|
| Aligned visual tokens | 28,626 | 28,626 |
| Certain separators | 21,081 | 21,079 |
| Uncertain separators | 1,146 | 1,146 |
| Total separators | 22,227 | 22,225 |
| Probability a certain box gap exceeds an uncertain one, with ties half-weighted (AUC) | 0.905279 | 0.905274 |

The published **0.905** holds at the reported precision. These figures concern the authors’ coordinate files, not a substitute run on the differently scaled 2014 XML. [Original run](contributions/spacing-before.json) · [Patched run](contributions/spacing-after.json). No inference about word meaning changes.

To reproduce, use a disposable clean checkout at the linked revision with NumPy and Matplotlib available. From this workspace:

```sh
repo=/path/to/clean/voynich-units
python3 scripts/check_upstream_spacing.py "$repo"
git -C "$repo" apply --check "$PWD/contributions/voynich-units-skip-nonadjacent.patch"
git -C "$repo" apply "$PWD/contributions/voynich-units-skip-nonadjacent.patch"
python3 -m unittest discover -s "$repo/tests" -p test_coordinate_tokens.py
python3 scripts/check_upstream_spacing.py "$repo"
```

## 2. A scan and source records for an existing transcription issue

**Suggested follow-up to [Voynichese Project issue 14](https://github.com/voynichese/voynichese/issues/14), not a new issue.** The reporter already identified the missing uncertainty marks and suggested the bottom jar. The evidence to add is the original XML geometry, the exact IVTFF loci, and a native-resolution image another reader can inspect.

On f102r2, look at [Yale image 1006251](https://collections.library.yale.edu/catalog/2002046?child_oid=1006251). Its catalogue label is `101v (part) and 102r`; the jar is on the right-hand panel. This [560 × 950 native-pixel crop](https://collections.library.yale.edu/iiif/2/1006251/5190,1820,560,950/full/0/default.jpg) shows three stacked lines on the green body of the lower jar. [Offline crop](data/yale/f102r2-lower-jar-1006251.jpg). Source: *Cipher manuscript*, Beinecke MS 408, Yale University, Beinecke Rare Book and Manuscript Library.

| Zero-based index in `data/f102r2.xml` | XML value | XML `x,y,width,height` | Matching IT entry | ZL entry at the same locus |
|---:|---|---|---|---|
| 129 | `dedloy` | `218,987,52,36` | `.13,@Lc`: `de?d?loy` | `loeekadag` (editor: top) |
| 130 | `osal` | `270,987,33,36` | `.14,+Lc`: `?o??sal` | `oshea??l` (middle) |
| 131 | `ralr` | `303,987,35,36` | `.15,+Lc`: `ra??l?r?` | `so???dch` (bottom) |

The three XML rectangles touch end to end on **one horizontal row**. Removing `?` from each IT record gives the three XML strings exactly. That documents the correspondence, not how the data exporter was implemented. The stacked placement and ZL’s location notes support the reporter’s identification; the paint and faint ink do not warrant declaring either set of characters correct. Suggested remedy: retain the alternate readings and uncertainty, mark the present rectangles unreliable for spatial analysis, and locate new rectangles on the project’s own image before editing coordinates. The XML page and the current Yale canvas do not share an origin or scale. [Original word-map documentation and download](https://github.com/voynichese/voynichese/blob/wiki/DataSets.md) · [IT edition](https://www.voynich.nu/data/IT2a-n.txt) · [ZL edition](https://www.voynich.nu/data/ZL3b-n.txt).

## 3. A review packet that preserves disagreement

[Download the local annotation collection](contributions/disputed-spaces.jsonld) or [read its CSV inventory](data/index/disputed-space-export.csv). It identifies **14 whole-word regions on 13 Yale canvases**, covering 16 places where ZL inserts a stop inside the group reported by IT. On `f68v3.1,@P0`, for example, the same region carries IT `sholschey` and ZL `shol.s.chey`. A reviewer can locate the writing without accepting either segmentation. The six other reverse-direction disputes lack an eligible region and are not given an invented one. See the [complete exclusion ledger](data/index/hidden-split-offsets.csv).

The JSON-LD uses the [W3C Web Annotation Data Model](https://www.w3.org/TR/annotation-model/): a single embedded page, one `Annotation` per region, one Yale canvas target with one four-corner `SvgSelector`, and two labeled `TextualBody` records citing their respective editions. Neither body is the preferred reading. No translated words, raster images, LLM predictions, or proposed split-pixel positions are included. Local UUIDs identify the annotations without implying Yale hosts or endorses them. Yale supplies the photographs and canvas frame; the Voynichese Project supplies the original word locations, preserved in Rozanova and Temerev’s dataset; the IT and ZL sources are cited in each body.

Reproduce with `python3 scripts/export_disputed_spaces.py`. All 14 selectors were parsed in an offline browser and matched corner-for-corner to the rendered atlas polygons and dimension-for-dimension to Yale’s manifest. This is a local exchange artifact, **not** a modified Yale manifest, a test of every IIIF client, or a request that maintainers replace their text. The next useful input is an independent reader’s review of the particular regions, not model votes copied into the record.

## 4. A candidate decoder fix with an explicit tradeoff

**Suggested title: Let a two-token fallback recognize composed prefix–suffix words as halves.** Target: [Greshko’s original `decrypt_naibbe.py`, lines 106–135](https://github.com/greshko/naibbe-cipher/blob/5145f526b52741a6dca14201147f687e62c7162e/decrypt_naibbe.py#L106-L135). This is a fix for a modern demonstration cipher tested on known Latin; it does not claim to decipher the manuscript. The [minimal patch and regression test](contributions/naibbe-compound-halves.patch) remove two membership guards. Those guards admit only strings that are printed separately in the component table, even though concatenating a legal prefix and suffix can produce another perfectly decodable word. The existing per-half decoder already rejects invalid words and is called with `compound=False`, so the proposed change does not add recursive splitting or change whole-token preference.

In the [pinned sample](NAIBBE-CONTROL.md), displayed token 1 of line 7 is `otedycthes`. The recorded original groups were `i ll`. With default settings upstream printed `[?]`; the patched decoder prints `i ll*`. Before and after the patch, decoding the intact 34,764-token file reproduced the author’s published 89,220 bytes exactly. The new synthetic test failed on pristine upstream and passed after `git apply`.

| Default-mode result on the 33,750 displayed tokens with space loss | Measured change |
|---|---|
| 32,765 tokens with no deleted internal space | All output strings unchanged |
| Previously unknown two-group merges | 715 now include the true letters: 528 unique, 187 ambiguous |
| Previously resolved two-group merges | 77 previously unique readings gained alternatives; none lost the true candidate |
| Starred preference | On **51** previously resolved tokens the star moved from a correct option to an incorrect one. On **117** newly resolved tokens the star also missed the truth. |
| Longer merges / atomic priority | All 28 three- or four-group merges stayed unknown. The 23 incorrect atomic readings of two-group merges still bypass fallback. |

The asterisk means *most evenly split ciphertext*, not *best-supported Latin*. On line 6, displayed token 4, `okalols` changed from `l er*` (true) to `(ed mq*|l er)`: the correct reading survives but is no longer starred. The two-line change is suitable for a maintainer who wants a more complete candidate set. It is not safe to advertise as an improvement to top-choice accuracy on already resolved tokens. Both default and expanded modes were run, with separate results; counts above refer to default mode only. No upstream expectation about this tradeoff is assumed.

Reproduce locally with `python3 scripts/check_naibbe_patch.py`. It checks input hashes, applies the patch to an unmodified temporary copy, runs its regression tests, checks the complete original-file decode, and measures both modes against known letter groups. [All counts](data/index/naibbe-patch-impact.csv) · [Every changed token and both outputs](data/index/naibbe-patch-changed.csv). Nothing has been sent to the maintainers.

## Where to contribute next

| Repository | Why approach it, and on what terms |
|---|---|
| [Voynich Swarm](https://github.com/Ayan-Bandyopadhyay/voynich-swarm/blob/main/CONTRIBUTING.md) | Explicitly welcomes outside experiments and code. Its protocol requires a leased task, one experiment per PR, and a local practice check; code changes go through human review. [PR 851](https://github.com/Ayan-Bandyopadhyay/voynich-swarm/pull/851) already inventories drawings on f101v. Do not duplicate it or pass off our full-corpus exploratory work as an experiment blind to that project’s test material. An image-locator or transcription-disagreement task agreed with the maintainers would fit. A pass there is a pass on the project’s test, not scholarly acceptance of a decipherment. |
| [`lrozanova/voynich-units`](https://github.com/lrozanova/voynich-units) | Best fit for the tested fix above. This is a paper’s reproduction archive; offering a small patch and both results lets the authors decide whether to keep the deposited version unchanged and document an erratum instead. |
| [Voynichese Project](https://github.com/voynichese/voynichese/issues) | The data documentation invites corrections through the tracker. Use the existing thread for the jar, not a competing word map. The code repository showed no push after 2016, so do not assume a reply or prompt merge. |
| [Yale Digital Humanities Lab](https://github.com/YaleDHLab/voynich) | Useful prior art with viewer data, but its README says the repository is archived and will receive no further updates. Cite it; do not plan a PR there. |
