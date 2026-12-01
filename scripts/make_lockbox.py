#!/usr/bin/env python3
"""Choose a reserved set of physical sheets that no exploratory test may read.

A sheet is (quire, bifolium_in_quire) from data/index/pages.csv. It is reserved when
the first byte of SHA-256("voynich-lockbox-2026-11-30:<quire>-<bifolium>") is below
0x33 (about 20%). The rule was fixed before any November 30 result existed.
Writes data/index/lockbox-2026-11-30.csv, one row per reserved page.
"""
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SALT = "voynich-lockbox-2026-11-30"


def reserved(quire, bifolium):
    return hashlib.sha256(f"{SALT}:{quire}-{bifolium}".encode()).digest()[0] < 0x33


def main():
    rows = list(csv.DictReader(open(ROOT / "data/index/pages.csv", newline="")))
    out = [r for r in rows if r["quire"] and r["bifolium_in_quire"] and reserved(r["quire"], r["bifolium_in_quire"])]
    with open(ROOT / "data/index/lockbox-2026-11-30.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ivtff_page", "quire", "bifolium_in_quire", "illustration", "currier", "davis_hand"])
        for r in out:
            w.writerow([r["ivtff_page"], r["quire"], r["bifolium_in_quire"], r["illustration"], r["currier"], r["davis_hand"]])
    sheets = sorted({(int(r["quire"]), int(r["bifolium_in_quire"])) for r in out})
    total = len({(r["quire"], r["bifolium_in_quire"]) for r in rows if r["quire"] and r["bifolium_in_quire"]})
    print(f"reserved {len(sheets)} of {total} sheets, {len(out)} of {len(rows)} pages: {sheets}")


if __name__ == "__main__":
    main()
