#!/usr/bin/env python3
"""Exploratory robustness checks for LOCKBOX-INK-PROTOCOL.md (added after its result).

1. Right half only: drop the left half of every 32x32 crop and the width/ink ratios, so a
   free left edge cannot drive the classifier. Train outside the lockbox, score the lockbox.
2. Owner-checked letters: train on machine-placed letters outside the lockbox, score only
   letters a person traced or checked (any page).
"""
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
OWNER = {"owner-traced", "owner-answered"}


def fit_score(xtr, ytr, xte, yte):
    sc = StandardScaler().fit(xtr)
    pca = PCA(n_components=min(20, xtr.shape[1]), svd_solver="randomized", random_state=SEED).fit(sc.transform(xtr))
    m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000, random_state=SEED)
    m.fit(pca.transform(sc.transform(xtr)), ytr)
    return roc_auc_score(yte, m.predict_proba(pca.transform(sc.transform(xte)))[:, 1])


def main():
    locked = set(pd.read_csv(allograph.LOCKBOX_CSV).ivtff_page)
    with tempfile.TemporaryDirectory() as tmp:
        empty = Path(tmp) / "empty.csv"
        empty.write_text("ivtff_page\n")
        allograph.LOCKBOX_CSV = empty
        frame, features = allograph.extract(allograph.load_letters(lambda m: None), lambda m: None)
    frame["lock"] = frame.page.isin(locked)
    right = features[:, :1024].reshape(-1, 32, 32)[:, :, 16:].reshape(len(frame), -1)
    rows = []
    for subset in ("A", "B"):
        for eva in ("c", "d", "o"):
            sel = frame.subset.eq(subset) & frame.eva.eq(eva) & (frame.initial | frame.medial) & ~(frame.initial & frame.final)
            y = frame.initial.to_numpy().astype(int)
            tr, te = (sel & ~frame.lock).to_numpy(), (sel & frame.lock).to_numpy()
            auc_r = fit_score(right[tr], y[tr], right[te], y[te])
            own = frame.trust.isin(OWNER).to_numpy()
            tr2, te2 = (sel & ~frame.lock).to_numpy() & ~own, sel.to_numpy() & own
            n_own = (int(y[te2].sum()), int((1 - y[te2]).sum()))
            auc_o = fit_score(features[tr2], y[tr2], features[te2], y[te2]) if min(n_own) >= 10 else float("nan")
            rows.append((subset, eva, round(auc_r, 4), n_own[0], n_own[1], round(auc_o, 4) if auc_o == auc_o else "too few"))
            print(rows[-1], flush=True)
    with (OUT / "robustness.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "eva", "lockbox_auc_right_half_only", "owner_checked_initial", "owner_checked_medial", "owner_checked_auc"])
        w.writerows(rows)


if __name__ == "__main__":
    main()
