#!/usr/bin/env python3
"""Build the inputs of the decoding learning-curve audit (OVERFIT-PROTOCOL.md).

Writes <outdir>/texts.tsv (text_id, page_id, tokens) and <outdir>/lm_corpus.txt.
"""
import csv
import gzip
import re
import sys
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = 100


def letters(tok):
    return "".join(c for c in unicodedata.normalize("NFD", tok.lower()) if "a" <= c <= "z")


def chunk(tokens, prefix):
    out = []
    for i in range(0, len(tokens) - PAGE + 1, PAGE):
        out.append((f"{prefix}-{i // PAGE:03d}", tokens[i:i + PAGE]))
    return out


def main(outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    rows = []
    for currier in ("A", "B"):
        pages = {}
        for r in vms_corpus.lines("ZL"):
            if r["currier"] == currier:
                pages.setdefault(r["page"], []).extend(t["text"] for t in r["tokens"] if t["clean"])
        rows += [(f"VMS_{currier}", p, t) for p, t in pages.items() if len(t) >= 50]
    latin = {}
    with gzip.open(ROOT / "data/controls/catmus/lines.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["language"] == "Latin" and row["century"] in ("14", "15") and row["region"] == "MainZone":
                toks = [w for w in (letters(x) for x in row["text"].split()) if w]
                if toks:
                    latin.setdefault(row["shelfmark"], []).append(toks)
    control = max(latin, key=lambda m: sum(len(l) for l in latin[m]))
    rows += [("LATIN_CONTROL_PLAIN", p, t) for p, t in chunk([w for l in latin[control] for w in l], "latin")]
    with open(outdir / "lm_corpus.txt", "w") as f:
        for ms, lines in sorted(latin.items()):
            if ms != control:
                for l in lines:
                    f.write(" ".join(l) + "\n")
    naibbe = ROOT / "data/controls/naibbe/encrypted/nathist_output_ciphertext.txt"
    toks = [t for t in re.split(r"[\s.]+", naibbe.read_text(errors="replace").lower()) if re.fullmatch(r"[a-z]+", t or "")]
    rows += [("NAIBBE", p, t) for p, t in chunk(toks, "naibbe")]
    with zipfile.ZipFile(ROOT / "data/controls/gibberish_transcriptions.zip") as z:
        for name in sorted(n for n in z.namelist() if n.endswith(".txt")):
            toks = [w for w in (letters(x) for x in z.read(name).decode("utf-8", "replace").split()) if w]
            rows += [("GIBBERISH", p, t) for p, t in chunk(toks, Path(name).stem.replace(" ", "_"))]
            if len(toks) % PAGE >= 50:
                rows.append(("GIBBERISH", Path(name).stem.replace(" ", "_") + "-tail", toks[-(len(toks) % PAGE):]))
    with open(outdir / "texts.tsv", "w") as f:
        f.write("text_id\tpage_id\ttokens\n")
        for tid, p, t in rows:
            f.write(f"{tid}\t{p}\t{' '.join(t)}\n")
    print("control manuscript:", control)
    print(Counter(r[0] for r in rows))


if __name__ == "__main__":
    main(sys.argv[1])
