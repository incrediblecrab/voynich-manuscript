#!/usr/bin/env python3
"""Registered ZL edge-alternation scan (SANDHI-SCAN-PROTOCOL.md).

For summarize, name inputs observed-{A,B}.json and perm-{A,B}-START.json
(START is the zero-based permutation index). log_or is signed. A skipped
cell has a null log_or; its OR is 0, "inf", or null (both MH sums zero).
"""
import argparse
import csv
import json
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

import vms_corpus
from yq_mechanism import CLEAN, parse, sep_type

UNITS = re.compile(r"ckh|cth|cph|cfh|ch|sh|[a-z]")
SEED = 20261201
CELL_FIELDS = ("side", "affix", "condition", "n_junctions", "n_cond", "OR", "log_or", "z")
KNOWN = ("right", "q", "y")
PLANT = ("right", "o", "n")


class Junctions(NamedTuple):
    pages: dict[str, slice]
    left: list[str]
    right: list[str]


def load_junctions(currier, dataset):
    if dataset not in ("discovery", "confirm"):
        raise ValueError(f"unknown dataset: {dataset}")
    _, meta, loci = vms_corpus.read_ivtff("ZL")
    locked = vms_corpus.lockbox_pages()
    by_page = defaultdict(list)
    for page, kind, payload in loci.values():
        if kind != "P" or meta[page].get("L") != currier:
            continue
        if (page in locked) != (dataset == "confirm"):
            continue
        tokens, seps, _, _ = parse(payload)
        by_page[page].extend((a, b) for a, b, sep in zip(tokens, tokens[1:], seps)
                             if sep_type(sep) == "certain" and CLEAN.fullmatch(a)
                             and CLEAN.fullmatch(b))
    if not by_page:
        raise ValueError(f"no {dataset} ZL paragraph pages for Currier {currier}")
    pages, left, right = {}, [], []
    for page, pairs in by_page.items():
        start = len(left)
        for a, b in pairs:
            left.append(a)
            right.append(b)
        pages[page] = slice(start, len(left))
    return Junctions(pages, left, right)


def shuffled(words, pages, rng):
    result = []
    for slots in pages.values():
        part = words[slots]
        rng.shuffle(part)
        result.extend(part)
    return result


def mh_odds(tables):
    """Tables supply a, b (condition true), and the two column totals."""
    ad_terms, bc_terms = [], []
    for a, b, marked, bare in tables:
        n = marked + bare
        if n:
            ad_terms.append(a * (bare - b) / n)
            bc_terms.append(b * (marked - a) / n)
    ad, bc = math.fsum(ad_terms), math.fsum(bc_terms)
    if bc:
        return ad / bc
    return math.inf if ad else None


def mh_z(tables):
    """Mantel-Haenszel log OR divided by its Robins-Breslow-Greenland standard error.

    Tables supply a, b (condition true) and the marked and bare column totals.
    Returns None when undefined.
    """
    R = S = PR = PSQR = QS = 0.0
    for a, b, marked, bare in tables:
        n = marked + bare
        if not n:
            continue
        c, d = marked - a, bare - b
        r, s = a * d / n, b * c / n
        p, q = (a + d) / n, (b + c) / n
        R += r
        S += s
        PR += p * r
        PSQR += p * s + q * r
        QS += q * s
    if R <= 0 or S <= 0:
        return None
    var = PR / (2 * R * R) + PSQR / (2 * R * S) + QS / (2 * S * S)
    if var <= 0:
        return None
    return math.log(R / S) / math.sqrt(var)


def finite_log(odds):
    return math.log(odds) if odds is not None and 0 < odds < math.inf else None


def output_odds(odds):
    return "inf" if odds == math.inf else odds


class Vocabulary:
    def __init__(self, words, edge):
        counts = Counter(words)
        self.words = list(counts)
        self.frequency = list(counts.values())
        self.index = {w: i for i, w in enumerate(self.words)}
        self.ids = list(map(self.index.__getitem__, words))
        self.units = [UNITS.findall(w) for w in self.words]
        edges = [u[edge] for u in self.units]
        self.edge_names = sorted(set(edges))
        codes = {e: i for i, e in enumerate(self.edge_names)}
        self.edge_ids = [codes[e] for e in edges]


class Cell(NamedTuple):
    side: str
    affix: str
    condition: str
    n_junctions: int
    n_cond: int
    forms: list[tuple[str, str]]
    terms: list[tuple[int, int, int, int]]

    def odds(self, bins):
        return mh_odds((bins[i], bins[j], m, n) for i, j, m, n in self.terms)

    def z(self, bins):
        return mh_z((bins[i], bins[j], m, n) for i, j, m, n in self.terms)

    def observed(self, bins):
        odds = self.odds(bins)
        return dict(zip(CELL_FIELDS, (*self[:5], output_odds(odds), finite_log(odds), self.z(bins))))


def discover_cells(side, vocab, offsets, conditions, bins):
    candidates = defaultdict(list)
    freq = vocab.frequency
    for i, u in enumerate(vocab.units):
        if freq[i] < 3:
            continue
        for k in (1, 2):
            if len(u) < k + 2:
                continue
            affix, stem = (u[:k], u[k:]) if side == "right" else (u[-k:], u[:-k])
            j = vocab.index.get("".join(stem))
            if j is not None and freq[j] >= 3:
                candidates["".join(affix)].append((i, j))

    for affix, pairs in sorted(candidates.items()):
        if len(pairs) < 5:
            continue
        # A word can be bare in one stratum and marked in another. Gates
        # count distinct junctions; the MH tables retain both memberships.
        members = {w for pair in pairs for w in pair}
        total = sum(freq[w] for w in members)
        if total < 100:
            continue
        forms = [(vocab.words[i], vocab.words[j]) for i, j in pairs]
        for e, condition in enumerate(conditions):
            n_cond = sum(bins[offsets[w] + e] for w in members)
            if n_cond >= 30 and total - n_cond >= 30:
                terms = [(offsets[i] + e, offsets[j] + e, freq[i], freq[j])
                         for i, j in pairs]
                yield Cell(side, affix, condition, total, n_cond, forms, terms)


class Scan:
    def __init__(self, data):
        self.pages = data.pages
        left, right = Vocabulary(data.left, -1), Vocabulary(data.right, 0)
        # Two dense word x opposite-edge histograms in one flat array.
        nr, nl = len(left.edge_names), len(right.edge_names)
        right_size = len(right.words) * nr
        rbase = [i * nr for i in range(len(right.words))]
        self.lbase = [right_size + i * nl for i in range(len(left.words))]
        self.size = right_size + len(left.words) * nl
        self.left = left.ids
        self.lend = left.edge_ids
        self.rbase = [rbase[i] for i in right.ids]
        self.rfirst = [right.edge_ids[i] for i in right.ids]
        self.observed = self.histogram(self.left)
        self.cells = list(discover_cells("right", right, rbase, left.edge_names, self.observed))
        self.cells.extend(discover_cells("left", left, self.lbase, right.edge_names, self.observed))

    def histogram(self, left):
        bins = [0] * self.size
        lend, lbase = self.lend, self.lbase
        for word, rb, rf in zip(left, self.rbase, self.rfirst):
            bins[rb + lend[word]] += 1
            bins[lbase[word] + rf] += 1
        return bins

    def null_max(self, rng, skipped=None):
        bins = self.histogram(shuffled(self.left, self.pages, rng))
        maximum = -1.0
        for cell in self.cells:
            value = cell.z(bins)
            if value is not None:
                maximum = max(maximum, abs(value))
            elif skipped is not None:
                skipped[(*cell[:3], output_odds(cell.odds(bins)))] += 1
        if maximum < 0:
            raise ValueError("null draw has no cell with a finite log OR")
        return maximum


def percentile(ordered, fraction):
    return ordered[math.ceil(fraction * len(ordered)) - 1]


def write_json(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(values, f, allow_nan=False, indent=2)
        f.write("\n")


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def observed(args):
    scan = Scan(load_junctions(args.currier, "discovery"))
    write_json(args.out, [cell.observed(scan.observed) for cell in scan.cells])


def perm(args):
    if args.start < 0 or args.count < 1:
        raise ValueError("--start must be nonnegative and --count must be positive")
    scan = Scan(load_junctions(args.currier, "discovery"))
    skipped = Counter()
    maxima = [scan.null_max(random.Random(args.seed_base + i), skipped)
              for i in range(args.start, args.start + args.count)]
    for (side, affix, condition, odds), n in skipped.items():
        print(f"{side} {affix} {condition}: skipped OR={odds} in {n}/{args.count} draws",
              file=sys.stderr)
    write_json(args.out, maxima)


def read_null(indir, currier):
    prefix = f"perm-{currier}-"
    chunks = sorted((int(p.stem[len(prefix):]), p) for p in indir.glob(prefix + "*.json"))
    null = []
    for start, path in chunks:
        if start != len(null):
            raise ValueError(f"{path}: expected chunk starting at {len(null)}")
        values = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(values, list) or not values or not all(
                math.isfinite(v) and v >= 0 for v in values):
            raise ValueError(f"{path}: expected a nonempty list of finite null maxima")
        null.extend(values)
    if len(null) != 1000:
        raise ValueError(f"Currier {currier}: expected 1000 maxima, found {len(null)}")
    return sorted(null)


def summarize(args):
    rows = []
    for currier in ("A", "B"):
        threshold = percentile(read_null(args.indir, currier), .95)
        path = args.indir / f"observed-{currier}.json"
        for cell in json.loads(path.read_text(encoding="utf-8")):
            value = cell["z"]
            hit = value is not None and abs(value) > threshold
            rows.append(dict(currier=currier, **cell, threshold=threshold, significant=hit))
        print(f"Currier {currier}: 95th percentile of null maxima = {threshold:g}")
    rows.sort(key=lambda r: -abs(r["z"]) if r["z"] is not None else math.inf)
    write_csv(args.out, ("currier", *CELL_FIELDS, "threshold", "significant"), rows)
    hits = [r for r in rows if r["significant"]]
    print(f"{len(hits)} significant cells")
    for r in hits:
        print(f"{r['currier']} {r['side']} {r['affix']} {r['condition']}: OR={r['OR']:g}")


def confirm_cell(cell, discovery_log, data, draws):
    columns = defaultdict(list)
    for i, (marked, bare) in enumerate(cell.forms):
        columns[marked].append(4 * i)
        columns[bare].append(4 * i + 1)
    if cell.side == "right":
        words, neighbors, edge = data.right, data.left, -1
    else:
        words, neighbors, edge = data.left, data.right, 0
    matches = {w for w in set(neighbors) if UNITS.findall(w)[edge] == cell.condition}
    by_page = []
    n = n_cond = 0
    for slots in data.pages.values():
        counts = Counter()
        for word, neighbor in zip(words[slots], neighbors[slots]):
            if word in columns:
                match = neighbor in matches
                n += 1
                n_cond += match
                for col in columns[word]:
                    counts[col if match else col + 2] += 1
        by_page.append(counts)

    def estimate(weights):
        totals = [0] * (4 * len(cell.forms))
        for page, weight in weights:
            for idx, count in by_page[page].items():
                totals[idx] += weight * count
        it = iter(totals)
        return mh_odds((a, b, a + c, b + d) for a, b, c, d in zip(it, it, it, it))

    odds = estimate((page, 1) for page in range(len(by_page)))
    boot = [estimate(weights) for weights in draws]
    missing = boot.count(None)
    lo = hi = None
    # Keep zero and infinite endpoints; do not condition the interval on
    # just the resamples where the common OR was defined.
    if not missing:
        boot.sort()
        lo, hi = percentile(boot, .025), percentile(boot, .975)
    confirmed = odds is not None and not missing and (
        (discovery_log > 0 and odds > 1 and lo > 1) or
        (discovery_log < 0 and odds < 1 and hi < 1))
    return (*cell[:3], discovery_log, n, n_cond, output_odds(odds), output_odds(lo),
            output_odds(hi), missing, confirmed)


def confirm(args):
    fields = ("side", "affix", "condition", "discovery_log_or", "n_junctions", "n_cond",
              "OR", "lo95", "hi95", "bootstrap_undefined", "confirmed")
    with args.cells.open(encoding="utf-8", newline="") as f:
        targets = {}
        for row in csv.DictReader(f):
            if row["currier"] == args.currier and row["significant"].lower() == "true":
                key = (row["side"], row["affix"], row["condition"])
                if key != KNOWN:
                    targets[key] = float(row["log_or"])
    rows = []
    if targets:
        discovery = Scan(load_junctions(args.currier, "discovery"))
        cells = {c[:3]: c for c in discovery.cells}
        data = load_junctions(args.currier, "confirm")
        pages = range(len(data.pages))
        rng = random.Random(SEED)
        draws = [Counter(rng.choices(pages, k=len(pages))).items() for _ in range(1000)]
        for key, discovery_log in targets.items():
            result = confirm_cell(cells[key], discovery_log, data, draws)
            rows.append(dict(currier=args.currier, **dict(zip(fields, result))))
    write_csv(args.out, ("currier", *fields), rows)


def dryrun(args):
    data = load_junctions(args.currier, "discovery")
    rights = set(data.right)
    replacements = {w: "o" + w for w in rights if "o" + w in rights}
    rng = random.Random(SEED)
    planted_hits = null_hits = 0
    for _ in range(10):
        left = shuffled(data.left, data.pages, rng)
        planted = [replacements[b] if a.endswith("n") and b in replacements and rng.random() < .5
                   else b for a, b in zip(left, data.right)]
        for plant, right in ((True, planted), (False, data.right)):
            scan = Scan(data._replace(left=left, right=right))
            threshold = percentile(sorted(scan.null_max(rng) for _ in range(200)), .95)
            hits = {c[:3] for c in scan.cells
                    if (v := c.z(scan.observed)) is not None and abs(v) > threshold}
            if plant:
                planted_hits += PLANT in hits
            else:
                null_hits += bool(hits)
    print(f"Planted (right, o, n) significant: {planted_hits}/10")
    print(f"Unplanted ANY cell significant: {null_hits}/10")
    return 0 if planted_hits >= 9 and null_hits <= 1 else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    for command in (observed, perm, summarize, confirm, dryrun):
        sub = subs.add_parser(command.__name__)
        sub.set_defaults(run=command)
        if command != summarize:
            sub.add_argument("--currier", choices=("B",) if command == dryrun else ("A", "B"),
                             required=True)
        if command != dryrun:
            sub.add_argument("--out", type=Path, required=True)
        if command == perm:
            for flag in ("--start", "--count", "--seed-base"):
                sub.add_argument(flag, type=int, required=True)
        if command == summarize:
            sub.add_argument("--indir", type=Path, required=True)
        if command == confirm:
            sub.add_argument("--cells", type=Path, required=True)
    args = parser.parse_args()
    return args.run(args)


if __name__ == "__main__":
    raise SystemExit(main())
