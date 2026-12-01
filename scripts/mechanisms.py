#!/usr/bin/env python3
"""Registered Currier B tests in MECHANISMS-PROTOCOL.md (stdlib only).

--dry-run reports only planted detections and null non-detections. A normal
run applies the same gate before writing real results. Percentiles use nearest
ranks; p-values include ties and the observed draw. M1 has an interval, not a
p-value. n counts junctions, except in M2 where it counts adjacent choices.
"""
import argparse
import csv
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus  # noqa: E402
import yq_gap  # noqa: E402
from yq_mechanism import CLEAN, parse, sep_type  # noqa: E402

SEED = 20261201
BOOT = 1000
SHUFFLES = 10000
LINE_SHUFFLES = 1000
RUNS = 10
OUT = vms_corpus.ROOT / "data/index/mechanisms.csv"


class Junction(NamedTuple):
    pos: int  # index of the left ZL token
    third: int
    left: str
    right: str

    @property
    def yq(self):
        return self.left.endswith("y") and self.right.startswith("q")


class Line(NamedTuple):
    page: str
    folio: str
    locus: str
    index: int
    paragraph: int
    tokens: list
    seps: list
    junctions: list


def load_lines():
    _, pages, loci = vms_corpus.read_ivtff("ZL")
    locked = vms_corpus.lockbox_pages()
    indices, paragraphs = Counter(), Counter()
    lines = []
    for locus, (page, kind, payload) in loci.items():
        if kind != "P" or page in locked or pages[page].get("L") != "B":
            continue
        tokens, seps, start, _ = parse(payload)
        paragraphs[page] += int(start)
        positions = [i for i, s in enumerate(seps) if sep_type(s) == "certain"
                     and CLEAN.fullmatch(tokens[i]) and CLEAN.fullmatch(tokens[i + 1])]
        junctions = [Junction(i, rank * 3 // len(positions), tokens[i], tokens[i + 1])
                     for rank, i in enumerate(positions)]
        lines.append(Line(page, re.sub(r"[rv]\d*$", "", page), locus, indices[page],
                          paragraphs[page], tokens, seps, junctions))
        indices[page] += 1
    return lines


def percentile(ordered, fraction):
    return ordered[math.ceil(len(ordered) * fraction) - 1]


class Permutation(NamedTuple):
    value: float
    null95: float
    p: float
    n: int


def permutation(value, n, draws):
    null = sorted(draws)
    p = (1 + sum(x >= value for x in null)) / (1 + len(null))
    return Permutation(value, percentile(null, .95), p, n)


def m1(lines, rng):
    rights = {j.right for line in lines for j in line.junctions}
    stems = {x for x in rights if x.startswith("o") and "q" + x in rights}
    by_page = {line.page: Counter() for line in lines}
    for line in lines:
        for j in line.junctions:
            q = j.right.startswith("q")
            stem = j.right[1:] if q else j.right
            if stem in stems:
                # Row-major: Y/qX, Y/X, non-Y/qX, non-Y/X.
                cell = 2 * int(not j.left.endswith("y")) + int(not q)
                by_page[line.page][stem, cell] += 1

    def odds(picks):
        tables = defaultdict(lambda: [0, 0, 0, 0])
        for page, weight in Counter(picks).items():
            for (stem, cell), count in by_page[page].items():
                tables[stem][cell] += weight * count
        ad = math.fsum(a * d / (a + b + c + d) for a, b, c, d in tables.values())
        bc = math.fsum(b * c / (a + b + c + d) for a, b, c, d in tables.values())
        if not (ad or bc):
            raise ValueError("M1: undefined common OR (both cross-product sums are zero)")
        return ad / bc if bc else math.inf

    pages = list(by_page)
    value = odds(pages)
    boot = sorted(odds(rng.choices(pages, k=len(pages))) for _ in range(BOOT))
    lo, hi = percentile(boot, .025), percentile(boot, .975)
    refuted = value <= 1 or lo <= 1 <= hi
    n = sum(sum(c.values()) for c in by_page.values())
    return ("M1", "MH common OR", value, f"[{lo!r}, {hi!r}]", "", n,
            "refuted" if refuted else "not refuted")


def sequences(lines):
    groups = defaultdict(list)
    for line in lines:  # file order, then increasing token position
        for j in line.junctions:
            if j.left.endswith("y") and j.right.startswith(("qok", "qot")):
                groups[line.page, j.right[3:]].append(j.right[2])
    return [s for s in groups.values() if len(s) >= 2]


def switches(s):
    return sum(a != b for a, b in zip(s, s[1:]))


def m2(groups, rng):
    n = sum(len(s) - 1 for s in groups)
    if not n:
        raise ValueError("M2: no adjacent choices")
    observed = sum(map(switches, groups))
    # Homogeneous groups and length-two groups have invariant switch counts.
    varying = [s[:] for s in groups if len(s) > 2 and len(set(s)) > 1]
    fixed = observed - sum(map(switches, varying))

    def draw():
        total = fixed
        for s in varying:
            rng.shuffle(s)
            total += switches(s)
        return total

    return permutation(observed, n, (draw() for _ in range(SHUFFLES)))


def pair_cells(lines):
    cells = defaultdict(list)
    for line in lines:
        for j in line.junctions:
            if j.yq:
                cells[line.page, j.third, line.folio].append((j.left, j.right))
    return [(folio, pairs) for (_, _, folio), pairs in cells.items()]


def shuffle_rights(cells, rng):
    out = []
    for folio, pairs in cells:
        rights = [r for _, r in pairs]
        rng.shuffle(rights)
        out.append((folio, [(pair[0], r) for pair, r in zip(pairs, rights)]))
    return out


def m3(cells, rng):
    n = sum(len(pairs) for _, pairs in cells)
    if not n:
        raise ValueError("M3: no Y.Q slots")

    def share(groups):
        first, repeated = {}, set()
        for folio, pairs in groups:
            for pair in pairs:
                if first.setdefault(pair, folio) != folio:
                    repeated.add(pair)
        return sum(pair in repeated for _, pairs in groups for pair in pairs) / n

    return permutation(share(cells), n, (share(shuffle_rights(cells, rng))
                                         for _ in range(LINE_SHUFFLES)))


def paragraph_lines(lines):
    groups = defaultdict(list)
    for line in lines:
        # Keep even empty lines, and the position of the first actual junction
        # (which need not be Y.Q) for the planted overwrite.
        groups[line.page, line.paragraph].append([
            (j.left[:-1], j.right[1:]) if j.yq else None for j in line.junctions])
    return list(groups.values())


def within_one(a, b):
    """Levenshtein <= 1: skip at most one substitution or one extra letter."""
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return (a[i + 1:] if len(a) == len(b) else a[i:]) == b[i + 1:]
    return True


def close_pair(pair, other):
    a, b = pair
    c, d = other
    return (a == c and within_one(b, d)) or (b == d and within_one(a, c))


def m4(paragraphs, rng):
    # Hits depend on the ordered pair of intact lines, not its shuffled position.
    tables = []
    for paragraph in paragraphs:
        if len(paragraph) < 2:
            continue
        lines = [[p for p in line if p is not None] for line in paragraph]
        sizes = list(map(len, lines))
        hits = [[sum(any(close_pair(p, q) for q in prev) for p in cur)
                 for cur in lines] for prev in lines]
        tables.append((list(range(len(lines))), sizes, sum(sizes), hits))

    def score(shuffle):
        total = n = 0
        for order, sizes, size, hits in tables:
            if shuffle:
                rng.shuffle(order)
            n += size - sizes[order[0]]
            total += sum(hits[a][b] for a, b in zip(order, order[1:]))
        if not n:
            raise ValueError("M4: no Y.Q slots with a preceding line")
        return total / n, n

    value, n = score(False)
    return permutation(value, n, (score(True)[0] for _ in range(LINE_SHUFFLES)))


def glyph_candidates(lines):
    """Replicate junction_gaps' whole-locus match; keep singleton groups only."""
    words = yq_gap.allen_words()
    out = []
    for line in lines:
        locus = line.locus.partition(",")[0]
        aw = words.get(locus)
        if not aw or not line.tokens or not all(CLEAN.fullmatch(t) for t in line.tokens):
            continue
        starts = [0] + [i + 1 for i, s in enumerate(line.seps) if sep_type(s) != "uncertain"]
        spans = list(zip(starts, starts[1:] + [len(line.tokens)]))
        if [w[1] for w in aw] != ["".join(line.tokens[i:k]) for i, k in spans]:
            continue
        # allen_words' boxes are indexed in reading order, from letter 1.
        singles = {i: (locus, num, len(boxes))
                   for (i, k), (num, _, boxes, _) in zip(spans, aw) if k == i + 1}
        for j in line.junctions:
            if j.left.endswith("y") and j.pos in singles and j.pos + 1 in singles:
                out.append((line.page, singles[j.pos], j.right.startswith("q")))
    return out


def page_depths(lines):
    slots = glyph_candidates(lines)
    loci = {key[0] for _, key, _ in slots}
    ids = {}
    with (yq_gap.GLYPHS / "words.tsv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["locus"] in loci:
                ids[r["word_id"]] = (r["locus"], int(r["word"]))

    o_boxes, y_bottoms = defaultdict(list), {}
    with (yq_gap.GLYPHS / "letters.tsv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            word = ids.get(r["word_id"])
            if word is None or r["eva"] not in ("o", "y") or not r["y1"]:
                continue
            locus, num = word
            bottom = float(r["y1"])
            if not math.isfinite(bottom):
                raise ValueError(f"M5: nonfinite glyph bottom at {locus}, word {num}")
            if r["eva"] == "o" and r["y0"]:
                height = bottom - float(r["y0"])
                if not math.isfinite(height) or height <= 0:
                    raise ValueError(f"M5: invalid o height at {locus}, word {num}")
                o_boxes[locus].append((bottom, height))
            elif r["eva"] == "y":
                y_bottoms[locus, num, int(r["letter"])] = bottom

    baseline = {}
    for locus, boxes in o_boxes.items():
        if len(boxes) >= 3:
            bottoms, heights = zip(*boxes)
            baseline[locus] = (yq_gap.median(bottoms), yq_gap.median(heights))
    groups = defaultdict(list)
    for page, key, q in slots:
        if key in y_bottoms and key[0] in baseline:
            bottom, height = baseline[key[0]]
            groups[page].append(((y_bottoms[key] - bottom) / height, q))
    return groups


def m5(groups, rng):
    all_depths = [d for rows in groups.values() for d, _ in rows]
    q_depths = [d for rows in groups.values() for d, q in rows if q]
    n, nq = len(all_depths), len(q_depths)
    if not 0 < nq < n:
        raise ValueError("M5: both Q-followed and non-Q-followed depths are required")
    total = math.fsum(all_depths)
    strata = [([d for d, _ in rows], sum(q for _, q in rows)) for rows in groups.values()]

    def difference(qsum):
        return qsum / nq - (total - qsum) / (n - nq)

    def draw():
        # Selecting the Q slots without replacement is a page label permutation.
        return difference(math.fsum(d for depths, k in strata for d in rng.sample(depths, k)))

    return permutation(difference(math.fsum(q_depths)), n, (draw() for _ in range(SHUFFLES)))


def shuffle_groups(groups, rng):
    result = [group[:] for group in groups]
    for group in result:
        rng.shuffle(group)
    return result


def plant_alternation(groups, rng):
    result = [s[:] for s in groups]
    for i in rng.sample(range(len(result)), (len(result) + 1) // 2):
        pattern = rng.choice(("kt", "tk"))
        result[i] = [pattern[j % 2] for j in range(len(result[i]))]
    return result


def plant_repeats(cells, rng):
    out = [(folio, pairs[:]) for folio, pairs in cells]
    slots = [(i, j) for i, (_, pairs) in enumerate(cells) for j in range(len(pairs))]
    selected = rng.sample(slots, (len(slots) + 5) // 10)
    targets = set(selected)
    donors = {}
    for i, j in selected:
        folio, pairs = out[i]
        if folio not in donors:
            donors[folio] = [cells[a][1][b] for a, b in slots
                             if cells[a][0] != folio and (a, b) not in targets]
        if not donors[folio]:
            raise ValueError(f"M3 plant: no unchanged donor outside {folio}")
        pairs[j] = rng.choice(donors[folio])
    return out


def plant_copies(paragraphs, rng):
    out = [[line[:] for line in para] for para in paragraphs]
    sources = [(p, i, j) for p, para in enumerate(out) for i in range(1, len(para))
               for j, pair in enumerate(para[i]) if pair is not None]
    needed = (len(sources) + 5) // 10
    rng.shuffle(sources)
    used = set()
    for p, i, j in sources:
        if not needed:
            break
        src, dst = (p, i, j), (p, i - 1, 0)
        if not out[p][i - 1] or src in used or dst in used:
            continue
        out[p][i - 1][0] = out[p][i][j]
        used.update((src, dst))
        needed -= 1
    if needed:
        raise ValueError("M4 plant: too few distinct writable predecessors")
    return out


def checks(seqs, cells, paras, rng):
    counts = []
    for name, data, shuffle, plant, test in (
        ("M2", seqs, shuffle_groups, plant_alternation, m2),
        ("M3", cells, shuffle_rights, plant_repeats, m3),
        ("M4", paras, shuffle_groups, plant_copies, m4),
    ):
        detected = accepted = 0
        for _ in range(RUNS):
            baseline = shuffle(data, rng)
            accepted += test(baseline, rng).p >= .05
            detected += test(plant(baseline, rng), rng).p < .05
        counts.append((name, detected, accepted))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="run only the planted/null checks")
    args = parser.parse_args()
    rng = random.Random(SEED)
    lines = load_lines()
    seqs, cells, paras = sequences(lines), pair_cells(lines), paragraph_lines(lines)
    counts = checks(seqs, cells, paras, rng)
    passed = all(d >= 9 and a >= 9 for _, d, a in counts)
    if args.dry_run:
        for name, d, a in counts:
            print(f"{name}: planted {d}/{RUNS}, null {a}/{RUNS}")
        return 0 if passed else 1
    if not passed:
        raise SystemExit("Planted/null checks failed; use --dry-run for counts.")

    rows = [m1(lines, rng)]
    for name, statistic, result in (
        ("M2", "switches", m2(seqs, rng)),
        ("M3", "cross-folio pair share", m3(cells, rng)),
        ("M4", "previous-line match share", m4(paras, rng)),
        ("M5", "mean depth Q minus non-Q", m5(page_depths(lines), rng)),
    ):
        refuted = result.value <= result.null95 or (name == "M5" and result.value <= 0)
        rows.append((name, statistic, *result, "refuted" if refuted else "not refuted"))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("mechanism", "statistic", "value", "lo_or_null95", "p", "n", "decision"))
        writer.writerows(rows)
    for row in rows:
        print(f"{row[0]}: {row[-1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
