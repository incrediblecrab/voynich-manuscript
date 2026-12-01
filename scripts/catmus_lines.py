#!/usr/bin/env python3
"""Extract the text and metadata of every CATMuS Medieval line (no images).

CATMuS Medieval v1.6.0 (CC BY 4.0, https://huggingface.co/datasets/CATMuS/medieval,
revision pinned below) transcribes manuscript lines graphemically, keeping scribal
abbreviation marks. Lines carry no page or line order, so only line-internal
statistics can be computed from them. Reads only the non-image parquet columns over
HTTP range requests and writes data/controls/catmus/lines.csv.gz.
"""
import csv
import gzip
from pathlib import Path

import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

REV = "e11965909ba89dea89476f665fc4d8541b0bf7a1"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/controls/catmus/lines.csv.gz"
COLS = ["text", "language", "century", "region", "script_type", "shelfmark", "verse", "genre", "project", "line_type", "gen_split"]


def main():
    fs = HfFileSystem()
    files = sorted(p for p in fs.glob(f"datasets/CATMuS/medieval@{REV}/**/*.parquet"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with gzip.open(OUT, "wt", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(["file"] + COLS)
        for p in files:
            rel = p.split(f"@{REV}/", 1)[1]
            t = pq.ParquetFile(fs.open(p)).read(columns=COLS).to_pylist()
            for row in t:
                w.writerow([rel] + [row[c] for c in COLS])
                n += 1
            print(rel, len(t), flush=True)
    print(f"files {len(files)} lines {n}")


if __name__ == "__main__":
    main()
