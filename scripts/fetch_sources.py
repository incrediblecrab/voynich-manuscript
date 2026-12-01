#!/usr/bin/env python3
"""Download the third-party files this repository does not redistribute, then verify them.

Reads direct download URLs from sources.tsv (column local_file) and from
data/controls/caesar/sources.csv, fetches only files that are missing, and checks
every file listed in data/SHA256SUMS that is present. Files with no direct URL
(the Gaskell-Bowern meaningful texts, the Naibbe and Rozanova code) are listed
with the page to obtain them from; they are never guessed.

Usage: python3 scripts/fetch_sources.py [--check-only]
"""
import csv
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRECT_SUFFIXES = (".pdf", ".txt", ".json", ".jpg", ".zip", ".tess", ".csv")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def targets():
    with open(ROOT / "sources.tsv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            local, url = row.get("local_file", ""), row.get("url", "")
            if local and url:
                yield local, url
    caesar = ROOT / "data/controls/caesar/sources.csv"
    if caesar.exists():
        with open(caesar, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                url = row["source_url"].replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
                yield f"data/controls/caesar/{row['filename']}", url


def main():
    check_only = "--check-only" in sys.argv
    manual = []
    for local, url in targets():
        path = ROOT / local
        if path.exists():
            continue
        direct = url.lower().split("?")[0].endswith(DIRECT_SUFFIXES) and "/tree/" not in url and "/blob/" not in url
        if check_only or not direct:
            manual.append((local, url))
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        print(f"fetch {local}")
        req = urllib.request.Request(url, headers={"User-Agent": "voynich-research-fetch/1.0"})
        with urllib.request.urlopen(req, timeout=300) as r, open(path, "wb") as out:
            out.write(r.read())
    bad = 0
    sums = ROOT / "data/SHA256SUMS"
    for line in sums.read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        name = name.lstrip("*")
        p = ROOT / name
        if p.is_file():
            if sha256(p) != digest:
                bad += 1
                print(f"MISMATCH {name}")
    for local, url in manual:
        print(f"missing {local}  (obtain from {url})")
    print(f"hash mismatches: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
