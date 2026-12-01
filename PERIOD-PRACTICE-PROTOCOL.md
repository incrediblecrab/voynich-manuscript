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
