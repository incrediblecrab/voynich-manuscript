# Is the edge-glyph coupling a scribal habit? A test against manuscripts as written

Registered November 30, 2026, before any coupling was computed on these controls. Part of the [November 30 run](RUN-2026-11-30.md).

**Background.** The last sign of one Voynich word predicts the first sign of the next more strongly than in any prose control: about 0.2 bits in ZL ([Rozanova and Temerev 2026](https://arxiv.org/abs/2608.17096); [Schwartz 2026](https://bootloops.ai/voynich.pdf); [Zhang and Sheng 2026](https://arxiv.org/abs/2610.34499)). No proposed generator reproduces it. Every comparison so far used modern editions or texts reduced to a–z, which remove what fifteenth-century scribes actually wrote: suspension and contraction marks concentrated at word ends, special initial forms (ꝯ, ꝑ), positional letter forms, and the scribe's own word division. A [literature check](RUN-2026-11-30.md) found no measurement on graphemic transcriptions of real manuscripts.

**Question 1.** Do medieval manuscripts transcribed as written reach the Voynich coupling? **Question 2.** Within the same manuscript, does keeping the scribal signs raise the coupling over a letters-only version? **Question 3 (line ends).** Are Voynich line-final tokens fragments, as split words are in medieval manuscripts?

**Texts.**
- MS 408: ZL paragraph lines outside the [lockbox](data/index/lockbox-2026-11-30.csv), clean tokens; Currier A and B separately. Units: EVA letters (primary) and the units `ckh cth cph cfh ch sh` + single letters (secondary).
- [CATMuS Medieval 1.6.0](data/controls/catmus/NOTICE.txt): main-zone default lines of every manuscript (shelfmark) dated to the 13th–16th centuries, in every language. Version G (graphemic): text as given, units are Unicode grapheme clusters (a base character with its combining marks). Version L (letters only): NFD, combining marks removed, only a–z kept, empty tokens dropped. Punctuation-only tokens are removed from both.
- Meaningless and mechanical controls: the pooled Gaskell–Bowern human nonsense documents (letters only), and the Naibbe ciphertext of Pliny.

**Coupling statistic.** For a text, all adjacent token pairs within a line. Draw 2,000 pairs without replacement; compute the plug-in mutual information between the last unit of the first token and the first unit of the second; subtract the mean over 20 permutations of the second tokens among the drawn pairs. Average over 20 draws. Texts with fewer than 2,000 pairs are excluded and listed. Secondary normalization: divide by the smaller of the two edge entropies.

**Line-end statistic.** Per text, draw 300 lines (texts with fewer are excluded). A token is an orphan if its letters-only type occurs nowhere else in the text, counting the whole text, not only the drawn lines. Report line-final orphan rate minus line-medial orphan rate, and line-initial minus medial, averaged over 20 draws. MS 408 additionally gets the ordered-line rejoin check: the share of line-final + next-line-initial concatenations that form a type attested inside lines, against the same share for line-final tokens paired with random other line starts on the same page.

**Decisions fixed now.**
- Q1: report the share of eligible CATMuS manuscripts whose version-G coupling is at least MS 408's, for A and B. "Within the range of scribal practice" if that share is at least 5%; otherwise "exceeds every/most manuscripts as written".
- Q2: paired sign test over manuscripts, G minus L; report the median difference.
- Q3: descriptive comparison of orphan excess; the rejoin check passes for "split words present" only if the observed share exceeds the same-page null by at least 5 percentage points.

**Limits.** CATMuS lines carry no order, so coupling across line breaks cannot be measured on the controls. Transcription conventions differ between CATMuS projects. Matching one statistic does not identify a language or show meaning, and failing to match does not show the opposite.

## Result

Run December 1, 2026, 12:00 a.m. with [scripts/scribal_coupling.py](scripts/scribal_coupling.py). An independent implementation written from the protocol alone by a separate worker agreed on every coupling value to within 0.02 bits; its line-end figures differ by up to about 0.03 on 12 manuscripts, all from a definitional difference over tokens made only of abbreviation signs. Eligible CATMuS manuscripts: 109 in version G (graphemic), 103 in version L (letters only), 13th–16th century, seven languages.

**Q1. Currier A sits inside the range of manuscripts as written; Currier B sits above almost all of them.**

| Text | Coupling, bits | Normalized | Share of the 109 graphemic manuscripts at or above it | Same, letters-only versions (103) |
|---|---:|---:|---:|---:|
| MS 408, ZL Currier A | 0.114 | 0.042 | 24.8% (raw), 11.9% (normalized) | 12.6% |
| MS 408, ZL Currier B | 0.251 | 0.111 | 1.8% (raw: 2 manuscripts), 0% (normalized) | 0% |
| Gaskell–Bowern human nonsense, pooled | 0.034 | 0.008 | | |
| Naibbe ciphertext of Pliny | 0.001 | 0.000 | | |
| CATMuS graphemic: median, 90th percentile, maximum | 0.085, 0.188, 0.295 | 0.025, 0.044, 0.069 | | |

The two graphemic manuscripts that reach Currier B's raw value are Paris, BnF, lat. 16204 (13th-century Latin, 0.295) and esp. 480 (13th-century Castilian, 0.254). No 14th- or 15th-century manuscript does (40 and 31 eligible). Under the protocol's 5% rule, Currier A is "within the range of scribal practice" and Currier B "exceeds most manuscripts as written". With entropy normalization, which removes the effect of a larger graphemic alphabet, Currier B exceeds every manuscript. Using EVA glyph units instead of letters changes the MS 408 values by at most 0.006 bits.

**Q2. Writing as the scribe wrote raises the coupling.** Graphemic exceeded letters-only in **99 of 103** manuscripts (two-sided sign test p ≈ 9 × 10⁻²⁵), median +0.023 bits. In some heavily abbreviated books the rise is large: London, BL, Cotton Nero E VI (15th-century Latin) goes from 0.086 to 0.201. Comparisons of MS 408 against modern normalized editions therefore overstate how unusual its coupling is. That matters for Currier A and does not rescue Currier B.

**Q3. Line ends.** MS 408's line-final orphan excess (0.127 A, 0.129 B) is inside the graphemic manuscripts' range (median 0.148, 10th–90th percentile 0.091–0.417). Its line-initial excess (0.119 A, 0.151 B) is high: the manuscripts' median is 0.069 and their 90th percentile 0.151. The ordered rejoin check found **no split words**. Line-final plus next-line-initial concatenations formed an attested type in 0.80% of 873 Currier A transitions (same-page null 0.38%) and 1.25% of 1,597 Currier B transitions (null 1.16%), far below the 5-point threshold. Medieval scribes split words at line ends routinely; the Voynich scribes, on this test, did not, yet their line-final tokens are as unusual as split words would make them.

**What this changes.** The edge-glyph coupling taken as unexplained since 2026 is two different findings. In Currier A it is at the level of an ordinary abbreviating scribe and needs no special mechanism. In Currier B it exceeds the 14th- and 15th-century manuscripts tested and approaches only two 13th-century books, so the open question narrows to Currier B. None of this identifies a language or shows that the text has meaning. A heavily abbreviated text, a cipher with positional rules and a writing procedure with sandhi-like habits could each produce the coupling.

**Limits.** CATMuS transcription conventions vary by project, so some differences between manuscripts are editorial. Lines carry no order, so coupling across line breaks was not compared. The Currier A and B samples have 5,841 and 16,524 edge pairs; every text was scored on equal 2,000-pair draws. [All per-text values](data/index/scribal-coupling.csv) · [Rejoin check](data/index/scribal-rejoin.csv).
