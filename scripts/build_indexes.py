"""Build offline indexes for the Yale and IVTFF snapshots. Uses only Python's standard library."""

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "index"
EDITIONS = {
    "FG": "FG2a-n",
    "CD": "CD2a-n",
    "IT": "IT2a-n",
    "ZL": "ZL3b-n",
    "GC": "GC2a-n",
    "RF": "RF1b-e",
}
PAGE = r"f(?:[0-9]+[rv][0-9]*|Ros)"
LOCUS = re.compile(rf"({PAGE})\.([0-9]+),(.)([PLCR])(.)")
PLAIN_LINE = re.compile(r"[a-z]+(?:\.[a-z]+)*")


def plain_payload(payload):
    """Keep the edition's literal dots; reject the whole locus if anything else is marked."""
    text = payload.replace("<%>", "").replace("<$>", "")
    return text if PLAIN_LINE.fullmatch(text) else None


def quire_number(letter):
    return ord(letter) - ord("A") + 1


def write_table(name, columns, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def canvas_index():
    manifest = json.loads((DATA / "yale/ms408-manifest.json").read_bytes())
    catalog, = manifest["homepage"]
    rows = []
    by_side = defaultdict(list)
    for pos, canvas in enumerate(manifest["items"], start=1):
        label, = canvas["label"]["none"]
        oid = canvas["id"].rsplit("/", 1)[1]
        annotation_page, = canvas["items"]
        annotation, = annotation_page["items"]
        image = annotation["body"]
        service, = image["service"]
        rows.append((pos, pos + 1, oid, label, canvas["width"], canvas["height"], canvas["id"], f"{catalog['id']}?child_oid={oid}", image["id"], service["@id"] + "/info.json"))
        for side in set(re.findall(r"\b[0-9]+[rv]\b", label)):
            by_side["f" + side].append(oid)
        if label == "85v and 86r (foldout)":
            by_side["fRos"].append(oid)
    write_table("canvases.csv", ("canvas_position", "pdf_page", "image_oid", "yale_label", "width_px", "height_px", "canvas_url", "viewer_url", "jpeg_url", "info_url"), rows)
    return by_side


def read_edition(stem, directory=None):
    path = (DATA / "ivtff" if directory is None else Path(directory)) / (stem + ".txt")
    lines = path.read_bytes().decode("latin-1").splitlines()
    header = lines[0].split()
    if header[:1] != ["#=IVTFF"] or header[2:3] != ["2.0"]:
        raise ValueError(f"{path}: not an IVTFF 2.0 file")
    pages = {}
    loci = {}
    current = None
    for n, line in enumerate(lines[1:], 2):
        if not line.strip() or line.startswith("#"):
            continue
        prefix, sep, body = line.partition(">")
        key = prefix[1:]
        if not line.startswith("<") or not sep:
            raise ValueError(f"{path}:{n}: unsupported record")
        if re.fullmatch(PAGE, key):
            if key in pages:
                raise ValueError(f"{path}:{n}: duplicate page {key}")
            current = key
            pages[key] = dict(re.findall(r"\$([A-Z])=(\S)(?=\s|>)", body))
        else:
            match = LOCUS.fullmatch(key)
            if match is None or match[1] != current or key in loci:
                raise ValueError(f"{path}:{n}: invalid or duplicate locus {key}")
            loci[key] = (current, match[4], body.strip())
    return header[1], pages, loci


def marker_comparison(editions):
    _, pages, zl = editions["ZL"]
    _, it_pages, it = editions["IT"]
    rows = []
    for register in ("A", "B"):
        shared = 0
        kept = 0
        used_pages = set()
        counts = {"ZL": Counter(), "IT": Counter()}
        for key in zl.keys() & it.keys():
            page, kind, z_text = zl[key]
            if kind != "P" or pages[page].get("I") != "H" or pages[page].get("L") != register:
                continue
            if (it_pages[page].get("I"), it_pages[page].get("L")) != ("H", register):
                raise ValueError(f"{key}: conflicting page annotations")
            shared += 1
            pair = [plain_payload(s) for s in (z_text, it[key][2])]
            if None in pair:
                continue
            kept += 1
            used_pages.add(page)
            for edition, text in zip(("ZL", "IT"), pair):
                counts[edition].update(text.split("."))
        for edition, tokens in counts.items():
            rows.append((register, edition, shared, kept, len(used_pages), sum(tokens.values()), tokens["chedy"], tokens["daiin"]))
    write_table("herbal-markers.csv", ("currier", "edition", "shared_P_loci", "retained_P_loci", "contributing_pages", "retained_tokens", "chedy", "daiin"), rows)


def main():
    OUT.mkdir(exist_ok=True)
    by_side = canvas_index()
    editions = {code: read_edition(stem) for code, stem in EDITIONS.items()}
    reference = editions["ZL"][1]
    sizes = {}
    totals = []
    for code, (alphabet, pages, loci) in editions.items():
        if pages.keys() - reference.keys():
            raise ValueError(f"{code}: pages not in the reference page index")
        sizes[code] = Counter(page for page, _, _ in loci.values())
        kinds = Counter(kind for _, kind, _ in loci.values())
        totals.append((code, EDITIONS[code] + ".txt", alphabet, len(pages), len(loci), *(kinds[k] for k in "PLCR")))
    write_table("editions.csv", ("edition", "file", "alphabet", "page_headers", "loci", "paragraph_loci", "label_loci", "circular_loci", "radial_loci"), totals)

    rows = []
    for page, tags in reference.items():
        side = re.sub(r"(?<=[rv])[0-9]+$", "", page)
        oids = by_side.get(side)
        if not oids:
            raise ValueError(f"{page}: no candidate Yale image; review foldout mapping")
        n = quire_number(tags["Q"])
        rows.append((page, n, tags["B"], tags["I"], tags.get("L", ""), tags["H"], ";".join(oids), *(sizes[k][page] if page in editions[k][1] else "" for k in editions)))
    write_table("pages.csv", ("ivtff_page", "quire", "bifolium_in_quire", "illustration", "currier", "davis_hand", "candidate_image_oids", *(k + "_loci" for k in editions)), rows)
    marker_comparison(editions)


if __name__ == "__main__":
    main()
