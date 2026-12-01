"""Frozen EDGE-PROTOCOL.md comparison: does the last EVA letter of a token help
predict the first letter of the next token more on real lines than on uniform
reorderings of the same interior tokens?

Standard library only. Reuses selection, constants, smoothing and the count
model from page_transfer.py (and, through it, build_indexes.py) without
modifying either script.

Boundary unit: one across-dot transition (last letter of token i, first letter
of token i+1) inside a line. Lines are never joined. The control holds the first
and last token of each line fixed and permutes interior token *occurrences*
uniformly; its expectation is computed in closed form (no random seed).
"""

import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_indexes import EDITIONS, OUT, plain_payload, read_edition, write_table  # noqa: E402
from page_transfer import (  # noqa: E402
    EDITION_CODES, INSUFFICIENT, MIN_SHEETS, OK, SPLIT_ORDER, SPLITS, STRATA,
    Model, fmt, mean, select_lines,
)

MIN_TOKENS = 4


def tokens_of(payload):
    """Plain-line filter from the first transfer test, split on the edition's dots."""
    text = plain_payload(payload)
    return text.split(".") if text is not None else None


def boundaries(tokens):
    """(last letter, first letter) for each adjacent token pair in one line."""
    return [(a[-1], b[0]) for a, b in zip(tokens, tokens[1:])]


def fit(lines):
    """Count model on across-dot transitions only: one 2-letter string per boundary."""
    pairs = [p + q for tokens in lines for p, q in boundaries(tokens)]
    model = Model(pairs)
    assert model.total == len(pairs)
    return model


def observed_sum(tokens, gain):
    return sum(gain(p, q) for p, q in boundaries(tokens))


def expected_sum(tokens, gain):
    """Exact mean of observed_sum over all permutations of the interior positions.

    Endpoints fixed; interior occurrences are distinct even when spelled alike.
    With m >= 2 interior tokens: the first boundary sees a uniformly chosen
    interior token, the last boundary likewise, and each of the m-1 interior
    boundaries sees a uniformly chosen ordered pair of distinct occurrences.
    """
    if len(tokens) < 3:
        return observed_sum(tokens, gain)
    head, interior, tail = tokens[0], tokens[1:-1], tokens[-1]
    m = len(interior)
    first = [t[0] for t in interior]
    last = [t[-1] for t in interior]
    total = sum(gain(head[-1], f) for f in first) / m
    total += sum(gain(l, tail[0]) for l in last) / m
    if m >= 2:
        cross = sum(gain(last[j], first[k]) for j in range(m) for k in range(m) if j != k)
        total += cross / m  # (m-1) boundaries * cross / (m(m-1))
    return total


def edge_records(editions):
    """Records per edition for loci with >= MIN_TOKENS tokens in BOTH editions."""
    records, conflicts, tally = select_lines(editions)
    out = {code: [] for code in EDITION_CODES}
    for z, i in zip(records["ZL"], records["IT"]):
        assert z["locus"] == i["locus"]
        toks = {code: tokens_of(editions[code][2][r["locus"]][2]) for code, r in (("ZL", z), ("IT", i))}
        if min(len(t) for t in toks.values()) < MIN_TOKENS:
            continue
        tally[(z["stratum"], z["split"], "min4_P_loci")] += 1
        for code, r in (("ZL", z), ("IT", i)):
            assert "".join(toks[code]) == r["letters"]
            out[code].append({**{k: v for k, v in r.items() if k != "letters"}, "tokens": toks[code]})
    return out, conflicts, tally


def analyze_stratum(records):
    """Score one edition x stratum. records: dicts with split, sheet, page, locus, tokens."""
    by_split = {s: [r for r in records if r["split"] == s] for s in SPLIT_ORDER}
    counts = {}
    for split, rows in by_split.items():
        sheets = defaultdict(int)
        for r in rows:
            sheets[r["sheet"]] += len(r["tokens"]) - 1
        counts[split] = {
            "sheets": len(sheets),
            "eligible_sheets": sum(1 for n in sheets.values() if n > 0),
            "pages": len({r["page"] for r in rows}),
            "lines": len(rows),
            "tokens": sum(len(r["tokens"]) for r in rows),
            "interior_tokens": sum(len(r["tokens"]) - 2 for r in rows),
            "boundaries": sum(sheets.values()),
        }
    status = OK if all(counts[s]["eligible_sheets"] >= MIN_SHEETS for s in SPLIT_ORDER) else INSUFFICIENT
    model = fit(r["tokens"] for r in by_split["train"]) if status == OK else None

    sheet_rows = []
    for split in SPLIT_ORDER:
        grouped = defaultdict(list)
        for r in by_split[split]:
            grouped[r["sheet"]].append(r)
        for sheet in sorted(grouped):
            rows = grouped[sheet]
            n = sum(len(r["tokens"]) - 1 for r in rows)
            row = {"split": split, "sheet": sheet, "pages": sorted({r["page"] for r in rows}),
                   "lines": len(rows), "tokens": sum(len(r["tokens"]) for r in rows), "boundaries": n,
                   "observed": None, "expected": None, "delta": None}
            if model is not None and split != "train" and n > 0:
                obs = sum(observed_sum(r["tokens"], model.gain) for r in rows) / n
                exp = sum(expected_sum(r["tokens"], model.gain) for r in rows) / n
                row.update(observed=obs, expected=exp, delta=obs - exp)
            sheet_rows.append(row)

    bands = {}
    if status == OK:
        for split in ("near", "far"):
            scored = [r for r in sheet_rows if r["split"] == split and r["delta"] is not None]
            bands[split] = {k: mean(r[k] for r in scored) for k in ("observed", "expected", "delta")}
            bands[split]["sheets_delta_positive"] = sum(r["delta"] > 0 for r in scored)
            bands[split]["sheets_scored"] = len(scored)
    return {"status": status, "counts": counts, "sheets": sheet_rows, "bands": bands}


def criterion(results_by_edition):
    """Positive observed-minus-expected in both bands and both editions."""
    if any(r["status"] != OK for r in results_by_edition.values()):
        return "not_evaluated"
    if all(r["bands"][b]["delta"] > 0 for r in results_by_edition.values() for b in ("near", "far")):
        return "met_positive_in_both"
    return "not_met"


def main():
    editions = {code: read_edition(EDITIONS[code]) for code in EDITION_CODES}
    records, conflicts, tally = edge_records(editions)
    results = {}
    for code in EDITION_CODES:
        for stratum in STRATA.values():
            results[(code, stratum)] = analyze_stratum([r for r in records[code] if r["stratum"] == stratum])
    verdicts = {s: criterion({c: results[(c, s)] for c in EDITION_CODES}) for s in STRATA.values()}

    sheet_out, band_out = [], []
    for (code, stratum), res in results.items():
        for r in res["sheets"]:
            sheet_out.append((code, stratum, r["split"], r["sheet"][0], r["sheet"][1], ";".join(r["pages"]),
                              len(r["pages"]), r["lines"], r["tokens"], r["boundaries"],
                              fmt(r["observed"]), fmt(r["expected"]), fmt(r["delta"]), res["status"]))
        for split in SPLIT_ORDER:
            c = res["counts"][split]
            b = res["bands"].get(split, {})
            band_out.append((code, stratum, split, "+".join(map(str, SPLITS[split])),
                             tally[(stratum, split, "shared_P_loci")], tally[(stratum, split, "retained_P_loci")],
                             tally[(stratum, split, "min4_P_loci")],
                             c["sheets"], c["eligible_sheets"], c["pages"], c["lines"], c["tokens"],
                             c["interior_tokens"], c["boundaries"],
                             b.get("sheets_scored", ""), b.get("sheets_delta_positive", ""),
                             fmt(b.get("observed")), fmt(b.get("expected")), fmt(b.get("delta")),
                             res["status"], verdicts[stratum]))

    OUT.mkdir(parents=True, exist_ok=True)
    write_table("edge-sheets.csv",
                ("edition", "stratum", "split", "quire", "bifolium_in_quire", "page_ids", "pages", "lines",
                 "tokens", "boundaries", "observed_gain_bits", "expected_permuted_gain_bits",
                 "observed_minus_expected_bits", "stratum_status"),
                sheet_out)
    write_table("edge-bands.csv",
                ("edition", "stratum", "split", "quires", "shared_P_loci", "plain_P_loci", "min4_both_P_loci",
                 "sheets", "eligible_sheets", "pages", "lines", "tokens", "interior_tokens", "boundaries",
                 "sheets_scored", "sheets_delta_positive", "mean_observed_gain_bits",
                 "mean_expected_permuted_gain_bits", "mean_observed_minus_expected_bits",
                 "stratum_status", "directional_criterion"),
                band_out)

    print("pages excluded for tag disagreement:", ", ".join(conflicts) or "none")
    for row in band_out:
        print(",".join(map(str, row)))


if __name__ == "__main__":
    main()
