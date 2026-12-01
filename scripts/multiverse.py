#!/usr/bin/env python3
"""Run one registered multiverse cell, or summarize the decisions across cells."""
import argparse
import csv
import json
import math
import random
from collections import Counter, defaultdict
from importlib import import_module
from pathlib import Path

from coupling_grid import write_json

EDITIONS = ("ZL", "IT", "RFd")
SEEDS = range(5)


def herbal(m, rng):
    first = m.page_first_tokens()
    pairs = m.leaf_pairs(first)
    values, decisions = {}, {}
    for name, fn in (("S1", m.s1), ("S2", m.s2)):
        keys = {p: fn(m.units(t)) for p, t in first.items()}
        same, n, null_mean, p = m.test(keys, pairs, rng)
        values[name] = dict(same_pairs=same, pairs=n, null_mean=null_mean, p=p)
        decisions[f"sig_{name}"] = p < 0.025
    return values, decisions


def fraction(num, den):
    return num / den if den else None


def coupling(m, rng):
    pages, meta = m.page_lines("B")
    # The other-quires draw and bootstrap advance main()'s RNG before "B all".
    strata = (
        ("B quire 13", {p: ls for p, ls in pages.items() if meta[p][0] == "13"}),
        ("B quire 20", {p: ls for p, ls in pages.items() if meta[p][0] == "20"}),
        ("B other quires", {p: ls for p, ls in pages.items() if meta[p][0] not in ("13", "20")}),
        ("B all", pages),
    )
    values = {}
    for name, group in strata:
        lines = [line for p in sorted(group) for line in group[p]]
        c, n = m.sc.coupling(lines, list, rng)
        lo, hi = m.boot(group, rng) if c else (None, None)
        if name != "B other quires":
            values[name] = dict(pages=len(group), edge_pairs=n, coupling_bits=c[0] if c else None,
                                boot_lo95=lo, boot_hi95=hi)
        if name == "B all":
            edges = m.edges_of(lines)
            if edges:
                raw, _, _, _ = m.contributions(edges)
                # The numerator must be for y->q even when it is not in the top ten.
                yq = edges.count(("y", "q"))
                ny = sum(a == "y" for a, _ in edges)
                nq = sum(b == "q" for _, b in edges)
                term = yq / n * math.log2(yq * n / (ny * nq)) if yq else 0.0
                values["yq_share_raw_mi"] = fraction(term, raw)
            else:
                values["yq_share_raw_mi"] = None
    lo, hi = values["B quire 20"]["boot_lo95"], values["B quire 13"]["boot_hi95"]
    return values, {"q20_gt_q13": lo > hi if lo is not None and hi is not None else None}


def finite(x):
    return float(x) if math.isfinite(x) else None


def mechanism(m, rng):
    junc = m.junctions("B")
    s1 = {}
    for name, n, yq, yo, oq, oo, r, lo, hi in m.s1(junc, rng):
        s1[name] = dict(pairs=n, y_then_q=yq, y_then_other=yo, other_then_q=oq, other_then_other=oo,
                        R=finite(r), boot_lo95=finite(lo), boot_hi95=finite(hi))
    pooled, = (row for row in m.s2(junc) if row[0] == "pooled")
    _, ny, yqo, yo, no, oqo, oo = pooled
    s2 = dict(forms="pooled", after_y_next_words=ny, after_y_qo=yqo, after_y_o=yo,
              after_other_next_words=no, after_other_qo=oqo, after_other_o=oo)
    combined = fraction((yqo + yo) * no, (oqo + oo) * ny)
    c, u, d, line = (s1[t] for t in ("certain", "uncertain", "drawing", "line break"))
    values = dict(s1=s1, s2=s2, combined_share_ratio=combined,
                  uncertain_share_yq=fraction(u["y_then_q"], u["y_then_q"] + c["y_then_q"]),
                  uncertain_share_all=fraction(u["pairs"], u["pairs"] + c["pairs"]))

    def contains_one(row):
        return row["boot_lo95"] <= 1 <= row["boot_hi95"]

    # No interval (e.g. no uncertain spaces) is not evidence for a negative decision.
    h1 = h2 = None
    if all(row["boot_lo95"] is not None for row in (c, u, d, line)):
        h1 = u["boot_lo95"] > c["boot_hi95"] and contains_one(d) and contains_one(line)
    if all(row["R"] is not None and row["boot_lo95"] is not None for row in (c, d)):
        h2 = all(row["R"] > 1.5 and not contains_one(row) for row in (c, d))
    return values, {"H1": h1, "H2": h2, "H3_rejected": combined > 1.5 if combined is not None else None}


def drawing(m, rng):
    # main() bootstraps B and A before A+B. Only the page choices consume RNG;
    # replay them without fitting the four sets of unused classifiers.
    for currier in ("B", "A"):
        pages = sorted(m.collect(currier))
        for _ in range(2 * m.BOOT * len(pages)):
            rng.choice(pages)
    data = m.collect(None)
    counts = Counter(role for tokens in data.values() for role, _ in tokens)
    values, decisions = {}, {}
    for edge, role in (("end", "pre_gap"), ("start", "post_gap")):
        v = lo = hi = decision = None
        if counts[role]:
            v = finite(m.index(data, edge, rng))
            lo, hi = map(finite, m.boot(data, edge, rng))
            if lo is not None and hi is not None:
                decision = "line-like" if lo > 0.5 else "mid-line-like" if hi < 0.5 else "intermediate"
        values[edge] = dict(gap_tokens=counts[role], index_I=v, boot_lo95=lo, boot_hi95=hi)
        decisions[edge] = decision
    return values, decisions


EXPERIMENTS = {
    1: ("herbal_order", herbal),
    6: ("b_coupling", coupling),
    7: ("yq_mechanism", mechanism),
    12: ("drawing_gap", drawing),
}


def run(edition, experiment, seed_index):
    name, compute = EXPERIMENTS[experiment]
    module = import_module(name)
    modules = [module]
    if experiment == 12:
        modules.append(import_module("yq_mechanism"))
    originals = [(m, m.EDITION, m.SEED) for m in modules]
    try:
        for m, _, seed in originals:
            m.EDITION, m.SEED = edition, seed + 1000 * seed_index
        values, decisions = compute(module, random.Random(module.SEED))
    finally:
        for m, original_edition, seed in originals:
            m.EDITION, m.SEED = original_edition, seed
    return dict(edition=edition, experiment=experiment, seed_index=seed_index,
                values=values, decisions=decisions)


def summarize(indir, out):
    groups = defaultdict(dict)
    seen = set()
    for path in sorted(indir.rglob("*.json")):
        cell = json.loads(path.read_text(encoding="utf-8"))
        key = (cell["experiment"], cell["edition"], cell["seed_index"])
        exp, ed, seed = key
        if exp not in EXPERIMENTS or ed not in EDITIONS or seed not in SEEDS:
            raise ValueError(f"{path}: unknown multiverse cell {key}")
        if key in seen:
            raise ValueError(f"{path}: duplicate multiverse cell {key}")
        seen.add(key)
        for name, vote in cell["decisions"].items():
            groups[exp, name][ed, seed] = vote
    if not groups:
        raise ValueError(f"{indir}: no multiverse decisions")

    rows = []
    for (exp, name), votes in sorted(groups.items()):
        majorities = []
        for ed in EDITIONS:
            missing = [i for i in SEEDS if (ed, i) not in votes]
            if missing:
                raise ValueError(f"experiment {exp}, {name}, {ed}: missing seeds {missing}")
            seeds = [votes[ed, i] for i in SEEDS]
            counts = Counter(v for v in seeds if v is not None)
            majority = next((v for v, n in counts.items() if n >= 4), "unstable")
            rows.append((exp, name, ed, *seeds, majority, ""))
            majorities.append(majority)
        robust = "unstable" not in majorities and len(set(majorities)) == 1
        rows.append((exp, name, "all", *([""] * len(SEEDS)), "",
                     "edition-robust" if robust else "edition-dependent"))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("experiment", "decision", "edition", *(f"seed_{i}" for i in SEEDS), "majority", "verdict"))
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    r = commands.add_parser("run")
    r.add_argument("--edition", choices=EDITIONS, required=True)
    r.add_argument("--experiment", type=int, choices=EXPERIMENTS, required=True)
    r.add_argument("--seed-index", type=int, choices=SEEDS, required=True)
    s = commands.add_parser("summarize")
    s.add_argument("--indir", type=Path, required=True)
    for command in (r, s):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "run":
        write_json(args.out, run(args.edition, args.experiment, args.seed_index))
    else:
        summarize(args.indir, args.out)


if __name__ == "__main__":
    main()
