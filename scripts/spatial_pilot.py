"""Inventory the original word maps and render one native-pixel, edition-aware overlay. Offline; Pillow for the illustration."""

import base64
import csv
import io
import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

from build_indexes import DATA, EDITIONS, OUT, ROOT, plain_payload, read_edition, write_table

SPATIAL = DATA / "spatial"
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)


def inventory():
    rows = {}
    with ZipFile(SPATIAL / "voynichese_data.zip") as archive:
        for name in archive.namelist():
            if not name.endswith(".xml"):
                continue
            page = ET.fromstring(archive.read(name))
            folio = page.attrib["name"]
            words = page.findall("word")
            width, height = (int(page.attrib[k]) for k in ("width", "height"))
            if page.tag != "folio" or folio in rows or Path(name).stem != folio or len(words) != int(page.attrib["wordCount"]):
                raise ValueError(f"{name}: invalid page identity or count")
            empty = outside = 0
            for i, word in enumerate(words):
                x, y, w, h = (int(word.attrib[k]) for k in ("x", "y", "width", "height"))
                if int(word.attrib["index"]) != i or min(w, h) < 0:
                    raise ValueError(f"{name}: invalid word index or size at {i}")
                empty += w == 0 or h == 0
                outside += min(x, y) < 0 or x + w > width or y + h > height
            rows[folio] = folio, width, height, len(words), empty, outside
    write_table("spatial-coverage.csv", ("vp_folio", "vp_width_px", "vp_height_px", "word_records", "zero_area", "out_of_frame"), (rows[k] for k in sorted(rows)))


def words(text, units):
    value = plain_payload(text)
    if value is None or value.replace(".", "") != "".join(u["eva"] for u in units):
        raise ValueError("unit labels and edition payload disagree")
    ends = []
    at = 0
    for u in units:
        at += len(u["eva"])
        ends.append(at)
    groups = []
    start = end = pos = 0
    for word in value.split("."):
        pos += len(word)
        if pos not in ends:
            raise ValueError("a proposed word cuts through a drawn unit")
        end = ends.index(pos) + 1
        groups.append((word, units[start:end]))
        start = end
    return groups


def element(parent, tag, **attrs):
    return ET.SubElement(parent, f"{{{SVG}}}{tag}", {k.replace("_", "-"): str(v) for k, v in attrs.items()})


def label(parent, x, y, caption, size=17, **attrs):
    element(parent, "text", x=x, y=y, font_size=size, **attrs).text = caption


def render(spec):
    key = spec["locus"]
    oid = spec["canvas_oid"]
    units = spec["units"]
    with (OUT / "canvases.csv").open() as f:
        canvas, = (r for r in csv.DictReader(f) if r["image_oid"] == oid)
    with (OUT / "pages.csv").open() as f:
        page, = (r for r in csv.DictReader(f) if r["ivtff_page"] == key.partition(".")[0])
    if page["candidate_image_oids"] != oid:
        raise ValueError("pilot requires an unambiguous single image")
    cx, cy, cw, ch = spec["crop_xywh"]
    with Image.open(ROOT / spec["image_file"]) as image:
        if image.size != (int(canvas["width_px"]), int(canvas["height_px"])) or not (0 <= cx < cx + cw <= image.width and 0 <= cy < cy + ch <= image.height):
            raise ValueError("image dimensions or crop do not match Yale canvas")
        crop = image.crop((cx, cy, cx + cw, cy + ch))
    for u in units:
        x, y, w, h = u["xywh"]
        if not (cx <= x < x + w <= cx + cw and cy <= y < y + h <= cy + ch):
            raise ValueError(f"unit outside crop: {u}")
    readings = {code: words(read_edition(EDITIONS[code])[2][key][2], units) for code in ("IT", "ZL")}

    svg = ET.Element(f"{{{SVG}}}svg", {"viewBox": "0 0 900 705", "width": "900", "height": "705", "role": "img", "aria-labelledby": "heading description", "font-family": "Arial, sans-serif", "fill": "#182c32"})
    element(svg, "title", id="heading").text = "One line, two ways to place a space"
    element(svg, "desc", id="description").text = f"{key}. {spec['method']} The upper view is unmarked. In the lower view, rectangles locate provisional sign groups. Brackets preserve both readings."
    element(svg, "rect", x=0, y=0, width=900, height=705, fill="#fbfaf7")
    label(svg, 32, 35, f"Beinecke MS 408  /  {page['ivtff_page']}  /  line {key.split('.')[1].split(',')[0]}", size=22, font_weight="bold")
    label(svg, 32, 61, "One line, two ways to place a space. The upper image is unmarked.")
    with io.BytesIO() as raw:
        crop.save(raw, format="PNG")
        uri = "data:image/png;base64," + base64.b64encode(raw.getvalue()).decode("ascii")
    scale = 1.35
    ox = (900 - cw * scale) / 2
    for i, oy in enumerate((75, 355)):
        # Within each nested view, all image and rectangle coordinates stay in native Yale pixels.
        view = element(svg, "svg", x=ox, y=oy, width=cw * scale, height=ch * scale, viewBox=f"{cx} {cy} {cw} {ch}")
        image = element(view, "image", x=cx, y=cy, width=cw, height=ch)
        image.set(f"{{{XLINK}}}href", uri)
        if i:
            for j, u in enumerate(units):
                x, y, w, h = u["xywh"]
                box = element(view, "rect", id=f"unit-{j+1}", x=x, y=y, width=w, height=h, fill="none", stroke="#005766", stroke_width=1, stroke_opacity=0.85)
                element(box, "title").text = f"{u['eva']} (provisional); Yale xywh {x},{y},{w},{h}"
    label(svg, 32, 340, "Provisional sign groups; a box is a locator, not a letter value or an ink outline.")
    for code, y in (("IT", 610), ("ZL", 644)):
        label(svg, 46, y + 9, code, size=17, font_weight="bold")
        for word, span in readings[code]:
            left = min(u["xywh"][0] for u in span)
            right = max(u["xywh"][0] + u["xywh"][2] for u in span)
            x1, x2 = (ox + scale * (v - cx) for v in (left, right))
            element(svg, "path", d=f"M{x1:.2f} {y-5} v5 H{x2:.2f} v-5", stroke="#3b5055", fill="none")
            label(svg, (x1 + x2) / 2, y + 18, word, size=16, text_anchor="middle", font_family="monospace")
    label(svg, 32, 687, f"Yale University, Beinecke Rare Book and Manuscript Library. Image {oid}. Same pixels in both views.", size=14)
    ET.ElementTree(svg).write(SPATIAL / "f32r-line6.svg", encoding="utf-8", xml_declaration=True)


def main():
    OUT.mkdir(exist_ok=True)
    inventory()
    render(json.loads((SPATIAL / "f32r-line6.json").read_bytes()))


if __name__ == "__main__":
    main()
