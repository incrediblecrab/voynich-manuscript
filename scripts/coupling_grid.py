#!/usr/bin/env python3
"""Run and summarize the registered edge-glyph coupling grid."""

import argparse
import csv
import hashlib
import json
import math
import random
import re
from itertools import product
from pathlib import Path

import scribal_coupling as sc
import vms_corpus

EVA = ("ZL", "IT", "RF")
EDITIONS = (*EVA, "GC")
SPACING = ("break", "join")
SIZES = (1000, 2000, 4000)
CURRIERS = ("A", "B")
GC_TOKEN = re.compile(r"[0-9A-Za-z(+]+")
FIELDS = (
    "edition", "uncertain", "pairs", "currier", "edges", "bits", "normalized",
    "max_bits_G_14_15", "max_norm_G_all", "share_G_at_or_above",
    "b_exceeds_raw", "b_exceeds_norm", "a_within",
)


def measure(lines, units, seed_key):
    digest = hashlib.sha256(seed_key.encode("utf-8")).hexdigest()
    rng = random.Random(int(digest, 16) % 2**32)
    stats, edges = sc.coupling(lines, units, rng)
    bits, normalized = stats if stats is not None else (None, None)
    if normalized is not None and math.isnan(normalized):
        normalized = None  # Zero marginal entropy: no normalized score.
    return {"edge_pairs": edges, "bits": bits, "normalized": normalized}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.write("\n")


def is_clean(edition, text, variant):
    if edition == "GC":
        return GC_TOKEN.fullmatch(text) is not None
    if variant == "rf152d":
        text = text.replace("@152;", "d")
    return re.fullmatch(r"[a-z]+", text) is not None


def vms(args):
    """Registered variant: unclear tokens are dropped, so their neighbors become adjacent.

    Exploratory variants (added after three local cells were seen; see COUPLING-GRID-PROTOCOL.md):
    strict  - lines are split at unclear tokens, so only truly adjacent clean tokens pair;
    rf152d  - RF's @152; (a d-form; ZL reads d) is read as d, then strict splitting applies.
    """
    by_currier = {currier: [] for currier in CURRIERS}
    for row in vms_corpus.lines(args.edition, uncertain_breaks=(args.uncertain == "break")):
        currier = row["currier"]
        if currier not in by_currier:
            continue
        if args.variant == "registered":
            tokens = [t["text"] for t in row["tokens"]
                      if (GC_TOKEN.fullmatch(t["text"]) if args.edition == "GC" else t["clean"])]
            if tokens:
                by_currier[currier].append(tokens)
            continue
        segment = []
        for t in row["tokens"]:
            text = t["text"].replace("@152;", "d") if args.variant == "rf152d" else t["text"]
            if is_clean(args.edition, t["text"], args.variant):
                segment.append(text)
            else:
                if segment:
                    by_currier[currier].append(segment)
                segment = []
        if segment:
            by_currier[currier].append(segment)

    sc.PAIRS = args.pairs  # Keep the shared DRAWS and PERMS unchanged.
    tag = "" if args.variant == "registered" else f"|{args.variant}"
    results = {
        currier: measure(lines, list, f"{args.edition}|{args.uncertain}|{args.pairs}|{currier}{tag}")
        for currier, lines in by_currier.items()
    }
    write_json(args.out, {"edition": args.edition, "uncertain": args.uncertain,
                          "pairs": args.pairs, "variant": args.variant, "results": results})


def catmus(args):
    sc.PAIRS = args.pairs
    by_ms, meta = sc.catmus_texts()
    rows = []
    for ms in sorted(by_ms):
        language, century, _, _ = meta[ms]
        lines = by_ms[ms]
        letter_lines = []
        for line in lines:
            tokens = [t for t in map(sc.letters_only, line) if t]
            if tokens:
                letter_lines.append(tokens)
        for version, text, units in (("G", lines, sc.graphemes), ("L", letter_lines, list)):
            scores = measure(text, units, f"catmus|{ms}|{version}|{args.pairs}")
            rows.append({"ms": ms, "language": language, "century": century,
                         "version": version, **scores})
    write_json(args.out, rows)


def read_artifacts(indir):
    if not indir.is_dir():
        raise NotADirectoryError(indir)
    cells, controls = {}, {}
    for path in sorted(indir.rglob("*.json")):
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            match = re.fullmatch(r"catmus-([0-9]+)\.json", path.name)
            if not match:
                raise ValueError(f"{path}: CATMuS lists must be named catmus-<pairs>.json to summarize")
            n = int(match[1])
            if n in controls:
                raise ValueError(f"{path}: duplicate CATMuS artifact for N={n}")
            controls[n] = [r for r in data if r["version"] == "G" and r["edge_pairs"] >= n]
        else:
            if data.get("variant", "registered") != VARIANT:
                continue
            key = (data["edition"], data["uncertain"], data["pairs"])
            if key in cells:
                raise ValueError(f"{path}: duplicate VMS cell {key}")
            cells[key] = data["results"]
    return cells, controls


def exceeds(value, maximum):
    return value > maximum if value is not None and maximum is not None else None


def summary_rows(cells, controls):
    for (edition, uncertain, n), results in sorted(cells.items()):
        refs = controls.get(n, [])
        raw_max = max((r["bits"] for r in refs if r["century"] in (14, 15)), default=None)
        norm_max = max((r["normalized"] for r in refs if r["normalized"] is not None), default=None)
        for currier in CURRIERS:
            result = results[currier]
            bits, norm = result["bits"], result["normalized"]
            share = (sum(r["bits"] >= bits for r in refs) / len(refs)
                     if refs and bits is not None else None)
            yield {
                "edition": edition, "uncertain": uncertain, "pairs": n, "currier": currier,
                "edges": result["edge_pairs"], "bits": bits, "normalized": norm,
                "max_bits_G_14_15": raw_max, "max_norm_G_all": norm_max,
                "share_G_at_or_above": share,
                "b_exceeds_raw": exceeds(bits, raw_max) if currier == "B" and edition in EVA else None,
                "b_exceeds_norm": exceeds(norm, norm_max) if currier == "B" else None,
                "a_within": share >= 0.05 if currier == "A" and edition in EVA and share is not None else None,
            }


def report_claim(currier, rows):
    failures, unavailable = [], []
    editions = EDITIONS if currier == "B" else EVA
    for edition, uncertain, n in product(editions, SPACING, SIZES):
        cell = f"{edition}/{uncertain}/{n}/{currier}"
        row = rows.get((edition, uncertain, n, currier))
        if row is None:
            unavailable.append(f"{cell}: missing VMS cell")
            continue
        if currier == "A":
            checks = {"a_within": f"need share_G_at_or_above={row['share_G_at_or_above']} >= 0.05"}
        else:
            checks = {"b_exceeds_norm": f"need normalized={row['normalized']} > max_norm_G_all={row['max_norm_G_all']}"}
            if edition in EVA:
                checks["b_exceeds_raw"] = f"need bits={row['bits']} > max_bits_G_14_15={row['max_bits_G_14_15']}"
        for flag, detail in checks.items():
            if row[flag] is False:
                failures.append(f"{cell}: {detail}")
            elif row[flag] is None:
                unavailable.append(f"{cell}: {detail}")

    verdict = "dependent on those choices" if failures else "incomplete" if unavailable else "robust"
    print(f"Claim {currier}: {verdict}")
    for detail in failures:
        print(f"  failed: {detail}")
    for detail in unavailable:
        print(f"  unavailable: {detail}")


VARIANT = "registered"


def summarize(args):
    global VARIANT
    VARIANT = args.variant
    print(f"variant: {VARIANT}")
    cells, controls = read_artifacts(args.indir)
    for n in sorted({n for _, _, n in cells} - controls.keys()):
        print(f"Missing CATMuS artifact for N={n}; reference comparisons are unavailable.")
    rows = {(r["edition"], r["uncertain"], r["pairs"], r["currier"]): r
            for r in summary_rows(cells, controls)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows.values())
    report_claim("B", rows)
    report_claim("A", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    v = commands.add_parser("vms")
    v.add_argument("--edition", choices=EDITIONS, required=True)
    v.add_argument("--uncertain", choices=SPACING, required=True)
    v.add_argument("--variant", choices=("registered", "strict", "rf152d"), default="registered")
    v.set_defaults(run=vms)
    c = commands.add_parser("catmus")
    c.set_defaults(run=catmus)
    s = commands.add_parser("summarize")
    s.add_argument("--indir", type=Path, required=True)
    s.add_argument("--variant", choices=("registered", "strict", "rf152d"), default="registered")
    s.set_defaults(run=summarize)
    for command in (v, c):
        command.add_argument("--pairs", type=int, required=True)
    for command in (v, c, s):
        command.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.command != "summarize" and args.pairs < 1:
        parser.error("--pairs must be positive")
    args.run(args)


if __name__ == "__main__":
    main()
