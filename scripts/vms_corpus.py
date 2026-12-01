"""Shared loader for the November 30, 2026 battery: ordered lines of one IVTFF edition.

Each line record keeps the page metadata from the page header, the locus type
(P paragraph, L label, C circular, R radial), the paragraph-start and
paragraph-end marks, whether the page is in the lockbox, and the tokens.

Token policy (fixed before any November 30 result):
- Inline comments <!...> are removed. <%> and <$> (paragraph start/end) are removed
  and recorded as flags. <-> (drawing interruption) is a certain word break that
  is also recorded as a gap position.
- Alternatives [a:b] keep the first reading; the token is flagged `alt`.
- Ligature braces {..} are removed when their contents are plain letters; anything
  else inside braces (e.g. {@209;h}) makes the token unclear.
- '.' is a certain break. ',' (uncertain break) is a break when uncertain_breaks=True
  (default) and otherwise joins the two sides.
- A token is `clean` when it is [a-z]+ with no '?', '*', '@' code, quote mark or
  alternative. Callers decide whether to drop unclear tokens or whole lines.
"""

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_indexes import EDITIONS, read_edition  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
LOCKBOX = ROOT / "data/index/lockbox-2026-11-30.csv"
PAGES = ROOT / "data/index/pages.csv"
CLEAN = re.compile(r"[a-z]+")


def read_ivtff(edition):
    """Read an IVTFF edition; RFd interprets RF's @152; d-form before tokenization."""
    if edition != "RFd":
        return read_edition(EDITIONS[edition])
    alphabet, pages, loci = read_edition(EDITIONS["RF"])
    return alphabet, pages, {
        key: (page, kind, payload.replace("@152;", "d"))
        for key, (page, kind, payload) in loci.items()
    }


def lockbox_pages():
    with LOCKBOX.open(newline="") as f:
        return {r["ivtff_page"] for r in csv.DictReader(f)}


def page_table():
    with PAGES.open(newline="") as f:
        return {r["ivtff_page"]: r for r in csv.DictReader(f)}


def _strip_comments(text):
    return re.sub(r"<![^>]*>", "", text)


def _first_alternative(text):
    flagged = "[" in text
    return re.sub(r"\[([^:\]]*)(?::[^\]]*)*\]", lambda m: m.group(1), text), flagged


def _clean_braces(token):
    unclear = False

    def repl(m):
        nonlocal unclear
        inner = m.group(1).replace("'", "")
        if CLEAN.fullmatch(inner):
            return inner
        unclear = True
        return m.group(0)

    return re.sub(r"\{([^}]*)\}", repl, token), unclear


def tokenize(payload, uncertain_breaks=True):
    """Return (tokens, info). tokens: list of dicts {text, clean, alt}. info: flags."""
    info = {"par_start": "<%>" in payload, "par_end": "<$>" in payload, "drawing_gaps": 0}
    text = _strip_comments(payload).replace("<%>", "").replace("<$>", "")
    info["drawing_gaps"] = text.count("<-")
    text = re.sub(r"<[-~]?>", ".", text)          # <-> and similar interruptions: certain break
    text = re.sub(r"<[^>]*>", "", text)            # any other inline markup
    text, alt_any = _first_alternative(text)
    if not uncertain_breaks:
        text = text.replace(",", "")
    parts = re.split(r"[.,]", text)
    tokens = []
    for part in parts:
        if not part:
            continue
        t, unclear = _clean_braces(part)
        clean = (not unclear) and CLEAN.fullmatch(t) is not None
        tokens.append({"text": t, "clean": clean, "alt": alt_any and "[" in payload})
    return tokens, info


def lines(edition="ZL", uncertain_breaks=True, include_lockbox=False, kinds=("P",)):
    """Yield line records in file order."""
    _, pages, loci = read_ivtff(edition)
    locked = lockbox_pages()
    meta = page_table()
    order = 0
    for key, (page, kind, payload) in loci.items():
        if kinds and kind not in kinds:
            continue
        in_lock = page in locked
        if in_lock and not include_lockbox:
            continue
        m = re.match(r"(f[0-9a-zA-Z]+)\.([0-9]+),(.)([PLCR])(.)", key)
        tokens, info = tokenize(payload, uncertain_breaks)
        row = meta.get(page, {})
        order += 1
        yield {
            "edition": edition, "locus": key, "page": page, "line_no": int(m.group(2)),
            "kind": kind, "locus_mark": m.group(3), "locus_sub": m.group(5), "order": order,
            "quire": row.get("quire", ""), "bifolium": row.get("bifolium_in_quire", ""),
            "illustration": pages[page].get("I", ""), "currier": pages[page].get("L", ""),
            "hand": pages[page].get("H", ""), "lockbox": in_lock,
            "tokens": tokens, **info,
        }


if __name__ == "__main__":
    n = sum(1 for _ in lines("ZL"))
    nl = sum(1 for _ in lines("ZL", include_lockbox=True))
    toks = sum(len(r["tokens"]) for r in lines("ZL"))
    clean = sum(t["clean"] for r in lines("ZL") for t in r["tokens"])
    print(f"ZL paragraph lines outside lockbox: {n} (all: {nl}); tokens {toks}, clean {clean}")
