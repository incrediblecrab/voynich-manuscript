#!/usr/bin/env python3
"""Edge-glyph coupling and line-end fragments: MS 408 against manuscripts as written.

Implements SCRIBAL-COUPLING-PROTOCOL.md. Clarifications fixed before any result
(recorded in RUN-2026-11-30.md): tokens are lowercased; leading and trailing
characters that are not letters, combining marks, '&' or the Tironian et are
stripped before units are taken; a token with no letter left is dropped.
"""
import csv
import gzip
import math
import random
import re
import sys
import unicodedata
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
SEED = 20261130
PAIRS, DRAWS, PERMS = 2000, 20, 20
LINES_PER_DRAW = 300
GLYPH_UNITS = re.compile(r"ckh|cth|cph|cfh|ch|sh|[a-z]")
KEEP = {"&", "\u204a"}


def is_core(ch):
    return unicodedata.category(ch)[0] in "LM" or ch in KEEP


def strip_token(tok):
    tok = tok.lower()
    i, j = 0, len(tok)
    while i < j and not is_core(tok[i]):
        i += 1
    while j > i and not is_core(tok[j - 1]):
        j -= 1
    tok = tok[i:j]
    if not any(unicodedata.category(c)[0] == "L" or c in KEEP for c in tok):
        return None
    return tok


def graphemes(tok):
    units = []
    for ch in tok:
        if units and unicodedata.combining(ch):
            units[-1] += ch
        else:
            units.append(ch)
    return units


def letters_only(tok):
    s = "".join(c for c in unicodedata.normalize("NFD", tok) if "a" <= c <= "z")
    return s or None


# ---------- texts: each is a list of lines, each line a list of tokens; plus a unit function

def catmus_texts():
    by_ms = defaultdict(list)
    meta = {}
    with gzip.open(ROOT / "data/controls/catmus/lines.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["region"] != "MainZone" or row["line_type"] != "DefaultLine":
                continue
            try:
                cent = int(row["century"])
            except ValueError:
                continue
            if not 13 <= cent <= 16:
                continue
            toks = [t for t in (strip_token(x) for x in row["text"].split()) if t]
            if toks:
                by_ms[row["shelfmark"]].append(toks)
                meta[row["shelfmark"]] = (row["language"], cent, row["script_type"], row["genre"])
    return by_ms, meta


def vms_texts():
    out = {}
    for currier in ("A", "B"):
        lines = []
        for r in vms_corpus.lines("ZL"):
            if r["currier"] != currier:
                continue
            toks = [t["text"] for t in r["tokens"] if t["clean"]]
            if toks:
                lines.append(toks)
        out[currier] = lines
    return out


def gibberish_lines():
    lines = []
    with zipfile.ZipFile(ROOT / "data/controls/gibberish_transcriptions.zip") as z:
        for name in sorted(z.namelist()):
            if not name.endswith(".txt"):
                continue
            for raw in z.read(name).decode("utf-8", "replace").splitlines():
                toks = [t for t in (letters_only(strip_token(x) or "") if strip_token(x) else None for x in raw.split()) if t]
                if toks:
                    lines.append(toks)
    return lines


def naibbe_lines():
    path = ROOT / "data/controls/naibbe/encrypted/nathist_output_ciphertext.txt"
    if not path.exists():
        return None
    lines = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        toks = [t for t in re.split(r"[\s.]+", raw.strip().lower()) if re.fullmatch(r"[a-z]+", t or "")]
        if toks:
            lines.append(toks)
    return lines


# ---------- statistics

def mi(pairs):
    n = len(pairs)
    joint = Counter(pairs)
    left = Counter(a for a, _ in pairs)
    right = Counter(b for _, b in pairs)
    h = 0.0
    for (a, b), c in joint.items():
        h += c / n * math.log2(c * n / (left[a] * right[b]))
    return h


def entropy(xs):
    n = len(xs)
    return -sum(c / n * math.log2(c / n) for c in Counter(xs).values())


def coupling(lines, unit_fn, rng):
    edges = []
    for toks in lines:
        us = [unit_fn(t) for t in toks]
        for a, b in zip(us, us[1:]):
            if a and b:
                edges.append((a[-1], b[0]))
    if len(edges) < PAIRS:
        return None, len(edges)
    vals, norms = [], []
    for _ in range(DRAWS):
        sample = rng.sample(edges, PAIRS)
        raw = mi(sample)
        rights = [b for _, b in sample]
        null = 0.0
        for _ in range(PERMS):
            rng.shuffle(rights)
            null += mi(list(zip((a for a, _ in sample), rights)))
        corrected = raw - null / PERMS
        vals.append(corrected)
        hmin = min(entropy([a for a, _ in sample]), entropy([b for _, b in sample]))
        norms.append(corrected / hmin if hmin > 0 else float("nan"))
    return (sum(vals) / DRAWS, sum(norms) / DRAWS), len(edges)


def orphan_excess(lines, type_fn, rng):
    eligible = [l for l in lines if len(l) >= 3]
    if len(eligible) < LINES_PER_DRAW:
        return None
    counts = Counter(type_fn(t) for l in lines for t in l)
    fin, ini = [], []
    for _ in range(DRAWS):
        sample = rng.sample(eligible, LINES_PER_DRAW)
        f = i = m = 0
        nm = 0
        for l in sample:
            types = [type_fn(t) for t in l]
            f += counts[types[-1]] == 1
            i += counts[types[0]] == 1
            for t in types[1:-1]:
                m += counts[t] == 1
                nm += 1
        fin.append(f / len(sample) - m / nm)
        ini.append(i / len(sample) - m / nm)
    return sum(fin) / DRAWS, sum(ini) / DRAWS


def vms_rejoin(rng):
    rows = []
    for currier in ("A", "B"):
        by_page = defaultdict(list)
        inside = Counter()
        for r in vms_corpus.lines("ZL"):
            if r["currier"] != currier:
                continue
            toks = [t["text"] for t in r["tokens"] if t["clean"]]
            if len(toks) < 2:
                continue
            by_page[r["page"]].append((r, toks))
            inside.update(toks[1:-1])
        obs = hits = null_hits = null_n = 0
        for page, recs in by_page.items():
            for (r1, t1), (r2, t2) in zip(recs, recs[1:]):
                if r2["par_start"] or r1["par_end"]:
                    continue
                obs += 1
                hits += inside[t1[-1] + t2[0]] > 0
                others = [t for (_, t) in recs if t is not t2]
                for _ in range(10):
                    o = rng.choice(others)
                    null_hits += inside[t1[-1] + o[0]] > 0
                    null_n += 1
        rows.append((currier, obs, hits / obs if obs else float("nan"), null_hits / null_n if null_n else float("nan")))
    return rows


def main():
    rng = random.Random(SEED)
    results = []
    vms = vms_texts()
    for currier, lines in vms.items():
        for label, fn in (("EVA letters", list), ("glyph units", GLYPH_UNITS.findall)):
            c, n = coupling(lines, fn, rng)
            oe = orphan_excess(lines, lambda t: t, rng)
            results.append(("MS408", f"ZL Currier {currier}", "", "", label, n, *(c or (None, None)), *(oe or (None, None))))
    gib = gibberish_lines()
    c, n = coupling(gib, list, rng)
    oe = orphan_excess(gib, lambda t: t, rng)
    results.append(("nonsense", "Gaskell-Bowern pooled", "", "", "letters", n, *(c or (None, None)), *(oe or (None, None))))
    nb = naibbe_lines()
    if nb:
        c, n = coupling(nb, list, rng)
        oe = orphan_excess(nb, lambda t: t, rng)
        results.append(("cipher", "Naibbe Pliny ciphertext", "", "", "letters", n, *(c or (None, None)), *(oe or (None, None))))
    by_ms, meta = catmus_texts()
    for ms in sorted(by_ms):
        lines = by_ms[ms]
        lang, cent, script, genre = meta[ms]
        g_lines = lines
        l_lines = [[x for x in (letters_only(t) for t in l) if x] for l in lines]
        for version, ls, fn in (("G", g_lines, graphemes), ("L", l_lines, list)):
            c, n = coupling(ls, fn, rng)
            oe = orphan_excess(ls, (lambda t: letters_only(t) or t), rng)
            results.append(("CATMuS", ms, lang, cent, version, n, *(c or (None, None)), *(oe or (None, None))))
        print(ms, flush=True)
    with (OUT / "scribal-coupling.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["group", "text", "language", "century", "version", "edge_pairs", "coupling_bits", "coupling_normalized", "final_orphan_excess", "initial_orphan_excess"])
        for r in results:
            w.writerow([f"{x:.5f}" if isinstance(x, float) else x for x in r])
    with (OUT / "scribal-rejoin.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "line_transitions", "rejoin_attested_share", "same_page_null_share"])
        for r in vms_rejoin(rng):
            w.writerow([f"{x:.5f}" if isinstance(x, float) else x for x in r])


if __name__ == "__main__":
    main()
