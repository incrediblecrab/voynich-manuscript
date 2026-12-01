#!/usr/bin/env python3
"""Anatomy of the Currier B -y | q- junction (JUNCTION-ANATOMY-PROTOCOL.md)."""
import csv
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import vms_corpus
from yq_mechanism import CLEAN, parse, sep_type

OUT = Path(__file__).resolve().parents[1] / "data/index/junction-anatomy.csv"
SEED = 20261201
BOOT = 1000
LEFT = ("-dy", "-ey", "-hy", "-ky", "-ty", "-ly", "-ry", "-oy", "other -y")
RIGHT = ("qok", "qot", "qol", "qod", "qop", "other q")
THIRDS = ("first", "middle", "last")
GROUPS = {
    "left_family": LEFT,
    "right_family": RIGHT,
    "position_third": THIRDS,
    "tokens_remaining": ("1", "2", "3", "4+"),
    "distance": ("skip_one",),
    "line_initial": ("first_vs_any", "previous_y_vs_non_y"),
}
ALL = ("adjacent", "all")


@dataclass
class Counts:
    n: int = 0
    hits: int = 0
    ref_n: int = 0
    ref_hits: int = 0

    def observe(self, exposed, hit):
        if exposed:
            self.n += 1
            self.hits += hit
        else:
            self.ref_n += 1
            self.ref_hits += hit

    def ratio(self):
        # Match yq_mechanism.ratio, including its empty-denominator convention.
        if not self.ref_hits:
            return math.nan
        return (self.hits / max(1, self.n)) / (self.ref_hits / self.ref_n)


def pool(blocks):
    total = Counts()
    for c in blocks:
        total.n += c.n
        total.hits += c.hits
        total.ref_n += c.ref_n
        total.ref_hits += c.ref_hits
    return total


def interval(blocks, rng):
    values = []
    for _ in range(BOOT):
        r = pool(rng.choice(blocks) for _ in blocks).ratio()
        if not math.isnan(r):
            values.append(r)
    if not values:
        return math.nan, math.nan
    values.sort()
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def collect():
    _, pages, loci = vms_corpus.read_ivtff("ZL")
    locked = vms_corpus.lockbox_pages()
    by_page = defaultdict(lambda: defaultdict(Counts))
    pairs = Counter()
    previous_last = {}
    for page, kind, payload in loci.values():
        if kind != "P" or page in locked or pages[page].get("L") != "B":
            continue
        stats = by_page[page]
        words, seps, _, _ = parse(payload)
        clean = [CLEAN.fullmatch(word) is not None for word in words]
        certain = [sep_type(sep) == "certain" for sep in seps]
        junctions = [i for i, ok in enumerate(certain) if ok and clean[i] and clean[i + 1]]
        for rank, i in enumerate(junctions):
            a, b = words[i:i + 2]
            y, q = a.endswith("y"), b.startswith("q")
            stats[ALL].observe(y, q)
            if y:
                family = "-" + a[-2:]
                stats["left_family", family if family in LEFT else "other -y"].observe(True, q)
            if q:
                family = b[:3]
                stats["right_family", family if family in RIGHT else "other q"].observe(y, True)
            if y and q:
                pairs[a, b] += 1

            third = THIRDS[3 * rank // len(junctions)]
            stats["position_third", third].observe(y, q)
            remaining = len(words) - i - 2
            if remaining:
                group = str(remaining) if remaining < 4 else "4+"
                stats["tokens_remaining", group].observe(y, q)

        for i in range(len(words) - 2):
            if clean[i] and clean[i + 2] and certain[i] and certain[i + 1]:
                stats["distance", "skip_one"].observe(words[i].endswith("y"), words[i + 2].startswith("q"))

        first_vs_any = stats["line_initial", "first_vs_any"]
        for word, ok in zip(words, clean):
            if ok:
                first_vs_any.observe(False, word.startswith("q"))
        if words and clean[0]:
            q = words[0].startswith("q")
            first_vs_any.observe(True, q)
            prev = previous_last.get(page)
            if prev is not None:
                stats["line_initial", "previous_y_vs_non_y"].observe(prev.endswith("y"), q)
        previous_last[page] = words[-1] if words and clean[-1] else None
    return by_page, pairs


def comparison(stats, question, group):
    c = stats[question, group]
    all_pairs = stats[ALL]
    if question == "left_family":
        # Narrow the exposed left words; keep the common non-y reference.
        return Counts(c.n, c.hits, all_pairs.ref_n, all_pairs.ref_hits)
    if question == "right_family":
        # Narrow the outcome, not the population at risk of that outcome.
        return Counts(all_pairs.n, c.hits, all_pairs.ref_n, c.ref_hits)
    return c


def rate(k, n):
    return k / n if n else math.nan


def summarize(by_page, pairs):
    rng = random.Random(SEED)
    pages = [by_page[p] for p in sorted(by_page)]
    rows = []
    estimates = {}
    for question, groups in GROUPS.items():
        for group in groups:
            blocks = [comparison(stats, question, group) for stats in pages]
            c = pool(blocks)
            note = ""
            if question == "left_family":
                if c.n < 100:
                    continue
                note = f"left-family junctions={c.n}; reference=all non-y left words"
            elif question == "right_family":
                support = c.hits + c.ref_hits
                if support < 100:
                    continue
                note = f"right-family junctions={support}; outcome=right word in family"
            elif question == "line_initial":
                if group == "first_vs_any":
                    note = "exposed=clean first words; reference=all clean words including firsts"
                else:
                    note = "consecutive P lines on same page, including paragraph breaks; reference=previous non-y"
                note += (f"; exposed_q={c.hits}/{c.n} ({rate(c.hits, c.n):.6g})"
                         f"; reference_q={c.ref_hits}/{c.ref_n} ({rate(c.ref_hits, c.ref_n):.6g})")
            r = c.ratio()
            lo, hi = interval(blocks, rng)
            estimates[question, group] = (r, lo, hi)
            rows.append((question, group, c.n, c.hits, r, lo, hi, note))

    top = sorted(pairs.items(), key=lambda item: (-item[1], item[0]))[:10]
    top_count = sum(count for _, count in top)
    all_pairs = pool(stats[ALL] for stats in pages)
    share = rate(top_count, all_pairs.hits)
    rows.append(("concentration", "top_10", all_pairs.n, all_pairs.hits, "", "", "",
                 f"top_10_count={top_count}; top_10_share={share}"))
    for (a, b), count in top:
        rows.append(("top_pairs", f"{a}>{b}", count, count / all_pairs.hits, "", "", "",
                     "columns 3 and 4: pair count, share of all y-to-q junctions"))
    return rows, estimates, share


def decisions(estimates, share):
    families = [r for (q, _), (r, _, _) in estimates.items() if q in ("left_family", "right_family")]
    passed = sum(r > 2 for r in families)
    failed = sum(r <= 2 for r in families)
    general = False if failed else (True if families and passed == len(families) else None)
    lexical = share > 0.5 if not math.isnan(share) else None
    if general is None or lexical is None:
        label = f"general={general}, lexical={lexical} (None=not estimable)"
    else:
        label = {(True, True): "both general and lexical", (True, False): "general rule only",
                 (False, True): "lexical only", (False, False): "neither general nor lexical"}[general, lexical]
    if passed and failed:
        label += "; mixed across families"
    print(f"1. Lexical or general: {label}. R > 2 in {passed}/{len(families)} eligible families; "
          f"top-10 share={share:.2%}.")

    first, flo, fhi = estimates["position_third", "first"]
    last, llo, lhi = estimates["position_third", "last"]
    if any(math.isnan(x) for x in (first, last, flo, fhi, llo, lhi)):
        label = "not estimable"
    else:
        label = "yes" if first != last and (fhi < llo or lhi < flo) else "no"
    print(f"2. Space-sensitive: {label}. First R={first:.4g} [{flo:.4g}, {fhi:.4g}]; "
          f"last R={last:.4g} [{llo:.4g}, {lhi:.4g}].")

    r, lo, hi = estimates["distance", "skip_one"]
    if math.isnan(lo) or math.isnan(hi):
        label = "not estimable"
    else:
        label = "yes" if hi < 1 or lo > 1 else "no"
    print(f"3. Reaches past the neighbour: {label}. Skip-one R={r:.4g} [{lo:.4g}, {hi:.4g}].")


def main():
    rows, estimates, share = summarize(*collect())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("question", "group", "n_y_junctions", "y_then_q", "R", "boot_lo95", "boot_hi95", "note"))
        writer.writerows(rows)
    decisions(estimates, share)


if __name__ == "__main__":
    main()
