"""Frozen REPRESENTATION-PROTOCOL.md sensitivity analysis.

Question: how much of the early-trained, held-out-sheet previous-letter gain comes
from spelling one sign with several EVA letters?

Selection (reused, not re-derived): the strict two-edition shared-locus policy S of
span_transfer / TRANSFER.md (plain-line filter in both editions, complete IVTFF locus
join, P loci, agreeing I/L/H/Q/B page tags, herbal pages, A/hand1 and B/hand2 kept
apart, train quires 1-2, near 3, far 5-7, sheet = (quire, bifolium), at least two
eligible sheets per split). The dropped ambiguous spans (policy B) are not used.

Representations, fixed before scoring:
  R0  every lowercase raw EVA letter is one unit (26-way alphabet).
  R6  cth ckh cph cfh ch sh collapsed, in that order (32-way alphabet).
  R9  R6 plus iin in ee, in that order (35-way alphabet).
The replacement order and the stand-in symbols are the published ones of Rozanova and
Temerev, analysis/reproduce_headlines.py at commit
956a7c4fc39981f4d116fa3f4edfccce6d065571 of github.com/lrozanova/voynich-units. The test
reads the literal definition from the unmodified source under data/controls/rozanova without
importing the upstream analysis. This scoring script uses no network resource. The symbols are
labels for collapsed units, not glyph identifications.

Conversion: each certain-dot-delimited token is converted on its own. For each
replacement in order, the token is scanned left to right and every leftmost,
non-overlapping run of still-raw letters equal to the replacement's raw sequence becomes
one unit (exactly what a chain of str.replace calls does, because a stand-in symbol is
never part of a raw sequence). A dot is therefore a hard barrier to a composite, but the
ordinary transition across a dot is kept once tokens are flattened within a line. Every
unit carries the raw [start, end) letter span inside its line's dot-free letter string.
Nothing is ever combined across a line.

Model: the frozen +0.5 unconditional versus previous-unit-conditional count model of
page_transfer.Model, refitted in each representation with that representation's
alphabet size in the denominator. Shuffle control: exact expectation over all
permutations of each held-out line's multiset of encoded units
(span_transfer.expected_run_score); no pseudorandom numbers. Gains are averaged within
a sheet first, then sheets equally.

Edge decomposition: with the R0 model and held-out raw transitions, each raw adjacency
is internal to an R9 unit (both letters inside one unit's raw span) or between R9 units
(including every adjacency across a dot). Additive contributions use the raw transition
count of the sheet as the denominator and sum to the raw observed gain; conditional
means use the subset's own count and are a different unit.

Standard library only. Reuses build_indexes, page_transfer and span_transfer without
modifying them and never calls their main() functions. Writes data/index/
representation-*.csv.
"""

import csv
import itertools
import math
import sys
from collections import Counter, defaultdict, namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_indexes import EDITIONS, OUT, plain_payload, quire_number, read_edition, write_table  # noqa: E402
from page_transfer import (  # noqa: E402
    ALPHABET, EDITION_CODES, INSUFFICIENT, MIN_SHEETS, OK, PSEUDOCOUNT, SPLIT_ORDER, SPLITS, STRATA,
    Model, fmt, mean, split_of, transitions,
)
from span_transfer import expected_run_score, shared_paragraph_loci  # noqa: E402
from span_transfer import select as span_select  # noqa: E402

SOURCE = ("Rozanova and Temerev, arXiv:2608.17096 section 2; "
          "github.com/lrozanova/voynich-units/blob/956a7c4fc39981f4d116fa3f4edfccce6d065571/"
          "analysis/reproduce_headlines.py (unmodified copy in data/controls/rozanova)")

# Published replacement order and stand-in symbols (see SOURCE). Do not reorder or extend.
PUBLISHED_SUBSTITUTIONS = (
    ("cth", "T"), ("ckh", "K"), ("cph", "P"), ("cfh", "F"), ("ch", "C"), ("sh", "S"),
    ("iin", "N"), ("in", "I"), ("ee", "E"),
)
REPRESENTATIONS = {
    "R0": (),
    "R6": PUBLISHED_SUBSTITUTIONS[:6],
    "R9": PUBLISHED_SUBSTITUTIONS[:9],
}
REP_ORDER = ("R0", "R6", "R9")
COARSENINGS = ("R6", "R9")
BANDS = ("near", "far")
RAW = frozenset(ALPHABET)


def alphabet_of(rep):
    """Raw a-z plus one distinct unit per listed composite; fixed without any data."""
    return ALPHABET + "".join(sym for _, sym in REPRESENTATIONS[rep])


def inverse_of(rep):
    inv = {c: c for c in ALPHABET}
    inv.update({sym: raw for raw, sym in REPRESENTATIONS[rep]})
    return inv


Unit = namedtuple("Unit", "symbol raw start end token")


# ----------------------------------------------------------------------------- conversion

def convert_token(token, subs, offset=0, token_index=0):
    """Units of one dot-free token, with raw letter spans offset by `offset`."""
    if not token or any(c not in RAW for c in token):
        raise ValueError(f"token is not plain lowercase EVA: {token!r}")
    units = [Unit(c, c, offset + i, offset + i + 1, token_index) for i, c in enumerate(token)]
    for raw, sym in subs:
        k = len(raw)
        out = []
        i = 0
        while i < len(units):
            window = units[i:i + k]
            if len(window) == k and all(u.symbol == u.raw and u.symbol == ch for u, ch in zip(window, raw)):
                out.append(Unit(sym, raw, window[0].start, window[-1].end, token_index))
                i += k
            else:
                out.append(units[i])
                i += 1
        units = out
    return units


def convert_line(text, subs):
    """Convert one plain line (tokens separated by certain dots). Returns (letters, units)."""
    units = []
    offset = 0
    for t, token in enumerate(text.split(".")):
        units.extend(convert_token(token, subs, offset, t))
        offset += len(token)
    return text.replace(".", ""), units


def literal_substitution(token, subs):
    """Reference: the literal sequential str.replace chain."""
    for raw, sym in subs:
        token = token.replace(raw, sym)
    return token


def symbols(units):
    return "".join(u.symbol for u in units)


def line_failures(text, rep):
    """List of check failures for one line (empty if all pass).

    Checks: literal substitution agreement per token; reversibility of the token string
    from symbols alone; exact raw-span reconstruction; spans contiguous and complete.
    """
    subs = REPRESENTATIONS[rep]
    inv = inverse_of(rep)
    letters, units = convert_line(text, subs)
    fails = []
    by_token = defaultdict(list)
    for u in units:
        by_token[u.token].append(u)
    for t, token in enumerate(text.split(".")):
        got = symbols(by_token[t])
        if got != literal_substitution(token, subs):
            fails.append(("literal_substitution", token, got))
        if "".join(inv[s] for s in got) != token:
            fails.append(("token_reversibility", token, got))
    if ".".join("".join(inv[u.symbol] for u in by_token[t]) for t in sorted(by_token)) != text:
        fails.append(("line_reversibility", text, symbols(units)))
    pos = 0
    for u in units:
        if u.start != pos or letters[u.start:u.end] != u.raw or inv[u.symbol] != u.raw:
            fails.append(("raw_span", text, u))
        pos = u.end
    if pos != len(letters):
        fails.append(("span_coverage", text, pos))
    return fails


# ----------------------------------------------------------------------------- model

class RepModel:
    """page_transfer.Model generalized to a representation's alphabet (+0.5 on every unit)."""

    def __init__(self, lines, alphabet):
        self.alphabet = alphabet
        self.units = frozenset(alphabet)
        self.next_counts = Counter()
        self.pair_counts = defaultdict(Counter)
        for prev, nxt in transitions(lines):
            if prev not in self.units or nxt not in self.units:
                raise ValueError(f"unit outside alphabet: {prev!r}{nxt!r}")
            self.next_counts[nxt] += 1
            self.pair_counts[prev][nxt] += 1
        self.total = sum(self.next_counts.values())
        self.row_totals = {p: sum(c.values()) for p, c in self.pair_counts.items()}
        self.smoothing = PSEUDOCOUNT * len(alphabet)

    def p_unconditional(self, nxt):
        return (self.next_counts[nxt] + PSEUDOCOUNT) / (self.total + self.smoothing)

    def p_conditional(self, prev, nxt):
        row = self.pair_counts.get(prev, Counter())
        return (row[nxt] + PSEUDOCOUNT) / (self.row_totals.get(prev, 0) + self.smoothing)

    def gain(self, prev, nxt):
        if prev not in self.units or nxt not in self.units:
            raise ValueError(f"unit outside alphabet: {prev!r}{nxt!r}")
        return math.log2(self.p_conditional(prev, nxt) / self.p_unconditional(nxt))


# ----------------------------------------------------------------------------- selection

def select(editions):
    """Strict policy S selection keeping each edition's dotted plain text.

    Returns records[edition] -> list of dicts, tally[(stratum, split, field)], conflicts.
    """
    records = {c: [] for c in EDITION_CODES}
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
        texts = [plain_payload(loc["payloads"][c]) for c in EDITION_CODES]
        if None in texts:
            continue
        tally[(stratum, split, "retained_P_loci")] += 1
        for code, text in zip(EDITION_CODES, texts):
            records[code].append({
                "stratum": stratum, "split": split, "sheet": (quire, bifolium),
                "page": loc["page"], "locus": loc["locus"], "text": text,
            })
    return records, tally, sorted(conflicts)


def encode(records):
    """Attach letters and per-representation units to every record (in place)."""
    for r in records:
        r["units"] = {}
        for rep in REP_ORDER:
            letters, units = convert_line(r["text"], REPRESENTATIONS[rep])
            r["letters"] = letters
            r["units"][rep] = units
            r.setdefault("symbols", {})[rep] = symbols(units)
    return records


# ----------------------------------------------------------------------------- part 1

def analyze(records, rep):
    """Score one representation x edition x stratum. Returns counts, sheets, bands, model."""
    by_split = {s: [r for r in records if r["split"] == s] for s in SPLIT_ORDER}
    counts = {}
    for split, rows in by_split.items():
        sheets = defaultdict(int)
        for r in rows:
            sheets[r["sheet"]] += max(len(r["symbols"][rep]) - 1, 0)
        counts[split] = {
            "loci": len(rows),
            "sheets": len(sheets),
            "eligible_sheets": sum(1 for v in sheets.values() if v > 0),
            "pages": len({r["page"] for r in rows}),
            "runs": sum(1 for r in rows if len(r["symbols"][rep]) >= 2),
            "raw_letters": sum(len(r["letters"]) for r in rows),
            "units": sum(len(r["symbols"][rep]) for r in rows),
            "transitions": sum(sheets.values()),
        }
    status = OK if all(counts[s]["eligible_sheets"] >= MIN_SHEETS for s in SPLIT_ORDER) else INSUFFICIENT
    model = None
    if status == OK:
        model = RepModel((r["symbols"][rep] for r in by_split["train"] if len(r["symbols"][rep]) >= 2),
                         alphabet_of(rep))

    sheet_rows = []
    for split in SPLIT_ORDER:
        grouped = defaultdict(list)
        for r in by_split[split]:
            grouped[r["sheet"]].append(r)
        for sheet in sorted(grouped):
            rows = grouped[sheet]
            lines = [r["symbols"][rep] for r in rows if len(r["symbols"][rep]) >= 2]
            n = sum(len(x) - 1 for x in lines)
            row = {"split": split, "sheet": sheet, "pages": sorted({r["page"] for r in rows}),
                   "loci": len(rows), "runs": len(lines), "raw_letters": sum(len(r["letters"]) for r in rows),
                   "units": sum(len(r["symbols"][rep]) for r in rows), "transitions": n,
                   "gain": None, "expected": None, "corrected": None}
            if model is not None and split != "train" and n > 0:
                observed = mean(model.gain(p, q) for p, q in transitions(lines))
                expected = sum(expected_run_score(x, model.gain) for x in lines) / n
                row.update(gain=observed, expected=expected, corrected=observed - expected)
            sheet_rows.append(row)

    bands = {}
    if status == OK:
        for split in BANDS:
            scored = [r for r in sheet_rows if r["split"] == split and r["gain"] is not None]
            bands[split] = {k: mean(r[k] for r in scored) for k in ("gain", "expected", "corrected")}
            bands[split]["scored_sheets"] = len(scored)
        bands["far_minus_near"] = {k: bands["far"][k] - bands["near"][k] for k in ("gain", "expected", "corrected")}
    return {"status": status, "counts": counts, "sheets": sheet_rows, "bands": bands, "model": model}


def robustness(results, stratum):
    """Protocol condition: positive observed gain in near and far, R6 and R9, both editions."""
    cells = [results[(rep, code, stratum)] for rep in COARSENINGS for code in EDITION_CODES]
    if any(c["status"] != OK for c in cells):
        return "not_evaluated"
    if all(c["bands"][b]["gain"] > 0 for c in cells for b in BANDS):
        return "positive_in_all_8_cells"
    return "nonpositive_cell_robustness_fails"


# ----------------------------------------------------------------------------- part 2

def line_edges(record):
    """Classify every raw adjacency of one line against its R9 units.

    Returns list of (prev, next, kind, across_dot) with kind 'internal' or 'between'.
    """
    letters = record["letters"]
    units = record["units"]["R9"]
    owner = [None] * len(letters)
    token = [None] * len(letters)
    for k, u in enumerate(units):
        for i in range(u.start, u.end):
            owner[i] = k
            token[i] = u.token
    if None in owner:
        raise AssertionError(f"{record.get('locus')}: raw letter not covered by an R9 unit")
    edges = []
    for i in range(len(letters) - 1):
        across = token[i] != token[i + 1]
        kind = "internal" if owner[i] == owner[i + 1] else "between"
        if across and kind == "internal":
            raise AssertionError(f"{record.get('locus')}: R9 unit crosses a dot")
        edges.append((letters[i], letters[i + 1], kind, across))
    # Counting identities tying the decomposition to the R9 transition count.
    n_between = sum(1 for e in edges if e[2] == "between")
    n_internal = len(edges) - n_between
    if n_between != max(len(units) - 1, 0) or n_internal != sum(len(u.raw) - 1 for u in units):
        raise AssertionError(f"{record.get('locus')}: raw adjacency accounting failed")
    return edges


def ratio(a, b):
    return a / b if b else None


def analyze_edges(records, r0):
    """Decompose held-out raw R0 gain into internal-to-R9 and between-R9 adjacencies."""
    model = r0["model"]
    r0_sheets = {(s["split"], s["sheet"]): s for s in r0["sheets"]}
    sheet_rows = []
    for split in SPLIT_ORDER:
        grouped = defaultdict(list)
        for r in records:
            if r["split"] == split:
                grouped[r["sheet"]].append(r)
        for sheet in sorted(grouped):
            rows = grouped[sheet]
            edges = [e for r in rows for e in line_edges(r)]
            n = len(edges)
            n_int = sum(1 for e in edges if e[2] == "internal")
            n_bet = n - n_int
            n_dot = sum(1 for e in edges if e[3])
            r9_transitions = sum(max(len(r["symbols"]["R9"]) - 1, 0) for r in rows)
            if n != r0_sheets[(split, sheet)]["transitions"] or n_bet != r9_transitions:
                raise AssertionError(f"{sheet}: edge counts disagree with part 1")
            row = {"split": split, "sheet": sheet, "pages": sorted({r["page"] for r in rows}),
                   "raw_transitions": n, "internal_n": n_int, "between_n": n_bet, "across_dot_n": n_dot,
                   "count_share_internal": ratio(n_int, n),
                   "sum_internal": None, "sum_between": None, "mean_internal": None, "mean_between": None,
                   "contrib_internal": None, "contrib_between": None, "observed": None, "residual": None}
            if model is not None and split != "train" and n > 0:
                s_int = sum(model.gain(a, b) for a, b, kind, _ in edges if kind == "internal")
                s_bet = sum(model.gain(a, b) for a, b, kind, _ in edges if kind == "between")
                observed = r0_sheets[(split, sheet)]["gain"]
                c_int, c_bet = s_int / n, s_bet / n
                residual = c_int + c_bet - observed
                if abs(residual) > 1e-12:
                    raise AssertionError(f"{sheet}: contributions do not sum to observed gain ({residual})")
                row.update(sum_internal=s_int, sum_between=s_bet, mean_internal=ratio(s_int, n_int),
                           mean_between=ratio(s_bet, n_bet), contrib_internal=c_int, contrib_between=c_bet,
                           observed=observed, residual=residual)
            sheet_rows.append(row)

    bands = {}
    for split in SPLIT_ORDER:
        rows = [r for r in sheet_rows if r["split"] == split]
        b = {k: sum(r[k] for r in rows) for k in ("raw_transitions", "internal_n", "between_n", "across_dot_n")}
        b["sheets"] = len(rows)
        b["count_share_internal_pooled"] = ratio(b["internal_n"], b["raw_transitions"])
        b["count_share_internal_sheet_mean"] = mean(r["count_share_internal"] for r in rows
                                                    if r["count_share_internal"] is not None)
        scored = [r for r in rows if r["observed"] is not None]
        if r0["status"] == OK and split != "train":
            b["contrib_internal"] = mean(r["contrib_internal"] for r in scored)
            b["contrib_between"] = mean(r["contrib_between"] for r in scored)
            b["observed"] = r0["bands"][split]["gain"]
            b["residual"] = b["contrib_internal"] + b["contrib_between"] - b["observed"]
            if abs(b["residual"]) > 1e-12:
                raise AssertionError(f"{split}: band contributions do not sum to observed gain")
            mi = [r["mean_internal"] for r in scored if r["mean_internal"] is not None]
            mb = [r["mean_between"] for r in scored if r["mean_between"] is not None]
            b.update(mean_internal=mean(mi), mean_between=mean(mb), sheets_internal=len(mi), sheets_between=len(mb),
                     gain_share_internal=ratio(b["contrib_internal"], b["observed"]),
                     gain_share_between=ratio(b["contrib_between"], b["observed"]))
        bands[split] = b
    if r0["status"] == OK:
        keys = ("contrib_internal", "contrib_between", "observed", "mean_internal", "mean_between",
                "count_share_internal_sheet_mean")
        bands["far_minus_near"] = {k: diff(bands["far"][k], bands["near"][k]) for k in keys}
    return {"status": r0["status"], "sheets": sheet_rows, "bands": bands}


def diff(a, b):
    """a - b, undefined (None) if either side is undefined (e.g. no internal transitions)."""
    return None if a is None or b is None else a - b


# ----------------------------------------------------------------------------- run

def run(editions):
    records, tally, conflicts = select(editions)
    for code in EDITION_CODES:
        encode(records[code])
    results, edges = {}, {}
    for code in EDITION_CODES:
        for stratum in STRATA.values():
            subset = [r for r in records[code] if r["stratum"] == stratum]
            for rep in REP_ORDER:
                results[(rep, code, stratum)] = analyze(subset, rep)
            edges[(code, stratum)] = analyze_edges(subset, results[("R0", code, stratum)])
    return records, tally, conflicts, results, edges


def read_span_bands():
    with (OUT / "span-bands.csv").open(newline="", encoding="utf-8") as f:
        return {(r["edition"], r["stratum"], r["split"]): r for r in csv.DictReader(f) if r["policy"] == "S"}


def parity_rows(results, tally, span_s):
    """Compare R0 to the pinned strict span results at their displayed precision."""
    out = []
    for code in EDITION_CODES:
        for stratum in STRATA.values():
            res = results[("R0", code, stratum)]
            for split in SPLIT_ORDER + ("far_minus_near",):
                pub = span_s[(code, stratum, split)]
                c = res["counts"].get(split, {})
                b = res["bands"].get(split, {})
                mine = {
                    "shared_P_loci": tally[(stratum, split, "shared_P_loci")] if split in SPLITS else "",
                    "retained_P_loci": c.get("loci", ""), "sheets": c.get("sheets", ""),
                    "eligible_sheets": c.get("eligible_sheets", ""), "pages": c.get("pages", ""),
                    "runs": c.get("runs", ""), "transitions": c.get("transitions", ""),
                    "mean_gain_bits": fmt(b.get("gain")),
                    "mean_expected_shuffled_gain_bits": fmt(b.get("expected")),
                    "mean_corrected_gain_bits": fmt(b.get("corrected")),
                    "stratum_status": res["status"],
                }
                for field, value in mine.items():
                    value, theirs = str(value), pub[field]
                    out.append((code, stratum, split, field, value, theirs, "match" if value == theirs else "MISMATCH"))
    return out


def selection_matches_span(editions, records):
    """Same loci, order and dot-free letters as span_transfer policy S."""
    span_records, _, _ = span_select(editions)
    fails = 0
    for code in EDITION_CODES:
        theirs = span_records["S"][code]
        mine = records[code]
        if len(theirs) != len(mine):
            return len(mine) + len(theirs)
        for a, b in zip(mine, theirs):
            letters = a["text"].replace(".", "")
            expected_runs = [letters] if len(letters) >= 2 else []
            same = (a["locus"], a["stratum"], a["split"], a["sheet"], a["page"]) == \
                   (b["locus"], b["stratum"], b["split"], b["sheet"], b["page"])
            fails += not (same and b["runs"] == expected_runs)
    return fails


def check_rows(editions, records, results, edges):
    rows = []
    rows.append(("selection_identical_to_span_policy_S", "both editions, all strict analysis loci",
                 sum(len(v) for v in records.values()), selection_matches_span(editions, records)))
    for code in EDITION_CODES:
        _, _, loci = editions[code]
        texts = [plain_payload(t) for _, _, t in loci.values()]
        texts = [t for t in texts if t is not None]
        tokens = sum(len(t.split(".")) for t in texts)
        for rep in COARSENINGS:
            fails = sum(1 for t in texts for f in line_failures(t, rep) if f[0] == "literal_substitution")
            rows.append((f"{rep}_matches_literal_sequential_replace", f"{code}: every plain-filter locus in file",
                         tokens, fails))
        scored = [r for r in records[code]]
        scored_tokens = sum(len(r["text"].split(".")) for r in scored)
        for rep in REP_ORDER:
            fails = sum(len(line_failures(r["text"], rep)) for r in scored)
            rows.append((f"{rep}_reversible_and_raw_spans_exact", f"{code}: every token in analysis loci",
                         scored_tokens, fails))
        for stratum in STRATA.values():
            e = edges[(code, stratum)]
            sheets = e["sheets"]
            bad = sum(1 for s in sheets if s["internal_n"] + s["between_n"] != s["raw_transitions"])
            rows.append(("raw_adjacency_internal_plus_between_equals_raw", f"{code} {stratum}: sheets, all splits",
                         len(sheets), bad))
            r9 = {(s["split"], s["sheet"]): s["transitions"] for s in results[("R9", code, stratum)]["sheets"]}
            bad = sum(1 for s in sheets if s["between_n"] != r9[(s["split"], s["sheet"])])
            rows.append(("between_n_equals_R9_transitions", f"{code} {stratum}: sheets, all splits", len(sheets), bad))
            res = results[("R0", code, stratum)]
            if res["model"] is not None:
                ref = Model(r["letters"] for r in records[code]
                            if r["stratum"] == stratum and r["split"] == "train" and len(r["letters"]) >= 2)
                bad = sum(1 for a in ALPHABET for b in ALPHABET if res["model"].gain(a, b) != ref.gain(a, b))
                rows.append(("R0_model_identical_to_page_transfer_Model", f"{code} {stratum}: all 26x26 pairs",
                             26 * 26, bad))
    return rows


def definition_rows():
    rows = []
    for rep in REP_ORDER:
        size = len(alphabet_of(rep))
        rows.append((rep, 0, "a..z", "a..z", size, "each lowercase raw EVA letter not consumed by a composite",
                     "TRANSFER.md"))
        for order, (raw, sym) in enumerate(REPRESENTATIONS[rep], 1):
            rows.append((rep, order, raw, sym, size, "sequential leftmost non-overlapping replacement within a "
                         "dot-delimited token", SOURCE))
    return rows


# ----------------------------------------------------------------------------- controls

CONTROL_CODEWORDS = ("ch", "sh")


def _line(seq, dot_every=2, split_codewords=False):
    if split_codewords:
        return ".".join(c for w in seq for c in w)
    words = ["".join(seq[i:i + dot_every]) for i in range(0, len(seq), dot_every)]
    return ".".join(words)


def control_records(name):
    """Deterministic synthetic records (no pseudorandom numbers).

    independent_codewords: every sequence of length L over two-letter codewords ch, sh.
        Each sheet holds one complete, permutation-closed set, so codeword order carries
        no ordering signal: the collapsed observed gain must equal its exact shuffle
        expectation, while raw letters show a large spelling-internal gain.
    ordered_codewords: positive control; codewords strictly alternate, a genuine order
        signal that must survive collapsing.
    dot_split_codewords: the independent sequences with a dot inside every codeword, so
        no composite may form; R6/R9 must reproduce R0 exactly.
    """
    layout = {"train": [(1, 1, 7), (2, 1, 8)], "near": [(3, 1, 3), (3, 2, 4)], "far": [(5, 1, 5), (5, 2, 6)]}
    records = []
    for split, sheets in layout.items():
        for quire, bif, length in sheets:
            if name == "ordered_codewords":
                seqs = [tuple(CONTROL_CODEWORDS[(s + i) % 2] for i in range(length)) for s in range(2)]
            else:
                seqs = list(itertools.product(CONTROL_CODEWORDS, repeat=length))
            for k, seq in enumerate(seqs):
                text = _line(seq, split_codewords=(name == "dot_split_codewords"))
                records.append({"stratum": "synthetic", "split": split, "sheet": (quire, bif),
                                "page": f"syn{quire}.{bif}", "locus": f"{name}.{quire}.{bif}.{k}", "text": text})
    return encode(records)


CONTROLS = ("independent_codewords", "ordered_codewords", "dot_split_codewords")


def run_controls():
    out = {}
    for name in CONTROLS:
        recs = control_records(name)
        res = {rep: analyze(recs, rep) for rep in REP_ORDER}
        out[name] = (res, analyze_edges(recs, res["R0"]))
    return out


def control_rows(controls):
    rows = []
    for name, (res, edge) in controls.items():
        for rep in REP_ORDER:
            r = res[rep]
            for split in SPLIT_ORDER + ("far_minus_near",):
                c = r["counts"].get(split, {})
                b = r["bands"].get(split, {})
                e = edge["bands"].get(split, {}) if rep == "R0" else {}
                rows.append((name, rep, len(alphabet_of(rep)), split, c.get("sheets", ""), c.get("loci", ""),
                             c.get("units", ""), c.get("transitions", ""),
                             fmt(b.get("gain")), fmt(b.get("expected")), fmt(b.get("corrected")),
                             e.get("internal_n", ""), e.get("between_n", ""),
                             fmt(e.get("contrib_internal")), fmt(e.get("contrib_between")),
                             fmt(e.get("mean_internal")), fmt(e.get("mean_between")), r["status"]))
    return rows


# ----------------------------------------------------------------------------- output

BAND_COLUMNS = (
    "representation", "alphabet_size", "edition", "stratum", "split", "quires", "shared_P_loci",
    "retained_P_loci", "sheets", "eligible_sheets", "scored_sheets", "pages", "lines_with_transitions",
    "raw_letters", "units", "transitions", "mean_observed_gain_bits_per_unit_transition",
    "mean_expected_shuffled_gain_bits_per_unit_transition", "mean_corrected_gain_bits_per_unit_transition",
    "observed_gain_positive", "stratum_status", "robustness_R6_R9_both_bands_both_editions",
)
SHEET_COLUMNS = (
    "representation", "alphabet_size", "edition", "stratum", "split", "quire", "bifolium_in_quire", "page_ids",
    "pages", "loci", "lines_with_transitions", "raw_letters", "units", "transitions",
    "observed_gain_bits_per_unit_transition", "expected_shuffled_gain_bits_per_unit_transition",
    "corrected_gain_bits_per_unit_transition", "stratum_status",
)
EDGE_COLUMNS = (
    "level", "edition", "stratum", "split", "quire", "bifolium_in_quire", "page_ids", "sheets",
    "raw_transitions", "internal_to_R9_unit_n", "between_R9_units_n", "between_across_dot_n",
    "internal_count_share_sheet", "internal_count_share_equal_sheet_mean", "internal_count_share_pooled",
    "internal_gain_sum_bits", "between_gain_sum_bits",
    "internal_additive_contribution_bits_per_raw_transition", "between_additive_contribution_bits_per_raw_transition",
    "R0_observed_gain_bits_per_raw_transition", "contribution_sum_minus_observed_bits",
    "internal_share_of_observed_gain", "between_share_of_observed_gain",
    "internal_conditional_mean_bits_per_internal_transition", "internal_conditional_mean_sheets",
    "between_conditional_mean_bits_per_between_transition", "between_conditional_mean_sheets",
    "stratum_status",
)


def fmt_e(x):
    return "" if x is None else f"{x:.3e}"


def main():
    editions = {code: read_edition(EDITIONS[code]) for code in EDITION_CODES}
    records, tally, conflicts, results, edges = run(editions)
    labels = {s: robustness(results, s) for s in STRATA.values()}

    band_out, sheet_out, edge_out = [], [], []
    for (rep, code, stratum), res in results.items():
        size = len(alphabet_of(rep))
        for r in res["sheets"]:
            sheet_out.append((rep, size, code, stratum, r["split"], r["sheet"][0], r["sheet"][1], ";".join(r["pages"]),
                              len(r["pages"]), r["loci"], r["runs"], r["raw_letters"], r["units"], r["transitions"],
                              fmt(r["gain"]), fmt(r["expected"]), fmt(r["corrected"]), res["status"]))
        for split in SPLIT_ORDER:
            c = res["counts"][split]
            b = res["bands"].get(split, {})
            positive = "" if b.get("gain") is None else ("yes" if b["gain"] > 0 else "no")
            band_out.append((rep, size, code, stratum, split, "+".join(map(str, SPLITS[split])),
                             tally[(stratum, split, "shared_P_loci")], c["loci"], c["sheets"], c["eligible_sheets"],
                             b.get("scored_sheets", ""), c["pages"], c["runs"], c["raw_letters"], c["units"],
                             c["transitions"], fmt(b.get("gain")), fmt(b.get("expected")), fmt(b.get("corrected")),
                             positive, res["status"], ""))
        d = res["bands"].get("far_minus_near", {})
        band_out.append((rep, size, code, stratum, "far_minus_near", "", "", "", "", "", "", "", "", "", "", "",
                         fmt(d.get("gain")), fmt(d.get("expected")), fmt(d.get("corrected")), "", res["status"],
                         labels[stratum] if rep in COARSENINGS else ""))

    for (code, stratum), e in edges.items():
        for s in e["sheets"]:
            edge_out.append(("sheet", code, stratum, s["split"], s["sheet"][0], s["sheet"][1], ";".join(s["pages"]), 1,
                             s["raw_transitions"], s["internal_n"], s["between_n"], s["across_dot_n"],
                             fmt(s["count_share_internal"]), "", "", fmt(s["sum_internal"]), fmt(s["sum_between"]),
                             fmt(s["contrib_internal"]), fmt(s["contrib_between"]), fmt(s["observed"]),
                             fmt_e(s["residual"]), "", "", fmt(s["mean_internal"]), "", fmt(s["mean_between"]), "",
                             e["status"]))
        for split in SPLIT_ORDER:
            b = e["bands"][split]
            edge_out.append(("band", code, stratum, split, "", "", "", b["sheets"], b["raw_transitions"],
                             b["internal_n"], b["between_n"], b["across_dot_n"], "",
                             fmt(b["count_share_internal_sheet_mean"]), fmt(b["count_share_internal_pooled"]), "", "",
                             fmt(b.get("contrib_internal")), fmt(b.get("contrib_between")), fmt(b.get("observed")),
                             fmt_e(b.get("residual")), fmt(b.get("gain_share_internal")),
                             fmt(b.get("gain_share_between")), fmt(b.get("mean_internal")), b.get("sheets_internal", ""),
                             fmt(b.get("mean_between")), b.get("sheets_between", ""), e["status"]))
        d = e["bands"].get("far_minus_near", {})
        edge_out.append(("far_minus_near", code, stratum, "far_minus_near", "", "", "", "", "", "", "", "", "",
                         fmt(d.get("count_share_internal_sheet_mean")), "", "", "",
                         fmt(d.get("contrib_internal")), fmt(d.get("contrib_between")), fmt(d.get("observed")),
                         "", "", "", fmt(d.get("mean_internal")), "", fmt(d.get("mean_between")), "", e["status"]))

    parity = parity_rows(results, tally, read_span_bands())
    checks = check_rows(editions, records, results, edges)
    controls = run_controls()

    write_table("representation-bands.csv", BAND_COLUMNS, band_out)
    write_table("representation-sheets.csv", SHEET_COLUMNS, sheet_out)
    write_table("representation-edges.csv", EDGE_COLUMNS, edge_out)
    write_table("representation-definitions.csv",
                ("representation", "replacement_order", "raw_sequence", "unit_symbol", "alphabet_size", "rule",
                 "source"), definition_rows())
    write_table("representation-parity.csv",
                ("edition", "stratum", "split", "field", "R0_value", "span_bands_policy_S_value", "verdict"), parity)
    write_table("representation-checks.csv", ("check", "scope", "items_checked", "failures"), checks)
    write_table("representation-controls.csv",
                ("control", "representation", "alphabet_size", "split", "sheets", "lines", "units", "transitions",
                 "mean_observed_gain_bits_per_unit_transition", "mean_expected_shuffled_gain_bits_per_unit_transition",
                 "mean_corrected_gain_bits_per_unit_transition", "R0_internal_to_R9_unit_n", "R0_between_R9_units_n",
                 "R0_internal_additive_contribution_bits_per_raw_transition",
                 "R0_between_additive_contribution_bits_per_raw_transition",
                 "R0_internal_conditional_mean_bits_per_internal_transition",
                 "R0_between_conditional_mean_bits_per_between_transition", "stratum_status"),
                control_rows(controls))

    print("pages excluded for tag disagreement:", ", ".join(conflicts) or "none")
    print("R0 parity mismatches:", sum(1 for r in parity if r[-1] == "MISMATCH"), "of", len(parity))
    print("check failures:", sum(r[-1] for r in checks), "over", len(checks), "checks")
    for s, label in labels.items():
        print(f"robustness {s}: {label}")
    for row in band_out:
        print(",".join(map(str, row)))
    if any(r[-1] == "MISMATCH" for r in parity) or any(r[-1] for r in checks):
        sys.exit(1)


if __name__ == "__main__":
    main()
