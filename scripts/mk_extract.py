#!/usr/bin/env python3
"""Extract manuscript writing from the Making and Knowing plain-text tc export."""

import argparse
import hashlib
import heapq
import re
from pathlib import Path


SUPPLIED = re.compile(r"\{[^{}\n]*\}|\[[^\[\]\n]*\]")
XML_TAG = re.compile(
    r"""<!--.*?-->|<\?.*?\?>|</?([A-Za-z_:][\w.:-]*)(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>""",
    re.DOTALL,
)
FOLIO = re.compile(r"(?:f(?:ol(?:io)?)?\.?\s*|p)?[0-9]{1,3}[rv]", re.I)


def strip_tag(match):
    name = (match.group(1) or "").rsplit(":", 1)[-1]
    return "\n" if name in {"lb", "pb"} else ""


def manuscript_lines(text):
    for raw in XML_TAG.sub(strip_tag, text).splitlines():
        line = SUPPLIED.sub("", raw)
        # Cancellation delimiters can nest, span lines, and occur inside words.
        # Keep the ink, not the delimiters. The export also has a stray '>'.
        line = line.replace("<-", "").replace("->", "").replace(">", "")
        line = " ".join(line.split())
        if line and not FOLIO.fullmatch(line):
            yield line


def line_hash(number):
    return hashlib.sha256(str(number).encode("ascii")).digest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    args = parser.parse_args()

    lines = list(manuscript_lines(args.source.read_text(encoding="utf-8-sig")))
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "mk.txt").open("w", encoding="utf-8", newline="\n") as corpus:
        corpus.writelines(line + "\n" for line in lines)

    sample = heapq.nsmallest(30, range(1, len(lines) + 1), key=line_hash)
    with (args.out / "report.txt").open("w", encoding="utf-8", newline="\n") as report:
        print(f"lines: {len(lines)}", file=report)
        print(f"tokens: {sum(len(line.split()) for line in lines)}", file=report)
        print("samples (lowest SHA-256 of the 1-based mk.txt line number in decimal ASCII):",
              file=report)
        for number in sample:
            print(f"{number}\t{lines[number - 1]}", file=report)


if __name__ == "__main__":
    main()
