"""Extract the as-written layer of CoReMA TEI transcriptions."""

import argparse
import csv
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET


NS = {"t": "http://www.tei-c.org/ns/1.0"}
TEI = "{" + NS["t"] + "}"
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
OMIT = {
    "ex", "expan", "corr", "reg", "del", "supplied", "note", "fw", "gap",
    "teiHeader", "editorialDecl", "desc", "figDesc", "listTranspose", "app",
    "witDetail", "certainty", "respons", "standOff", "annotation", "interp",
    "interpGrp", "index",
}
READINGS = {TEI + name for name in ("sic", "orig", "abbr")}
HARD_BREAK = object()
WORD_CONTINUES = object()
FIELDS = ("id", "title", "orig_date_text", "not_before", "not_after", "lines", "tokens")


def events(node):
    """Yield literal text fragments and line boundaries in document order."""
    if not node.tag.startswith(TEI):
        return
    tag = node.tag[len(TEI):]
    if tag in OMIT or node.get("type") == "editorial":
        return
    if tag in ("lb", "pb", "cb"):
        yield WORD_CONTINUES if tag == "lb" and node.get("break") == "no" else HARD_BREAK
        return
    if tag == "space":
        yield " "
        return
    if tag == "choice":
        for child in node:
            if child.tag in READINGS:
                yield from events(child)
                break
        return

    if node.text:
        yield node.text
    for child in node:
        yield from events(child)
        # A tail belongs to the surrounding text, even if the child was omitted.
        if child.tail:
            yield child.tail


def physical_lines(body):
    fragments = []
    for event in events(body):
        if event is HARD_BREAK or event is WORD_CONTINUES:
            yield "".join(fragments).split(), event
            fragments.clear()
        else:
            fragments.append(event)
    yield "".join(fragments).split(), HARD_BREAK


def diplomatic_lines(body):
    pending = ""
    for words, boundary in physical_lines(body):
        # A continued word can span inline tags or even several physical lines.
        if pending and words:
            pending += words.pop(0)
            if words:
                yield pending
        if words:
            pending = " ".join(words)
        if boundary is HARD_BREAK and pending:
            yield pending
            pending = ""


def label(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def origin_date(root):
    origins = root.findall("t:teiHeader//t:msDesc//t:origDate", NS)
    if not origins:
        return "", "", ""
    # M11 also has a date scoped to particular folios.
    origin = next((o for o in origins if not o.get("corresp")), origins[0])
    dates = origin.findall("t:date", NS)
    german = (d for d in dates if d.get(XML_LANG, "").split("-")[0] == "de")
    date = next(german, dates[0] if dates else origin)

    def bound(*attributes):
        for element in (origin, date):
            for attribute in attributes:
                value = element.get(attribute)
                if value:
                    return value
        return ""

    return (label(date) or label(origin), bound("when", "notBefore", "from"),
            bound("when", "notAfter", "to"))


def sample_numbers(line_count):
    def digest(number):
        return hashlib.sha256(str(number).encode("ascii")).digest()

    ranked = sorted(range(1, line_count + 1), key=digest)
    return sorted(ranked[:10])


def extract(source, outdir, meta, samples):
    try:
        root = ET.parse(source).getroot()
    except ET.ParseError as exc:
        raise ValueError(f"{source}: {exc}") from exc
    body = root.find("t:text/t:body", NS)
    if body is None:
        raise ValueError(f"{source}: missing TEI text/body")
    lines = list(diplomatic_lines(body))
    with (outdir / (source.stem + ".txt")).open("w", encoding="utf-8", newline="\n") as out:
        for line in lines:
            out.write(line + "\n")

    title = label(root.find("t:teiHeader/t:fileDesc/t:titleStmt/t:title", NS))
    meta.writerow((source.stem, title, *origin_date(root), len(lines),
                   sum(len(line.split()) for line in lines)))
    samples.write(f"[{source.stem}]\n")
    for number in sample_numbers(len(lines)):
        samples.write(f"{number}\t{lines[number - 1]}\n")
    samples.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indir", required=True, type=Path)
    parser.add_argument("--outdir", required=True, type=Path)
    args = parser.parse_args()
    if not args.indir.is_dir():
        parser.error(f"not an input directory: {args.indir}")
    sources = sorted(path for path in args.indir.glob("*.xml") if path.is_file())
    if not sources:
        parser.error(f"no *.xml files in {args.indir}")
    if any(path.stem.casefold() == "samples" for path in sources):
        parser.error("a manuscript output would conflict with samples.txt")

    args.outdir.mkdir(parents=True, exist_ok=True)
    with (args.outdir / "meta.csv").open("w", encoding="utf-8", newline="") as table, \
         (args.outdir / "samples.txt").open("w", encoding="utf-8", newline="\n") as samples:
        meta = csv.writer(table)
        meta.writerow(FIELDS)
        for source in sources:
            extract(source, args.outdir, meta, samples)


if __name__ == "__main__":
    main()
