#!/usr/bin/env python3
"""Select hidden-split target, positive-control and negative-control locations.

Implements only the location-selection part of HIDDEN-SPLIT.md. No image pixels
are read or scored, and no darkness or hidden cut position is used for ranking.

Inputs (all frozen, offline): the IVTFF snapshots (ZL3b-n, IT2a-n), the
boundary-case index, pages.csv, the pinned viewer word records, and the fixed
Yale registration. The supplied modules are imported for their helpers only;
none of their ``main()`` functions is called, so no supplied file is rewritten.

Outputs:
  hidden-split-offsets.csv  one row per reverse-direction (ZL_only) offset,
                            including every excluded offset and its reason.
  hidden-split-sites.csv    one row per selected unique trial location.

Conventions (fixed in code, documented here):
  * Viewer coordinates are the 636 x 900 viewer frame of the word records.
    The frame size is taken from the registration (``view_wh``) and the PDF
    photograph size from ``pdf_wh``; ``view_to_pdf`` is the fixed affine.
  * Outer (padded) crop = unpadded box grown symmetrically by 15% of its width
    on each horizontal side and 15% of its height on each vertical side.
    All four corners of both the unpadded box and the padded crop must lie in
    [0, W] x [0, H] of the viewer frame AND, after the affine, of the PDF frame.
  * Local checkpoints: ``gap_register.local_support`` at a box centre must be
    >= ``gap_register.MIN_LOCAL``. Positive controls require this at both
    component centres and at the union centre.
  * reference_pct (positive controls only) = centre of the gap between the
    left component's right edge and the right component's left edge, as a
    percentage of the unpadded union box width (the 0-100 ruler span),
    rounded half-even to 2 decimals by Python's ``round``. Targets and
    negatives have an empty reference; no offset-derived position is written.
  * Ranking key per target: (|EVA length difference|,
    |log aspect difference| rounded to 9 decimals, sha256 of page+indices).
  * Allocation: one used-index set per page across both classes, seeded with
    every located target word index on the page (selected or not). Targets are
    served round-robin in order of first viewer index; within round r the
    class order is positive-then-negative for even r and negative-then-positive
    for odd r. Up to three of each class per target.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_indexes import DATA, EDITIONS, LOCUS, plain_payload, read_edition  # noqa: E402
from gap_join import find_runs, letters_and_dots, pair_problem, read_runtime, strip_paragraph_tags  # noqa: E402
from gap_register import MIN_LOCAL, local_support  # noqa: E402

from gap_packet import DEVELOPMENT_QUIRE

DEVELOPMENT_QUIRES = frozenset({int(DEVELOPMENT_QUIRE)})
PAD_FRACTION = 0.15
MAX_PER_CLASS = 3
ASPECT_DECIMALS = 9
REFERENCE_DECIMALS = 2
ID_PREFIX = "hs-"
DIRECTION = "ZL_only"

SITE_FIELDS = (
    "site_id", "kind", "page", "canvas_oid", "quire", "bifolium", "locus",
    "viewer_indices", "left", "top", "width", "height", "reference_pct",
    "matched_target_id", "eva_length",
)
OFFSET_FIELDS = (
    "page", "locus", "offset", "direction", "canvas_oid", "quire", "bifolium",
    "registration_status", "status", "target_id", "target_viewer_index",
    "offsets_in_word", "positive_selected", "negative_selected",
    "positive_shortage", "negative_shortage",
)


# --------------------------------------------------------------------------- geometry

@dataclass(frozen=True)
class Box:
    left: float
    top: float
    width: float
    height: float

    @property
    def right(self):
        return self.left + self.width

    @property
    def bottom(self):
        return self.top + self.height

    @property
    def center(self):
        return (self.left + self.width / 2, self.top + self.height / 2)

    def corners(self):
        return ((self.left, self.top), (self.right, self.top),
                (self.left, self.bottom), (self.right, self.bottom))

    def padded(self, fraction=PAD_FRACTION):
        dx, dy = fraction * self.width, fraction * self.height
        return Box(self.left - dx, self.top - dy, self.width + 2 * dx, self.height + 2 * dy)

    def intersects(self, other):
        return (min(self.right, other.right) > max(self.left, other.left)
                and min(self.bottom, other.bottom) > max(self.top, other.top))


def word_box(word):
    return Box(float(word.x), float(word.y), float(word.w), float(word.h))


def union(boxes):
    left = min(b.left for b in boxes)
    top = min(b.top for b in boxes)
    return Box(left, top, max(b.right for b in boxes) - left, max(b.bottom for b in boxes) - top)


def inside(points, width, height):
    return all(0 <= x <= width and 0 <= y <= height for x, y in points)


def to_pdf(matrix, point):
    x, y = point
    return (matrix[0][0] * x + matrix[0][1] * y + matrix[0][2],
            matrix[1][0] * x + matrix[1][1] * y + matrix[1][2])


def spatial_problem(components, registration):
    """Shared gate for targets, positives (2 components) and negatives (1).

    Returns "" when every check passes, otherwise the first failing reason.
    """
    boxes = list(components)
    if any(not (b.width > 0 and b.height > 0) for b in boxes):
        return "nonpositive_geometry"
    whole = union(boxes)
    view_w, view_h = registration["view_wh"]
    pdf_w, pdf_h = registration["pdf_wh"]
    matrix = registration["view_to_pdf"]
    for label, box in (("box", whole), ("crop", whole.padded())):
        if not inside(box.corners(), view_w, view_h):
            return f"{label}_outside_viewer_frame"
        if not inside([to_pdf(matrix, c) for c in box.corners()], pdf_w, pdf_h):
            return f"{label}_outside_pdf_frame"
    centers = [whole.center] + ([b.center for b in boxes] if len(boxes) > 1 else [])
    if any(local_support(registration, c) < MIN_LOCAL for c in centers):
        return "insufficient_local_checkpoints"
    return ""


# --------------------------------------------------------------------------- ids and ranking

def digest(*parts):
    return hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()


def site_id(page, indices):
    return ID_PREFIX + digest("hidden-split-site-v1", page, ";".join(map(str, indices)))[:16]


def log_aspect(box):
    return math.log(box.width / box.height)


def rank_key(target, candidate):
    return (abs(candidate.eva_length - target.eva_length),
            round(abs(log_aspect(candidate.box) - log_aspect(target.box)), ASPECT_DECIMALS),
            digest("rank", candidate.page, ";".join(map(str, candidate.indices))))


# --------------------------------------------------------------------------- data records

@dataclass
class Site:
    kind: str
    page: str
    locus: str
    indices: tuple
    box: Box
    eva_length: int
    reference_pct: Optional[float] = None
    matched_target_id: str = ""

    @property
    def id(self):
        return site_id(self.page, self.indices)


@dataclass
class OffsetRow:
    page: str
    locus: str
    offset: int
    status: str = ""
    viewer_index: Optional[int] = None
    word_box: Optional[Box] = None
    word_text: str = ""
    target_id: str = ""
    offsets_in_word: str = ""
    positive_selected: Optional[int] = None
    negative_selected: Optional[int] = None


@dataclass
class PageContext:
    page: str
    quire: int
    bifolium: str
    canvas_oid: str
    registration: dict
    words: list = field(default_factory=list)
    runtime_status: str = ""


# --------------------------------------------------------------------------- targets

def locate_targets(page_ctx, records):
    """Return OffsetRow per ZL_only offset of one page, assigning first failing reason."""
    rows = []
    for record in records:
        cell = record["ZL_only_after_letter_offsets"]
        for value in (cell.split(";") if cell else []):
            rows.append((record, OffsetRow(record["ivtff_page"], record["locus"], int(value))))
    reg = page_ctx.registration
    for record, row in rows:
        if page_ctx.quire in DEVELOPMENT_QUIRES:
            row.status = "development_quire"
            continue
        if ";" in page_ctx.canvas_oid:
            row.status = "ambiguous_exposure"
            continue
        if reg.get("status") != "ok":
            row.status = "registration_" + str(reg.get("status", "missing"))
            continue
        if page_ctx.runtime_status:
            row.status = page_ctx.runtime_status
            continue
        same_line = {(strip_paragraph_tags(r["IT_payload"]), strip_paragraph_tags(r["ZL_payload"]))
                     for r in records if r["locus"] == row.locus}
        if len(same_line) != 1:
            row.status = "conflicting_line_records"
            continue
        it_payload, zl_payload = next(iter(same_line))
        it_letters, it_dots = letters_and_dots(it_payload)
        zl_letters, zl_dots = letters_and_dots(zl_payload)
        if not it_letters or any(not "a" <= c <= "z" for c in it_letters + zl_letters):
            row.status = "unsupported_payload"
            continue
        if it_letters != zl_letters:
            row.status = "letter_sequence_mismatch"
            continue
        if not 0 < row.offset < len(it_letters) or row.offset not in zl_dots - it_dots:
            row.status = "offset_not_reverse_disputed"
            continue
        runs = find_runs(it_letters, page_ctx.words)
        if not runs:
            row.status = "line_not_found"
            continue
        if len(runs) != 1:
            row.status = "ambiguous_line_match"
            continue
        start, stop = runs[0]
        consumed = 0
        enclosing = None
        for index in range(start, stop):
            length = len(page_ctx.words[index].text)
            if consumed < row.offset < consumed + length:
                enclosing = index
            consumed += length
        if enclosing is None:
            row.status = "offset_on_viewer_boundary"
            continue
        word = page_ctx.words[enclosing]
        row.viewer_index = enclosing
        row.word_box = word_box(word)
        row.word_text = word.text
        problem = spatial_problem([row.word_box], reg)
        row.status = problem or "ok"
    return [row for _, row in rows]


# --------------------------------------------------------------------------- controls

def agreeing_lines(page, zl_loci, it_loci):
    """Plain P loci on a page where both editions agree exactly, as token lists."""
    lines = []
    for key in sorted(zl_loci.keys() & it_loci.keys()):
        z_page, z_kind, z_body = zl_loci[key]
        i_page, i_kind, i_body = it_loci[key]
        if z_page != page or i_page != page or z_kind != "P" or i_kind != "P":
            continue
        z_text, i_text = plain_payload(z_body), plain_payload(i_body)
        if z_text is None or i_text is None or z_text != i_text:
            continue
        lines.append((key, z_text.split(".")))
    return lines


def whole_token_runs(tokens, words):
    """Start indices where the token list equals consecutive viewer word texts."""
    n = len(tokens)
    return [s for s in range(len(words) - n + 1)
            if all(words[s + k].text == tokens[k] for k in range(n))]


def control_candidates(page_ctx, lines, excluded_indices, target_boxes):
    """Return (positives, negatives, rejection Counter)."""
    words = page_ctx.words
    reasons = Counter()
    matched = []
    for locus, tokens in lines:
        starts = whole_token_runs(tokens, words)
        letter_runs = find_runs("".join(tokens), words)
        if len(starts) != 1:
            reasons["line_" + ("not_found" if not starts else "ambiguous")] += 1
            continue
        if len(letter_runs) != 1:
            reasons["line_ambiguous_letter_run"] += 1
            continue
        matched.append((locus, tokens, starts[0]))
    claims = Counter(i for _, tokens, s in matched for i in range(s, s + len(tokens)))
    positives, negatives = [], []
    for locus, tokens, start in matched:
        if any(claims[i] > 1 for i in range(start, start + len(tokens))):
            reasons["line_index_claimed_twice"] += 1
            continue
        stop = start + len(tokens)
        singles = [((i,), "negative") for i in range(start, stop)]
        pairs = [((i, i + 1), "positive") for i in range(start, stop - 1)]
        for indices, kind in singles + pairs:
            components = [word_box(words[i]) for i in indices]
            if set(indices) & excluded_indices:
                reasons[f"{kind}:target_word_index"] += 1
                continue
            if kind == "positive":
                problem = pair_problem(words[indices[0]], words[indices[1]])
                if problem:
                    reasons[f"{kind}:{problem}"] += 1
                    continue
            problem = spatial_problem(components, page_ctx.registration)
            if problem:
                reasons[f"{kind}:{problem}"] += 1
                continue
            whole = union(components)
            if any(whole.intersects(t) or any(c.intersects(t) for c in components) for t in target_boxes):
                reasons[f"{kind}:overlaps_target_box"] += 1
                continue
            reference = None
            if kind == "positive":
                gap_center = (components[0].right + components[1].left) / 2
                reference = round(100 * (gap_center - whole.left) / whole.width, REFERENCE_DECIMALS)
            site = Site(kind, page_ctx.page, locus, indices, whole,
                        sum(len(words[i].text) for i in indices), reference)
            (positives if kind == "positive" else negatives).append(site)
    return positives, negatives, reasons


def allocate(targets, positives, negatives, used):
    """Round-robin allocation; returns list of (target, control) and mutates used."""
    pools = {"positive": list(positives), "negative": list(negatives)}
    chosen = []
    counts = {t.id: Counter() for t in targets}
    for round_number in range(MAX_PER_CLASS):
        order = ("positive", "negative") if round_number % 2 == 0 else ("negative", "positive")
        for target in targets:
            for kind in order:
                available = [c for c in pools[kind] if not set(c.indices) & used]
                if not available:
                    continue
                best = min(available, key=lambda c: rank_key(target, c))
                used.update(best.indices)
                pools[kind].remove(best)
                best.matched_target_id = target.id
                counts[target.id][kind] += 1
                chosen.append(best)
    return chosen, counts


# --------------------------------------------------------------------------- driver

def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def select(cases_path, pages_path, registration_path, boxes_dir, ivtff_dir):
    cases = [r for r in read_csv(cases_path) if r["ZL_only_after_letter_offsets"]]
    pages = {r["ivtff_page"]: r for r in read_csv(pages_path)}
    registration = json.loads(registration_path.read_text(encoding="utf-8"))
    zl = read_edition(EDITIONS['ZL'], ivtff_dir)
    it = read_edition(EDITIONS['IT'], ivtff_dir)

    by_page = defaultdict(list)
    for record in cases:
        by_page[record["ivtff_page"]].append(record)

    offset_rows, sites, diagnostics = [], [], {}
    for page in sorted(by_page, key=page_sort_key):
        meta = pages[page]
        reg = registration.get(page, {"status": "missing"})
        ctx = PageContext(page, int(meta["quire"]), meta["bifolium_in_quire"],
                          meta["candidate_image_oids"], reg)
        try:
            ctx.words = read_runtime(boxes_dir / f"{page}.js")
        except FileNotFoundError:
            ctx.runtime_status = "runtime_missing"
        except (OSError, ValueError):
            ctx.runtime_status = "invalid_runtime"
        records = sorted(by_page[page], key=lambda r: locus_sort_key(r["locus"]))
        rows = locate_targets(ctx, records)

        targets = {}
        for row in rows:
            if row.status != "ok":
                continue
            if row.viewer_index not in targets:
                targets[row.viewer_index] = Site("target", page, row.locus, (row.viewer_index,),
                                                 row.word_box, len(row.word_text))
        for row in rows:
            if row.status == "ok":
                row.target_id = targets[row.viewer_index].id
                row.offsets_in_word = ";".join(str(r.offset) for r in rows
                                               if r.status == "ok" and r.viewer_index == row.viewer_index)
        ordered = [targets[i] for i in sorted(targets)]
        if ordered:
            located = {r.viewer_index for r in rows if r.viewer_index is not None}
            target_boxes = [r.word_box for r in rows if r.word_box is not None]
            lines = agreeing_lines(page, zl[2], it[2])
            positives, negatives, reasons = control_candidates(ctx, lines, located, target_boxes)
            chosen, counts = allocate(ordered, positives, negatives, set(located))
            for row in rows:
                if row.target_id:
                    row.positive_selected = counts[row.target_id]["positive"]
                    row.negative_selected = counts[row.target_id]["negative"]
            sites.extend(ordered)
            sites.extend(chosen)
            diagnostics[page] = {"agreeing_lines": len(lines), "positive_pool": len(positives),
                                 "negative_pool": len(negatives), "rejections": dict(sorted(reasons.items()))}
        offset_rows.extend((ctx, row) for row in rows)
    return offset_rows, sites, diagnostics


def page_sort_key(page):
    match = re.fullmatch(r"f([0-9]+)([rv])([0-9]*)", page)
    return (int(match[1]), match[2], int(match[3] or 0)) if match else (10**9, page, 0)


def locus_sort_key(locus):
    match = LOCUS.fullmatch(locus)
    return (int(match[2]) if match else 0, locus)


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return repr(round(value, 6)) if value != int(value) else str(int(value))
    return str(value)


def write_outputs(out_dir, offset_rows, sites, pages_meta):
    out_dir.mkdir(parents=True, exist_ok=True)
    site_rows = []
    for site in sorted(sites, key=lambda s: (page_sort_key(s.page), s.indices, s.kind)):
        meta = pages_meta[site.page]
        site_rows.append({
            "site_id": site.id, "kind": site.kind, "page": site.page,
            "canvas_oid": meta.canvas_oid, "quire": meta.quire, "bifolium": meta.bifolium,
            "locus": site.locus, "viewer_indices": ";".join(map(str, site.indices)),
            "left": fmt(site.box.left), "top": fmt(site.box.top),
            "width": fmt(site.box.width), "height": fmt(site.box.height),
            "reference_pct": f"{site.reference_pct:.{REFERENCE_DECIMALS}f}" if site.kind == "positive" else "",
            "matched_target_id": site.matched_target_id, "eva_length": site.eva_length,
        })
    rows = []
    for ctx, row in offset_rows:
        selected = row.status == "ok"
        rows.append({
            "page": row.page, "locus": row.locus, "offset": row.offset, "direction": DIRECTION,
            "canvas_oid": ctx.canvas_oid, "quire": ctx.quire, "bifolium": ctx.bifolium,
            "registration_status": ctx.registration.get("status", "missing"), "status": row.status,
            "target_id": row.target_id, "target_viewer_index": fmt(row.viewer_index),
            "offsets_in_word": row.offsets_in_word,
            "positive_selected": fmt(row.positive_selected), "negative_selected": fmt(row.negative_selected),
            "positive_shortage": fmt(MAX_PER_CLASS - row.positive_selected) if selected else "",
            "negative_shortage": fmt(MAX_PER_CLASS - row.negative_selected) if selected else "",
        })
    for name, fields_, data in (("hidden-split-sites.csv", SITE_FIELDS, site_rows),
                                ("hidden-split-offsets.csv", OFFSET_FIELDS, rows)):
        with (out_dir / name).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields_, lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    return rows, site_rows


def summarize(offset_rows, site_rows, diagnostics):
    status = Counter(r["status"] for r in offset_rows)
    kinds = Counter(r["kind"] for r in site_rows)
    lines = [f"offsets: {len(offset_rows)}; " + ", ".join(f"{k}={v}" for k, v in sorted(status.items())),
             "sites: " + ", ".join(f"{k}={kinds[k]}" for k in ("target", "positive", "negative"))]
    for kind in ("positive", "negative"):
        rows = [r for r in site_rows if r["kind"] == kind]
        sheets = {(r["quire"], r["bifolium"]) for r in rows}
        widths = sorted(float(r["width"]) for r in rows)
        median = widths[len(widths) // 2] if widths else float("nan")
        lines.append(f"{kind}: n={len(rows)} sheets={len(sheets)} median_width={median:.1f} "
                     f"width_range={widths[0] if widths else '-'}..{widths[-1] if widths else '-'}")
    ok = [r for r in offset_rows if r["status"] == "ok"]
    words = {r["target_id"]: r for r in ok}
    lines.append("target words: %d; positive shortage total=%d; negative shortage total=%d" % (
        len(words), sum(int(r["positive_shortage"]) for r in words.values()),
        sum(int(r["negative_shortage"]) for r in words.values())))
    for page, info in diagnostics.items():
        lines.append(f"  {page}: {json.dumps(info, sort_keys=True)}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--cases", type=Path, default=DATA / "index/boundary-cases.csv")
    parser.add_argument("--pages", type=Path, default=DATA / "index/pages.csv")
    parser.add_argument("--registration", type=Path, default=DATA / "gap-study/registration.json")
    parser.add_argument("--boxes-dir", type=Path, default=DATA / "gap-study/boxes")
    parser.add_argument("--ivtff-dir", type=Path, default=DATA / "ivtff")
    parser.add_argument("--out-dir", type=Path, default=DATA / "index")
    args = parser.parse_args(argv)
    offset_rows, sites, diagnostics = select(args.cases, args.pages, args.registration,
                                             args.boxes_dir, args.ivtff_dir)
    meta = {ctx.page: ctx for ctx, _ in offset_rows}
    rows, site_rows = write_outputs(args.out_dir, offset_rows, sites, meta)
    print(summarize(rows, site_rows, diagnostics))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
