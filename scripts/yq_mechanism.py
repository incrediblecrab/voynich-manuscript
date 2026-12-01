#!/usr/bin/env python3
"""Why does qo- follow -y? Junction-type enrichment and complementary distribution (YQ-MECHANISM-PROTOCOL.md)."""
import csv
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_indexes import EDITIONS, read_edition  # noqa: E402
import vms_corpus  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
SEED = 20261201
BOOT = 1000
CLEAN = re.compile(r"[a-z]+")


def parse(payload):
    """Return (tokens, separators between consecutive tokens, par_start, par_end)."""
    text = re.sub(r"<![^>]*>", "", payload)
    par_start, par_end = "<%>" in text, "<$>" in text
    text = text.replace("<%>", "").replace("<$>", "")
    text = re.sub(r"<[-~]?>", "|", text)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[([^:\]]*)(?::[^\]]*)*\]", lambda m: m.group(1), text)
    text = re.sub(r"\{([a-z']*)\}", lambda m: m.group(1).replace("'", ""), text)
    parts = re.split(r"([.,|]+)", text)
    toks, seps = [], []
    pending = ""
    for part in parts:
        if not part:
            continue
        if re.fullmatch(r"[.,|]+", part):
            pending += part
            continue
        if toks:
            seps.append(pending)
        toks.append(part)
        pending = ""
    return toks, seps, par_start, par_end


def sep_type(sep):
    if "|" in sep:
        return "drawing"
    if "," in sep and "." not in sep:
        return "uncertain"
    return "certain"


def junctions(currier):
    """Yield (page, type, prev, next) for clean word pairs."""
    _, pages, loci = read_edition(EDITIONS["ZL"])
    locked = vms_corpus.lockbox_pages()
    by_page = defaultdict(list)
    for key, (page, kind, payload) in loci.items():
        if kind != "P" or page in locked or pages[page].get("L") != currier:
            continue
        by_page[page].append(parse(payload))
    out = []
    for page, lines in by_page.items():
        for toks, seps, _, _ in lines:
            for a, b, s in zip(toks, toks[1:], seps):
                if CLEAN.fullmatch(a) and CLEAN.fullmatch(b):
                    out.append((page, sep_type(s), a, b))
        for (t1, _, _, e1), (t2, _, s2, _) in zip(lines, lines[1:]):
            if not t1 or not t2:
                continue
            a, b = t1[-1], t2[0]
            if CLEAN.fullmatch(a) and CLEAN.fullmatch(b):
                out.append((page, "paragraph break" if (e1 or s2) else "line break", a, b))
    return out


TYPES = ("certain", "uncertain", "drawing", "line break", "paragraph break")


def ratio(rows):
    c = Counter()
    for _, _, a, b in rows:
        c[(a.endswith("y"), b.startswith("q"))] += 1
    py = c[(True, True)] / max(1, c[(True, True)] + c[(True, False)])
    pn = c[(False, True)] / max(1, c[(False, True)] + c[(False, False)])
    return (py / pn if pn else float("nan")), c


def s1(junc, rng):
    rows = []
    by_page = defaultdict(list)
    for j in junc:
        by_page[j[0]].append(j)
    pages = sorted(by_page)
    for t in TYPES:
        sel = [j for j in junc if j[1] == t]
        r, c = ratio(sel)
        boots = []
        for _ in range(BOOT):
            pick = [rng.choice(pages) for _ in pages]
            bs = [j for p in pick for j in by_page[p] if j[1] == t]
            rb, _ = ratio(bs)
            if rb == rb:
                boots.append(rb)
        boots.sort()
        lo = boots[int(0.025 * len(boots))] if boots else float("nan")
        hi = boots[int(0.975 * len(boots)) - 1] if boots else float("nan")
        rows.append((t, sum(c.values()), c[(True, True)], c[(True, False)], c[(False, True)], c[(False, False)], r, lo, hi))
    return rows


def s2(junc):
    adj = [j for j in junc if j[1] in ("certain", "uncertain")]
    qo = Counter(b[2:] for _, _, _, b in adj if b.startswith("qo"))
    o = Counter(b[1:] for _, _, _, b in adj if b.startswith("o"))
    stems = sorted(x for x in qo if qo[x] >= 20 and o[x] >= 20)
    rows = []
    def tally(stemset):
        res = {}
        for cond in (True, False):
            nxt = [b for _, _, a, b in adj if a.endswith("y") == cond]
            q = sum(1 for b in nxt if b.startswith("qo") and b[2:] in stemset)
            oo = sum(1 for b in nxt if b.startswith("o") and b[1:] in stemset)
            res[cond] = (len(nxt), q, oo)
        return res
    for x in stems:
        r = tally({x})
        rows.append((f"qo{x} / o{x}", *r[True], *r[False]))
    r = tally(set(stems))
    rows.append(("pooled", *r[True], *r[False]))
    return rows


def main():
    rng = random.Random(SEED)
    out1, out2 = [], []
    for currier in ("B", "A"):
        junc = junctions(currier)
        for row in s1(junc, rng):
            out1.append((currier, *row))
            print(currier, row, flush=True)
        for row in s2(junc):
            out2.append((currier, *row))
    with (OUT / "yq-junctions.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "junction", "pairs", "y_then_q", "y_then_other", "other_then_q", "other_then_other", "R", "boot_lo95", "boot_hi95"])
        for r in out1:
            w.writerow([f"{x:.4f}" if isinstance(x, float) else x for x in r])
    with (OUT / "yq-complement.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["currier", "forms", "after_y_next_words", "after_y_qo", "after_y_o", "after_other_next_words", "after_other_qo", "after_other_o"])
        w.writerows(out2)


if __name__ == "__main__":
    main()
