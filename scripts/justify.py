#!/usr/bin/env python3
"""Does spelling track remaining line space? Part A of JUNCTION-PRODUCTION-PROTOCOL.md."""
import argparse
import csv
import math
import random
import re
import sys
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus
from build_indexes import write_table
from yq_gap import GLYPHS
from yq_mechanism import CLEAN, parse, sep_type

SEED = 20261201
BOOT = 1000
FAMILIES = ("E", "I")
TERTILES = ("least", "middle", "most")
CELLS = tuple((family, t) for family in FAMILIES for t in range(3))


class GlyphWord(NamedTuple):
    number: int
    reading: str
    right: float
    height: float


class Token(NamedTuple):
    page: str
    family: str
    skeleton: str
    tertile: int
    long: bool


class Estimate(NamedTuple):
    n: int
    p_long: float
    lo: float
    hi: float


def paragraph_lines():
    _, pages, loci = vms_corpus.read_ivtff("ZL")
    locked = vms_corpus.lockbox_pages()
    for key, (page, kind, payload) in loci.items():
        if kind != "P" or page in locked or pages[page].get("L") != "B":
            continue
        toks, seps, _, _ = parse(payload)
        words = toks[:1]
        for sep, tok in zip(seps, toks[1:]):
            if sep_type(sep) == "uncertain":
                words[-1] += tok
            else:
                words.append(tok)
        if len(words) >= 2:
            yield page, key.partition(",")[0], words


def coordinate(text):
    try:
        return float(text)
    except ValueError:
        return math.nan


def geometry_words(lines):
    wanted = {locus for _, locus, _ in lines}
    glyphs = defaultdict(list)
    with (GLYPHS / "words.tsv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["locus"] in wanted:
                height = coordinate(r["box_y1"]) - coordinate(r["box_y0"])
                glyphs[r["locus"]].append(GlyphWord(
                    int(r["word"]), "".join(r["reading"].split()), coordinate(r["ink_x1"]), height
                ))

    skipped = 0
    for page, locus, words in lines:
        mapped = sorted(glyphs.get(locus, ()), key=lambda w: w.number)
        if not all(CLEAN.fullmatch(w) for w in words) or [w.reading for w in mapped] != words:
            continue
        # Match the entire line before filtering geometry; never substitute an earlier endpoint.
        end = mapped[-1].right
        for w in mapped[:-1]:
            if not all(map(math.isfinite, (end, w.right, w.height))) or w.height <= 0:
                skipped += 1
                continue
            yield page, w.reading, (end - w.right) / w.height
    if skipped:
        print(f"geometry: skipped {skipped} matched words with unusable geometry", file=sys.stderr)


def eva_words(lines):
    for page, _, words in lines:
        remaining = 0
        for i in range(len(words) - 1, -1, -1):
            word = words[i]
            if i < len(words) - 1 and CLEAN.fullmatch(word):
                yield page, word, remaining
            remaining += sum(len(run) for run in CLEAN.findall(word))


def variants(word):
    if "e" in word:
        yield "E", "ee" in word
    runs = re.findall(r"a(i+)[nr]", word)
    if runs:
        yield "I", any(len(run) >= 2 for run in runs)


def eligible_tokens(observations):
    groups = defaultdict(list)
    for page, word, space in observations:
        skeleton = re.sub(r"([ei])\1+", r"\1", word)
        for family, long in variants(word):
            groups[family, skeleton].append((page, space, long))

    by_family = defaultdict(list)
    for (family, skeleton), group in groups.items():
        n_long = sum(long for _, _, long in group)
        if min(n_long, len(group) - n_long) >= 10:
            by_family[family].extend((page, skeleton, space, long) for page, space, long in group)

    tokens = []
    for family, group in by_family.items():
        spaces = sorted(space for _, _, space, _ in group)
        n = len(spaces)
        # Empirical 1/3 and 2/3 quantiles; equal space stays in the same tertile.
        cuts = (spaces[(n - 1) // 3], spaces[(2 * n - 1) // 3])
        for page, skeleton, space, long in group:
            tokens.append(Token(page, family, skeleton, bisect_left(cuts, space), long))
    return tokens


def estimates(tokens, labels, rng):
    if not tokens:
        raise ValueError("No eligible tokens for this analysis")
    by_page = defaultdict(lambda: {cell: [0, 0] for cell in CELLS})
    for token, long in zip(tokens, labels):
        counts = by_page[token.page][token.family, token.tertile]
        counts[0] += 1
        counts[1] += long
    pages = [by_page[p] for p in sorted(by_page)]

    def pooled(sample):
        for cell in CELLS:
            n = sum(page[cell][0] for page in sample)
            k = sum(page[cell][1] for page in sample)
            yield cell, n, k / n if n else math.nan

    boot = defaultdict(list)
    for _ in range(BOOT):
        for cell, n, p in pooled(rng.choices(pages, k=len(pages))):
            if n:
                boot[cell].append(p)

    result = {}
    for cell, n, p in pooled(pages):
        values = sorted(boot[cell])
        # Central 97.5% interval: trim 1/80 of the replicates from each tail.
        tail = len(values) // 80
        lo, hi = (values[tail], values[-1 - tail]) if values else (math.nan, math.nan)
        result[cell] = Estimate(n, p, lo, hi)
    return result


def tracking_families(result):
    hits = []
    for family in FAMILIES:
        least, most = result[family, 0], result[family, 2]
        if least.p_long < most.p_long and least.hi < most.lo:
            hits.append(family)
    return hits


def planted_check(tokens, rng):
    strata = defaultdict(list)
    for i, token in enumerate(tokens):
        strata[token.family, token.skeleton].append(i)
    planted_hits = shuffled_hits = 0
    for _ in range(10):
        labels = [rng.random() < (0.30, 0.45, 0.60)[t.tertile] for t in tokens]
        planted_hits += bool(tracking_families(estimates(tokens, labels, rng)))
        for indices in strata.values():
            shuffled = [labels[i] for i in indices]
            rng.shuffle(shuffled)
            for i, label in zip(indices, shuffled):
                labels[i] = label
        shuffled_hits += bool(tracking_families(estimates(tokens, labels, rng)))
    print(f"Geometry check: planted detections {planted_hits}/10; "
          f"within-skeleton shuffled detections {shuffled_hits}/10.")
    return planted_hits >= 9 and shuffled_hits <= 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="run only the synthetic label check")
    args = parser.parse_args()
    lines = list(paragraph_lines())
    primary = eligible_tokens(geometry_words(lines))
    rng = random.Random(SEED)
    if not planted_check(primary, rng):
        raise SystemExit("Planted check failed; no observed results computed.")
    if args.dry_run:
        return

    rows = []
    for analysis, tokens in (("geometry", primary), ("eva_letters", eligible_tokens(eva_words(lines)))):
        result = estimates(tokens, [t.long for t in tokens], rng)
        for (family, t), estimate in result.items():
            rows.append((family, analysis, TERTILES[t], *estimate))
        hits = tracking_families(result)
        decision = f"spelling tracks space ({', '.join(hits)})" if hits else "spelling tracks space not detected"
        print(f"{analysis}: {decision}")
    write_table("justify.csv", ("family", "analysis", "tertile", "n", "p_long", "lo", "hi"), rows)


if __name__ == "__main__":
    main()
