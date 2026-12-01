#!/usr/bin/env python3
"""Junction strength by paragraph line and page half (JUNCTION-PRODUCTION-PROTOCOL.md, part C)."""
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
BOOT = 1000
CLEAN = re.compile(r"[a-z]+")


def junctions():
    _, pages, loci = vms_corpus.read_ivtff("ZL")
    locked = vms_corpus.lockbox_pages()
    by_page = defaultdict(list)
    for key, (page, kind, payload) in loci.items():
        if kind == "P" and page not in locked and pages[page].get("L") == "B":
            by_page[page].append(parse(payload))
    rows = []
    for page, lines in by_page.items():
        n = len(lines)
        for i, (toks, seps, ps, pe) in enumerate(lines):
            role = "first line" if ps else ("last line" if pe else "middle lines")
            half = "top half" if i < n / 2 else "bottom half"
            for a, b, s in zip(toks, toks[1:], seps):
                if sep_type(s) == "certain" and CLEAN.fullmatch(a) and CLEAN.fullmatch(b):
                    rows.append((page, role, half, a, b))
    return rows


def ratio(rows):
    yq = sum(1 for *_, a, b in rows if a.endswith("y") and b.startswith("q"))
    yn = sum(1 for *_, a, b in rows if a.endswith("y"))
    oq = sum(1 for *_, a, b in rows if not a.endswith("y") and b.startswith("q"))
    on = sum(1 for *_, a, b in rows if not a.endswith("y"))
    return (yq / yn) / (oq / on) if yn and on and oq else float("nan")


def boot(rows, rng, n=BOOT):
    by = defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    pages = sorted(by)
    vals = sorted(v for v in (ratio([r for p in (rng.choice(pages) for _ in pages) for r in by[p]]) for _ in range(n)) if v == v)
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def categories(rows):
    cats = {}
    for idx, name in ((1, "role"), (2, "half")):
        for value in sorted({r[idx] for r in rows}):
            cats[f"{name}: {value}"] = [r for r in rows if r[idx] == value]
    return cats


def decide(cats, rng, n=BOOT):
    iv = {k: boot(v, rng, n) for k, v in cats.items()}
    keys = list(iv)
    hit = any(iv[a][1] < iv[b][0] or iv[b][1] < iv[a][0] for i, a in enumerate(keys) for b in keys[i + 1:])
    return hit, iv


def main():
    rng = random.Random(SEED)
    rows = junctions()
    if "--dry-run" in sys.argv:
        nonq = [r[4] for r in rows if not r[4].startswith("q")]
        detected = 0
        for _ in range(10):
            planted = []
            for r in rows:
                if r[1] == "first line" and r[3].endswith("y") and r[4].startswith("q") and rng.random() < 0.5:
                    r = r[:4] + (rng.choice(nonq),)
                planted.append(r)
            detected += decide(categories(planted), rng, 300)[0]
        print(f"planted halving on first lines detected in {detected} of 10 runs")
        return
    cats = categories(rows)
    hit, iv = decide(cats, rng)
    with (ROOT / "data/index/junction-position.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["category", "junctions", "y_junctions", "R", "boot_lo95", "boot_hi95"])
        for k, v in cats.items():
            w.writerow([k, len(v), sum(1 for r in v if r[3].endswith("y")), f"{ratio(v):.4f}", f"{iv[k][0]:.4f}", f"{iv[k][1]:.4f}"])
            print(k, len(v), round(ratio(v), 3), [round(x, 3) for x in iv[k]])
    print("position-dependent:", hit)


if __name__ == "__main__":
    main()
