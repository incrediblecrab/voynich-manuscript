#!/usr/bin/env python3
"""Currier B edge-glyph coupling by section, hand and letter pair (B-COUPLING-PROTOCOL.md)."""
import csv
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scribal_coupling as sc  # noqa: E402
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
EDITION = "ZL"
SEED = 20261201
BOOT = 200


def page_lines(currier):
    pages = defaultdict(list)
    meta = {}
    for r in vms_corpus.lines(EDITION):
        if r["currier"] != currier:
            continue
        toks = [t["text"] for t in r["tokens"] if t["clean"]]
        if toks:
            pages[r["page"]].append(toks)
            meta[r["page"]] = (r["quire"], r["hand"], r["illustration"])
    return pages, meta


def edges_of(lines, unit=list):
    out = []
    for toks in lines:
        us = [unit(t) for t in toks]
        for a, b in zip(us, us[1:]):
            out.append((a[-1], b[0]))
    return out


def single_draw(edges, rng):
    s = rng.sample(edges, sc.PAIRS)
    raw = sc.mi(s)
    rights = [b for _, b in s]
    null = 0.0
    for _ in range(sc.PERMS):
        rng.shuffle(rights)
        null += sc.mi(list(zip((a for a, _ in s), rights)))
    return raw - null / sc.PERMS


def boot(pages, rng):
    keys = sorted(pages)
    vals = []
    for _ in range(BOOT):
        pick = [rng.choice(keys) for _ in keys]
        e = edges_of([l for k in pick for l in pages[k]])
        if len(e) >= sc.PAIRS:
            vals.append(single_draw(e, rng))
    vals.sort()
    if len(vals) < BOOT * 0.9:
        return None, None
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def contributions(edges):
    n = len(edges)
    joint = Counter(edges)
    left = Counter(a for a, _ in edges)
    right = Counter(b for _, b in edges)
    contrib = {(a, b): c / n * math.log2(c * n / (left[a] * right[b])) for (a, b), c in joint.items()}
    total = sum(contrib.values())
    top = sorted(contrib.items(), key=lambda kv: -kv[1])
    return total, [(a, b, joint[(a, b)], v) for (a, b), v in top[:10]], sum(v for _, v in top[:1]) / total, sum(v for _, v in top[:5]) / total


def main():
    rng = random.Random(SEED)
    pagesB, metaB = page_lines("B")
    strata = {
        "B quire 13": {p: l for p, l in pagesB.items() if metaB[p][0] == "13"},
        "B quire 20": {p: l for p, l in pagesB.items() if metaB[p][0] == "20"},
        "B other quires": {p: l for p, l in pagesB.items() if metaB[p][0] not in ("13", "20")},
        "B all": pagesB,
    }
    for hand in sorted({m[1] for m in metaB.values()}):
        strata[f"B hand {hand}"] = {p: l for p, l in pagesB.items() if metaB[p][1] == hand}
    pagesA, _ = page_lines("A")
    strata["A all"] = pagesA
    rows, decomp = [], []
    for name, pages in strata.items():
        lines = [l for p in sorted(pages) for l in pages[p]]
        c, n = sc.coupling(lines, list, rng)
        lo, hi = boot(pages, rng) if c else (None, None)
        rows.append((name, len(pages), n, c[0] if c else None, lo, hi))
        if n:
            total, top, s1, s5 = contributions(edges_of(lines))
            for a, b, cnt, v in top:
                decomp.append((name, a, b, cnt, v, total, s1, s5))
        print(name, len(pages), n, c, lo, hi, flush=True)
    by_ms, _ = sc.catmus_texts()
    for ms in ("Paris, BnF, lat. 16204", "Paris, BnF, esp. 480"):
        key = next((k for k in by_ms if k.strip() == ms), None)
        if key:
            total, top, s1, s5 = contributions(edges_of(by_ms[key], sc.graphemes))
            for a, b, cnt, v in top:
                decomp.append((f"CATMuS {ms} (G)", a, b, cnt, v, total, s1, s5))
    with (OUT / "b-coupling-strata.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["stratum", "pages", "edge_pairs", "coupling_bits", "boot_lo95", "boot_hi95"])
        for r in rows:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])
    with (OUT / "b-coupling-pairs.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["text", "last_unit", "first_unit", "count", "pointwise_contribution_bits", "raw_mi_bits", "top1_share", "top5_share"])
        for r in decomp:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
