# Why decodings break after a few pages: an overfitting audit

Registered November 30, 2026, before any fit was run. Part of the [November 30 run](RUN-2026-11-30.md).

**Prior work.** [Schwartz (2026)](https://bootloops.ai/voynich.pdf) fits 130 reading hypotheses on half of each scribe's pages and scores the other half, and measures a "decipherment illusion" from unconstrained optimizers. [Zhang and Sheng (2026)](https://arxiv.org/abs/2610.34499) fit generators and solvers with matched budgets and held-out statistics. Neither measures how the gap between fitted and held-out performance changes with **the number of pages used to fit**, which is the shape of the familiar complaint. This audit measures that learning curve; it does not repeat their language-by-language tests.

**Question.** Many proposed readings of MS 408 appear to work on a few pages and then fail. Is that pattern what any flexible mapping produces when fitted to a few pages of **any** text, including text with no message? And where does MS 408 fall between a text that a correct key decodes and text that has no key?

**Texts (each split into pages of equal token count where no real page exists).**
1. MS 408, ZL paragraph text, real pages outside the [lockbox](data/index/lockbox-2026-11-30.csv), clean tokens only.
2. Positive control: Latin manuscript lines from [CATMuS Medieval](https://huggingface.co/datasets/CATMuS/medieval) (CC BY 4.0), one 14th–15th-century manuscript not used for the language model, letters reduced to base a–z, enciphered by a random one-to-one letter substitution. A correct decoder exists.
3. Naibbe cipher output of known Latin (verbose homophonic; a single-letter substitution model is the wrong class, so it should fail like nonsense).
4. Human nonsense: the longest documents of Gaskell and Bowern's released gibberish archive.
5. MS 408 with letters shuffled within each page (keeps page letter counts, destroys order).

**Target language model.** Character 4-gram model with Kneser-Ney-style smoothing and a word list, both from CATMuS Latin lines of the 14th–15th centuries, excluding the control manuscript. Letters reduced to a–z.

**Mapping families, from rigid to flexible.**
- F1: one-to-one map from the source's most frequent symbols to Latin letters.
- F2: many-to-one map, with each source symbol allowed to map to a letter or to nothing.
- F3: F2 plus a separate map for word-initial and word-final positions (positional homophones).
- F4: a word codebook: each of the fit pages' source word types maps to any Latin word list entry.

**Fit and evaluation.** For k = 1, 2, 4, 8, 16 fit pages, 10 random draws of fit pages per k, fit by simulated annealing (fixed schedule, 20,000 steps per restart, 5 restarts) to maximize per-character LM log-likelihood plus a word-list hit bonus. Evaluate the fitted map, unchanged, on 20 pages not used for fitting. Report: fit-page word-hit rate, held-out word-hit rate, held-out per-character LM gain over a random map of the same family, and the number of free parameters.

**Primary statistics.** (a) Held-out ÷ fit word-hit ratio by family and k. (b) Held-out LM gain with a 95% interval across draws.

**Expectations fixed in advance.** For the positive control, F1 held-out ≈ fit, with gain far above zero. For nonsense and shuffled text, fit scores rise with flexibility while held-out gain stays near zero. **A reading of MS 408 is only supported by this audit if MS 408 behaves like the positive control in some family and unlike every negative control.** We expect it will not under these simple families; that would be a negative result about these families, not about every possible cipher.

**What this cannot show.** Failure under letter-level maps does not rule out a verbose cipher, a code book or an unknown language. Success would still need independent checks: it would only identify a candidate.

## Result

Run December 1, 2026, 12:07 a.m. with [scripts/overfit.py](scripts/overfit.py) on inputs from [scripts/overfit_inputs.py](scripts/overfit_inputs.py) (`python3 scripts/overfit_inputs.py DIR`, then `python3 scripts/overfit.py` in DIR). A Copilot worker wrote the runner from a fixed brief; it was reviewed and run locally. Texts: 76 Currier A and 61 Currier B pages; the Latin control is London, BL, Cotton Nero E VI (15th century) in 104 pages of 100 words, enciphered by a random letter permutation; 347 Naibbe pages; 101 nonsense pages; letters-shuffled Currier A. 1,200 fits. Implementation note: all letter-map families were scored word type by word type, each word with two spaces of left context.

**Calibration failed in two ways, so this audit cannot rank MS 408 as registered.**
1. The search recovered only **76–82%** of the true key letters of the enciphered Latin (mean over draws, k = 1–16). The frequent letters were right and the rare ones often wrong, so held-out text scored −4.7 bits per character instead of the much better score plain Latin would get.
2. The registered gain over a random map of the same family does not separate the controls. Human nonsense gains 2.4–3.1 bits per character under F1 and letter-shuffled MS 408 3.4–3.6, against about 5.0 for MS 408 and 5.9 for the Latin cipher. Any map that matches frequent letters to frequent Latin letters earns most of that gain, so a random map is too weak a baseline. In F2, which may delete letters, every text reaches 57–75% held-out word hits. Deleting letters can shrink words to very short, frequent Latin forms; the fitted maps were not saved, so this mechanism is a likely explanation, not an inspected one.

**What the learning curve does show.** Held-out ÷ fitted word-hit ratio, F1 (one-to-one letters):

| Text | k = 1 | k = 2 | k = 4 | k = 16 |
|---|---:|---:|---:|---:|
| Latin, enciphered (correct key exists) | 0.95 | 0.97 | 1.02 | 0.99 |
| MS 408 Currier A | 0.62 | 0.86 | 0.93 | 0.98 |
| MS 408 Currier B | 0.82 | 0.89 | 0.95 | 0.96 |
| Naibbe ciphertext | 0.82 | 0.90 | 1.00 | 0.94 |
| Human nonsense | 0.53 | 0.69 | 0.88 | 0.98 |
| Currier A, letters shuffled | 0.79 | 0.85 | 0.83 | 0.97 |

The "works on a few pages, then breaks" gap appears for letter-level maps only when one or two pages are used to fit, and it appears for meaningless text as well. From four pages on, the fitted map scores about as well on unseen pages for every text, including nonsense. Letter maps with 20–60 free parameters do not overfit much; the scores they settle at are simply uninformative. The positional family F3 shows the same pattern with larger early gaps (MS 408 A 0.69 at k = 1).

**Reading.** If published decodings break after a few pages, letter-level overfitting is not the main reason, because maps of this size generalize from four pages whether or not the text means anything. The break more plausibly comes from freedoms these families do not include: choosing a language per word, anagramming, flexible spelling or word-level glosses. The F4 codebook illustrates this: fitted on 16 pages, it covers only 60% (Currier A) and 76% (Currier B) of held-out tokens, so a word-level reading must invent new equations on every page. [Schwartz (2026)](https://bootloops.ai/voynich.pdf) measures that kind of freedom directly. A positive control the search actually solves, and a frequency-matched baseline, would be needed before this audit could say where MS 408 falls; neither was registered, so neither was added after seeing these numbers. [Per-fit rows](experiments/overfit/out/fits.csv) · [Summary](experiments/overfit/out/summary.csv).
