#!/usr/bin/env python3
"""Select dain/daiin/chedy examples and extract 64 x 32 Yale rasters (MINIM-PROTOCOL.md).

Implements only population, geometry and raster extraction. Nothing here reduces
tiles to features, builds folds or scores a predictor.

Inputs (offline, read-only): data/ivtff/{ZL3b-n,IT2a-n}.txt, data/index/pages.csv,
data/index/canvases.csv, data/gap-study/boxes/*.js (public runtime words),
data/gap-study/{registration,atlas-registration-extra}.json (established
viewer-to-PDF transforms), data/atlas/words.csv.gz (the original atlas's
accepted boxes) and data/yale/ms408-facsimile.pdf (Yale photographs).

Outputs: data/index/minim-tokens.csv, data/index/minim-selection.csv and
data/minim/tiles/<id>.png for kept rows only.

Funnel, one terminal status per candidate row (first failing gate wins):
  1. population   a token exactly equal to dain, daiin or chedy in an IT or ZL
                  locus (paragraph tags <%> <$> removed, split on the literal '.'
                  only, so labels fused to ',' '<->' '[..:..]' markup are not
                  recognized) on a page of the three frozen groups. The k-th label
                  token of IT and of ZL in a locus form one row (see label_pairs).
  2. edition      locus present in both editions, P type in both, plain payload
                  in both, identical payloads.
  3. runtime      whole token list equals consecutive runtime word texts exactly
                  once on the page (full runtime list, not only accepted boxes).
  4. claims       a viewer index claimed by two matched loci (any agreeing P locus
                  on the page, with or without a label) drops both loci.
  5. atlas        atlas row for (page, viewer_index) is 'accepted' and agrees
                  with the runtime record (text and raw box); registration ok.
  6. geometry     unpadded box corners inside the viewer frame and, after the
                  registered affine, inside [0, W-1] x [0, H-1] of the PDF photo.
  7. raster       64 x 32 cv2.remap (bilinear) at output-cell centres; no clamping.
  8. duplicates   same physical site (canvas + exact native polygon) or identical
                  raster bytes across rows: every member is dropped.
  9. cap          per group/label/physical sheet (quire, bifolium) keep the first
                  ten by sha256(f"minim-shot-v1/{page}/{viewer_index}").
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from build_indexes import EDITIONS, LOCUS, plain_payload, read_edition  # noqa: E402
from gap_join import read_runtime  # noqa: E402
from gap_register import MIN_LOCAL, local_support  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LABELS = ("dain", "daiin", "chedy")
GROUPS = {  # (illustration, currier, davis_hand) from the page index
    "herbal_A1": ("H", "A", "1"),
    "bathing_B2": ("B", "B", "2"),
    "starred_B3": ("S", "B", "3"),
}
TILE_W, TILE_H = 64, 32
CAP = 10
SHOT_KEY = "minim-shot-v1"
RARE_FORM = re.compile(r"da(i*)n")

STAGES = (
    ("edition", ("locus_missing_in_IT", "locus_missing_in_ZL", "not_paragraph_locus",
                 "not_plain_payload", "editions_disagree")),
    ("runtime", ("runtime_missing", "invalid_runtime", "sequence_not_found", "sequence_ambiguous")),
    ("claims", ("index_claimed_by_multiple_loci",)),
    ("atlas", ("atlas_row_missing", "atlas_runtime_mismatch", "canvas_mismatch",
               "registration_failed", "insufficient_local_support", "nonpositive_area",
               "atlas_not_accepted")),
    ("geometry", ("box_outside_viewer_frame", "box_outside_pdf_frame")),
    ("duplicates", ("duplicate_physical_site", "duplicate_pixels")),
    ("cap", ("over_cap",)),
)

TOKEN_FIELDS = (
    "id", "status", "group", "label", "quire", "bifolium", "sheet", "page", "locus",
    "token_index", "IT_index", "ZL_index", "locator", "IT_token", "ZL_token", "viewer_index", "canvas_oid",
    "view_x", "view_y", "width", "height", "local_checkpoints",
    "native_x0", "native_y0", "native_x1", "native_y1",
    "native_x2", "native_y2", "native_x3", "native_y3",
    "order_key", "pixel_sha256", "tile_sha256", "detail",
)
SELECTION_FIELDS = ("section", "order", "group", "label", "stage", "reason",
                    "n_before", "count", "n_after", "detail")


# --------------------------------------------------------------------------- small helpers

def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def order_key(page: str, viewer_index: int) -> str:
    return sha256_hex(f"{SHOT_KEY}/{page}/{viewer_index}".encode("utf-8"))


def tile_id(page: str, viewer_index: int) -> str:
    return "m-" + order_key(page, viewer_index)[:16]


def page_sort_key(page):
    match = re.fullmatch(r"f([0-9]+)([rv])([0-9]*)", page)
    return (int(match[1]), match[2], int(match[3] or 0)) if match else (10**9, page, 0)


def locus_sort_key(locus):
    match = LOCUS.fullmatch(locus)
    return (int(match[2]) if match else 0, locus)


def tokens_of(body):
    """Exact tokens of a payload: tags removed, split on literal dots (no other cleaning)."""
    return body.replace("<%>", "").replace("<$>", "").split(".")


def group_of(page_row):
    tags = (page_row["illustration"], page_row["currier"], page_row["davis_hand"])
    for name, wanted in GROUPS.items():
        if tags == wanted:
            return name
    return None


def whole_token_runs(tokens, texts):
    n = len(tokens)
    return [s for s in range(len(texts) - n + 1) if texts[s:s + n] == tokens]


def edition_problem(key, zl_loci, it_loci):
    """First failing exact-plain-agreement reason for a locus key, or ''."""
    if key not in it_loci:
        return "locus_missing_in_IT"
    if key not in zl_loci:
        return "locus_missing_in_ZL"
    if zl_loci[key][1] != "P" or it_loci[key][1] != "P":
        return "not_paragraph_locus"
    z, i = plain_payload(zl_loci[key][2]), plain_payload(it_loci[key][2])
    if z is None or i is None:
        return "not_plain_payload"
    if z != i:
        return "editions_disagree"
    return ""


# --------------------------------------------------------------------------- geometry and raster

def box_corners(x, y, w, h):
    return ((x, y), (x + w, y), (x + w, y + h), (x, y + h))  # TL, TR, BR, BL (atlas order)


def to_pdf(matrix, points):
    a = np.asarray(matrix, dtype=np.float64)
    p = np.asarray(points, dtype=np.float64)
    return p @ a[:, :2].T + a[:, 2]


def geometry_problem(box, view_wh, matrix, photo_wh):
    """'' if the unpadded box lies inside both frames; never clamps."""
    x, y, w, h = box
    if not (w > 0 and h > 0):
        return "box_outside_viewer_frame"
    corners = box_corners(x, y, w, h)
    vw, vh = view_wh
    if not all(0 <= cx <= vw and 0 <= cy <= vh for cx, cy in corners):
        return "box_outside_viewer_frame"
    pw, ph = photo_wh
    pdf = to_pdf(matrix, corners)
    if not (np.all(pdf[:, 0] >= 0) and np.all(pdf[:, 0] <= pw - 1)
            and np.all(pdf[:, 1] >= 0) and np.all(pdf[:, 1] <= ph - 1)):
        return "box_outside_pdf_frame"
    return ""


def sample_maps(box, matrix):
    """PDF-pixel sample coordinates of the 64 x 32 output-cell centres of a viewer box."""
    x, y, w, h = box
    jj, ii = np.meshgrid(np.arange(TILE_W, dtype=np.float64), np.arange(TILE_H, dtype=np.float64))
    u = x + (jj + 0.5) * (w / TILE_W)
    v = y + (ii + 0.5) * (h / TILE_H)
    a = np.asarray(matrix, dtype=np.float64)
    px = a[0, 0] * u + a[0, 1] * v + a[0, 2]
    py = a[1, 0] * u + a[1, 1] * v + a[1, 2]
    return px.astype(np.float32), py.astype(np.float32)


def extract_tile(photo, box, matrix):
    """Bilinear cv2.remap of the registered unpadded box; raises if any sample is out of frame."""
    px, py = sample_maps(box, matrix)
    h, w = photo.shape[:2]
    if px.min() < 0 or py.min() < 0 or px.max() > w - 1 or py.max() > h - 1:
        raise ValueError("sample outside photograph")
    tile = cv2.remap(photo, px, py, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if tile.shape != (TILE_H, TILE_W):
        raise ValueError(f"unexpected tile shape {tile.shape}")
    return tile


def png_bytes(tile):
    buffer = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(tile, dtype=np.uint8), mode="L").save(buffer, format="PNG")
    return buffer.getvalue()


# --------------------------------------------------------------------------- population

def label_pairs(it_tokens, zl_tokens):
    """One (IT index, ZL index) pair per written occurrence of a class label in a locus.

    The editions may tokenize a locus differently (e.g. ZL ',' uncertain spaces), so
    positions are not comparable. The k-th class-label token of IT is paired with the
    k-th class-label token of ZL; surplus tokens of either edition get their own row
    (None on the other side). In agreeing loci this reduces to identical indices.
    """
    it_pos = [i for i, t in enumerate(it_tokens) if t in LABELS]
    zl_pos = [i for i, t in enumerate(zl_tokens) if t in LABELS]
    n = max(len(it_pos), len(zl_pos))
    return [(it_pos[k] if k < len(it_pos) else None, zl_pos[k] if k < len(zl_pos) else None) for k in range(n)]


def candidate_rows(page, meta, group, zl_loci, it_loci, runtime, runtime_status):
    """Rows for one page through the edition, runtime and claim gates."""
    keys = sorted({k for k, v in zl_loci.items() if v[0] == page} | {k for k, v in it_loci.items() if v[0] == page},
                  key=locus_sort_key)
    texts = [w.text for w in runtime]
    rows, matched = [], {}
    for key in keys:
        it_tokens = tokens_of(it_loci[key][2]) if key in it_loci else []
        zl_tokens = tokens_of(zl_loci[key][2]) if key in zl_loci else []
        problem = edition_problem(key, zl_loci, it_loci)
        agreed = not problem
        start = None
        # Every agreeing P locus (with or without a label) is matched, so that claims are complete.
        if agreed:
            if runtime_status:
                problem = runtime_status
            else:
                runs = whole_token_runs(it_tokens, texts)
                if not runs:
                    problem = "sequence_not_found"
                elif len(runs) > 1:
                    problem = "sequence_ambiguous"
                else:
                    start = runs[0]
                    matched[key] = range(start, start + len(it_tokens))
        for it_i, zl_i in label_pairs(it_tokens, zl_tokens):
            it_t = it_tokens[it_i] if it_i is not None else ""
            zl_t = zl_tokens[zl_i] if zl_i is not None else ""
            if agreed:
                locator = f"{key}#{it_i}"
            else:
                locator = f"{key}#IT{'-' if it_i is None else it_i}/ZL{'-' if zl_i is None else zl_i}"
            rows.append({
                "status": problem, "group": group, "label": it_t if agreed else "",
                "quire": meta["quire"], "bifolium": meta["bifolium_in_quire"],
                "sheet": f"q{meta['quire']}b{meta['bifolium_in_quire']}", "page": page, "locus": key,
                "token_index": it_i if it_i is not None else zl_i, "IT_index": it_i, "ZL_index": zl_i,
                "locator": locator, "IT_token": it_t, "ZL_token": zl_t,
                "viewer_index": start + it_i if start is not None else None,
            })
    claims = Counter(i for span in matched.values() for i in span)
    doubled = {key for key, span in matched.items() if any(claims[i] > 1 for i in span)}
    for row in rows:
        if not row["status"] and row["locus"] in doubled:
            row["status"] = "index_claimed_by_multiple_loci"
            others = sorted(k for k in doubled if k != row["locus"]
                            and set(matched[k]) & set(matched[row["locus"]]))
            row["detail"] = "shared with " + ";".join(others)
    return rows


def atlas_problem(row, atlas_row, word, reg):
    if atlas_row is None:
        return "atlas_row_missing", ""
    raw = json.loads(atlas_row["raw_box"])
    box = [float(v) for v in raw[1:]]
    if (atlas_row["text"] != word.text or box != [word.x, word.y, word.w, word.h]
            or [float(atlas_row[k]) for k in ("view_x", "view_y", "view_width", "view_height")] != box):
        return "atlas_runtime_mismatch", ""
    status = atlas_row["status"]
    if status == "registration_failed" or reg.get("status") != "ok":
        return "registration_failed", atlas_row["registration_status"] or str(reg.get("status", "missing"))
    if status in ("insufficient_local_support", "nonpositive_area"):
        return status, ""
    if status != "accepted":
        return "atlas_not_accepted", status
    if atlas_row["canvas_oid"] != reg.get("canvas_oid") or ";" in atlas_row["canvas_oid"]:
        return "canvas_mismatch", ""
    return "", ""


# --------------------------------------------------------------------------- driver

def read_csv_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def run(root: Path, photo_loader=None):
    data = root / "data"
    sources = []

    def source(path, role):
        sources.append((role, path.relative_to(root).as_posix(), sha256_hex(path.read_bytes())))
        return path

    zl_stem, it_stem = EDITIONS["ZL"], EDITIONS["IT"]
    _, zl_pages, zl_loci = read_edition(zl_stem, source(data / "ivtff" / f"{zl_stem}.txt", "ZL edition").parent)
    _, it_pages, it_loci = read_edition(it_stem, source(data / "ivtff" / f"{it_stem}.txt", "IT edition").parent)
    pages = {r["ivtff_page"]: r for r in read_csv_rows(source(data / "index/pages.csv", "page index"))}
    canvases = {r["image_oid"]: r for r in read_csv_rows(source(data / "index/canvases.csv", "canvas index"))}
    registration = {}
    for name in ("registration.json", "atlas-registration-extra.json"):
        part = json.loads(source(data / "gap-study" / name, "registration").read_text(encoding="utf-8"))
        if registration.keys() & part.keys():
            raise ValueError(f"{name}: page registered twice")
        registration.update(part)
    atlas_path = source(data / "atlas/words.csv.gz", "atlas accepted boxes")
    with gzip.open(atlas_path, "rt", newline="", encoding="utf-8") as handle:
        atlas = {}
        for r in csv.DictReader(handle):
            key = (r["ivtff_page"], int(r["viewer_index"]))
            if key in atlas:
                raise ValueError(f"atlas row repeated: {key}")
            r["_vocab"] = int(r["dictionary_index"])
            atlas[key] = r

    group_pages = sorted((p for p, r in pages.items() if group_of(r)), key=page_sort_key)
    tag_conflicts = [p for p in group_pages
                     if tuple(it_pages.get(p, {}).get(t) for t in "ILH") != tuple(zl_pages[p].get(t) for t in "ILH")]

    rows, runtimes, page_stats = [], {}, []
    for page in group_pages:
        meta = pages[page]
        path = data / "gap-study/boxes" / f"{page}.js"
        words, rstatus = [], ""
        try:
            words = read_runtime(path)
            sources.append(("runtime words", path.relative_to(root).as_posix(), sha256_hex(path.read_bytes())))
        except FileNotFoundError:
            rstatus = "runtime_missing"
        except (OSError, ValueError):
            rstatus = "invalid_runtime"
        runtimes[page] = words
        page_rows = candidate_rows(page, meta, group_of(meta), zl_loci, it_loci, words, rstatus)
        reg = registration.get(page, {"status": "missing", "canvas_oid": ""})
        page_stats.append((group_of(meta), page, reg.get("status"), reg.get("canvas_oid", ""), len(page_rows)))
        for row in page_rows:
            row.setdefault("detail", "")
            if page in tag_conflicts and not row["status"]:
                row["status"], row["detail"] = "not_paragraph_locus", "IT/ZL page tags conflict"
            if row["status"]:
                continue
            vi = row["viewer_index"]
            arow = atlas.get((page, vi))
            problem, detail = atlas_problem(row, arow, words[vi], reg)
            row["canvas_oid"] = reg.get("canvas_oid", "")
            row.update(view_x=words[vi].x, view_y=words[vi].y, width=words[vi].w, height=words[vi].h)
            if problem:
                row["status"], row["detail"] = problem, detail
                continue
            support = local_support(reg, np.array([words[vi].x + words[vi].w / 2, words[vi].y + words[vi].h / 2]))
            if support != int(arow["local_checkpoints"]) or support < MIN_LOCAL:
                raise ValueError(f"{page}/{vi}: local support disagrees with atlas")
            row["local_checkpoints"] = support
            for k in range(4):
                row[f"native_x{k}"], row[f"native_y{k}"] = arow[f"native_x{k}"], arow[f"native_y{k}"]
        rows.extend(page_rows)

    # Geometry and rasters, one photograph at a time.
    if photo_loader is None:
        from pypdf import PdfReader
        from gap_register import yale_pixels
        pdf = PdfReader(source(data / "yale/ms408-facsimile.pdf", "Yale photographs"))

        def photo_loader(oid):
            return yale_pixels(pdf, canvases[oid])

    pending = defaultdict(list)
    for row in rows:
        if not row["status"]:
            pending[row["canvas_oid"]].append(row)
    tiles = {}
    for oid in sorted(pending, key=lambda o: int(o)):
        photo = photo_loader(oid)
        for row in pending[oid]:
            reg = registration[row["page"]]
            if list(photo.shape[::-1]) != list(reg["pdf_wh"]):
                raise ValueError(f"{oid}: photograph size differs from registration")
            box = (float(row["view_x"]), float(row["view_y"]), float(row["width"]), float(row["height"]))
            problem = geometry_problem(box, reg["view_wh"], reg["view_to_pdf"], photo.shape[::-1])
            if problem:
                row["status"] = problem
                continue
            tile = extract_tile(photo, box, reg["view_to_pdf"])
            tiles[row["locator"]] = tile
            row["pixel_sha256"] = sha256_hex(tile.tobytes())
        del photo
    generated = len(tiles)

    # Duplicates over all rasterized rows: drop every member of a shared site or shared pixels.
    rastered = [r for r in rows if not r["status"]]
    site_key = lambda r: (r["canvas_oid"],) + tuple(r[f"native_{a}{k}"] for k in range(4) for a in "xy")  # noqa: E731
    sites = Counter(site_key(r) for r in rastered)
    pixels = Counter(r["pixel_sha256"] for r in rastered)
    dup_sites = sum(1 for n in sites.values() if n > 1)
    dup_pixels = sum(1 for n in pixels.values() if n > 1)
    for r in rastered:
        if sites[site_key(r)] > 1:
            r["status"], r["detail"] = "duplicate_physical_site", f"{sites[site_key(r)]} rows share canvas+native polygon"
        elif pixels[r["pixel_sha256"]] > 1:
            r["status"], r["detail"] = "duplicate_pixels", f"{pixels[r['pixel_sha256']]} rows share raster bytes"

    # Cap: deterministic digest order per group/label/physical sheet.
    cells = defaultdict(list)
    for r in rows:
        if not r["status"]:
            r["order_key"] = order_key(r["page"], r["viewer_index"])
            cells[(r["group"], r["label"], r["quire"], r["bifolium"])].append(r)
    for members in cells.values():
        members.sort(key=lambda r: r["order_key"])
        for rank, r in enumerate(members):
            if rank >= CAP:
                r["status"], r["detail"] = "over_cap", f"rank {rank + 1} of {len(members)}"
            else:
                r["status"] = "kept"
    for r in rows:
        if r.get("viewer_index") is not None and not r.get("order_key"):
            r["order_key"] = order_key(r["page"], r["viewer_index"])
        if r.get("viewer_index") is not None:
            r["id"] = tile_id(r["page"], r["viewer_index"])

    kept = [r for r in rows if r["status"] == "kept"]
    if len({r["id"] for r in kept}) != len(kept) or len({r["pixel_sha256"] for r in kept}) != len(kept):
        raise ValueError("kept ids or pixels not unique")
    if any(r["label"] not in LABELS for r in kept):
        raise ValueError("kept label outside class set")
    pngs = {}
    for r in kept:
        raw = png_bytes(tiles[r["locator"]])
        r["tile_sha256"] = sha256_hex(raw)
        pngs[r["id"]] = raw

    catalogue = catalogue_rows(group_pages, pages, zl_loci, it_loci, runtimes, rows, page_stats, tag_conflicts)
    return dict(rows=rows, pngs=pngs, sources=sources, generated=generated,
                dup_sites=dup_sites, dup_pixels=dup_pixels, catalogue=catalogue)


def catalogue_rows(group_pages, pages, zl_loci, it_loci, runtimes, rows, page_stats, tag_conflicts):
    """Descriptive counts: rare dai*n forms in agreeing loci and runtime label words with no row."""
    out = []
    rare = Counter()
    for key in zl_loci.keys() & it_loci.keys():
        page = zl_loci[key][0]
        if page not in pages or not group_of(pages[page]) or edition_problem(key, zl_loci, it_loci):
            continue
        for token in plain_payload(zl_loci[key][2]).split("."):
            if RARE_FORM.fullmatch(token) and token not in LABELS:
                rare[(group_of(pages[page]), token)] += 1
    for (group, token), n in sorted(rare.items()):
        out.append(dict(section="catalogue", group=group, label=token, stage="rare_form_in_agreeing_loci",
                        count=n, detail="exact dai*n form outside the class set; not represented"))
    claimed = {(r["page"], r["viewer_index"]) for r in rows if r.get("viewer_index") is not None}
    loose = Counter()
    for page in group_pages:
        for vi, word in enumerate(runtimes[page]):
            if word.text in LABELS and (page, vi) not in claimed:
                loose[(group_of(pages[page]), word.text)] += 1
    for group in GROUPS:
        for label in LABELS:
            out.append(dict(section="catalogue", group=group, label=label, stage="runtime_label_word_without_row",
                            count=loose[(group, label)],
                            detail="runtime word text equals label but no eligible locus token maps to it"))
    for group, page, status, oid, n in page_stats:
        out.append(dict(section="page", group=group, label="", stage="registration", reason=status,
                        count=n, detail=f"{page} canvas={oid}"))
    for page in tag_conflicts:
        out.append(dict(section="catalogue", group=group_of(pages[page]), stage="page_tag_conflict", detail=page, count=1))
    return out


def nominal_label(row):
    """Funnel class: the agreed label, else the IT token if it is a label, else the ZL token."""
    return row["label"] or (row["IT_token"] if row["IT_token"] in LABELS else row["ZL_token"])


def selection_rows(result):
    rows = result["rows"]
    out = []
    for n, (role, path, digest) in enumerate(result["sources"], 1):
        out.append(dict(section="source", order=n, stage=role, detail=f"{path} sha256={digest}"))
    order = 0
    for group in list(GROUPS) + ["all"]:
        for label in list(LABELS) + ["any"]:
            def member(r):
                if group != "all" and r["group"] != group:
                    return False
                return label == "any" or nominal_label(r) == label
            subset = [r for r in rows if member(r)]
            remaining = len(subset)
            order += 1
            out.append(dict(section="funnel", order=order, group=group, label=label, stage="population",
                            reason="recognized_occurrence", n_before="", count=remaining, n_after=remaining,
                            detail="exact token equality in IT or ZL on group pages"))
            for stage, reasons in STAGES:
                before = remaining
                for reason in reasons:
                    k = sum(1 for r in subset if r["status"] == reason)
                    order += 1
                    out.append(dict(section="funnel", order=order, group=group, label=label, stage=stage,
                                    reason=reason, n_before=before, count=k, n_after=""))
                    remaining -= k
                order += 1
                out.append(dict(section="funnel", order=order, group=group, label=label, stage=stage,
                                reason="survivors", n_before=before, count=before - remaining, n_after=remaining))
            kept = sum(1 for r in subset if r["status"] == "kept")
            if kept != remaining:
                raise ValueError("funnel does not reconcile")
            order += 1
            out.append(dict(section="funnel", order=order, group=group, label=label, stage="kept",
                            reason="kept", n_before=remaining, count=kept, n_after=kept))
    kept = [r for r in rows if r["status"] == "kept"]
    out.append(dict(section="images", stage="rasters_generated", count=result["generated"],
                    detail="in-memory 64x32 rasters for every geometry-eligible row (before duplicates and cap)"))
    out.append(dict(section="images", stage="tiles_written", count=len(result["pngs"]),
                    detail="data/minim/tiles/<id>.png, kept rows only"))
    out.append(dict(section="duplicates", stage="physical_site_groups", count=result["dup_sites"],
                    detail="canvas+exact native polygon shared by >1 rastered row; all members dropped"))
    out.append(dict(section="duplicates", stage="identical_pixel_groups", count=result["dup_pixels"],
                    detail="identical raster bytes shared by >1 rastered row; all members dropped"))
    sheets = defaultdict(Counter)
    over = defaultdict(Counter)
    for r in rows:
        if r["status"] in ("kept", "over_cap"):
            (sheets if r["status"] == "kept" else over)[(r["group"], r["label"])][r["sheet"]] += 1
    for group in GROUPS:
        for label in LABELS:
            per = sheets[(group, label)]
            out.append(dict(section="class_counts", group=group, label=label, stage="kept_total",
                            count=sum(per.values()), detail=f"sheets={len(per)}"))
            for sheet in sorted(per.keys() | over[(group, label)].keys()):
                out.append(dict(section="class_counts", group=group, label=label, stage="kept_per_sheet",
                                reason=sheet, count=per[sheet], detail=f"over_cap={over[(group, label)][sheet]}"))
    if len(kept) != len(result["pngs"]):
        raise ValueError("kept rows and tiles differ")
    out.extend(result["catalogue"])
    return out


def fmt(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return str(int(value)) if value == int(value) else repr(value)
    return str(value)


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: fmt(row.get(k)) for k in fields})


def write_outputs(root, result):
    tiles_dir = root / "data/minim/tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    stale = {p.stem for p in tiles_dir.glob("*.png")} - result["pngs"].keys()
    if stale or any(p.suffix != ".png" for p in tiles_dir.iterdir()):
        raise ValueError(f"tile directory has unexpected files; review before rerun: {sorted(stale)[:5]}")
    for name, raw in result["pngs"].items():
        (tiles_dir / f"{name}.png").write_bytes(raw)
    write_csv(root / "data/index/minim-tokens.csv", TOKEN_FIELDS, result["rows"])
    write_csv(root / "data/index/minim-selection.csv", SELECTION_FIELDS, selection_rows(result))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    cv2.setNumThreads(1)
    result = run(args.root)
    write_outputs(args.root, result)
    status = Counter(r["status"] for r in result["rows"])
    print(f"rows={len(result['rows'])} rasters={result['generated']} tiles={len(result['pngs'])}")
    for k, v in sorted(status.items()):
        print(f"  {k}: {v}")
    kept = Counter((r["group"], r["label"]) for r in result["rows"] if r["status"] == "kept")
    for group in GROUPS:
        print(f"  kept {group}: " + ", ".join(f"{label}={kept[(group, label)]}" for label in LABELS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
