#!/usr/bin/env python3
"""Exploratory follow-ups to SCRIBAL-COUPLING-PROTOCOL.md, added December 1, 2026 after its result.

1. Power of the rejoin check: plant split words into MS 408's real line breaks at known
   rates and rerun the same statistic.
2. Is letters-only coupling lower than graphemic because abbreviation signs carry the
   coupling, or only because any coarser alphabet has less mutual information? Compare
   the letters-only coupling with random merges of the graphemic edge units down to the
   same number of edge-unit types.
"""
import csv
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scribal_coupling as sc  # noqa: E402
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
SEED = 20261201


def rejoin_power(rng):
    rows = []
    for currier in ("A", "B"):
        by_page = defaultdict(list)
        for r in vms_corpus.lines("ZL"):
            if r["currier"] == currier:
                toks = [t["text"] for t in r["tokens"] if t["clean"]]
                if len(toks) >= 2:
                    by_page[r["page"]].append((r, toks))
        for rate in (0.0, 0.05, 0.10, 0.20):
            planted = {}
            for page, recs in by_page.items():
                new = [[r, list(t)] for r, t in recs]
                for i in range(len(new) - 1):
                    r1, r2 = new[i][0], new[i + 1][0]
                    if r2["par_start"] or r1["par_end"]:
                        continue
                    last = new[i][1][-1]
                    if len(last) >= 4 and rng.random() < rate:
                        cut = rng.randrange(2, len(last) - 1)
                        new[i][1][-1] = last[:cut]
                        new[i + 1][1].insert(0, last[cut:])
                planted[page] = new
            inside = Counter()
            for recs in planted.values():
                for _, t in recs:
                    inside.update(t[1:-1])
            obs = hits = null_hits = null_n = 0
            for recs in planted.values():
                for (r1, t1), (r2, t2) in zip(recs, recs[1:]):
                    if r2["par_start"] or r1["par_end"]:
                        continue
                    obs += 1
                    hits += inside[t1[-1] + t2[0]] > 0
                    others = [t for (_, t) in recs if t is not t2]
                    for _ in range(10):
                        o = rng.choice(others)
                        null_hits += inside[t1[-1] + o[0]] > 0
                        null_n += 1
            rows.append((currier, rate, obs, hits / obs, null_hits / null_n, hits / obs - null_hits / null_n))
    return rows


def merged_coupling(rng):
    by_ms, meta = sc.catmus_texts()
    rows = []
    for ms in sorted(by_ms):
        lines = by_ms[ms]
        g_edges, l_edges = [], []
        for toks in lines:
            us = [sc.graphemes(t) for t in toks]
            for a, b in zip(us, us[1:]):
                g_edges.append((a[-1], b[0]))
            ls = [x for x in (sc.letters_only(t) for t in toks) if x]
            for a, b in zip(ls, ls[1:]):
                l_edges.append((a[-1], b[0]))
        if len(g_edges) < sc.PAIRS or len(l_edges) < sc.PAIRS:
            continue
        k_left = len({a for a, _ in l_edges})
        k_right = len({b for _, b in l_edges})
        def corrected(edges, draws=5):
            vals = []
            for _ in range(draws):
                s = rng.sample(edges, sc.PAIRS)
                raw = sc.mi(s)
                rights = [b for _, b in s]
                null = 0.0
                for _ in range(10):
                    rng.shuffle(rights)
                    null += sc.mi(list(zip((a for a, _ in s), rights)))
                vals.append(raw - null / 10)
            return sum(vals) / len(vals)
        g = corrected(g_edges)
        l = corrected(l_edges)
        merges = []
        lefts = sorted({a for a, _ in g_edges})
        rights_all = sorted({b for _, b in g_edges})
        for _ in range(5):
            if len(lefts) < k_left or len(rights_all) < k_right:
                break
            lm = {u: rng.randrange(k_left) for u in lefts}
            rm = {u: rng.randrange(k_right) for u in rights_all}
            merges.append(corrected([(lm[a], rm[b]) for a, b in g_edges], draws=2))
        if merges:
            rows.append((ms, meta[ms][0], meta[ms][1], len(lefts), len(rights_all), k_left, k_right, g, l, sum(merges) / len(merges)))
        print(ms, flush=True)
    return rows


def main():
    rng = random.Random(SEED)
    with (OUT / "scribal-rejoin-power.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "planted_split_rate", "line_transitions", "rejoin_attested_share", "same_page_null_share", "excess"])
        for r in rejoin_power(rng):
            w.writerow([f"{x:.5f}" if isinstance(x, float) else x for x in r])
    with (OUT / "scribal-merge-control.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["text", "language", "century", "graphemic_left_types", "graphemic_right_types", "letters_left_types", "letters_right_types", "graphemic_coupling", "letters_only_coupling", "random_merge_coupling"])
        for r in merged_coupling(rng):
            w.writerow([f"{x:.5f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
