#!/usr/bin/env python3
"""Does a drawing interruption act like a line break? (DRAWING-GAP-PROTOCOL.md)

Index I places tokens beside a drawing gap on a scale from mid-line (0) to line edge (1),
using a classifier trained only on tokens away from any drawing gap.
"""
import csv
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_indexes import EDITIONS, read_edition  # noqa: E402
import vms_corpus  # noqa: E402
from yq_mechanism import parse, sep_type  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
SEED = 20261201
BOOT = 1000
UNITS = re.compile(r"ckh|cth|cph|cfh|ch|sh|[a-z]")
CLEAN = re.compile(r"[a-z]+")


def feats(tok, edge):
    u = UNITS.findall(tok)
    if edge == "end":
        return {"last=" + u[-1]: 1, "last2=" + "".join(u[-2:]): 1, f"len={min(len(u), 8)}": 1}
    return {"first=" + u[0]: 1, "first2=" + "".join(u[:2]): 1, f"len={min(len(u), 8)}": 1}


def collect(currier):
    """Per page: lists of (role, token). Roles: mid, line_final, line_initial, pre_gap, post_gap."""
    _, pages, loci = read_edition(EDITIONS["ZL"])
    locked = vms_corpus.lockbox_pages()
    out = defaultdict(list)
    for key, (page, kind, payload) in loci.items():
        if kind != "P" or page in locked or (currier and pages[page].get("L") != currier):
            continue
        toks, seps, ps, pe = parse(payload)
        n = len(toks)
        gap_adj = set()
        for i, s in enumerate(seps):
            if sep_type(s) == "drawing":
                gap_adj.update({i, i + 1})
                if CLEAN.fullmatch(toks[i]):
                    out[page].append(("pre_gap", toks[i]))
                if CLEAN.fullmatch(toks[i + 1]):
                    out[page].append(("post_gap", toks[i + 1]))
        for i, t in enumerate(toks):
            if not CLEAN.fullmatch(t) or i in gap_adj:
                continue
            if i == n - 1:
                out[page].append(("line_final", t))
            elif i == 0:
                if not ps:
                    out[page].append(("line_initial", t))
            else:
                out[page].append(("mid", t))
    return out


def index(by_page, edge, rng, pages=None):
    role_edge, role_gap = ("line_final", "pre_gap") if edge == "end" else ("line_initial", "post_gap")
    pages = pages if pages is not None else sorted(by_page)
    rows = [(p, r, t) for p in pages for r, t in by_page[p]]
    train = [(feats(t, edge), 1 if r == role_edge else 0, p) for p, r, t in rows if r in (role_edge, "mid")]
    if not train or not any(y for _, y, _ in train):
        return float("nan")
    # two-fold by page for the reference points; the model for gap tokens uses all reference tokens
    ps = sorted({p for _, _, p in train})
    half = set(ps[::2])
    vec = DictVectorizer()
    X = vec.fit_transform([f for f, _, _ in train])
    y = np.array([y for _, y, _ in train])
    grp = np.array([p in half for _, _, p in train])
    prob = np.zeros(len(y))
    for fold in (True, False):
        m = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(X[grp != fold], y[grp != fold])
        prob[grp == fold] = m.predict_proba(X[grp == fold])[:, 1]
    p_mid, p_edge = prob[y == 0].mean(), prob[y == 1].mean()
    m = LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced").fit(X, y)
    gap = [feats(t, edge) for p, r, t in rows if r == role_gap]
    if not gap:
        return float("nan")
    p_gap = m.predict_proba(vec.transform(gap))[:, 1].mean()
    return (p_gap - p_mid) / (p_edge - p_mid)


def boot(by_page, edge, rng):
    pages = sorted(by_page)
    vals = []
    for _ in range(BOOT):
        pick = [rng.choice(pages) for _ in pages]
        relabeled = {f"{p}#{i}": by_page[p] for i, p in enumerate(pick)}
        v = index(relabeled, edge, rng)
        if v == v:
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def plant(by_page, rng, as_edge):
    """Replace gap tokens with tokens drawn from line-edge (as_edge=True) or mid-line pools."""
    pool_end = [t for v in by_page.values() for r, t in v if r == ("line_final" if as_edge else "mid")]
    pool_start = [t for v in by_page.values() for r, t in v if r == ("line_initial" if as_edge else "mid")]
    out = {}
    for p, v in by_page.items():
        out[p] = [(r, rng.choice(pool_end) if r == "pre_gap" else rng.choice(pool_start) if r == "post_gap" else t) for r, t in v]
    return out


def main(dry_run=False):
    rng = random.Random(SEED)
    rows = []
    for currier in ("B", "A", None):
        by_page = collect(currier)
        counts = defaultdict(int)
        for v in by_page.values():
            for r, _ in v:
                counts[r] += 1
        label = currier or "A+B"
        targets = [("planted edge", plant(by_page, rng, True)), ("planted mid", plant(by_page, rng, False))] if dry_run else [("MS 408", by_page)]
        for name, data in targets:
            for edge in ("end", "start"):
                v = index(data, edge, rng)
                lo, hi = boot(data, edge, rng) if not dry_run else (float("nan"), float("nan"))
                rows.append((label, name, "pre-gap vs line-final" if edge == "end" else "post-gap vs line-initial", counts["pre_gap" if edge == "end" else "post_gap"], round(v, 4), round(lo, 4), round(hi, 4)))
                print(rows[-1], flush=True)
    if not dry_run:
        with (OUT / "drawing-gap.csv").open("w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["currier", "text", "comparison", "gap_tokens", "index_I", "boot_lo95", "boot_hi95"])
            w.writerows(rows)


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
