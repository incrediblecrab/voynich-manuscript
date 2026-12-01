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
