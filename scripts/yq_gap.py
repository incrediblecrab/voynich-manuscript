#!/usr/bin/env python3
"""Ink gap at y.q junctions, 2x2 interaction design (YQ-GAP-PROTOCOL.md)."""
import csv
import random
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_indexes import EDITIONS, read_edition  # noqa: E402
import vms_corpus  # noqa: E402
from yq_mechanism import parse, sep_type  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GLYPHS = ROOT / "experiments/allograph/cache/glyph-map"
OUT = ROOT / "data/index"
SEED = 20261201
BOOT = 1000


def allen_words():
    """locus -> list of (word number, reading, [letter (x0, x1)], word-box height), in order."""
    letters = defaultdict(dict)
    with (GLYPHS / "letters.tsv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                letters[r["word_id"]][int(r["letter"])] = (float(r["x0"]), float(r["x1"]))
            except ValueError:
                continue
    by_locus = defaultdict(list)
    with (GLYPHS / "words.tsv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            try:
                h = float(r["box_y1"]) - float(r["box_y0"])
            except ValueError:
                continue
            reading = r["reading"].split()
            boxes = [letters[r["word_id"]].get(i + 1) for i in range(len(reading))]
            if any(b is None for b in boxes):
                continue
            by_locus[r["locus"]].append((int(r["word"]), "".join(reading), boxes, h))
    return {k: sorted(v) for k, v in by_locus.items()}


def junction_gaps():
    _, pages, loci = read_edition(EDITIONS["ZL"])
    locked = vms_corpus.lockbox_pages()
    words = allen_words()
    rows = []
    matched = unmatched = 0
    for key, (page, kind, payload) in loci.items():
        if kind != "P" or page in locked:
            continue
        currier = pages[page].get("L")
        if currier not in ("A", "B"):
            continue
        m = re.match(r"(f[0-9a-zA-Z]+\.[0-9]+),", key)
        toks, seps, _, _ = parse(payload)
        aw = words.get(m.group(1))
        if not aw or not all(re.fullmatch(r"[a-z]+", t) for t in toks):
            unmatched += 1
            continue
        # The glyph map splits words at certain spaces and drawings, not at uncertain ones.
        # Rebuild its words from the ZL tokens and require an exact match.
        groups, cur = [], [0]
        for i, s in enumerate(seps):
            if sep_type(s) == "uncertain":
                cur.append(i + 1)
            else:
                groups.append(cur)
                cur = [i + 1]
        groups.append(cur)
        if [w[1] for w in aw] != ["".join(toks[j] for j in g) for g in groups]:
            unmatched += 1
            continue
        matched += 1
        # Locate every ZL token's first and last letter box.
        span = {}
        for (_, _, boxes, h), g in zip(aw, groups):
            pos = 0
            for j in g:
                span[j] = (boxes[pos], boxes[pos + len(toks[j]) - 1], h)
                pos += len(toks[j])
        for i, s in enumerate(seps):
            t = sep_type(s)
            if t not in ("certain", "uncertain"):
                continue
            a, b = toks[i], toks[i + 1]
            (_, last, ha), (first, _, hb) = span[i], span[i + 1]
            hm = (ha + hb) / 2
            if hm <= 0:
                continue
            rows.append((page, currier, t, a.endswith("y"), b.startswith("q"), (first[0] - last[1]) / hm))
    return rows, matched, unmatched


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def median(xs):
    s = sorted(xs)
    n = len(s)
    return float("nan") if not n else (s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2)


def cells(rows, stat):
    g = defaultdict(list)
    for _, _, _, y, q, gap in rows:
        g[(y, q)].append(gap)
    c = {k: stat(v) for k, v in g.items()}
    inter = (c.get((True, True), float("nan")) - c.get((True, False), float("nan"))) - (c.get((False, True), float("nan")) - c.get((False, False), float("nan")))
    return inter, {k: (len(v), stat(v)) for k, v in g.items()}


def boot(rows, fn, rng):
    by_page = defaultdict(list)
    for r in rows:
        by_page[r[0]].append(r)
    pages = sorted(by_page)
    vals = []
    for _ in range(BOOT):
        pick = [r for p in (rng.choice(pages) for _ in pages) for r in by_page[p]]
        v = fn(pick)
        if v == v:
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def main():
    rng = random.Random(SEED)
    rows, matched, unmatched = junction_gaps()
    print(f"loci matched {matched}, unmatched {unmatched}, junctions {len(rows)}")
    out = []
    for currier in ("B", "A"):
        sub = [r for r in rows if r[1] == currier]
        cert = [r for r in sub if r[2] == "certain"]
        unc = [r for r in sub if r[2] == "uncertain"]
        diff = lambda rs: mean([r[5] for r in rs if r[2] == "uncertain"]) - mean([r[5] for r in rs if r[2] == "certain"])
        lo, hi = boot(sub, diff, rng)
        out.append((currier, "control: uncertain minus certain, mean", len(unc), len(cert), diff(sub), lo, hi, ""))
        for label, stat in (("mean", mean), ("median", median)):
            inter, cl = cells(cert, stat)
            lo, hi = boot(cert, lambda rs: cells(rs, stat)[0], rng)
            detail = "; ".join(f"{'y' if k[0] else 'other'}->{'q' if k[1] else 'other'}: n={n} {v:.4f}" for k, (n, v) in sorted(cl.items(), reverse=True))
            out.append((currier, f"interaction (certain spaces), {label}", "", len(cert), inter, lo, hi, detail))
    for r in out:
        print(r)
    with (OUT / "yq-gap.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "statistic", "n_uncertain", "n_certain", "value_gap_over_height", "boot_lo95", "boot_hi95", "cells"])
        for r in out:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
