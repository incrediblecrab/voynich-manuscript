#!/usr/bin/env python3
"""Is the -y | q- junction a scribe's habit or a rule of the system? (SCRIBE-JUNCTION-PROTOCOL.md)"""
import csv
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus  # noqa: E402
from yq_mechanism import parse, sep_type  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261201
BOOT = 2000
CLEAN = re.compile(r"[a-z]+")


def junctions():
    """(currier, hand, page, prev, next) for clean same-line neighbours at certain spaces, all pages."""
    _, pages, loci = vms_corpus.read_ivtff("ZL")
    out = []
    for key, (page, kind, payload) in loci.items():
        if kind != "P":
            continue
        toks, seps, _, _ = parse(payload)
        meta = pages[page]
        for a, b, s in zip(toks, toks[1:], seps):
            if sep_type(s) == "certain" and CLEAN.fullmatch(a) and CLEAN.fullmatch(b):
                out.append((meta.get("L", ""), meta.get("H", ""), page, a, b))
    return out


def ratio(rows):
    yq = sum(1 for *_, a, b in rows if a.endswith("y") and b.startswith("q"))
    yn = sum(1 for *_, a, b in rows if a.endswith("y"))
    oq = sum(1 for *_, a, b in rows if not a.endswith("y") and b.startswith("q"))
    on = sum(1 for *_, a, b in rows if not a.endswith("y"))
    if not yn or not on or not oq:
        return float("nan"), yn
    return (yq / yn) / (oq / on), yn


def boot(rows, rng, n=BOOT):
    by_page = defaultdict(list)
    for r in rows:
        by_page[r[2]].append(r)
    pages = sorted(by_page)
    vals = []
    for _ in range(n):
        v, _ = ratio([r for p in (rng.choice(pages) for _ in pages) for r in by_page[p]])
        if v == v:
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def overlap(a, b):
    return not (a[1] < b[0] or b[1] < a[0])


def dry_run(rows, rng, splits=50):
    """Split hand 2's pages at random into two pseudo-hands; count non-overlapping intervals."""
    h2 = [r for r in rows if r[0] == "B" and r[1] == "2"]
    pages = sorted({r[2] for r in h2})
    hits = 0
    for _ in range(splits):
        half = set(rng.sample(pages, len(pages) // 2))
        a = [r for r in h2 if r[2] in half]
        b = [r for r in h2 if r[2] not in half]
        if not overlap(boot(a, rng, 500), boot(b, rng, 500)):
            hits += 1
    return hits, splits


def main():
    rng = random.Random(SEED)
    rows = junctions()
    if "--dry-run" in sys.argv:
        print("dry run: non-overlapping intervals in %d of %d random splits of hand 2" % dry_run(rows, rng))
        return
    groups = {}
    for (cur, hand) in sorted({(r[0], r[1]) for r in rows}):
        g = [r for r in rows if r[0] == cur and r[1] == hand]
        r_, yn = ratio(g)
        lo, hi = boot(g, rng) if yn >= 50 else (float("nan"), float("nan"))
        groups[cur, hand] = (r_, lo, hi, yn, len({x[2] for x in g}))
        print(cur, hand, groups[cur, hand], flush=True)
    with (ROOT / "data/index/scribe-junction.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "hand", "R", "boot_lo95", "boot_hi95", "y_junctions", "pages"])
        for (cur, hand), v in groups.items():
            w.writerow([cur, hand] + [f"{x:.4f}" if isinstance(x, float) else x for x in v])


if __name__ == "__main__":
    main()
