#!/usr/bin/env python3
"""Exploratory (post hoc): do significant edge alternations follow one vowel/consonant pattern?

Classes fixed here after seeing the scan: vowel-like units o a e y i; every other unit
consonant-like. Prediction: an alternation is favored (OR > 1) when it makes the junction
alternate class (vowel-like ending -> consonant-like start, or consonant-like ending ->
vowel-like start) and disfavored when it makes both sides the same class.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNITS = re.compile(r"ckh|cth|cph|cfh|ch|sh|[a-z]")
V = set("oaeyi")


def cls(u):
    return "V" if u in V else "C"


def main():
    rows = [r for r in csv.DictReader(open(ROOT / "data/index/sandhi-scan.csv")) if r["significant"] == "True"]
    out = []
    for r in rows:
        or_ = float(r["OR"]) if r["OR"] not in ("inf", "") else float("inf")
        if r["side"] == "right":
            # pX vs X: the junction's right edge becomes the prefix's first unit instead of the stem's.
            left_edge = r["condition"]
            new_start = UNITS.findall(r["affix"])[0]
            favored_if = cls(left_edge) != cls(new_start)
        else:
            right_edge = r["condition"]
            new_end = UNITS.findall(r["affix"])[-1]
            favored_if = cls(new_end) != cls(right_edge)
        agrees = (or_ > 1) == favored_if
        out.append((r["currier"], r["side"], r["affix"], r["condition"], or_, favored_if, agrees))
    for c in ("A", "B"):
        sub = [x for x in out if x[0] == c]
        k = sum(x[-1] for x in sub)
        print(f"Currier {c}: {k} of {len(sub)} significant alternations agree with alternating V/C")
        for x in sub:
            if not x[-1]:
                print("   disagrees:", x[1:5])
    with (ROOT / "data/index/sandhi-pattern.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "side", "affix", "condition", "OR", "alternating_predicts_favored", "agrees"])
        w.writerows(out)


if __name__ == "__main__":
    main()
