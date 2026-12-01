"""Position tests on Ryan Allen's Voynich glyph map (ryanallen.com/voynich, CC BY 4.0).

Implements ALLOGRAPH-PROTOCOL.md. Drafted by a Copilot worker from a fixed brief, reviewed
and run here. Download the glyph map first:
  mkdir -p experiments/allograph/cache && curl -L -o experiments/allograph/cache/glyph-map.zip \
    https://ryanallen.com/voynich/glyph-map/glyph-map.zip && unzip -d experiments/allograph/cache experiments/allograph/cache/glyph-map.zip
"""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                 "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
import pandas as pd
from PIL import Image
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler


REPO = Path(__file__).resolve().parents[1]
GLYPHS = REPO / "experiments/allograph/cache/glyph-map"
OUT = REPO / "experiments/allograph/out"
PAGES_CSV = REPO / "data/index/pages.csv"
LOCKBOX_CSV = REPO / "data/index/lockbox-2026-11-30.csv"
SEED = 20261130
SIDE = 32
BOX = ["box_x0", "box_y0", "box_x1", "box_y1"]
SHEET = ["quire", "bifolium_in_quire"]
OWNER = {"owner-traced", "owner-answered"}
RESULT_COLUMNS = ["test", "subset", "eva", "n_pos", "n_neg", "n_sheets",
                  "auc", "null_p99", "null_max", "p_value"]


def load_letters(log):
    pages = pd.read_csv(PAGES_CSV, usecols=["ivtff_page", "currier", *SHEET])
    pages = pages.rename(columns={"ivtff_page": "page", "currier": "subset"})
    locked = set(pd.read_csv(LOCKBOX_CSV).ivtff_page)
    words = pd.read_csv(GLYPHS / "words.tsv", sep="\t", keep_default_na=False,
                        usecols=["word_id", "page", "locus", "word", "reading", *BOX])
    letters = pd.read_csv(GLYPHS / "letters.tsv", sep="\t", keep_default_na=False,
                          usecols=["word_id", "letter", "eva", "trust", "image",
                                   "pixels", "x0", "y0", "x1", "y1"])
    log(f"input: pages={len(pages)} words={len(words)} letters={len(letters)} "
        f"lockbox_pages={len(locked)}")
    if not letters.word_id.isin(words.word_id).all():
        raise ValueError("Letter references an unknown word_id")
    for name in ("after_lockbox", "after_sheet_metadata", "after_currier"):
        if name == "after_lockbox":
            pages = pages.loc[~pages.page.isin(locked)]
            words = words.loc[~words.page.isin(locked)]
        else:
            keep = (pages[SHEET].notna().all(axis=1) if name == "after_sheet_metadata"
                    else pages.subset.isin(["A", "B"]))
            pages = pages.loc[keep]
            words = words.loc[words.page.isin(pages.page)]
        letters = letters.loc[letters.word_id.isin(words.word_id)]
        log(f"{name}: pages={len(pages)} words={len(words)} letters={len(letters)}")

    words = words.merge(pages, on="page", validate="many_to_one")
    words["length"] = words.reading.str.split().str.len()
    words["word"] = pd.to_numeric(words.word, errors="raise")
    words["line_final"] = words.word.eq(words.groupby(["page", "locus"]).word.transform("max"))
    frame = letters.merge(words.drop(columns=["locus", "word", "reading"]),
                          on="word_id", validate="many_to_one")
    frame = frame.loc[~frame.eva.str.contains("+", regex=False)].copy()
    log(f"after_excluding_overlaid: letters={len(frame)}")
    frame = frame.loc[frame.pixels > 0].copy()
    log(f"after_excluding_zero_tsv_pixels: letters={len(frame)}")
    for col in ["x0", "y0", "x1", "y1", *BOX]:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    missing = frame[["x0", "y0", "x1", "y1", *BOX]].isna().any(axis=1)
    log(f"excluding letters with missing letter or word-box geometry: {int(missing.sum())}")
    frame = frame.loc[~missing].copy()
    for col in ["x0", "y0", "x1", "y1", *BOX]:
        frame[col] = frame[col].astype("int64")
    if not frame.letter.between(1, frame.length).all():
        raise ValueError("Letter index is outside its word reading")
    frame["initial"] = frame.letter.eq(1)
    frame["final"] = frame.letter.eq(frame.length)
    frame["medial"] = ~frame.initial & ~frame.final
    frame["sheet"] = frame.groupby(SHEET, sort=True).ngroup()
    return frame.reset_index(drop=True)


def area_axis(a, size):
    """Exact pixel-area averages along axis 0, including fractional edge pixels."""
    n = len(a)
    edges = np.linspace(0, n, size + 1)
    whole = edges.astype(np.intp)
    sums = np.empty((n + 1, a.shape[1]), dtype=np.float64)
    sums[0] = 0
    np.cumsum(a, axis=0, dtype=np.float64, out=sums[1:])
    integral = sums[whole] + (edges - whole)[:, None] * a[np.minimum(whole, n - 1)]
    return np.diff(integral, axis=0) * (size / n)


def raster(xs, ys, row):
    width, height = row.x1 - row.x0, row.y1 - row.y0
    H = row.box_y1 - row.box_y0
    if min(width, height, H) <= 0:
        raise ValueError(f"Invalid geometry for {row.word_id}:{row.letter}")
    inside = (xs >= row.x0) & (xs < row.x1) & (ys >= row.y0) & (ys < row.y1)
    if not inside.any():
        return None
    crop = np.zeros((height, width), dtype=np.uint8)
    crop[ys[inside] - row.y0, xs[inside] - row.x0] = 1
    w, h = [max(1, round(d * SIDE / H)) for d in (width, height)]
    small = area_axis(area_axis(crop.T, w).T, h).clip(0, 1)
    canvas = np.zeros((SIDE, SIDE), dtype=np.float32)
    x, y = (SIDE - w) // 2, (SIDE - h) // 2
    cw, ch = min(w, SIDE), min(h, SIDE)
    dx, dy, sx, sy = max(x, 0), max(y, 0), max(-x, 0), max(-y, 0)
    canvas[dy:dy + ch, dx:dx + cw] = small[sy:sy + ch, sx:sx + cw]
    return canvas, (width / H, height / H, row.pixels / H**2)


def extract(frame, log):
    features = np.empty((len(frame), SIDE**2 + 3), dtype=np.float32)
    keep = np.zeros(len(frame), dtype=bool)
    for page, rows in frame.groupby("page", sort=True):
        with np.load(GLYPHS / "masks" / f"{page}.npz", allow_pickle=False) as mask:
            words = {v: i for i, v in enumerate(mask["words"].astype(str))}
            index = mask["letter"].astype(np.int64)
            assigned = np.flatnonzero(index >= 0)
            stride = max(int(index.max(initial=-1)) + 1, int(rows.letter.max()))
            codes = mask["word"][assigned].astype(np.int64) * stride + index[assigned]
            order = np.argsort(codes, kind="stable")
            codes, assigned = codes[order], assigned[order]
            xs = mask["x"][assigned].astype(np.int32)
            ys = mask["y"][assigned].astype(np.int32)
            images = mask["image"][assigned] if "images" in mask else None
            image_ids = ({v: i for i, v in enumerate(mask["images"].astype(str))}
                         if images is not None else {})
        keys = np.array([words[w] for w in rows.word_id]) * stride + rows.letter.to_numpy() - 1
        starts = np.searchsorted(codes, keys)
        ends = np.searchsorted(codes, keys, side="right")
        for row, start, end in zip(rows.itertuples(), starts, ends):
            x, y = xs[start:end], ys[start:end]
            if images is not None:
                same = images[start:end] == image_ids[row.image]
                x, y = x[same], y[same]
            result = raster(x, y, row)
            if result is not None:
                canvas, ratios = result
                features[row.Index, :SIDE**2] = canvas.ravel()
                features[row.Index, SIDE**2:] = ratios
                keep[row.Index] = True
    log(f"after_excluding_empty_mask_crops: letters={keep.sum()} removed={(~keep).sum()}")
    if not keep.all():
        frame, features = frame.loc[keep].reset_index(drop=True), features[keep]
    for subset, sub in frame.groupby("subset", sort=True):
        log(f"features {subset}: pages={sub.page.nunique()} sheets={sub.sheet.nunique()} "
            f"words={sub.word_id.nunique()} letters={len(sub)} initial={sub.initial.sum()} "
            f"final={sub.final.sum()} medial={sub.medial.sum()} "
            f"singletons={(sub.initial & sub.final).sum()}")
    return frame, features


@dataclass
class Test:
    name: str
    subset: str
    eva: str
    rows: np.ndarray
    labels: np.ndarray


def define_tests(frame, log):
    tests = []

    def add(name, subset, eva, pos, neg, minimum):
        if min(pos.sum(), neg.sum()) >= minimum:
            use = pos | neg
            tests.append(Test(name, subset, eva, use.index[use].to_numpy(),
                              pos.loc[use].to_numpy(dtype=np.int8)))

    for subset, sub in frame.groupby("subset", sort=True):
        trusted = sub.loc[sub.trust.isin(OWNER)]
        counts = trusted.groupby("eva")[["final", "medial"]].sum()
        log(f"sensitivity {subset}: owner_letters={len(trusted)}; final/medial: " +
            " ".join(f"{r.Index}={r.final}/{r.medial}" for r in counts.itertuples()))
        for eva, group in sub.groupby("eva", sort=True):
            add("primary_final_vs_medial", subset, eva, group.final, group.medial, 300)
            add("secondary_initial_vs_medial", subset, eva, group.initial, group.medial, 300)
            add("secondary_line_final_word", subset, eva,
                group.final & group.line_final, group.final & ~group.line_final, 300)
            owner = group.trust.isin(OWNER)
            add("sensitivity_final_vs_medial", subset, eva,
                owner & group.final, owner & group.medial, 30)
        ao = sub.loc[sub.eva.isin(["a", "o"])]
        tests.append(Test("calibration", subset, "a_vs_o", ao.index.to_numpy(),
                          ao.eva.eq("a").to_numpy(dtype=np.int8)))
    return tests


def permutation_labels(test, pages, test_id, numbers):
    groups = [np.flatnonzero(pages == p) for p in np.unique(pages)]
    labels = np.empty((len(numbers), len(pages)), dtype=np.int8)
    for i, number in enumerate(numbers):
        if number == 0:
            labels[i] = test.labels
        else:
            rng = np.random.default_rng(np.random.SeedSequence([SEED, test_id, number]))
            for ix in groups:
                labels[i, ix] = rng.permutation(test.labels[ix])
    return labels


def cross_validate(test, test_id, numbers, frame, features):
    meta = frame.iloc[test.rows]
    sheet = meta.sheet.to_numpy()
    labels = permutation_labels(test, meta.page.to_numpy(), test_id, numbers)
    oof = np.full(labels.shape, np.nan, dtype=np.float64)
    for hold in np.unique(sheet):
        train = sheet != hold
        scaler = StandardScaler()
        x_train = scaler.fit_transform(features[test.rows[train]])
        x_test = scaler.transform(features[test.rows[~train]])
        # With a fixed PCA seed, these training-only transforms are identical for
        # every label permutation. Only the supervised fit needs to be repeated.
        pca = PCA(n_components=20, svd_solver="randomized", random_state=SEED)
        z_train = np.ascontiguousarray(pca.fit_transform(x_train), dtype=np.float64)
        z_test = np.ascontiguousarray(pca.transform(x_test), dtype=np.float64)
        for i, y in enumerate(labels):
            model = LogisticRegression(C=1.0, class_weight="balanced", solver="lbfgs",
                                       max_iter=1000, tol=1e-6, random_state=SEED)
            model.fit(z_train, y[train])
            oof[i, ~train] = model.predict_proba(z_test)[:, 1]
    if not np.isfinite(oof).all():
        raise ValueError(f"Missing held-out probabilities for {test.name}/{test.subset}/{test.eva}")
    return np.array([roc_auc_score(y, prob) for y, prob in zip(labels, oof)])


def analyze(tests, frame, features, start_time, log):
    rows, pending = [], []
    for i, test in enumerate(tests):
        y = test.labels
        sheets = frame.sheet.to_numpy()[test.rows]
        holds = np.unique(sheets)
        row = dict(test=test.name, subset=test.subset, eva=test.eva, n_pos=int(y.sum()),
                   n_neg=int(len(y) - y.sum()), n_sheets=len(holds))
        rows.append(row)
        if len(holds) < 2 or any((sheets != h).sum() < 20 or
                                 np.unique(y[sheets != h]).size < 2 for h in holds):
            log(f"not estimable: {test.name} {test.subset} {test.eva}; "
                "a training fold lacks 20 samples or both classes, or fewer than two sheets")
        elif test.name == "calibration":
            row["auc"] = cross_validate(test, i, [0], frame, features)[0]
        else:
            pending.append(i)

    first = {}
    half_start = monotonic()
    for i in pending:
        scores = cross_validate(tests[i], i, range(101), frame, features)
        rows[i]["auc"], first[i] = scores[0], scores[1:]
    elapsed_half = monotonic() - half_start
    projected = (half_start - start_time) + 2 * elapsed_half
    reduce = projected > 40 * 60
    B = 100 if reduce else 200
    log(f"permutations={B}; " + (
        f"reduced from 200: projected full run {projected / 60:.1f} minutes exceeds 40"
        if reduce else "full requested permutation budget"))
    for i in pending:
        null = first[i]
        if not reduce:
            second = cross_validate(tests[i], i, range(101, 201), frame, features)
            null = np.concatenate((null, second))
        rows[i].update(null_p99=np.percentile(null, 99), null_max=null.max(),
                       p_value=(1 + np.count_nonzero(null >= rows[i]["auc"])) / (1 + B))
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def write_artifacts(tests, frame, features, log):
    shapes = OUT / "mean_shapes"
    shapes.mkdir(exist_ok=True)
    tested = sorted({(t.subset, t.eva) for t in tests if t.name != "calibration"})
    for subset, eva in tested:
        group = frame.loc[frame.subset.eq(subset) & frame.eva.eq(eva)]
        for position in ("final", "medial"):
            ix = group.index[group[position]].to_numpy()
            if not len(ix):
                log(f"mean shape unavailable: {subset} {eva} has no {position} instances")
                continue
            mean = features[ix, :SIDE**2].mean(axis=0, dtype=np.float64)
            image = Image.fromarray(np.rint(255 * mean.reshape(SIDE, SIDE)).astype(np.uint8))
            image.resize((4 * SIDE, 4 * SIDE), Image.Resampling.NEAREST).save(
                shapes / f"{subset}_{eva}_{position}.png")
    audit = []
    columns = ["word_id", "letter", "eva", "position", "page", "image",
               "x0", "y0", "x1", "y1", *BOX]
    for eva in sorted({eva for _, eva in tested}):
        for position in ("final", "medial"):
            group = frame.loc[frame.eva.eq(eva) & frame[position]].copy()
            group["rank_hash"] = [hashlib.sha256(f"{w}:{n}".encode()).digest()
                                  for w, n in zip(group.word_id, group.letter)]
            sample = group.sort_values("rank_hash").head(15).assign(position=position)
            audit.extend(sample[columns].to_dict("records"))
            if len(sample) < 15:
                log(f"audit {eva} {position}: only {len(sample)} instances exist across A+B")
    pd.DataFrame(audit, columns=columns).to_csv(OUT / "audit.csv", index=False)
    log(f"artifacts: tested_subset_eva_pairs={len(tested)} audit_rows={len(audit)}")


def main():
    start = monotonic()
    OUT.mkdir(exist_ok=True)
    with (OUT / "run.log").open("w", encoding="utf-8") as stream:
        def log(message):
            print(message, file=stream, flush=True)

        log(f"seed={SEED}; source: Ryan Allen, Voynich glyph map, ryanallen.com/voynich (CC BY 4.0)")
        frame, features = extract(load_letters(log), log)
        tests = define_tests(frame, log)
        log("positions use the full reading; singleton letters are both initial and final")
        log("positive classes: final, initial, line-final word, calibration 'a', owner final")
        log("null: labels permuted within page; pooled leave-one-sheet-out probabilities; "
            "calibration reports observed AUC only")
        results = analyze(tests, frame, features, start, log)
        write_artifacts(tests, frame, features, log)
        results.to_csv(OUT / "results.csv", index=False)
        log(f"results: rows={len(results)} estimable={results.auc.notna().sum()}")
    for name in ("results.csv", "run.log"):
        print(f"out/{name}")
        print((OUT / name).read_text(encoding="utf-8"), end="")


if __name__ == "__main__":
    main()
