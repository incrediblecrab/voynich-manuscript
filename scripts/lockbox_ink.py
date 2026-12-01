#!/usr/bin/env python3
"""Lockbox confirmation of word-initial ink forms (LOCKBOX-INK-PROTOCOL.md)."""
import csv
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import allograph  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "experiments/lockbox-ink"
SEED = 20261201
PERMS = 1000


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    locked = set(pd.read_csv(allograph.LOCKBOX_CSV).ivtff_page)
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp) / "empty.csv"
        empty.write_text("ivtff_page\n")
        allograph.LOCKBOX_CSV = empty  # load every page, split below
        log_lines = []
        frame, features = allograph.extract(allograph.load_letters(log_lines.append), log_lines.append)
    frame["lock"] = frame.page.isin(locked)
    rng = np.random.default_rng(SEED)
    rows = []
    for subset in ("A", "B"):
        for eva in ("c", "d", "o"):
            sel = frame.subset.eq(subset) & frame.eva.eq(eva) & (frame.initial | frame.medial) & ~(frame.initial & frame.final)
            train = sel & ~frame.lock
            test = sel & frame.lock
            ytr = frame.initial[train].to_numpy().astype(int)
            yte = frame.initial[test].to_numpy().astype(int)
            scaler = StandardScaler().fit(features[train.to_numpy()])
            pca = PCA(n_components=20, svd_solver="randomized", random_state=SEED).fit(scaler.transform(features[train.to_numpy()]))
            model = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000, random_state=SEED)
            model.fit(pca.transform(scaler.transform(features[train.to_numpy()])), ytr)
            prob = model.predict_proba(pca.transform(scaler.transform(features[test.to_numpy()])))[:, 1]
            auc = roc_auc_score(yte, prob)
            pages = frame.page[test].to_numpy()
            groups = [np.flatnonzero(pages == p) for p in np.unique(pages)]
            ge = 0
            for _ in range(PERMS):
                y = yte.copy()
                for ix in groups:
                    y[ix] = rng.permutation(y[ix])
                ge += roc_auc_score(y, prob) >= auc
            p = (1 + ge) / (1 + PERMS)
            rows.append((subset, eva, int(ytr.sum()), int((1 - ytr).sum()), int(yte.sum()), int((1 - yte).sum()), len(groups), auc, p))
            print(rows[-1], flush=True)
    with (OUT / "results.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "eva", "train_initial", "train_medial", "lockbox_initial", "lockbox_medial", "lockbox_pages", "lockbox_auc", "perm_p"])
        for r in rows:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
