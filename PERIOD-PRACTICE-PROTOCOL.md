# Three period-practice tests: code signs, repeated plant names, closing formulas

Registered December 1, 2026, 12:45 a.m., before any of the statistics below were computed. Part of the [November 30 run](RUN-2026-11-30.md). Each idea came from asking what a literate person of about 1400–1440 would have done, and each had no published test in a literature check run the same night (search agents could not read login-only forum replies). Pages in the [lockbox](data/index/lockbox-2026-11-30.csv) are excluded throughout. ZL transliteration; tokens per [scripts/vms_corpus.py](scripts/vms_corpus.py) except where stated.

## A. Do rare signs behave like nomenclator code signs?

**Premise.** Fifteenth-century cipher keys often added a nomenclator: special signs for frequent names and words, written as whole words, which cluster where their topic is discussed.

**Signs.** Every ZL `@nnn;` code, and every EVA letter with fewer than 100 occurrences in ZL text of all locus types, both counted over the whole file. A sign type is tested if it has at least three occurrences outside the lockbox.

**Statistics.**
- **Clustering:** for each tested type, the number of distinct pages its occurrences fall on, D. Null: place the same number of occurrences at random token positions over all non-lockbox pages (page probability proportional to its token count), 10,000 times. Report each type's expected D and one-sided p for clustering, and the total observed D against the total expected over all types, with the same simulation.
- **Standing alone:** the share of occurrences that form a whole token by themselves (between separators), against the same share for all occurrences of ordinary EVA letters.

**Calibration.** Planted nomenclator: replace every occurrence of the 20 most page-concentrated word types that occur 3 to 10 times (fewest distinct pages per occurrence) by a unique code each; the clustering test must reach p < 0.001 in total. Planted decoration: scatter 182 codes at random token positions; it must not (p > 0.05).

**Decision.** Nomenclator-like if the total clustering test gives p < 0.01 **and** the standing-alone share is at least twice the ordinary-letter share. Decoration-like if clustering p > 0.05. Anything else is mixed. Clustering alone could also come from one scribe's or one section's habits; that is reported, not resolved.

## B. Does a herbal page repeat its first word?

**Premise.** A *Circa instans*-type entry names its plant first and repeats the name in the text.

**Data.** Herbal (`H`) pages. The first token of the first paragraph line on each page (the "first word") and, separately, the first token of every paragraph.

**Statistic.** For each first word w on page p: does w occur again on page p? Control: up to 20 other tokens from the same page, drawn at random from tokens whose whole-manuscript frequency falls in the same log₂ bin as w's (bins 1, 2–3, 4–7, …), each scored the same way. Compare the rate for first words with the control rate (difference and 95% page-bootstrap interval). Two versions: exact token, and the token with one leading gallows (`k t p f` or a benched gallows) removed, applied to first words and controls alike. Bonferroni over the two versions.

**Calibration.** Plant a repeat: on each page, copy the first word into a random later position and rerun; the difference must be clearly positive.

**Decision.** "Repeated like a herbal entry" if either version's difference is positive with an interval excluding 0 (after Bonferroni, 97.5% intervals).

## C. Do paragraphs end on a formula?

**Premise.** Recipe collections close entries with set phrases (*and serve it forth*). Openings in MS 408 have been studied; paragraph endings have not.

**Data.** Starred pages (quire 20, `S`) and pharmaceutical pages (`P`), paragraph text. Paragraph-final tokens: the last token of a line carrying `<$>`. Comparison: line-final tokens of lines inside paragraphs on the same pages.

**Statistics.** Top-1 share, top-5 share and Shannon entropy of the token types, each on equal-sized random subsamples (the smaller group's size, 1,000 draws), reported as paragraph-final minus inner-line-final.

**Control text.** *The Forme of Cury* ([Project Gutenberg #8102](https://www.gutenberg.org/ebooks/8102), public domain, c. 1390): each recipe is a paragraph. Paragraph-final words against the last words of the recipes' sentences other than the final one. A formula-closing collection must show higher top-5 share at recipe ends.

**Decision.** Formula-like endings if MS 408's paragraph-final top-5 share exceeds the inner-line-final share with a 95% interval excluding 0 **and** the control shows the same direction.

## Results

Run December 1, 2026, 12:39 a.m. with [scripts/period_practice.py](scripts/period_practice.py). [All values](data/index/period-practice.csv). The Forme of Cury control text is the Project Gutenberg release (`7cury10.txt`) as mirrored at [archive.org](https://archive.org/download/theformeofcury08102gut/7cury10.txt), because gutenberg.org returned errors; SHA-256 `9ab6842492b09af1611750f9bcf0a6bfb66efd4e7364cb275f7cc9788cb090c7`.

### A. Rare signs: "nomenclator-like" by the registered rule, but driven by two known diagrams

Rare EVA letters under the rule were `I b j u v x z`; with ZL's `@` codes, 19 sign types had at least three occurrences (130 occurrences). They fall on **79 distinct pages against 122.8 expected** (p = 0.0001), and **34% of occurrences stand alone** as a whole token, against 0.7% for ordinary letters. Both calibrations behaved: planted name codes gave 59 pages against 123 (p = 0.0005), and scattered signs gave 129 against 123 (p = 1.0). Under the registered decision this counts as **nomenclator-like**.

The breakdown changes the reading. The clustering and the standing-alone share come mostly from two pages where signs are written as a sequence rather than in running text: the ring of signs on **f57v** (14 of 15 `v`, 7 of 29 `x`, and every occurrence of `@170;` and `@171;`) and the column of signs in the margin of **f49v** (see [Zandbergen's illustration guide](https://www.voynich.nu/illustr.html)). Of the 44 occurrences in circular text, 30 stand alone; of the 73 in paragraph text, 4 do. In an exploratory rerun on paragraph text only, without f57v and f49v, nine sign types (66 occurrences) fell on 56 pages against 62.4 expected (p = 0.002) and stood alone 1.5% of the time. That is mild clustering of the kind a scribe's or section's habit produces, and nothing like code words. The registered result is reported as it came out. On the evidence it reflects special-purpose diagram sequences, not code signs scattered through the running text.

### B. Herbal first words are not repeated on their pages: null

On 86 herbal pages, the first word recurs elsewhere on its page 1.2% of the time, against 1.6% for frequency-matched words on the same page (difference −0.005, 97.5% interval −0.028 to 0.027). With a leading gallows removed: 16.3% against 21.6% (−0.053, −0.127 to 0.009). A planted repeat was detected easily (+0.89 and +0.69). This sits with the earlier finding that page-initial words are mostly unique ([Stolfi](https://www.ic.unicamp.br/~stolfi/EXPORT/00-EXPORT/98-01-27-plant-names/); [Zandbergen](https://www.voynich.nu/extra/labels.html)). If they name the plant, the text does not repeat the name the way a *Circa instans* entry does.

### C. Paragraphs do not close on a formula: null

On starred (quire 20) and pharmaceutical pages, the top-5 share of paragraph-final tokens (255) is no higher than that of inner line-final tokens (718): difference +0.001 (95% interval −0.040 to 0.045). Entropy is slightly lower (−0.33 bits, −0.60 to −0.09). The most frequent paragraph-final tokens are `daiin`, `cheody` and `chedy`, five times each. In the Forme of Cury control, recipe-final words are far more concentrated than other sentence-final words (top-5 share +0.55, 0.46 to 0.62; *forth* ends 101 of the 165 recipes with at least two sentences). An earlier run let the editor's footnotes leak into recipe text (giving +0.33 and 69 of 170); the parser now stops each recipe at its first footnote, and only the control's numbers changed. Under the registered rule MS 408 shows **no formula-like ending**, at the paragraph level where a recipe collection shows one plainly.
