#!/usr/bin/env python3
"""Edge-glyph coupling of recipe editions and a non-recipe control (GENRE-PROTOCOL.md)."""
import csv
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scribal_coupling as sc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
TEXTS = ("harley279", "harley4016", "libercure", "pricke")


def lines_of(name):
    out = []
    for line in (ROOT / "data/controls/recipes/extracted" / f"{name}.txt").read_text(encoding="utf-8").splitlines():
        toks = [t for t in (sc.strip_token(x) for x in line.split()) if t]
        if toks:
            out.append(toks)
    return out


def main():
    rows = []
    for name in TEXTS:
        lines = lines_of(name)
        for n in (1000, 2000, 4000):
            sc.PAIRS = n
            c, pairs = sc.coupling(lines, sc.graphemes, random.Random(f"{name}|{n}"))
            rows.append((name, n, pairs, *(c or (None, None))))
            print(rows[-1], flush=True)
    with (ROOT / "data/index/genre-coupling.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["text", "pairs_drawn", "edge_pairs", "coupling_bits", "coupling_normalized"])
        for r in rows:
            w.writerow([f"{x:.5f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
