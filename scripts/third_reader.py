"""Third-reader protocol: what did Glen Claston's v101 transcription mark at an
IT/ZL spacing-only disputed space?  Implements THIRD-READER-PROTOCOL.md only.

Inputs (read only; nothing else is opened, in particular no RF file):
  <data>/ivtff/IT2a-n.txt, <data>/ivtff/ZL3b-n.txt, <data>/ivtff/GC2a-n.txt
  <data>/index/boundary-cases.csv  (the recorded IT-ZL spacing-only loci)
Outputs (CSV, deterministic, no timestamps):
  third-reader-targets.csv, third-reader-controls.csv,
  third-reader-summary.csv, third-reader-anchors.csv

Fixed choices that the protocol leaves open (documented, not tuned):
  * "Sheet" = physical sheet = (quire, bifolium_in_quire) from the ZL page
    header ($Q, $B).  Hold-out, ">= 2 other sheets", ">= 5 sheets" and the
    "same sheet" of controls all use it.
  * Development = every page of quire 4 (contains f30v and f32r).  Development
    targets get their own summary rows and no controls; quire-4 records still
    train dictionaries for *other* sheets.
  * GC plain = strip <%> and <$> only, then the payload must fullmatch
    [A-Za-z0-9]+(?:\\.[A-Za-z0-9]+)*  (ASCII, case-sensitive).  Commas,
    ?, !, @nnn;, +, &, (, *, brackets, comments, etc. make the whole locus
    ineligible.  GC is joined only on the complete IVTFF identifier.
  * EVA plain = build_indexes.plain_payload (lowercase EVA + literal dots).
  * Dictionary thresholds use integer arithmetic: 10*pair >= 9*total.
  * Controls: candidates are P loci on the same sheet where the tag-stripped
    IT and ZL plain payloads are identical.  Targets are visited in plain
    Python sorted() order of the locus string; per target the intact-word
    control is chosen before the two-word control.  Ties after span-length
    distance are broken by the lowest SHA-256 hex digest of
    "gc-control-v1/<target>/<kind>/<candidate>/<0-based token index>" with
    kind literals "intact-word" and "two-word".  The token index is the
    intact token, or the first token of a two-word pair.  Intact counterfactual
    split is at len//2.
  * A 2-group interval never locates the exact EVA split; only identity
    support (the withheld dictionary maps the internal EVA token(s) to the
    GC group(s) exactly, in order) is the stronger level.
"""

import argparse
import csv
import hashlib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_indexes  # noqa: E402  (read_edition, plain_payload only)
import compare_boundaries  # noqa: E402  (boundary_positions, compare_boundaries)

ROOT = Path(__file__).resolve().parents[1]
EDITION_FILES = {code: build_indexes.EDITIONS[code] for code in ('IT', 'ZL', 'GC')}
PARAGRAPH_MARKS = ("<%>", "<$>")
GC_PLAIN = re.compile(r"[A-Za-z0-9]+(?:\.[A-Za-z0-9]+)*")
DEVELOPMENT_QUIRES = frozenset({4})
MIN_PAIR_COUNT = 3
MIN_PAIR_SHEETS = 2
PURITY_NUM, PURITY_DEN = 9, 10
CAL_MIN_SELECTED = 20
CAL_MIN_CALLED = 10
CAL_MIN_CALLED_SHEETS = 5
CAL_NUM, CAL_DEN = 9, 10
HASH_PREFIX = "gc-control-v1/"
INTACT, TWO = "intact-word", "two-word"
KINDS = (INTACT, TWO)
EDGE = "<edge>"


# ---------------------------------------------------------------- parsing

def gc_tokens(payload):
    """GC plain rule: list of case-sensitive ASCII alphanumeric groups or None."""
    text = payload
    for mark in PARAGRAPH_MARKS:
        text = text.replace(mark, "")
    if not GC_PLAIN.fullmatch(text):
        return None
    return text.split(".")


def eva_tokens(payload):
    text = build_indexes.plain_payload(payload)
    return None if text is None else text.split(".")


def gc_line_numbers(path):
    """1-based file line of each locus record, for source inspection."""
    numbers = {}
    lines = Path(path).read_bytes().decode("latin-1").splitlines()
    for n, line in enumerate(lines, 1):
        if line.startswith("<"):
            key = line[1:].partition(">")[0]
            if "." in key:
                numbers[key] = n
    return numbers


def sheet_map(zl_pages):
    sheets = {}
    for page, tags in zl_pages.items():
        if "Q" not in tags or "B" not in tags:
            raise ValueError(f"{page}: missing $Q/$B; cannot assign a physical sheet")
        quire = build_indexes.quire_number(tags["Q"])
        sheets[page] = (quire, f"Q{quire:02d}.B{tags['B']}")
    return sheets


# ---------------------------------------------------------------- dictionary

def training_rows(it, zl, gc, sheets):
    """Positionally paired (sheet, locus, index, eva, gc) candidates.

    P loci where IT and ZL plain token lists are identical, GC is plain and
    the GC and EVA counts match.  Never filtered by any target: hold-out is
    applied later by fit_dictionary, which drops the whole held-out sheet.
    """
    rows = []
    for key in sorted(zl):
        page, kind, zl_payload = zl[key]
        if kind != "P" or key not in it or key not in gc:
            continue
        z, i = eva_tokens(zl_payload), eva_tokens(it[key][2])
        if z is None or z != i:
            continue
        g = gc_tokens(gc[key][2])
        if g is None or len(g) != len(z):
            continue
        sheet = sheets[page][1]
        rows.extend((sheet, key, n, e, f) for n, (e, f) in enumerate(zip(z, g)))
    return rows


class Dictionary:
    """EVA -> GC mapping fitted with one physical sheet withheld."""

    def __init__(self, rows, held_out_sheet):
        self.held_out_sheet = held_out_sheet
        self.pair = Counter()
        self.eva_total = Counter()
        self.gc_total = Counter()
        self.pair_sheets = defaultdict(set)
        self.by_eva = defaultdict(Counter)
        for sheet, _, _, e, g in rows:
            if sheet == held_out_sheet:
                continue
            self.pair[e, g] += 1
            self.eva_total[e] += 1
            self.gc_total[g] += 1
            self.pair_sheets[e, g].add(sheet)
            self.by_eva[e][g] += 1
        self._cache = {}

    def evaluate(self, eva):
        """Full evidence record for one EVA form (usable or not)."""
        if eva in self._cache:
            return self._cache[eva]
        forms = self.by_eva.get(eva)
        record = {"eva": eva, "gc": "", "pair_count": 0, "eva_total": 0,
                  "gc_total": 0, "pair_sheets": 0, "top_tied": "",
                  "usable": False, "reason": "absent"}
        if forms:
            top = max(forms.values())
            leaders = sorted(g for g, n in forms.items() if n == top)
            g = leaders[0]
            pair = self.pair[eva, g]
            record.update(gc=g, pair_count=pair, eva_total=self.eva_total[eva],
                          gc_total=self.gc_total[g],
                          pair_sheets=len(self.pair_sheets[eva, g]),
                          top_tied="yes" if len(leaders) > 1 else "no")
            if len(leaders) > 1:
                record["reason"] = "tied_top_gc_form"
                record["gc"] = "|".join(leaders)
            elif pair < MIN_PAIR_COUNT:
                record["reason"] = "pair_count_lt_3"
            elif record["pair_sheets"] < MIN_PAIR_SHEETS:
                record["reason"] = "pair_sheets_lt_2"
            elif PURITY_DEN * pair < PURITY_NUM * record["eva_total"]:
                record["reason"] = "eva_share_lt_90pct"
            elif PURITY_DEN * pair < PURITY_NUM * record["gc_total"]:
                record["reason"] = "gc_purity_lt_90pct"
            else:
                record["reason"] = "usable"
                record["usable"] = True
        self._cache[eva] = record
        return record

    def get(self, eva):
        record = self.evaluate(eva)
        return record["gc"] if record["usable"] else None


# ---------------------------------------------------------------- judgment

def judge(gc_payload, left, right, one_reading, two_reading, dictionary):
    """Anchor flanks in a GC locus and count the groups strictly between.

    left/right: EVA flank token or None for a locus edge.  one_reading is a
    1-tuple and two_reading a 2-tuple of EVA tokens for the interval.
    Returns a dict of judgment fields plus an evidence list.
    """
    out = {"gc_plain": "", "gc_token_count": "", "left_anchor": "",
           "right_anchor": "", "left_status": "", "right_status": "",
           "left_gc_index": "", "right_gc_index": "", "between_count": "",
           "between_groups": "", "call": "", "identity_gc": "",
           "identity_support": "", "status": ""}
    evidence = []
    if gc_payload is None:
        out["status"] = "gc_missing"
        return out, evidence
    tokens = gc_tokens(gc_payload)
    if tokens is None:
        out.update(gc_plain="no", status="gc_not_plain")
        return out, evidence
    out.update(gc_plain="yes", gc_token_count=len(tokens))
    index = {}
    for side, eva in (("left", left), ("right", right)):
        if eva is None:
            out[side + "_status"] = "edge"
            continue
        record = dictionary.evaluate(eva)
        occurrences = tokens.count(record["gc"]) if record["usable"] else ""
        evidence.append((side + "_flank", record, occurrences))
        if not record["usable"]:
            out[side + "_status"] = "unmapped"
            continue
        out[side + "_anchor"] = record["gc"]
        if occurrences == 0:
            out[side + "_status"] = "missing"
        elif occurrences > 1:
            out[side + "_status"] = "duplicated"
        else:
            out[side + "_status"] = "unique"
            index[side] = tokens.index(record["gc"])
            out[side + "_gc_index"] = index[side]
    for side in ("left", "right"):
        if out[side + "_status"] not in ("edge", "unique"):
            out["status"] = f"{side}_anchor_{out[side + '_status']}"
            return out, evidence
    if "left" in index and "right" in index and index["left"] >= index["right"]:
        out["status"] = "anchor_order"
        return out, evidence
    start = index["left"] + 1 if "left" in index else 0
    end = index["right"] if "right" in index else len(tokens)
    between = tokens[start:end]
    out.update(between_count=len(between), between_groups=".".join(between))
    if len(between) not in (1, 2):
        out.update(call="neither", status="anchored_neither")
        return out, evidence
    out["call"] = "one" if len(between) == 1 else "two"
    reading = one_reading if len(between) == 1 else two_reading
    mapped = []
    for n, eva in enumerate(reading, 1):
        record = dictionary.evaluate(eva)
        mapped.append(record["gc"] if record["usable"] else "?")
        evidence.append((f"internal_{n}", record,
                         tokens.count(record["gc"]) if record["usable"] else ""))
    out["identity_gc"] = ".".join(mapped)
    out["identity_support"] = "yes" if mapped == between else "no"
    out["status"] = f"anchored_{out['call']}" + ("_identity" if mapped == between else "")
    return out, evidence


# ---------------------------------------------------------------- targets

def locate_targets(cases, it, zl, sheets):
    """Recompute and structure every recorded spacing-only locus (one row each)."""
    _, recomputed = compare_boundaries.compare_boundaries(
        list(dict.fromkeys(p for p, _, _ in zl.values())), zl, it)
    recomputed = {row[1]: row for row in recomputed}
    recorded = [row["locus"] for row in cases]
    if len(set(recorded)) != len(recorded):
        raise ValueError("duplicate locus in boundary-cases.csv")
    if set(recorded) != set(recomputed):
        raise ValueError("boundary-cases.csv does not match the current IT/ZL files")
    targets = []
    for row in cases:
        key = row["locus"]
        page, _, it_payload, zl_payload, it_off, zl_off = recomputed[key]
        if (page, it_payload, zl_payload, it_off, zl_off) != (
                row["ivtff_page"], row["IT_payload"], row["ZL_payload"],
                row["IT_only_after_letter_offsets"], row["ZL_only_after_letter_offsets"]):
            raise ValueError(f"{key}: boundary-cases.csv row differs from recomputation")
        quire, sheet = sheets[page]
        it_list = [int(x) for x in it_off.split(";") if x]
        zl_list = [int(x) for x in zl_off.split(";") if x]
        t = {"ivtff_page": page, "locus": key, "sheet": sheet, "quire": quire,
             "sample": "development" if quire in DEVELOPMENT_QUIRES else "primary",
             "IT_payload": it_payload, "ZL_payload": zl_payload,
             "IT_only_offsets": it_off, "ZL_only_offsets": zl_off,
             "offset_count": len(it_list) + len(zl_list)}
        if t["offset_count"] != 1:
            sides = [s for s, lst in (("IT", it_list), ("ZL", zl_list)) if lst]
            t.update(direction="multiple:" + "+".join(sides), status="excluded_multiple_offsets")
            targets.append(t)
            continue
        splitter = "IT" if it_list else "ZL"
        k = (it_list or zl_list)[0]
        split = eva_tokens(it_payload if splitter == "IT" else zl_payload)
        unsplit = eva_tokens(zl_payload if splitter == "IT" else it_payload)
        start = 0
        for j, token in enumerate(unsplit):
            if start < k < start + len(token):
                break
            start += len(token)
        else:
            raise ValueError(f"{key}: offset {k} not inside an unsplit token")
        word = unsplit[j]
        pieces = (word[:k - start], word[k - start:])
        if split != unsplit[:j] + list(pieces) + unsplit[j + 1:]:
            raise ValueError(f"{key}: readings do not differ by one token versus two")
        left = unsplit[j - 1] if j > 0 else None
        right = unsplit[j + 1] if j + 1 < len(unsplit) else None
        t.update(direction=f"{splitter}-split", splitter=splitter,
                 unsplit_editor="ZL" if splitter == "IT" else "IT", split_offset=k,
                 span_index=j, local_span=word, span_letters=len(word),
                 split_left=pieces[0], split_right=pieces[1],
                 left_flank=left, right_flank=right,
                 EVA_unsplit_count=len(unsplit), EVA_split_count=len(split))
        t["status"] = "pending" if (left or right) else "excluded_no_flank"
        targets.append(t)
    return targets


# ---------------------------------------------------------------- controls

def control_candidates(it, zl, sheets):
    """Per sheet: sorted list of (locus, tokens) where IT and ZL agree exactly."""
    by_sheet = defaultdict(list)
    for key in sorted(zl):
        page, kind, zl_payload = zl[key]
        if kind != "P" or key not in it:
            continue
        z, i = eva_tokens(zl_payload), eva_tokens(it[key][2])
        if z is not None and z == i:
            by_sheet[sheets[page][1]].append((key, z))
    return by_sheet


def control_hash(target, kind, candidate, index):
    text = f"{HASH_PREFIX}{target}/{kind}/{candidate}/{index}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def select_controls(targets, it, zl, sheets):
    """Pure EVA selection, made before any GC record is read.

    Returns one row per (eligible target, kind), including shortages.
    """
    candidates = control_candidates(it, zl, sheets)
    used = defaultdict(set)
    rows = []
    eligible = [t for t in targets if t["status"] == "pending" and t["sample"] == "primary"]
    for t in sorted(eligible, key=lambda t: t["locus"]):
        want_left, want_right = t["left_flank"] is not None, t["right_flank"] is not None
        for kind in KINDS:
            best = None
            pool = 0
            for locus, tokens in candidates[t["sheet"]]:
                if locus == t["locus"] or locus in used[t["sheet"]]:
                    continue
                n = len(tokens)
                width = 1 if kind == INTACT else 2
                for i in range(n - width + 1):
                    span = tokens[i:i + width]
                    if kind == INTACT and len(span[0]) < 2:
                        continue
                    if (i > 0) != want_left or (i + width < n) != want_right:
                        continue
                    pool += 1
                    letters = sum(map(len, span))
                    digest = control_hash(t["locus"], kind, locus, i)
                    rank = (abs(letters - t["span_letters"]), digest)
                    if best is None or rank < best[0]:
                        best = (rank, locus, i, tokens, span, letters, digest)
            row = {"target_locus": t["locus"], "target_direction": t["direction"],
                   "sheet": t["sheet"], "kind": kind,
                   "target_span_letters": t["span_letters"],
                   "flanks": ("L" if want_left else "-") + ("R" if want_right else "-"),
                   "eligible_positions": pool}
            if best is None:
                row["selection"] = "short"
                rows.append(row)
                continue
            (distance, digest), locus, i, tokens, span, letters, digest = best
            used[t["sheet"]].add(locus)
            width = len(span)
            if kind == INTACT:
                word = span[0]
                one, two = (word,), (word[:len(word) // 2], word[len(word) // 2:])
                counterfactual = ".".join(two)
            else:
                one, two = ("".join(span),), tuple(span)
                counterfactual = one[0]
            row.update(selection="selected", control_locus=locus,
                       control_page=zl[locus][0], token_index=i,
                       shared_reading=".".join(span), counterfactual=counterfactual,
                       span_letters=letters, letter_distance=distance, sha256=digest,
                       left_flank=tokens[i - 1] if i > 0 else None,
                       right_flank=tokens[i + width] if i + width < len(tokens) else None,
                       one_reading=one, two_reading=two,
                       expected_call="one" if kind == INTACT else "two",
                       EVA_payload=zl[locus][2])
            rows.append(row)
    return rows


# ---------------------------------------------------------------- driver

def frac(num, den):
    return f"{num}/{den}" if den else f"{num}/0"


def evidence_rows(record_type, record_id, sheet, evidence):
    out = []
    for role, rec, occurrences in evidence:
        share = frac(rec["pair_count"], rec["eva_total"])
        purity = frac(rec["pair_count"], rec["gc_total"])
        out.append((record_type, record_id, sheet, role, rec["eva"], rec["gc"],
                    "yes" if rec["usable"] else "no", rec["reason"], rec["pair_count"],
                    rec["eva_total"], rec["gc_total"], share, purity,
                    rec["pair_sheets"], rec["top_tied"], occurrences))
    return out


def run(data_dir, out_dir):
    data_dir, out_dir = Path(data_dir), Path(out_dir)
    ivtff = data_dir / "ivtff"
    with (data_dir / "index" / "boundary-cases.csv").open(newline="", encoding="utf-8") as f:
        cases = list(csv.DictReader(f))
    _, zl_pages, zl = build_indexes.read_edition(EDITION_FILES["ZL"], ivtff)
    _, _, it = build_indexes.read_edition(EDITION_FILES["IT"], ivtff)
    sheets = sheet_map(zl_pages)
    targets = locate_targets(cases, it, zl, sheets)
    # Controls are fixed here, before the GC file is opened.
    controls = select_controls(targets, it, zl, sheets)

    alphabet, _, gc = build_indexes.read_edition(EDITION_FILES["GC"], ivtff)
    if alphabet != "v101":
        raise ValueError(f"GC file alphabet is {alphabet!r}, expected v101")
    gc_lines = gc_line_numbers(ivtff / (EDITION_FILES["GC"] + ".txt"))
    rows = training_rows(it, zl, gc, sheets)
    dictionaries = {}

    def dictionary(sheet):
        if sheet not in dictionaries:
            dictionaries[sheet] = Dictionary(rows, sheet)
        return dictionaries[sheet]

    anchors = []
    for t in targets:
        t["GC_line"] = gc_lines.get(t["locus"], "")
        t["GC_payload"] = gc[t["locus"]][2] if t["locus"] in gc else ""
        t["gc_present"] = "yes" if t["locus"] in gc else "no"
        if t["status"] != "pending":
            continue
        judged, evidence = judge(gc[t["locus"]][2] if t["locus"] in gc else None,
                                 t["left_flank"], t["right_flank"], (t["local_span"],),
                                 (t["split_left"], t["split_right"]), dictionary(t["sheet"]))
        t.update(judged)
        if t["call"] == "one":
            t["call_agrees_with"] = t["unsplit_editor"]
        elif t["call"] == "two":
            t["call_agrees_with"] = t["splitter"]
        elif t["call"] == "neither":
            t["call_agrees_with"] = "neither"
        anchors += evidence_rows("target", t["locus"], t["sheet"], evidence)

    for c in controls:
        if c["selection"] != "selected":
            continue
        key = c["control_locus"]
        c["GC_line"] = gc_lines.get(key, "")
        c["GC_payload"] = gc[key][2] if key in gc else ""
        c["gc_present"] = "yes" if key in gc else "no"
        judged, evidence = judge(gc[key][2] if key in gc else None, c["left_flank"],
                                 c["right_flank"], c["one_reading"], c["two_reading"],
                                 dictionary(c["sheet"]))
        c.update(judged)
        c["recovered"] = "yes" if c["call"] == c["expected_call"] else "no"
        anchors += evidence_rows("control", f"{c['target_locus']}|{c['kind']}",
                                 c["sheet"], evidence)

    write(out_dir / "third-reader-targets.csv", TARGET_COLUMNS, targets)
    write(out_dir / "third-reader-controls.csv", CONTROL_COLUMNS, controls)
    with (out_dir / "third-reader-anchors.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(ANCHOR_COLUMNS)
        w.writerows(anchors)
    summary = summarize(targets, controls, rows, len(dictionaries))
    with (out_dir / "third-reader-summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(SUMMARY_COLUMNS)
        w.writerows(summary)
    return targets, controls, summary


TARGET_COLUMNS = (
    "ivtff_page", "locus", "sheet", "quire", "sample", "direction", "status",
    "offset_count", "IT_only_offsets", "ZL_only_offsets", "splitter", "unsplit_editor",
    "split_offset", "local_span", "span_letters", "split_left", "split_right",
    "left_flank", "right_flank", "EVA_unsplit_count", "EVA_split_count",
    "gc_present", "GC_line", "GC_payload", "gc_plain", "gc_token_count",
    "left_status", "left_anchor", "left_gc_index", "right_status", "right_anchor",
    "right_gc_index", "between_count", "between_groups", "call", "call_agrees_with",
    "identity_gc", "identity_support", "IT_payload", "ZL_payload")
CONTROL_COLUMNS = (
    "target_locus", "target_direction", "sheet", "kind", "selection", "flanks",
    "eligible_positions", "target_span_letters", "control_locus", "control_page",
    "token_index", "shared_reading", "counterfactual", "span_letters", "letter_distance",
    "sha256", "left_flank", "right_flank", "expected_call", "status", "gc_present", "GC_line",
    "GC_payload", "gc_plain", "gc_token_count", "left_status", "left_anchor",
    "left_gc_index", "right_status", "right_anchor", "right_gc_index", "between_count",
    "between_groups", "call", "recovered", "identity_gc", "identity_support", "EVA_payload")
ANCHOR_COLUMNS = (
    "record_type", "record_id", "held_out_sheet", "role", "EVA_form", "GC_form",
    "usable", "reason", "train_pair_count", "train_EVA_total", "train_GC_total",
    "EVA_share", "GC_purity", "train_pair_sheets", "top_GC_tied",
    "occurrences_in_GC_locus")
SUMMARY_COLUMNS = ("section", "sample", "group", "measure", "value")


def write(path, columns, records):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns)
        for r in records:
            # None only ever stands for a locus edge in place of a flank word.
            w.writerow([EDGE if r.get(c, "") is None else r.get(c, "") for c in columns])


TARGET_STAGES = (
    ("original", lambda t: True),
    ("single_offset", lambda t: t["offset_count"] == 1),
    ("flanked", lambda t: t["offset_count"] == 1 and t["status"] != "excluded_no_flank"),
    ("gc_present", lambda t: t.get("gc_present") == "yes" and t["offset_count"] == 1
     and t["status"] != "excluded_no_flank"),
    ("gc_plain", lambda t: t.get("gc_plain") == "yes"),
    ("anchored", lambda t: t.get("call", "") != ""),
    ("call_one", lambda t: t.get("call") == "one"),
    ("call_two", lambda t: t.get("call") == "two"),
    ("call_neither", lambda t: t.get("call") == "neither"),
    ("agrees_with_unsplit_editor", lambda t: t.get("call") == "one"),
    ("agrees_with_splitting_editor", lambda t: t.get("call") == "two"),
    ("identity_matched", lambda t: t.get("identity_support") == "yes"),
    ("identity_matched_one", lambda t: t.get("identity_support") == "yes" and t["call"] == "one"),
    ("identity_matched_two", lambda t: t.get("identity_support") == "yes" and t["call"] == "two"),
)


def summarize(targets, controls, rows, n_dictionaries):
    out = [("inputs", "all", "training", "aligned_token_pairs", len(rows)),
           ("inputs", "all", "training", "training_loci", len({r[1] for r in rows})),
           ("inputs", "all", "training", "training_sheets", len({r[0] for r in rows})),
           ("inputs", "all", "training", "held_out_dictionaries_fitted", n_dictionaries)]
    directions = sorted({t["direction"] for t in targets})
    for sample in ("primary", "development", "all"):
        pool = [t for t in targets if sample == "all" or t["sample"] == sample]
        for group in ("all", *directions):
            sub = [t for t in pool if group == "all" or t["direction"] == group]
            for name, test in TARGET_STAGES:
                out.append(("targets", sample, group, name, sum(1 for t in sub if test(t))))
            for status, n in sorted(Counter(t["status"] for t in sub).items()):
                out.append(("targets", sample, group, "status:" + status, n))

    verdict = {}
    for kind in KINDS:
        sub = [c for c in controls if c["kind"] == kind]
        sel = [c for c in sub if c["selection"] == "selected"]
        called = [c for c in sel if c.get("call") in ("one", "two")]
        match = [c for c in called if c["recovered"] == "yes"]
        sheets_called = len({c["sheet"] for c in called})
        passed = (len(sel) >= CAL_MIN_SELECTED and len(called) >= CAL_MIN_CALLED
                  and sheets_called >= CAL_MIN_CALLED_SHEETS
                  and CAL_DEN * len(match) >= CAL_NUM * len(called) and called != [])
        verdict[kind] = passed
        for group in ("all", *sorted({c["target_direction"] for c in sub})):
            g = [c for c in sub if group == "all" or c["target_direction"] == group]
            gs = [c for c in g if c["selection"] == "selected"]
            gc_called = [c for c in gs if c.get("call") in ("one", "two")]
            values = (
                ("eligible_targets", len(g)),
                ("selected", len(gs)),
                ("short", len(g) - len(gs)),
                ("gc_present", sum(1 for c in gs if c.get("gc_present") == "yes")),
                ("gc_plain", sum(1 for c in gs if c.get("gc_plain") == "yes")),
                ("anchored", sum(1 for c in gs if c.get("call", "") != "")),
                ("call_one", sum(1 for c in gs if c.get("call") == "one")),
                ("call_two", sum(1 for c in gs if c.get("call") == "two")),
                ("call_neither", sum(1 for c in gs if c.get("call") == "neither")),
                ("one_or_two_calls", len(gc_called)),
                ("one_or_two_call_sheets", len({c["sheet"] for c in gc_called})),
                ("calls_matching_class", sum(1 for c in gc_called if c["recovered"] == "yes")),
                ("accuracy_over_calls", frac(sum(1 for c in gc_called if c["recovered"] == "yes"),
                                             len(gc_called))),
                ("recovered_over_all_selected",
                 frac(sum(1 for c in gs if c.get("recovered") == "yes"), len(gs))),
                ("identity_matched", sum(1 for c in gs if c.get("identity_support") == "yes")),
            )
            for measure, value in values:
                out.append(("controls", "primary", f"{kind}|{group}", measure, value))
            for status, n in sorted(Counter(c.get("status", "short") or "short"
                                            for c in g).items()):
                out.append(("controls", "primary", f"{kind}|{group}", "status:" + status, n))
        out.append(("calibration", "primary", kind, "pass", "yes" if passed else "no"))
    both = all(verdict.values())
    out.append(("calibration", "primary", "both_classes", "pass", "yes" if both else "no"))
    out.append(("calibration", "primary", "both_classes", "outcome",
                "count-based corroboration may be proposed (no annotation written)" if both
                else "calibration failed: target counts are diagnostic only; nothing promoted"))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", default=str(ROOT / "data"))
    parser.add_argument("--out", default=None, help="default: <data>/index")
    args = parser.parse_args(argv)
    out = Path(args.out) if args.out else Path(args.data) / "index"
    out.mkdir(parents=True, exist_ok=True)
    run(args.data, out)


if __name__ == "__main__":
    main()
