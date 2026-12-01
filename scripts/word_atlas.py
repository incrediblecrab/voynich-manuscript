"""Render the pinned public-viewer word boxes on Yale photographs, entirely offline."""

import argparse
import csv
import gzip
import io
import json
import math
import re
from collections import Counter
from html import escape
from pathlib import Path

from PIL import Image
from pypdf import PdfReader

from build_indexes import DATA, OUT, PAGE
from gap_assets import SNAPSHOT, STUDY, UPSTREAM
from gap_register import MIN_LOCAL, local_support, table


PDF = DATA / "yale/ms408-facsimile.pdf"
ATLAS = DATA / "atlas"
IMAGE_LONG_SIDE = 1600
BOX_SOURCE = f"https://github.com/lrozanova/voynich-units/tree/{SNAPSHOT}/{UPSTREAM}"
YALE_SOURCE = "https://collections.library.yale.edu/catalog/2002046"
VIEW_COLUMNS = ("view_x", "view_y", "view_width", "view_height")
NATIVE_COLUMNS = tuple(f"native_{axis}{corner}" for corner in range(4) for axis in "xy")
WORD_COLUMNS = (
    "ivtff_page", "viewer_index", "dictionary_index", "text",
    "canvas_oid", "canvas_url", "registration_status", "status", "detail",
    *VIEW_COLUMNS, "local_checkpoints", *NATIVE_COLUMNS, "raw_box",
)
COVERAGE_COLUMNS = (
    "ivtff_page", "candidate_image_oids", "canvas_oid", "canvas_url",
    "status", "registration_status", "detail", "source_records", "accepted",
    "skipped", "atlas_page", "svg",
)
STATUS_LABELS = {
    "accepted": "Available",
    "partial": "Available with omissions",
    "missing_box_source": "No local box source",
    "missing_registration": "Not registered",
    "registration_failed": "Registration rejected",
    "invalid_registration": "Invalid registration",
    "no_supported_boxes": "No displayable boxes",
    "empty_box_source": "Empty box source",
    "invalid_box": "Invalid box geometry",
    "invalid_word_reference": "Invalid word reference",
    "nonpositive_area": "Non-positive box area",
    "out_of_frame": "Outside the Yale photograph",
    "insufficient_local_support": "Too few nearby checkpoints",
}

STYLE = """
:root { color-scheme: light; --ink: #26382f; --muted: #59675e; --paper: #f5f2e9; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink);
       font: 16px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
main { max-width: 1440px; margin: auto; padding: 32px clamp(18px, 4vw, 60px) 60px; }
a { color: #24594f; text-underline-offset: .2em; }
a:hover { color: #933f20; }
a:focus-visible { outline: 3px solid #b57530; outline-offset: 4px; }
h1, h2, h3 { font-family: Georgia, "Times New Roman", serif; font-weight: 400; line-height: 1.15; }
h1 { font-size: clamp(2.3rem, 5vw, 4.3rem); margin: .3em 0; }
h2 { font-size: 2rem; margin-top: 1.6em; }
h3 { font-size: 1.6rem; margin: .3em 0; }
p { max-width: 78ch; }
.eyebrow { text-transform: uppercase; letter-spacing: .15em; font-size: .76rem; color: var(--muted); }
.lede { font: 1.2rem/1.6 Georgia, serif; max-width: 65ch; }
.muted, small { color: var(--muted); }
nav { display: flex; flex-wrap: wrap; gap: 12px 24px; margin: 20px 0; }
.stats { display: flex; flex-wrap: wrap; gap: 24px 50px; padding: 24px 0;
         margin: 28px 0; border-block: 1px solid #c8cebf; }
.stats strong { display: block; font: 2rem/1.2 Georgia, serif; }
.stats span { font-size: .86rem; color: var(--muted); }
.gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 24px; }
.card { background: #fffcf5; border: 1px solid #d2d5c7; border-radius: 5px; overflow: hidden; }
.card img { width: 100%; height: 310px; object-fit: contain; display: block;
            background: #e7e3d7; padding: 14px; }
.card-body { padding: 20px; }
.card nav { margin-bottom: 0; gap: 10px 18px; font-size: .9rem; }
.badge { display: inline-block; border-radius: 3px; padding: 2px 8px;
         background: #e4ebdc; font-size: .8rem; }
.empty { padding: 24px; border: 1px solid #c8cebf; }
details { margin-top: 24px; border-top: 1px solid #c8cebf; padding-top: 16px; }
summary { cursor: pointer; font-weight: 600; }
.table-scroll { overflow-x: auto; margin-top: 16px; }
table { border-collapse: collapse; width: 100%; font-size: .88rem; text-align: left; }
th, td { padding: 10px 14px 10px 0; border-bottom: 1px solid #d8dccf; vertical-align: top; }
th { color: var(--muted); font-weight: 600; }
.workspace { display: grid; grid-template-columns: minmax(0, 3fr) minmax(240px, 1fr);
             align-items: start; gap: 28px; margin-top: 24px; }
.plate { background: #e7e3d7; padding: 12px; border: 1px solid #c8cebf; }
.plate object { display: block; width: 100%; height: auto; }
.plate p { margin: 10px 4px 0; font-size: .85rem; }
.reading h2 { margin: 0 0 16px; }
.word-list { list-style: none; padding: 0; margin: 0; }
.word-list li { border-bottom: 1px solid #d8dccf; scroll-margin-top: 24px; }
.word-list a { display: flex; gap: 16px; padding: 8px; text-decoration: none; overflow-wrap: anywhere; }
.word-list .number { min-width: 3em; color: var(--muted); font: .78rem/1.9 monospace; }
.word-list li:target { background: #f6d98c; outline: 2px solid #ad7030; }
.omissions { font-size: .85rem; }
.omissions li { margin-bottom: 8px; overflow-wrap: anywhere; }
.sources { margin-top: 48px; padding-top: 12px; border-top: 1px solid #c8cebf; font-size: .9rem; }
code { overflow-wrap: anywhere; }
@media (max-width: 760px) {
  .workspace { grid-template-columns: 1fr; }
  main { padding-top: 20px; }
  .stats { gap: 20px; }
}
"""


def load_registrations():
    registrations = {}
    for name in ("registration.json", "atlas-registration-extra.json"):
        path = STUDY / name
        if name == "atlas-registration-extra.json" and not path.exists():
            continue
        entries = json.loads(path.read_bytes())
        if not isinstance(entries, dict):
            raise ValueError(f"{path}: expected a page-to-registration object")
        overlap = registrations.keys() & entries.keys()
        if overlap:
            raise ValueError(f"overlapping registration pages: {', '.join(sorted(overlap))}")
        for page, reg in entries.items():
            if not isinstance(reg, dict) or not isinstance(reg.get("status"), str):
                raise ValueError(f"{path}: invalid registration record for {page}")
        registrations.update(entries)
    return registrations


def finite_numbers(values, length):
    if not isinstance(values, (list, tuple)) or len(values) != length:
        raise ValueError(f"expected {length} numbers")
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values):
        raise ValueError("expected numeric values, not strings or booleans")
    try:
        result = tuple(float(v) for v in values)
    except OverflowError as error:
        raise ValueError("unrepresentable numeric value") from error
    if not all(math.isfinite(v) for v in result):
        raise ValueError("non-finite numeric value")
    return result


def registration_problem(reg, canvas, candidates):
    if canvas is None or reg.get("canvas_oid") not in candidates:
        return "registration does not identify a candidate Yale canvas"
    try:
        matrix = reg.get("view_to_pdf")
        if not isinstance(matrix, list) or len(matrix) != 2:
            raise ValueError("view_to_pdf must be a 2 by 3 affine")
        a, b = (finite_numbers(row, 3) for row in matrix)
        determinant = a[0] * b[1] - a[1] * b[0]
        if not math.isfinite(determinant) or determinant <= 0:
            raise ValueError("view_to_pdf must have a positive, finite determinant")
        for name in ("pdf_wh", "view_wh"):
            if min(finite_numbers(reg.get(name), 2)) <= 0:
                raise ValueError(f"{name} must be positive")
        if min(int(canvas["width_px"]), int(canvas["height_px"])) <= 0:
            raise ValueError("native canvas dimensions must be positive")
        checkpoints = reg.get("local_check_xy")
        if not isinstance(checkpoints, list):
            raise ValueError("local_check_xy must be a list of checkpoint pairs")
        for point in checkpoints:
            finite_numbers(point, 2)
    except ValueError as error:
        return str(error)
    return ""


def project_box(rect, reg, canvas):
    """Return (status, native corners or None, center checkpoint count or None)."""
    try:
        x, y, width, height = finite_numbers(rect, 4)
    except ValueError:
        return "invalid_box", None, None
    if width <= 0 or height <= 0:
        return "nonpositive_area", None, None
    a, b = reg["view_to_pdf"]
    sx = int(canvas["width_px"]) / reg["pdf_wh"][0]
    sy = int(canvas["height_px"]) / reg["pdf_wh"][1]
    corners = ((x, y), (x + width, y), (x + width, y + height), (x, y + height))
    points = tuple(((a[0] * px + a[1] * py + a[2]) * sx,
                    (b[0] * px + b[1] * py + b[2]) * sy) for px, py in corners)
    if not all(math.isfinite(v) for point in points for v in point):
        return "invalid_box", None, None
    if any(not (0 <= px <= int(canvas["width_px"]) and
                0 <= py <= int(canvas["height_px"])) for px, py in points):
        return "out_of_frame", None, None
    # Check support in viewer coordinates at the center, not at the transformed corners.
    support = local_support(reg, (x + width / 2, y + height / 2))
    if support < MIN_LOCAL:
        return "insufficient_local_support", None, support
    return "accepted", points, support


def read_runtime(path):
    data = json.loads(path.read_bytes())
    if (not isinstance(data, list) or len(data) != 2 or
            not all(isinstance(part, list) for part in data)):
        raise ValueError(f"{path}: expected [word dictionary, runtime boxes], not JavaScript")
    return data


def word_records(page, dictionary, boxes, reg, canvas, failure, detail):
    records = []
    for index, box in enumerate(boxes):
        row = dict.fromkeys(WORD_COLUMNS, "")
        row.update(
            ivtff_page=page, viewer_index=index,
            canvas_oid=canvas["image_oid"] if canvas else "",
            canvas_url=canvas["canvas_url"] if canvas else "",
            registration_status=reg["status"] if reg else "missing_registration",
            raw_box=json.dumps(box, ensure_ascii=True, sort_keys=True, separators=(",", ":")),
        )
        reference = box[0] if isinstance(box, list) and box else None
        if reference is not None:
            row["dictionary_index"] = reference
        if isinstance(box, list):
            row.update(zip(VIEW_COLUMNS, box[1:5]))
        if (type(reference) is not int or not 0 <= reference < len(dictionary) or
                not isinstance(dictionary[reference], list) or not dictionary[reference] or
                not isinstance(dictionary[reference][0], str)):
            row["status"] = "invalid_word_reference"
        else:
            row["text"] = dictionary[reference][0]
            if len(box) != 5:
                row["status"] = "invalid_box"
            elif failure:
                row.update(status=failure, detail=detail)
            else:
                status, points, support = project_box(box[1:], reg, canvas)
                row.update(status=status, local_checkpoints=support if support is not None else "")
                if points is not None:
                    row.update(zip(NATIVE_COLUMNS, (format(v, ".6f") for point in points for v in point)))
        records.append(row)
    return records


def label(text):
    # JSON/CSV can hold controls which XML cannot; preserve the original only in the CSV.
    text = str(text)
    clean = "".join(c if c in "\t\n\r" or "\u0020" <= c <= "\ud7ff" or
                    "\ue000" <= c <= "\ufffd" or "\U00010000" <= c <= "\U0010ffff"
                    else "\ufffd" for c in text)
    return escape(clean, quote=True)


def write_background(pdf, canvas, output, pdf_wh):
    page = pdf.pages[int(canvas["pdf_page"]) - 1]
    if len(page.images) != 1:
        raise ValueError(f"{canvas['image_oid']}: expected one photograph in the pinned PDF")
    image = page.images[0].image.convert("RGB")
    if tuple(pdf_wh) != image.size:
        raise ValueError(f"{canvas['image_oid']}: registration pdf_wh differs from the pinned PDF")
    native = (int(canvas["width_px"]), int(canvas["height_px"]))
    scale = min(1.0, IMAGE_LONG_SIDE / max(native),
                image.width / native[0], image.height / native[1])
    size = tuple(max(1, round(value * scale)) for value in native)
    image.resize(size, Image.Resampling.LANCZOS).save(
        output / "images" / f"{canvas['image_oid']}.jpg",
        quality=85, optimize=True, progressive=True, exif=b"",
    )
    return image.size


def write_svg(output, page, canvas, records):
    width, height = canvas["width_px"], canvas["height_px"]
    polygons = []
    for row in records:
        if row["status"] != "accepted":
            continue
        index = row["viewer_index"]
        points = " ".join(f"{row[f'native_x{i}']},{row[f'native_y{i}']}" for i in range(4))
        title = label(f"{page} / viewer index {index}: {row['text']} "
                      f"({row['local_checkpoints']} nearby checkpoints)")
        polygons.append(
            f'<a href="{page}.html#word-{index}" target="_top" aria-label="{title}">'
            f'<polygon id="box-{index}" points="{points}"><title>{title}</title></polygon></a>'
        )
    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"
     viewBox="0 0 {width} {height}" role="document" aria-labelledby="title description">
<title id="title">{page}: public viewer word boxes on the Yale photograph</title>
<desc id="description">Photograph: Yale Beinecke Library, MS 408, pinned facsimile PDF.
Outlines are registered public viewer boxes, not new OCR or exact glyph boundaries.
Hover for the supplied transcription; click to read its offline record.</desc>
<style>
polygon {{ fill: transparent; stroke: #00645d; stroke-opacity: .85;
           stroke-width: 1; vector-effect: non-scaling-stroke; cursor: pointer; }}
a:hover polygon, a:focus polygon, polygon:target {{
  fill: #f3c14d; fill-opacity: .25; stroke: #933f20; stroke-width: 2; stroke-opacity: 1;
}}
</style>
<image href="../images/{canvas['image_oid']}.jpg" x="0" y="0"
       width="{width}" height="{height}" preserveAspectRatio="none"/>
{''.join(polygons)}
</svg>
"""
    (output / "pages" / f"{page}.svg").write_text(svg, encoding="utf-8")


def document(title, body):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{label(title)}</title><style>{STYLE}</style></head>
<body><main>{body}
<footer class="sources"><h2>Sources &amp; limits</h2>
<p>Photographs: <a href="{YALE_SOURCE}">Yale Beinecke Library, MS 408 (online)</a>,
derived from the pinned local facsimile PDF. Word boxes and original transcription labels:
the public Voynichese viewer, preserved in the
<a href="{BOX_SOURCE}">voynich-units snapshot (online)</a>,
<code>{SNAPSHOT}</code>.</p>
<p>This is not new OCR. The supplied labels are not assertions of exact glyph readings,
and the outlines are not exact glyph boundaries. Only accepted affine registrations,
in-frame four-corner projections, and boxes with at least {MIN_LOCAL} checkpoints near
their viewer-coordinate center are shown. Omissions are deliberate; no boxes are invented.
Photographs and navigation work offline. Only links marked online require a connection.</p>
</footer></main></body></html>
"""


def write_page(output, coverage, canvas, records):
    page = coverage["ivtff_page"]
    words, omissions = [], []
    for row in records:
        index, text = row["viewer_index"], label(row["text"])
        if row["status"] == "accepted":
            words.append(f'<li id="word-{index}"><a href="{page}.svg#box-{index}">'
                         f'<span class="number">#{index}</span><span>{text}</span></a></li>')
        else:
            omissions.append(f'<li>#{index} {text}: {label(STATUS_LABELS[row["status"]])}</li>')
    body = f"""
<nav><a href="../index.html">All panels</a><a href="{page}.svg">Open native-coordinate SVG</a>
<a href="{label(canvas['viewer_url'])}">Yale original (online)</a></nav>
<div class="eyebrow">The Voynich word atlas / Panel {page}</div>
<h1>Folio {label(canvas['yale_label'])}</h1>
<p class="lede">{coverage['accepted']} of {coverage['source_records']} runtime boxes shown.
Hover over an outline to read its label. Click it to select the record below or alongside
the photograph; a record link opens its highlighted outline.</p>
<p class="muted">Native canvas {label(canvas['image_oid'])} /
{canvas['width_px']} &times; {canvas['height_px']} pixels.
Record numbers are the original zero-based viewer indices, including gaps.</p>
<div class="workspace"><section class="plate" aria-label="Annotated photograph">
<object type="image/svg+xml" data="{page}.svg" width="{canvas['width_px']}"
        height="{canvas['height_px']}" aria-label="{page} annotated Yale photograph">
<a href="{page}.svg">Open the annotated photograph</a></object>
<p>Thin green outlines mark supported boxes. Browser zoom enlarges the photograph.</p>
</section><section class="reading"><h2>Viewer labels</h2>
<ol class="word-list">{''.join(words)}</ol>
<details class="omissions"><summary>{coverage['skipped']} records not outlined</summary>
<ul>{''.join(omissions)}</ul></details></section></div>
"""
    (output / coverage["atlas_page"]).write_text(document(f"{page} | Voynich word atlas", body), encoding="utf-8")


def write_index(output, coverage, canvases):
    cards, ledger = [], []
    for row in coverage:
        page = row["ivtff_page"]
        originals = " / ".join(
            f'<a href="{label(canvases[oid]["viewer_url"])}">Yale {label(canvases[oid]["yale_label"])} (online)</a>'
            for oid in row["candidate_image_oids"].split(";")
        )
        name = page
        if row["accepted"]:
            canvas = canvases[row["canvas_oid"]]
            name = f'<a href="{row["atlas_page"]}">{page}</a>'
            cards.append(f"""
<article class="card"><a href="{row['atlas_page']}" aria-label="Browse panel {page}">
<img src="images/{row['canvas_oid']}.jpg" alt="Yale photograph, folio {label(canvas['yale_label'])}"
     width="{canvas['width_px']}" height="{canvas['height_px']}" loading="lazy"></a>
<div class="card-body"><div class="eyebrow">Panel {page}</div>
<h3><a href="{row['atlas_page']}">Folio {label(canvas['yale_label'])}</a></h3>
<span class="badge">{row['accepted']} / {row['source_records']} boxes shown</span>
<nav><a href="{row['atlas_page']}">Browse atlas</a><a href="{row['svg']}">SVG</a>
<a href="{label(canvas['viewer_url'])}">Yale original (online)</a></nav></div></article>
""")
        ledger.append(f"<tr><th scope=\"row\">{name}</th><td>{label(STATUS_LABELS[row['status']])}</td>"
                      f"<td>{label(row['registration_status'])}"
                      f"{': ' + label(row['detail']) if row['detail'] else ''}</td>"
                      f"<td>{row['source_records']}</td><td>{row['accepted']}</td>"
                      f"<td>{row['skipped']}</td><td>{originals}</td></tr>")
    counts = Counter(row["status"] for row in coverage)
    accepted = sum(row["accepted"] for row in coverage)
    total = sum(row["source_records"] for row in coverage)
    gallery = ''.join(cards) or '<p class="empty">No boxes qualify for display. See the coverage ledger for reasons.</p>'
    body = f"""
<div class="eyebrow">Yale Beinecke Library / MS 408</div>
<h1>The Voynich word atlas</h1>
<p class="lede">Explore public viewer word boxes on Yale's manuscript photographs.
A carefully limited overlay, with the original labels kept intact and every omission accounted for.</p>
<nav><a href="#panels">Browse panels</a><a href="#coverage">Coverage ledger</a>
<a href="coverage.csv">Coverage CSV</a><a href="words.csv.gz">All word records (CSV.gz)</a></nav>
<div class="stats"><div><strong>{len(cards)} / {len(coverage)}</strong><span>panels available</span></div>
<div><strong>{accepted:,} / {total:,}</strong><span>runtime boxes shown</span></div>
<div><strong>{counts['missing_box_source']}</strong><span>panels without local box sources</span></div></div>
<p class="muted">A missing source is not evidence that a panel has no writing.
Rejected registrations and unsupported boxes remain in the downloads, without native coordinates.</p>
<h2 id="panels">Browse the manuscript</h2><div class="gallery">{gallery}</div>
<details id="coverage"><summary>Coverage ledger / all {len(coverage)} IVTFF panels</summary>
<div class="table-scroll"><table><thead><tr><th>Panel</th><th>Availability</th><th>Registration</th>
<th>Records</th><th>Shown</th><th>Skipped</th><th>Original photograph</th></tr></thead>
<tbody>{''.join(ledger)}</tbody></table></div></details>
<p class="muted">The word download has one row per runtime record, including skipped records.
Native x0/y0 through x3/y3 follow the box corners clockwise from the viewer's top left.
Blank native coordinates mean no accepted projection; viewer_index is never renumbered.</p>
"""
    (output / "index.html").write_text(document("The Voynich word atlas", body), encoding="utf-8")


def write_rows(stream, columns, rows):
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


def build_atlas(output):
    output = Path(output)
    pages = table(OUT / "pages.csv", "ivtff_page")
    canvases = table(OUT / "canvases.csv", "image_oid")
    registrations = load_registrations()
    unknown = (registrations.keys() | {p.stem for p in (STUDY / "boxes").glob("*.js")}) - pages.keys()
    if unknown:
        raise ValueError(f"pages absent from the IVTFF index: {', '.join(sorted(unknown))}")
    for page, row in pages.items():
        if re.fullmatch(PAGE, page) is None:
            raise ValueError(f"invalid IVTFF page identifier: {page}")
        for oid in row["candidate_image_oids"].split(";"):
            if oid not in canvases or re.fullmatch(r"[A-Za-z0-9_-]+", oid) is None:
                raise ValueError(f"{page}: invalid candidate canvas {oid}")
    for subdir in ("pages", "images"):
        (output / subdir).mkdir(parents=True, exist_ok=True)

    coverage, words = [], []
    backgrounds = {}
    pdf = None
    for page, source in pages.items():
        reg = registrations.get(page)
        candidates = source["candidate_image_oids"].split(";")
        oid = reg.get("canvas_oid", "") if reg else ""
        if not oid and len(candidates) == 1:
            oid = candidates[0]
        canvas = canvases.get(oid)
        failure, detail = "", ""
        if reg is None:
            failure = "missing_registration"
        elif reg["status"] != "ok":
            failure = "registration_failed"
        else:
            detail = registration_problem(reg, canvas, candidates)
            if detail:
                failure = "invalid_registration"
        path = STUDY / "boxes" / f"{page}.js"
        records = []
        if path.exists():
            dictionary, boxes = read_runtime(path)
            records = word_records(page, dictionary, boxes, reg, canvas, failure, detail)
        accepted = sum(r["status"] == "accepted" for r in records)
        if not path.exists():
            status = "missing_box_source"
        elif failure:
            status = failure
        elif not records:
            status = "empty_box_source"
        elif not accepted:
            status = "no_supported_boxes"
        else:
            status = "accepted" if accepted == len(records) else "partial"
        row = dict(
            ivtff_page=page, candidate_image_oids=source["candidate_image_oids"],
            canvas_oid=canvas["image_oid"] if canvas else "",
            canvas_url=canvas["canvas_url"] if canvas else "",
            status=status, registration_status=reg["status"] if reg else "missing_registration",
            detail=detail, source_records=len(records), accepted=accepted, skipped=len(records) - accepted,
            atlas_page=f"pages/{page}.html" if accepted else "", svg=f"pages/{page}.svg" if accepted else "",
        )
        if accepted:
            if oid not in backgrounds:
                if pdf is None:
                    pdf = PdfReader(PDF)
                backgrounds[oid] = write_background(pdf, canvas, output, reg["pdf_wh"])
            if tuple(reg["pdf_wh"]) != backgrounds[oid]:
                raise ValueError(f"{page}: shared canvas has inconsistent registration pdf_wh")
            write_svg(output, page, canvas, records)
            write_page(output, row, canvas, records)
        coverage.append(row)
        words.extend(records)

    with (output / "coverage.csv").open("w", encoding="utf-8", newline="") as stream:
        write_rows(stream, COVERAGE_COLUMNS, coverage)
    with (output / "words.csv.gz").open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as stream:
                write_rows(stream, WORD_COLUMNS, words)
    write_index(output, coverage, canvases)

    # Remove only known generated artifacts that no longer have accepted records.
    for row in coverage:
        if not row["accepted"]:
            for suffix in ("html", "svg"):
                (output / "pages" / f"{row['ivtff_page']}.{suffix}").unlink(missing_ok=True)
    for oid in {oid for row in pages.values() for oid in row["candidate_image_oids"].split(";")} - backgrounds.keys():
        (output / "images" / f"{oid}.jpg").unlink(missing_ok=True)
    return coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ATLAS, help="atlas directory (default: data/atlas)")
    options = parser.parse_args()
    coverage = build_atlas(options.output)
    shown = sum(bool(row["accepted"]) for row in coverage)
    accepted = sum(row["accepted"] for row in coverage)
    total = sum(row["source_records"] for row in coverage)
    missing = sum(row["status"] == "missing_box_source" for row in coverage)
    rejected = sum(row["status"] in ("registration_failed", "invalid_registration") for row in coverage)
    print(f"Atlas: {shown}/{len(coverage)} panels; {accepted}/{total} boxes accepted; "
          f"{missing} missing box sources; {rejected} rejected registrations.")
    for name in ("index.html", "coverage.csv", "words.csv.gz"):
        print(options.output.resolve() / name)


if __name__ == "__main__":
    main()
