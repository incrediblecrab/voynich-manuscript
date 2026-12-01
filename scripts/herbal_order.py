#!/usr/bin/env python3
"""Leaf-adjacency test of alphabetical order on herbal pages (HERBAL-ORDER-PROTOCOL.md)."""
import csv
import gzip
import random
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
UNITS = re.compile(r"ckh|cth|cph|cfh|ch|sh|[a-z]")
GALLOWS = {"k", "t", "p", "f", "ckh", "cth", "cph", "cfh"}
PERMS = 10000
EDITION = "ZL"
SEED = 20261130


def units(word):
    return UNITS.findall(word)


def s1(u):
    return u[0]


def s2(u):
    if u[0] in GALLOWS and len(u) > 1:
        return u[1]
    return u[0]


def page_first_tokens():
    first = {}
    for r in vms_corpus.lines(EDITION):
        if r["illustration"] != "H" or r["page"] in first:
            continue
        toks = r["tokens"]
        first[r["page"]] = toks[0]["text"] if toks and toks[0]["clean"] else None
    return {p: t for p, t in first.items() if t}


def leaf_pairs(pages):
    pairs = []
    for p in pages:
        m = re.fullmatch(r"f([0-9]+)r", p)
        if m and f"f{m.group(1)}v" in pages:
            pairs.append((p, f"f{m.group(1)}v"))
    return pairs


def test(keys, pairs, rng):
    """keys: page -> key. Returns observed same-key rate among pairs, null rates, p."""
    obs = sum(keys[a] == keys[b] for a, b in pairs)
    pages = sorted({p for pr in pairs for p in pr})
    count = 0
    null = []
    for _ in range(PERMS):
        shuffled = pages[:]
        rng.shuffle(shuffled)
        it = iter(shuffled)
        k = sum(keys[a] == keys[b] for a, b in zip(it, it))
        null.append(k)
        count += k >= obs
    return obs, len(pairs), sum(null) / len(null), (1 + count) / (1 + PERMS)


def latin_list(n=250):
    """Positive control: n distinct Latin words (>= 4 letters) from CATMuS 14th-15th c. Latin, sorted."""
    words = set()
    with gzip.open(ROOT / "data/controls/catmus/lines.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["language"] != "Latin" or row["century"] not in ("14", "15"):
                continue
            for w in row["text"].split():
                w = "".join(c for c in unicodedata.normalize("NFD", w.lower()) if "a" <= c <= "z")
                if len(w) >= 4:
                    words.add(w)
    rng = random.Random(SEED)
    sample = sorted(rng.sample(sorted(words), n))
    return sample


def calibrate(rng):
    words = latin_list()
    rows = []
    for name, order in (("alphabetical", words), ("random", rng.sample(words, len(words)))):
        pages = {}
        pairs = []
        for i in range(0, len(order) - 1, 2):
            a, b = f"c{i}r", f"c{i}v"
            pages[a], pages[b] = order[i][0], order[i + 1][0]
            pairs.append((a, b))
        rows.append((f"calibration-{name}", "first letter", *test(pages, pairs, rng)))
    return rows


def main():
    rng = random.Random(SEED)
    first = page_first_tokens()
    pairs = leaf_pairs(first)
    rows = []
    for name, fn in (("S1", s1), ("S2", s2)):
        keys = {p: fn(units(t)) for p, t in first.items()}
        rows.append((f"MS408-{EDITION}-herbal", name, *test(keys, pairs, rng)))
    rows += calibrate(rng)
    with (OUT / "herbal-order.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["text", "statistic", "same_pairs", "pairs", "null_mean_same_pairs", "p_one_sided"])
        w.writerows(rows)
    with (OUT / "herbal-order-pages.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["recto", "verso", "recto_first_token", "verso_first_token"])
        for a, b in pairs:
            w.writerow([a, b, first[a], first[b]])
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
