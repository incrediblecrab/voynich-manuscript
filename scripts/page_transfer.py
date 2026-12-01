"""Frozen TRANSFER.md comparison: does previous-letter information carry from
herbal quires 1-2 to quire 3 (near) and quires 5-7 (far)?

Standard library only. Reuses the IVTFF parser, edition IDs and plain-line
filter from build_indexes.py without modifying it.

Shuffle control: for each held-out line, random.Random(f"{SHUFFLE_SEED}|{edition}|{locus}")
(string seeding, which is hashed with SHA-512 and is independent of PYTHONHASHSEED)
permutes the line's letters SHUFFLES times in succession.
"""

import math
import random
from collections import Counter, defaultdict

from build_indexes import EDITIONS, OUT, plain_payload, quire_number, read_edition, write_table

EDITION_CODES = ("ZL", "IT")
PAGE_TAGS = ("I", "L", "H", "Q", "B")
STRATA = {("A", "1"): "A/hand1", ("B", "2"): "B/hand2"}
SPLITS = {"train": (1, 2), "near": (3,), "far": (5, 6, 7)}
SPLIT_ORDER = ("train", "near", "far")
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
PSEUDOCOUNT = 0.5
SHUFFLES = 100
SHUFFLE_SEED = "transfer-2026-11-28"
MIN_SHEETS = 2
OK = "ok"
INSUFFICIENT = "insufficient_coverage"


def split_of(quire):
    for name, quires in SPLITS.items():
        if quire in quires:
            return name
    return None


def letters_of(payload):
    """Apply the herbal-marker plain-line filter; return letters without dots, or None."""
    text = plain_payload(payload)
    return text.replace(".", "") if text is not None else None


def transitions(lines):
    """Adjacent letter pairs inside each line; no start/end events, nothing across lines."""
    for line in lines:
        yield from zip(line, line[1:])


def select_lines(editions):
    """Return (records, conflicts, tally).

    records[edition] is a sorted list of dicts for retained herbal P loci in a
    scored split; conflicts lists pages whose tags differ between editions.
    """
    _, z_pages, z_loci = editions["ZL"]
    _, i_pages, i_loci = editions["IT"]
    records = {code: [] for code in EDITION_CODES}
    conflicts = set()
    tally = Counter()
    for key in sorted(z_loci.keys() & i_loci.keys()):
        page, kind, z_text = z_loci[key]
        i_page, i_kind, i_text = i_loci[key]
        if kind != "P" or i_kind != "P" or i_page != page:
            continue
        z_tags = tuple(z_pages[page].get(t) for t in PAGE_TAGS)
        i_tags = tuple(i_pages.get(page, {}).get(t) for t in PAGE_TAGS)
        if z_tags != i_tags:
            conflicts.add(page)
            continue
        illustration, currier, hand, quire_letter, bifolium = z_tags
        if illustration != "H":
            continue
        stratum = STRATA.get((currier, hand))
        if stratum is None:
            continue
        quire = quire_number(quire_letter)
        split = split_of(quire)
        if split is None:
            continue
        tally[(stratum, split, "shared_P_loci")] += 1
        pair = (letters_of(z_text), letters_of(i_text))
        if None in pair:
            continue
        tally[(stratum, split, "retained_P_loci")] += 1
        for code, letters in zip(EDITION_CODES, pair):
            records[code].append({
                "stratum": stratum,
                "split": split,
                "sheet": (quire, bifolium),
                "page": page,
                "locus": key,
                "letters": letters,
            })
    return records, sorted(conflicts), tally


class Model:
    """Unconditional and previous-letter-conditional next-letter counts, +0.5 on a-z."""

    def __init__(self, lines):
        self.next_counts = Counter()
        self.pair_counts = defaultdict(Counter)
        for prev, nxt in transitions(lines):
            self.next_counts[nxt] += 1
            self.pair_counts[prev][nxt] += 1
        self.total = sum(self.next_counts.values())
        self.row_totals = {p: sum(c.values()) for p, c in self.pair_counts.items()}
        self.smoothing = PSEUDOCOUNT * len(ALPHABET)

    def p_unconditional(self, nxt):
        return (self.next_counts[nxt] + PSEUDOCOUNT) / (self.total + self.smoothing)

    def p_conditional(self, prev, nxt):
        row = self.pair_counts.get(prev, Counter())
        return (row[nxt] + PSEUDOCOUNT) / (self.row_totals.get(prev, 0) + self.smoothing)

    def gain(self, prev, nxt):
        if prev not in ALPHABET or nxt not in ALPHABET:
            raise ValueError(f"letter outside a-z: {prev!r}{nxt!r}")
        return math.log2(self.p_conditional(prev, nxt) / self.p_unconditional(nxt))


def shuffles(letters, key, count=SHUFFLES):
    """Reproducible within-line permutations preserving length and letter counts."""
    rng = random.Random(f"{SHUFFLE_SEED}|{key}")
    chars = list(letters)
    out = []
    for _ in range(count):
        rng.shuffle(chars)
        out.append("".join(chars))
    return out


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else None


def analyze_stratum(records, edition, shuffles_per_line=SHUFFLES):
    """Score one edition x stratum. records: dicts with split, sheet, page, locus, letters."""
    by_split = {s: [r for r in records if r["split"] == s] for s in SPLIT_ORDER}
    counts = {}
    for split, rows in by_split.items():
        sheets = defaultdict(int)
        pages = set()
        for r in rows:
            sheets[r["sheet"]] += len(r["letters"]) - 1
            pages.add(r["page"])
        counts[split] = {
            "sheets": len(sheets),
            "eligible_sheets": sum(1 for n in sheets.values() if n > 0),
            "pages": len(pages),
            "lines": len(rows),
            "transitions": sum(sheets.values()),
        }
    status = OK if all(counts[s]["eligible_sheets"] >= MIN_SHEETS for s in SPLIT_ORDER) else INSUFFICIENT

    sheet_rows = []
    model = Model(r["letters"] for r in by_split["train"]) if status == OK else None
    for split in SPLIT_ORDER:
        grouped = defaultdict(list)
        for r in by_split[split]:
            grouped[r["sheet"]].append(r)
        for sheet in sorted(grouped):
            rows = grouped[sheet]
            n = sum(len(r["letters"]) - 1 for r in rows)
            row = {
                "split": split,
                "sheet": sheet,
                "pages": sorted({r["page"] for r in rows}),
                "lines": len(rows),
                "transitions": n,
                "gain": None,
                "shuffled_gain": None,
                "corrected_gain": None,
            }
            if model is not None and split != "train" and n > 0:
                observed = mean(model.gain(p, q) for p, q in transitions(r["letters"] for r in rows))
                per_shuffle = [[] for _ in range(shuffles_per_line)]
                for r in rows:
                    for i, s in enumerate(shuffles(r["letters"], f"{edition}|{r['locus']}", shuffles_per_line)):
                        per_shuffle[i].append(s)
                shuffled = mean(mean(model.gain(p, q) for p, q in transitions(lines)) for lines in per_shuffle)
                row.update(gain=observed, shuffled_gain=shuffled, corrected_gain=observed - shuffled)
            sheet_rows.append(row)

    bands = {}
    if status == OK:
        for split in ("near", "far"):
            scored = [r for r in sheet_rows if r["split"] == split and r["gain"] is not None]
            bands[split] = {k: mean(r[k] for r in scored) for k in ("gain", "shuffled_gain", "corrected_gain")}
        bands["far_minus_near"] = {k: bands["far"][k] - bands["near"][k] for k in bands["far"]}
    return {"status": status, "counts": counts, "sheets": sheet_rows, "bands": bands}


def criterion(results_by_edition):
    """Directional criterion for one stratum across both editions."""
    if any(r["status"] != OK for r in results_by_edition.values()):
        return "not_evaluated"
    if all(r["bands"]["far_minus_near"]["corrected_gain"] < 0 for r in results_by_edition.values()):
        return "met_negative_in_both"
    return "not_met"


def fmt(x):
    return "" if x is None else f"{x:.6f}"


def main():
    editions = {code: read_edition(EDITIONS[code]) for code in EDITION_CODES}
    records, conflicts, tally = select_lines(editions)
    results = {}
    for code in EDITION_CODES:
        for stratum in STRATA.values():
            subset = [r for r in records[code] if r["stratum"] == stratum]
            results[(code, stratum)] = analyze_stratum(subset, code)
    verdicts = {s: criterion({c: results[(c, s)] for c in EDITION_CODES}) for s in STRATA.values()}

    sheet_out = []
    band_out = []
    for (code, stratum), res in results.items():
        for r in res["sheets"]:
            sheet_out.append((code, stratum, r["split"], r["sheet"][0], r["sheet"][1], ";".join(r["pages"]),
                              len(r["pages"]), r["lines"], r["transitions"],
                              fmt(r["gain"]), fmt(r["shuffled_gain"]), fmt(r["corrected_gain"]), res["status"]))
        for split in SPLIT_ORDER:
            c = res["counts"][split]
            b = res["bands"].get(split, {})
            band_out.append((code, stratum, split, "+".join(map(str, SPLITS[split])),
                             tally[(stratum, split, "shared_P_loci")], tally[(stratum, split, "retained_P_loci")],
                             c["sheets"], c["eligible_sheets"], c["pages"], c["lines"], c["transitions"],
                             fmt(b.get("gain")), fmt(b.get("shuffled_gain")), fmt(b.get("corrected_gain")),
                             res["status"], ""))
        d = res["bands"].get("far_minus_near", {})
        band_out.append((code, stratum, "far_minus_near", "", "", "", "", "", "", "", "",
                         fmt(d.get("gain")), fmt(d.get("shuffled_gain")), fmt(d.get("corrected_gain")),
                         res["status"], verdicts[stratum]))

    OUT.mkdir(parents=True, exist_ok=True)
    write_table("transfer-sheets.csv",
              ("edition", "stratum", "split", "quire", "bifolium_in_quire", "page_ids", "pages", "lines",
               "transitions", "gain_bits", "shuffled_gain_bits", "corrected_gain_bits", "stratum_status"),
              sheet_out)
    write_table("transfer-bands.csv",
              ("edition", "stratum", "split", "quires", "shared_P_loci", "retained_P_loci", "sheets",
               "eligible_sheets", "pages", "lines", "transitions", "mean_gain_bits", "mean_shuffled_gain_bits",
               "mean_corrected_gain_bits", "stratum_status", "directional_criterion"),
              band_out)

    print("pages excluded for tag disagreement:", ", ".join(conflicts) or "none")
    for row in band_out:
        print(",".join(map(str, row)))


if __name__ == "__main__":
    main()
