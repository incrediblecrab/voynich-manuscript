#!/usr/bin/env python3
"""Size and shape of edge-glyph coupling in CoReMA recipe manuscripts (COREMA-PROTOCOL.md)."""
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import b_coupling as bc  # noqa: E402
import scribal_coupling as sc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "data/controls/corema/extracted"


def main():
    meta = {r["id"]: r for r in csv.DictReader(open(EX / "meta.csv", encoding="utf-8"))}
    rows = []
    sc.PAIRS = 2000
    for path in sorted(EX.glob("*.txt")):
        if path.stem in ("samples",):
            continue
        lines = []
        for line in path.read_text(encoding="utf-8").splitlines():
            toks = [t for t in (sc.strip_token(x) for x in line.split()) if t]
            if toks:
                lines.append(toks)
        c, n = sc.coupling(lines, sc.graphemes, random.Random(f"corema|{path.stem}"))
        if not c:
            rows.append((path.stem, meta.get(path.stem, {}).get("orig_date_text", ""), n, None, None, None, ""))
            continue
        total, top, s1, _ = bc.contributions(bc.edges_of(lines, sc.graphemes))
        rows.append((path.stem, meta.get(path.stem, {}).get("orig_date_text", ""), n, c[0], c[1], s1, f"{top[0][0]}>{top[0][1]}"))
    out = ROOT / "data/index/corema-coupling.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "date", "edge_pairs", "coupling_bits", "coupling_normalized", "top_pair_share", "top_pair"])
        for r in rows:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])
    elig = [r for r in rows if r[3] is not None]
    print("eligible", len(elig), "of", len(rows))
    for r in sorted(elig, key=lambda r: -r[4])[:12]:
        print(r)
    print("size pass (norm >= 0.084):", [r[0] for r in elig if r[4] >= 0.084])
    print("shape pass (norm >= 0.084 and top >= 0.30):", [r[0] for r in elig if r[4] >= 0.084 and r[5] >= 0.30])
    print("max top-pair share:", max(elig, key=lambda r: r[5]))


if __name__ == "__main__":
    main()
