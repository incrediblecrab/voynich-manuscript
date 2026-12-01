#!/usr/bin/env python3
"""Part B of JUNCTION-PRODUCTION-PROTOCOL.md, using Ryan Allen's glyph map (CC BY 4.0)."""

import allograph  # Sets numerical-library thread limits before importing NumPy.
import numpy as np
import pandas as pd
from PIL import Image

from build_indexes import EDITIONS, read_edition


OUT = allograph.REPO / "experiments/junction-ink"
PERMUTATIONS = 200
RESULT_COLUMNS = ["test", "subset", "n_pos", "n_neg", "n_sheets", "auc",
                  "null_p99", "null_max", "p_value"]


def word_context(pages):
    """Look up neighbors in the full word map, not just words with usable crops."""
    _, _, loci = read_edition(EDITIONS["ZL"])
    paragraphs = {key.split(",", 1)[0] for key, (page, kind, _) in loci.items()
                  if page in pages and kind == "P"}
    words = pd.read_csv(allograph.GLYPHS / "words.tsv", sep="\t", keep_default_na=False,
                        usecols=["page", "locus", "word", "word_id", "reading"],
                        dtype={"word": int})
    words = words.loc[words.page.isin(pages) & words.locus.isin(paragraphs)]
    keys = ["page", "locus", "word"]
    tokens = words.set_index(keys, verify_integrity=True).reading.str.split()

    def neighbor_edge(offset, edge):
        lookup = words[keys].assign(word=words.word + offset)
        return tokens.str[edge].reindex(pd.MultiIndex.from_frame(lookup)).to_numpy()

    return words[["page", "word_id"]].assign(next_initial=neighbor_edge(1, 0),
                                              prev_final=neighbor_edge(-1, -1))


def load_crops():
    letters = allograph.load_letters(print)
    context = word_context(set(letters.page))
    candidates = letters.loc[letters.eva.isin(["a", "o", "y", "q"])]
    frame = candidates.merge(context, on=["page", "word_id"], validate="many_to_one")
    return allograph.extract(frame.reset_index(drop=True), print)


def define_tests(frame):
    for subset in ("B", "A"):
        sub = frame.loc[frame.subset.eq(subset)]
        ao = sub.loc[sub.eva.isin(["a", "o"])]
        y = sub.loc[sub.eva.eq("y") & sub.final & sub.next_initial.notna()]
        q = sub.loc[sub.eva.eq("q") & sub.initial & sub.prev_final.notna()]
        for name, eva, group, positive in (
            ("calibration", "a_vs_o", ao, ao.eva.eq("a")),
            ("final_y_before_q", "y", y, y.next_initial.eq("q")),
            ("initial_q_after_y", "q", q, q.prev_final.eq("y")),
        ):
            yield allograph.Test(name, subset, eva, group.index.to_numpy(),
                                 positive.to_numpy(dtype=np.int8))


def score(test, test_id, frame, features):
    y = test.labels
    sheets = frame.sheet.to_numpy()[test.rows]
    holds = np.unique(sheets)
    n_pos = int(y.sum())
    row = dict(test=test.name, subset=test.subset, n_pos=n_pos, n_neg=len(y) - n_pos,
               n_sheets=len(holds))
    if len(holds) < 2 or any((sheets != h).sum() < 20 or np.unique(y[sheets != h]).size < 2
                             for h in holds):
        print(f"{test.subset} {test.name}: not estimable; need two sheets and "
              "at least 20 samples and both classes in every training fold")
        return row

    scores = allograph.cross_validate(test, test_id, range(PERMUTATIONS + 1), frame, features)
    auc, null = scores[0], scores[1:]
    row.update(auc=auc, null_p99=np.percentile(null, 99), null_max=null.max(),
               p_value=(1 + np.count_nonzero(null >= auc)) / (1 + PERMUTATIONS))
    return row


def write_mean_shapes(test, features, directory):
    side = allograph.SIDE
    for label, name in ((1, "positive"), (0, "negative")):
        ix = test.rows[test.labels == label]
        if not len(ix):
            print(f"{test.subset} {test.name}: no {name} crops for mean shape")
            continue
        mean = features[ix, :side**2].mean(axis=0, dtype=np.float64).reshape(side, side)
        image = Image.fromarray(np.rint(255 * mean).astype(np.uint8))
        image.resize((4 * side, 4 * side), Image.Resampling.NEAREST).save(
            directory / f"{test.subset}_{test.name}_{name}.png")


def print_decisions(results):
    for subset, role in (("B", "primary"), ("A", "secondary")):
        sub = results.loc[results.subset.eq(subset)].set_index("test")
        calibration = sub.at["calibration", "auc"]
        junctions = sub.drop(index="calibration")
        hits = junctions.index[(junctions.auc >= 0.60) & (junctions.p_value <= 0.01)]
        if pd.isna(calibration):
            decision = "inconclusive: calibration not estimable"
        elif calibration < 0.85:
            decision = f"inconclusive: calibration failed (AUC {calibration:.4f} < 0.85)"
        elif len(hits):
            finding = "junction visible in the ink" if subset == "B" else "secondary criterion met"
            decision = f"calibration passed; {finding}: {', '.join(hits)}"
        elif junctions[["auc", "p_value"]].isna().any().any():
            decision = "calibration passed; inconclusive: a junction test was not estimable"
        else:
            decision = "calibration passed; neither junction test met the visibility criterion"
        print(f"Currier {subset} ({role}): {decision}")


def main():
    frame, features = load_crops()
    shapes = OUT / "mean_shapes"
    shapes.mkdir(parents=True, exist_ok=True)
    rows = []
    for test_id, test in enumerate(define_tests(frame)):
        rows.append(score(test, test_id, frame, features))
        write_mean_shapes(test, features, shapes)
    results = pd.DataFrame(rows, columns=RESULT_COLUMNS)
    results.to_csv(OUT / "results.csv", index=False)
    print_decisions(results)


if __name__ == "__main__":
    main()
