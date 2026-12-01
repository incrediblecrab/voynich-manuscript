"""Frozen SPAN-PROTOCOL.md sensitivity and coverage analysis.

Policy S: the original TRANSFER.md plain-line filter (page_transfer.letters_of) in
both editions, one run per retained locus.
Policy B: barrier spans. Each edition's payload is tokenized; ordinary a-z bytes
are kept, certain stops '.' are ignored inside a run, and every other mark is a
barrier. Contents of [...], {...} and <...> are excluded whole (nesting allowed,
<...> atomic). <%> at the very start and <$> at the very end are removed without
a barrier. Malformed structure rejects the whole payload (no surviving runs).
A locus is retained under B if neither payload is rejected and each edition has
at least one run of two or more letters. One-letter runs never count.

Interpretive choice not named in the protocol: a top-level apostrophe (ZL writes
qo'ky, e'a'iin) is treated as a barrier with its own markup category.

Shuffle control: exact expectation over all permutations of each held-out run's
letter multiset; pair (a, b) occurs count(a) * (count(b) - [a == b]) / n times in
expectation. No pseudorandom numbers are used.

Standard library only. Reuses build_indexes and page_transfer without modifying
them, and never calls their main() functions. Writes data/index/span-*.csv.
"""

import csv
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_indexes import EDITIONS, OUT, quire_number, read_edition, write_table  # noqa: E402
from page_transfer import (  # noqa: E402
    EDITION_CODES, INSUFFICIENT, MIN_SHEETS, OK, PAGE_TAGS, SPLIT_ORDER, SPLITS, STRATA,
    Model, fmt, letters_of, mean, split_of, transitions,
)

POLICIES = ("S", "B")
LETTERS = frozenset("abcdefghijklmnopqrstuvwxyz")
RARE = re.compile(r"@[0-9]+;")
CLOSER = {"[": "]", "{": "}"}

# Markup categories recorded from tokenizer events (never from regex on the raw text).
CATEGORIES = (
    "uncertain_space",        # top-level ','
    "unreadable",             # top-level '?'
    "rare_escape",            # top-level @nnn;
    "apostrophe",             # top-level "'"
    "alternative",            # [..:..] (contents excluded)
    "brace_group",            # {...} (contents excluded)
    "comment",                # <!...>
    "interruption",           # <->
    "gap_tag",                # <~>
    "inline_metadata",        # <@...>, e.g. <@H=2>
    "inner_paragraph_mark",   # <%> not at the start or <$> not at the end
    "rejected_malformed",     # payload rejected; no runs
)


class Parsed:
    """Tokenizer result for one payload. runs is None when rejected."""

    def __init__(self, runs, flags, reason=None):
        self.runs = runs
        self.flags = flags
        self.reason = reason

    @property
    def rejected(self):
        return self.runs is None

    def scored_runs(self):
        return [] if self.runs is None else [r for r in self.runs if len(r) >= 2]

    def plain_letters(self):
        """Recognizably plain top-level letters (one-letter runs included); None if rejected."""
        return None if self.runs is None else sum(map(len, self.runs))


def _reject(flags, reason):
    flags = set(flags)
    flags.add("rejected_malformed")
    return Parsed(None, frozenset(flags), reason)


def _end_of_angle(text, i):
    """Index just past the '>' closing the '<' at text[i], or None if malformed."""
    j = i + 1
    while j < len(text):
        if text[j] == ">":
            return j + 1 if j > i + 1 else None
        if text[j] == "<":
            return None
        j += 1
    return None


def _end_of_group(text, i):
    """Index just past the closer matching '[' or '{' at text[i]; validates nesting.

    Returns (end, None) or (None, reason).
    """
    stack = [(i, False)]  # Each open group tracks its own top-level colon.
    j = i + 1
    while j < len(text):
        ch = text[j]
        if ch == "<":
            end = _end_of_angle(text, j)
            if end is None:
                return None, "malformed angle tag inside group"
            j = end
            continue
        if ch in CLOSER:
            stack.append((j, False))
        elif ch in "]}":
            start, has_colon = stack.pop()
            if CLOSER[text[start]] != ch:
                return None, f"crossed or stray {ch!r} inside group"
            if j == start + 1:
                return None, "empty group"
            if text[start] == "[" and not has_colon:
                return None, "square brackets without ':' alternatives"
            if not stack:
                return j + 1, None
        elif ch == ">":
            return None, "stray '>' inside group"
        elif ch == ":":
            stack[-1] = (stack[-1][0], True)
        j += 1
    return None, f"unclosed {text[i]!r}"


def parse_payload(payload):
    """Barrier tokenizer for policy B. See module docstring for the rules."""
    text = payload
    runs = []
    flags = set()
    buf = []

    def barrier():
        if buf:
            runs.append("".join(buf))
            buf.clear()

    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in LETTERS:
            buf.append(ch)
            i += 1
        elif ch == ".":
            i += 1
        elif ch == ",":
            flags.add("uncertain_space")
            barrier()
            i += 1
        elif ch == "?":
            flags.add("unreadable")
            barrier()
            i += 1
        elif ch == "'":
            flags.add("apostrophe")
            barrier()
            i += 1
        elif ch == "@":
            m = RARE.match(text, i)
            if m is None:
                return _reject(flags, f"bad rare-character escape at {i}")
            flags.add("rare_escape")
            barrier()
            i = m.end()
        elif ch in CLOSER:
            end, reason = _end_of_group(text, i)
            if end is None:
                return _reject(flags, f"{reason} at {i}")
            flags.add("alternative" if ch == "[" else "brace_group")
            barrier()
            i = end
        elif ch == "<":
            end = _end_of_angle(text, i)
            if end is None:
                return _reject(flags, f"malformed angle tag at {i}")
            tag = text[i:end]
            if tag == "<%>" and i == 0:
                pass
            elif tag == "<$>" and end == n:
                pass
            else:
                if tag in ("<%>", "<$>"):
                    flags.add("inner_paragraph_mark")
                elif tag == "<->":
                    flags.add("interruption")
                elif tag == "<~>":
                    flags.add("gap_tag")
                elif tag.startswith("<!"):
                    flags.add("comment")
                elif tag.startswith("<@"):
                    flags.add("inline_metadata")
                else:
                    return _reject(flags, f"unknown angle tag {tag!r} at {i}")
                barrier()
            i = end
        else:
            return _reject(flags, f"unexpected byte {ch!r} at {i}")
    barrier()
    return Parsed(runs, frozenset(flags))


def strict_runs(payload):
    """Policy S: original filter. Returns (retained, runs) with one-letter runs omitted."""
    letters = letters_of(payload)
    if letters is None:
        return False, []
    return True, ([letters] if len(letters) >= 2 else [])


def expected_run_score(run, gain):
    """Exact mean, over all permutations of run's letters, of the summed adjacent-pair gains."""
    n = len(run)
    if n < 2:
        return 0
    counts = Counter(run)
    total = 0
    for a, ca in counts.items():
        for b, cb in counts.items():
            k = ca * (cb - (a == b))
            if k:
                total += k * gain(a, b) / n
    return total


def page_tags(pages, page):
    return tuple(pages.get(page, {}).get(t) for t in PAGE_TAGS)


def shared_paragraph_loci(editions):
    """All loci joined on the complete identifier that are P in both editions on the same page."""
    _, z_pages, z_loci = editions["ZL"]
    _, i_pages, i_loci = editions["IT"]
    out = []
    for key in sorted(z_loci.keys() & i_loci.keys()):
        page, kind, z_text = z_loci[key]
        i_page, i_kind, i_text = i_loci[key]
        if kind != "P" or i_kind != "P" or i_page != page:
            continue
        out.append({
            "locus": key,
            "page": page,
            "z_tags": page_tags(z_pages, page),
            "i_tags": page_tags(i_pages, page),
            "payloads": {"ZL": z_text, "IT": i_text},
        })
    return out


def select(editions):
    """One join for both policies (same rules as page_transfer.select_lines).

    Returns records[policy][edition] -> list of dicts and tally[(stratum, split, field)].
    Shared counts are computed before any policy is applied.
    """
    records = {p: {c: [] for c in EDITION_CODES} for p in POLICIES}
    tally = Counter()
    conflicts = set()
    for loc in shared_paragraph_loci(editions):
        if loc["z_tags"] != loc["i_tags"]:
            conflicts.add(loc["page"])
            continue
        illustration, currier, hand, quire_letter, bifolium = loc["z_tags"]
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
        per_policy = {
            "S": [strict_runs(loc["payloads"][c]) for c in EDITION_CODES],
            "B": [],
        }
        for c in EDITION_CODES:
            parsed = parse_payload(loc["payloads"][c])
            runs = parsed.scored_runs()
            per_policy["B"].append((not parsed.rejected and bool(runs), runs))
        for policy, pair in per_policy.items():
            if not all(ok for ok, _ in pair):
                continue
            tally[(stratum, split, f"retained_{policy}")] += 1
            for code, (_, runs) in zip(EDITION_CODES, pair):
                records[policy][code].append({
                    "stratum": stratum,
                    "split": split,
                    "sheet": (quire, bifolium),
                    "page": loc["page"],
                    "locus": loc["locus"],
                    "runs": runs,
                })
    return records, tally, sorted(conflicts)


def analyze(records):
    """Score one policy x edition x stratum with the frozen count model and exact control."""
    by_split = {s: [r for r in records if r["split"] == s] for s in SPLIT_ORDER}
    counts = {}
    for split, rows in by_split.items():
        sheets = defaultdict(int)
        for r in rows:
            sheets[r["sheet"]] += sum(len(x) - 1 for x in r["runs"])
        counts[split] = {
            "loci": len(rows),
            "sheets": len(sheets),
            "eligible_sheets": sum(1 for v in sheets.values() if v > 0),
            "pages": len({r["page"] for r in rows}),
            "runs": sum(len(r["runs"]) for r in rows),
            "transitions": sum(sheets.values()),
        }
    status = OK if all(counts[s]["eligible_sheets"] >= MIN_SHEETS for s in SPLIT_ORDER) else INSUFFICIENT
    model = Model(x for r in by_split["train"] for x in r["runs"]) if status == OK else None

    sheet_rows = []
    for split in SPLIT_ORDER:
        grouped = defaultdict(list)
        for r in by_split[split]:
            grouped[r["sheet"]].append(r)
        for sheet in sorted(grouped):
            rows = grouped[sheet]
            runs = [x for r in rows for x in r["runs"]]
            n = sum(len(x) - 1 for x in runs)
            row = {"split": split, "sheet": sheet, "pages": sorted({r["page"] for r in rows}),
                   "loci": len(rows), "runs": len(runs), "transitions": n,
                   "gain": None, "expected": None, "corrected": None}
            if model is not None and split != "train" and n > 0:
                observed = mean(model.gain(p, q) for p, q in transitions(runs))
                expected = sum(expected_run_score(x, model.gain) for x in runs) / n
                row.update(gain=observed, expected=expected, corrected=observed - expected)
            sheet_rows.append(row)

    bands = {}
    if status == OK:
        for split in ("near", "far"):
            scored = [r for r in sheet_rows if r["split"] == split and r["gain"] is not None]
            bands[split] = {k: mean(r[k] for r in scored) for k in ("gain", "expected", "corrected")}
        bands["far_minus_near"] = {k: bands["far"][k] - bands["near"][k] for k in bands["far"]}
    return {"status": status, "counts": counts, "sheets": sheet_rows, "bands": bands}


def contrast_label(results, stratum):
    """Protocol wording for one stratum, comparing B against S in both editions."""
    pairs = [(results[("S", c, stratum)], results[("B", c, stratum)]) for c in EDITION_CODES]
    if any(s["status"] != OK or b["status"] != OK for s, b in pairs):
        return "not_evaluated"
    signs = [((s["bands"]["far_minus_near"]["corrected"] >= 0), (b["bands"]["far_minus_near"]["corrected"] >= 0))
             for s, b in pairs]
    if any(s != b for s, b in signs):
        return "selection_sensitive"
    if all(b for _, b in signs):
        return "survived_this_relaxation"
    return "sign_unchanged_negative"


def directional(results, policy, stratum):
    rs = [results[(policy, c, stratum)] for c in EDITION_CODES]
    if any(r["status"] != OK for r in rs):
        return "not_evaluated"
    return "met_negative_in_both" if all(r["bands"]["far_minus_near"]["corrected"] < 0 for r in rs) else "not_met"


def read_transfer_bands():
    with (OUT / "transfer-bands.csv").open(newline="", encoding="utf-8") as f:
        return {(r["edition"], r["stratum"], r["split"]): r for r in csv.DictReader(f)}


def median_or_blank(values):
    values = [v for v in values if v is not None]
    return f"{statistics.median(values):g}" if values else ""


def coverage(editions):
    """Inventory every shared P locus (all sections) under both policies."""
    loci = shared_paragraph_loci(editions)
    items = []
    for loc in loci:
        section, currier, hand, quire_letter, bifolium = loc["z_tags"]
        parsed = {c: parse_payload(loc["payloads"][c]) for c in EDITION_CODES}
        kept_s = all(strict_runs(loc["payloads"][c])[0] for c in EDITION_CODES)
        kept_b = all(not p.rejected and p.scored_runs() for p in parsed.values())
        items.append({
            "group": (section or "", currier or "", hand or ""),
            "tag_conflict": loc["z_tags"] != loc["i_tags"],
            "page": loc["page"],
            "sheet": (quire_letter, bifolium),
            "parsed": parsed,
            "S": kept_s,
            "B": kept_b,
        })
    groups = sorted({it["group"] for it in items})
    cov_rows = []
    mark_rows = []
    for group in groups + [("ALL", "ALL", "ALL")]:
        sel = items if group[0] == "ALL" else [it for it in items if it["group"] == group]
        pages = sorted({it["page"] for it in sel})
        sheets = sorted({it["sheet"] for it in sel})
        row = list(group) + [len(sel), sum(it["tag_conflict"] for it in sel), len(pages), len(sheets)]
        for policy in POLICIES:
            kept = [it for it in sel if it[policy]]
            dropped = [it for it in sel if not it[policy]]
            row += [len(kept), len(dropped),
                    len(pages) - len({it["page"] for it in kept}),
                    len(sheets) - len({it["sheet"] for it in kept})]
            for code in EDITION_CODES:
                row += [median_or_blank(it["parsed"][code].plain_letters() for it in kept),
                        median_or_blank(it["parsed"][code].plain_letters() for it in dropped)]
        row += [sum(it["B"] and not it["S"] for it in sel), sum(it["S"] and not it["B"] for it in sel),
                sum(any(p.rejected for p in it["parsed"].values()) for it in sel)]
        cov_rows.append(tuple(row))
        for cat in CATEGORIES:
            z = [cat in it["parsed"]["ZL"].flags for it in sel]
            i = [cat in it["parsed"]["IT"].flags for it in sel]
            either = [a or b for a, b in zip(z, i)]
            mark_rows.append((*group, cat, len(sel), sum(z), sum(i), sum(either),
                              sum(a and b for a, b in zip(z, i)),
                              sum(e and it["B"] for e, it in zip(either, sel)),
                              sum(e and it["S"] for e, it in zip(either, sel))))
    return cov_rows, mark_rows, items


COVERAGE_COLUMNS = (
    "section", "currier", "hand", "shared_P_loci", "tag_conflict_loci", "pages", "sheets",
    "S_kept_loci", "S_dropped_loci", "S_zero_support_pages", "S_zero_support_sheets",
    "S_ZL_median_plain_letters_kept", "S_ZL_median_plain_letters_dropped",
    "S_IT_median_plain_letters_kept", "S_IT_median_plain_letters_dropped",
    "B_kept_loci", "B_dropped_loci", "B_zero_support_pages", "B_zero_support_sheets",
    "B_ZL_median_plain_letters_kept", "B_ZL_median_plain_letters_dropped",
    "B_IT_median_plain_letters_kept", "B_IT_median_plain_letters_dropped",
    "kept_B_not_S", "kept_S_not_B", "loci_with_rejected_payload",
)
MARKUP_COLUMNS = ("section", "currier", "hand", "category", "shared_P_loci", "ZL_flagged", "IT_flagged",
                  "either_flagged", "both_flagged", "either_flagged_kept_B", "either_flagged_kept_S")


def run(editions):
    records, tally, conflicts = select(editions)
    results = {}
    for policy in POLICIES:
        for code in EDITION_CODES:
            for stratum in STRATA.values():
                subset = [r for r in records[policy][code] if r["stratum"] == stratum]
                results[(policy, code, stratum)] = analyze(subset)
    return records, tally, conflicts, results


def main():
    editions = {code: read_edition(EDITIONS[code]) for code in EDITION_CODES}
    records, tally, conflicts, results = run(editions)
    labels = {s: contrast_label(results, s) for s in STRATA.values()}
    published = read_transfer_bands()

    band_out, sheet_out, parity_out = [], [], []
    for (policy, code, stratum), res in results.items():
        for r in res["sheets"]:
            sheet_out.append((policy, code, stratum, r["split"], r["sheet"][0], r["sheet"][1], ";".join(r["pages"]),
                              len(r["pages"]), r["loci"], r["runs"], r["transitions"],
                              fmt(r["gain"]), fmt(r["expected"]), fmt(r["corrected"]), res["status"]))
        for split in SPLIT_ORDER:
            c = res["counts"][split]
            b = res["bands"].get(split, {})
            band_out.append((policy, code, stratum, split, "+".join(map(str, SPLITS[split])),
                             tally[(stratum, split, "shared_P_loci")], c["loci"], c["sheets"], c["eligible_sheets"],
                             c["pages"], c["runs"], c["transitions"],
                             fmt(b.get("gain")), fmt(b.get("expected")), fmt(b.get("corrected")),
                             res["status"], "", "", ""))
        d = res["bands"].get("far_minus_near", {})
        s_d = results[("S", code, stratum)]["bands"].get("far_minus_near", {})
        change = (d["corrected"] - s_d["corrected"]) if d and s_d else None
        band_out.append((policy, code, stratum, "far_minus_near", "", "", "", "", "", "", "", "",
                         fmt(d.get("gain")), fmt(d.get("expected")), fmt(d.get("corrected")),
                         res["status"], directional(results, policy, stratum),
                         fmt(change) if policy == "B" else "", labels[stratum]))

        if policy == "S":
            for split in SPLIT_ORDER + ("far_minus_near",):
                pub = published[(code, stratum, split)]
                c = res["counts"].get(split, {})
                b = res["bands"].get(split, {})
                for field, mine, theirs in (
                    ("shared_P_loci", tally[(stratum, split, "shared_P_loci")] if split in SPLITS else "", pub["shared_P_loci"]),
                    ("retained_P_loci", c.get("loci", ""), pub["retained_P_loci"]),
                    ("sheets", c.get("sheets", ""), pub["sheets"]),
                    ("eligible_sheets", c.get("eligible_sheets", ""), pub["eligible_sheets"]),
                    ("pages", c.get("pages", ""), pub["pages"]),
                    ("transitions", c.get("transitions", ""), pub["transitions"]),
                    ("mean_gain_bits", fmt(b.get("gain")), pub["mean_gain_bits"]),
                    ("shuffled_gain_bits_exact_vs_mc", fmt(b.get("expected")), pub["mean_shuffled_gain_bits"]),
                    ("corrected_gain_bits_exact_vs_mc", fmt(b.get("corrected")), pub["mean_corrected_gain_bits"]),
                ):
                    mine, theirs = str(mine), str(theirs)
                    if mine == "" and theirs == "":
                        continue
                    if "exact_vs_mc" in field and mine and theirs:
                        diff = fmt(float(mine) - float(theirs))
                        verdict = "expected_mc_noise"
                    else:
                        diff = ""
                        verdict = "match" if mine == theirs else "MISMATCH"
                    parity_out.append((code, stratum, split, field, mine, theirs, diff, verdict))

    write_table("span-bands.csv",
                ("policy", "edition", "stratum", "split", "quires", "shared_P_loci", "retained_P_loci", "sheets",
                 "eligible_sheets", "pages", "runs", "transitions", "mean_gain_bits",
                 "mean_expected_shuffled_gain_bits", "mean_corrected_gain_bits", "stratum_status",
                 "directional_criterion", "contrast_change_B_minus_S_bits", "sensitivity"),
                band_out)
    write_table("span-sheets.csv",
                ("policy", "edition", "stratum", "split", "quire", "bifolium_in_quire", "page_ids", "pages", "loci",
                 "runs", "transitions", "gain_bits", "expected_shuffled_gain_bits", "corrected_gain_bits",
                 "stratum_status"),
                sheet_out)
    cov_rows, mark_rows, items = coverage(editions)
    write_table("span-coverage.csv", COVERAGE_COLUMNS, cov_rows)
    write_table("span-markup.csv", MARKUP_COLUMNS, mark_rows)
    write_table("span-parity.csv",
                ("edition", "stratum", "split", "field", "span_S_value", "transfer_bands_value", "difference",
                 "verdict"),
                parity_out)

    # Diagnostics printed for the report (not tables).
    s_vs_b = Counter()
    for loc in shared_paragraph_loci(editions):
        for code in EDITION_CODES:
            letters = letters_of(loc["payloads"][code])
            if letters is None:
                continue
            p = parse_payload(loc["payloads"][code])
            s_vs_b["strict_payloads"] += 1
            if p.runs != [letters]:
                s_vs_b["strict_payloads_where_B_runs_differ"] += 1
    print("pages excluded for tag disagreement:", ", ".join(conflicts) or "none")
    for code in EDITION_CODES:
        _, _, loci = editions[code]
        other = editions["IT" if code == "ZL" else "ZL"][2]
        unjoined = sum(1 for k, (_, kind, _) in loci.items() if kind == "P" and
                       (k not in other or other[k][1] != "P"))
        print(f"{code} P loci not joined as P in the other edition: {unjoined}")
    print("rejected payloads among shared P loci:",
          sum(it["parsed"][c].rejected for it in items for c in EDITION_CODES))
    for k in ("strict_payloads", "strict_payloads_where_B_runs_differ"):
        print(f"{k}: {s_vs_b[k]}")
    b_loci = {r["locus"] for r in records["B"]["ZL"]}
    s_only = Counter((r["stratum"], r["split"]) for r in records["S"]["ZL"] if r["locus"] not in b_loci)
    for stratum in STRATA.values():
        for split in SPLIT_ORDER:
            print(f"{stratum} {split}: analysis loci kept by S but not B (a one-letter edition line): "
                  f"{s_only[(stratum, split)]}")
    print("parity mismatches:", sum(1 for r in parity_out if r[-1] == "MISMATCH"))
    for row in band_out:
        print(",".join(map(str, row)))


if __name__ == "__main__":
    main()
