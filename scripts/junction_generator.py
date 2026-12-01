#!/usr/bin/env python3
"""Run the registered junction-rule generator (JUNCTION-GENERATOR-PROTOCOL.md)."""
import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import b_coupling as bc
import genre_coupling
import scribal_coupling as sc
import vms_corpus

TEXTS = ("VMS_B", "HARLEY4016")
KS = (0, 1, 2, 3, 5, 10, 20)
STATS = ("coupling_bits", "coupling_normalized", "top1_share", "line_break_coupling_bits")


def load_text(text):
    if text == "HARLEY4016":
        # The extracted edition has ordered lines but no page identifiers.
        return [genre_coupling.lines_of("harley4016")], sc.graphemes
    if text != "VMS_B":
        raise ValueError(f"unknown text: {text}")
    pages = defaultdict(list)
    for row in vms_corpus.lines("ZL", kinds=("P",), include_lockbox=False):
        if row["currier"] == "B":
            pages[row["page"]].append([t["text"] for t in row["tokens"] if t["clean"]])
    return list(pages.values()), list


def ranked_pairs(edges):
    """Rank every observed pair by its signed contribution, as in bc.contributions."""
    n = len(edges)
    joint = Counter(edges)
    left = Counter(a for a, _ in edges)
    right = Counter(b for _, b in edges)
    scores = {(a, b): c / n * math.log2(c * n / (left[a] * right[b]))
              for (a, b), c in joint.items()}
    return sorted(scores, key=scores.__getitem__, reverse=True)


def generate(pages, unit, k, rng):
    """Match the real joint distribution of edge units coarsened to the top-k rule cells.

    Correction made before any registered run (see JUNCTION-GENERATOR-PROTOCOL.md): left
    classes are each ruled last unit plus "other"; right classes are each ruled first unit
    plus "other". For every left class the next token's right class is drawn from the real
    conditional distribution over right classes, so both P(b | a) and P(b | not a) are kept.
    """
    lines = [line for page in pages for line in page if line]
    edges = bc.edges_of(lines, unit)
    ranked = ranked_pairs(edges)
    if not 0 <= k <= len(ranked):
        raise ValueError(f"k={k} outside [0, {len(ranked)}] observed pairs")
    rules = ranked[:k]
    left_ruled = {a for a, _ in rules}
    right_ruled = {b for _, b in rules}

    def lclass(a):
        return a if a in left_ruled else "<other>"

    def rclass(b):
        return b if b in right_ruled else "<other>"

    initials = [line[0] for line in lines]
    rest = [t for line in lines for t in line[1:]]
    pools = defaultdict(list)
    for t in rest:
        pools[rclass(unit(t)[0])].append(t)
    successors = defaultdict(list)
    for a, b in edges:
        successors[lclass(a)].append(rclass(b))

    def draw_line(line):
        if not line:
            return []
        drawn = [rng.choice(initials)]
        for _ in range(1, len(line)):
            cls = rng.choice(successors[lclass(unit(drawn[-1])[-1])])
            drawn.append(rng.choice(pools[cls]))
        return drawn

    return [[draw_line(line) for line in page] for page in pages], rules


def measure(pages, unit, rng):
    lines = [line for page in pages for line in page]
    coupling, n = sc.coupling(lines, unit, rng)
    if coupling is None:
        raise ValueError(f"need {sc.PAIRS} within-line pairs for coupling; found {n}")
    top1 = bc.contributions(bc.edges_of(lines, unit))[2]
    breaks = [(unit(line[-1])[-1], unit(nxt[0])[0])
              for page in pages for line, nxt in zip(page, page[1:]) if line and nxt]
    if not breaks:
        raise ValueError("no within-page line breaks with tokens on both sides")
    left = [a for a, _ in breaks]
    right = [b for _, b in breaks]
    null = 0.0
    for _ in range(sc.PERMS):
        rng.shuffle(right)
        null += sc.mi(list(zip(left, right)))
    return {
        "edge_pairs": n, "line_break_pairs": len(breaks),
        "coupling_bits": coupling[0], "coupling_normalized": coupling[1],
        "top1_share": top1, "line_break_coupling_bits": sc.mi(breaks) - null / sc.PERMS,
    }


def summarize(indir, out):
    real = {}
    runs = defaultdict(lambda: defaultdict(dict))
    for path in sorted(indir.rglob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        text = record["text"]
        if text not in TEXTS:
            raise ValueError(f"{path}: unknown text {text}")
        if record["mode"] == "real":
            if text in real:
                raise ValueError(f"{path}: duplicate real result for {text}")
            real[text] = record
        elif record["mode"] == "run":
            seeds = runs[text][record["k"]]
            if record["seed"] in seeds:
                raise ValueError(f"{path}: duplicate seed for {text}, k={record['k']}")
            seeds[record["seed"]] = record
        else:
            raise ValueError(f"{path}: unknown mode {record['mode']}")
    if not runs or runs.keys() != real.keys():
        raise ValueError("summary requires both generated and real results for each input text")

    rows = []
    needed = {}
    for text in sorted(runs):
        text_rows = []
        needed[text] = None
        for k, seeds in sorted(runs[text].items()):
            row = {"text": text, "k": k, "n_seeds": len(seeds)}
            for stat in STATS:
                values = [record[stat] for record in seeds.values()]
                row[f"{stat}_mean"] = mean(values)
                row[f"{stat}_min"] = min(values)
                row[f"{stat}_max"] = max(values)
                row[f"{stat}_real"] = real[text][stat]
            if needed[text] is None and row["coupling_normalized_mean"] >= 0.9 * real[text]["coupling_normalized"]:
                needed[text] = k
            text_rows.append(row)
        for row in text_rows:
            row["rules_needed"] = needed[text] if needed[text] is not None else "not reached"
        rows.extend(text_rows)
        print(f"{text} rules_needed: {text_rows[0]['rules_needed']}")

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    if not all(text in runs and set(runs[text]) == set(KS)
               and all(set(seeds) == set(range(20)) for seeds in runs[text].values())
               for text in TEXTS):
        print("Registered decision unavailable: inputs do not match the registered k and seed grid.")
        return
    b, harley = needed["VMS_B"], needed["HARLEY4016"]
    few = b is not None and b <= 3 and (harley is None or harley > b)
    print("Registered decision: VMS_B is few-rule." if few else
          "Registered decision: VMS_B does not meet the few-rule criterion.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    for name in ("run", "real", "summarize"):
        sub = commands.add_parser(name)
        sub.add_argument("--out", type=Path, required=True)
        if name == "summarize":
            sub.add_argument("--indir", type=Path, required=True)
        else:
            sub.add_argument("--text", choices=TEXTS, required=True)
        if name == "run":
            sub.add_argument("--k", type=int, required=True)
            sub.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    if args.mode == "summarize":
        summarize(args.indir, args.out)
        return

    pages, unit = load_text(args.text)
    seed = args.seed if args.mode == "run" else bc.SEED
    record = {"mode": args.mode, "text": args.text, "seed": seed, "pairs_drawn": sc.PAIRS,
              "page_policy": "IVTFF pages" if args.text == "VMS_B" else "unpaginated, single block"}
    if args.mode == "run":
        pages, rules = generate(pages, unit, args.k, random.Random(seed))
        record.update(k=args.k, rules=rules)
    record.update(measure(pages, unit, random.Random(f"measure|{args.text}|{seed}")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
