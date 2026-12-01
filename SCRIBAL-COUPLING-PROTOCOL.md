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
