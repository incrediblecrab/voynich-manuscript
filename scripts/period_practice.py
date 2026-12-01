#!/usr/bin/env python3
"""Three period-practice tests (PERIOD-PRACTICE-PROTOCOL.md): code signs, repeated first words, closing formulas."""
import csv
import math
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_indexes import EDITIONS, read_edition  # noqa: E402
import vms_corpus  # noqa: E402
from yq_mechanism import parse  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/index"
SEED = 20261201
CODE = re.compile(r"@[0-9]+;")
GALLOWS = ("ckh", "cth", "cph", "cfh", "k", "t", "p", "f")


# ---------------------------------------------------------------- A. rare signs

def raw_tokens():
    """(page, token) for every token of every locus type outside the lockbox; also whole-file letter counts."""
    _, pages, loci = read_edition(EDITIONS["ZL"])
    locked = vms_corpus.lockbox_pages()
    toks, whole = [], Counter()
    for key, (page, kind, payload) in loci.items():
        t, _, _, _ = parse(payload)
        for x in t:
            whole.update(CODE.findall(x))
            whole.update(CODE.sub("", x))
            if page not in locked:
                toks.append((page, x))
    return toks, whole


def signs_in(token, rare_letters):
    out = CODE.findall(token)
    out += [c for c in CODE.sub("", token) if c in rare_letters]
    return out


def clustering(occ_pages, page_weights, rng, sims=10000):
    """occ_pages: {type: [page,...]}. Returns per-type (n, D, expected D, p) and total test."""
    pages = list(page_weights)
    weights = [page_weights[p] for p in pages]
    cum = []
    s = 0
    for w in weights:
        s += w
        cum.append(s)
    def draw(n):
        import bisect
        return {pages[bisect.bisect_left(cum, rng.random() * s)] for _ in range(n)}
    per_type = {}
    totals = []
    obs_total = sum(len(set(v)) for v in occ_pages.values())
    sim_by_type = {k: [] for k in occ_pages}
    for _ in range(sims):
        tot = 0
        for k, v in occ_pages.items():
            d = len(draw(len(v)))
            sim_by_type[k].append(d)
            tot += d
        totals.append(tot)
    for k, v in occ_pages.items():
        d = len(set(v))
        sims_k = sim_by_type[k]
        per_type[k] = (len(v), d, sum(sims_k) / len(sims_k), (1 + sum(x <= d for x in sims_k)) / (1 + len(sims_k)))
    p_total = (1 + sum(x <= obs_total for x in totals)) / (1 + len(totals))
    return per_type, obs_total, sum(totals) / len(totals), p_total


def part_a(rng):
    toks, whole = raw_tokens()
    rare_letters = {c for c, n in whole.items() if len(c) == 1 and c.isalpha() and n < 100}
    page_weights = Counter(p for p, _ in toks)
    occ = defaultdict(list)
    alone = Counter()
    for page, t in toks:
        for s in signs_in(t, rare_letters):
            occ[s].append(page)
            alone[s] += t == s
    tested = {k: v for k, v in occ.items() if len(v) >= 3}
    per_type, obs, exp, p = clustering(tested, page_weights, rng)
    n_occ = sum(len(v) for v in tested.values())
    alone_share = sum(alone[k] for k in tested) / n_occ
    ordinary = [(t, c) for _, t in toks for c in CODE.sub("", t) if c.isalpha() and c not in rare_letters]
    ord_alone = sum(t == c for t, c in ordinary) / len(ordinary)
    # calibration: planted nomenclator and planted decoration
    word_pages = defaultdict(list)
    for page, t in toks:
        if re.fullmatch(r"[a-z]+", t):
            word_pages[t].append(page)
    cands = [(len(set(v)) / len(v), w) for w, v in word_pages.items() if 3 <= len(v) <= 10]
    planted = {f"code:{w}": word_pages[w] for _, w in sorted(cands)[:20]}
    _, pobs, pexp, pp = clustering(planted, page_weights, rng, sims=2000)
    all_pages = [p for p, _ in toks]
    deco = {f"deco{i}": [rng.choice(all_pages) for _ in range(len(v))] for i, v in enumerate(tested.values())}
    _, dobs, dexp, dp = clustering(deco, page_weights, rng, sims=2000)
    rows = [("A", "rare letters (<100 in ZL)", "".join(sorted(rare_letters)), "", "", ""),
            ("A", "tested sign types / occurrences", len(tested), n_occ, "", ""),
            ("A", "total distinct pages observed / expected / p(clustered)", obs, round(exp, 2), p, ""),
            ("A", "standing-alone share, rare signs / ordinary letters", round(alone_share, 4), round(ord_alone, 4), "", ""),
            ("A", "calibration planted nomenclator: observed / expected / p", pobs, round(pexp, 2), pp, ""),
            ("A", "calibration planted decoration: observed / expected / p", dobs, round(dexp, 2), dp, "")]
    for k, (n, d, e, pk) in sorted(per_type.items(), key=lambda kv: kv[1][3]):
        rows.append(("A-type", k, n, d, round(e, 2), round(pk, 4)))
    return rows


# ---------------------------------------------------------------- B. first words

def strip_gallows(t):
    for g in GALLOWS:
        if t.startswith(g) and len(t) > len(g):
            return t[len(g):]
    return t


def part_b(rng):
    pages = defaultdict(list)
    for r in vms_corpus.lines("ZL"):
        if r["illustration"] == "H":
            pages[r["page"]].append(r)
    alltoks = [t["text"] for r in vms_corpus.lines("ZL") for t in r["tokens"] if t["clean"]]
    rows = []
    for version, fn in (("exact", lambda t: t), ("leading gallows removed", strip_gallows)):
        freq = Counter(fn(t) for t in alltoks)
        def binof(t):
            return int(math.log2(freq[fn(t)])) if freq[fn(t)] else -1
        for planted in (False, True):
            per_page = []
            for page, lines in sorted(pages.items()):
                toks = [t["text"] for r in lines for t in r["tokens"] if t["clean"]]
                if len(toks) < 10 or not lines[0]["tokens"] or not lines[0]["tokens"][0]["clean"]:
                    continue
                first = toks[0]
                if planted:
                    toks = toks[:]
                    toks.insert(rng.randrange(2, len(toks) + 1), first)
                forms = Counter(fn(t) for t in toks)
                r_first = forms[fn(first)] >= 2
                pool = [i for i in range(1, len(toks)) if binof(toks[i]) == binof(first)]
                pick = rng.sample(pool, min(20, len(pool)))
                if not pick:
                    continue
                r_ctrl = sum(forms[fn(toks[i])] >= 2 for i in pick) / len(pick)
                per_page.append((page, r_first, r_ctrl))
            diff = sum(a - b for _, a, b in per_page) / len(per_page)
            boots = []
            for _ in range(1000):
                s = [rng.choice(per_page) for _ in per_page]
                boots.append(sum(a - b for _, a, b in s) / len(s))
            boots.sort()
            rows.append(("B", f"{version}{' (planted repeat)' if planted else ''}", len(per_page),
                         round(sum(a for _, a, _ in per_page) / len(per_page), 4),
                         round(sum(b for _, _, b in per_page) / len(per_page), 4),
                         f"{diff:.4f} [{boots[12]:.4f}, {boots[987]:.4f}] (97.5%)"))
    return rows


# ---------------------------------------------------------------- C. closing formulas

def concentration(tokens):
    c = Counter(tokens)
    n = len(tokens)
    top = [v for _, v in c.most_common(5)]
    ent = -sum(v / n * math.log2(v / n) for v in c.values())
    return top[0] / n, sum(top) / n, ent


def compare(final_by_unit, inner_by_unit, rng, draws=1000):
    units = sorted(set(final_by_unit) | set(inner_by_unit))
    out = []
    for _ in range(draws):
        pick = [rng.choice(units) for _ in units]
        f = [t for u in pick for t in final_by_unit.get(u, [])]
        g = [t for u in pick for t in inner_by_unit.get(u, [])]
        n = min(len(f), len(g))
        if n < 10:
            continue
        cf = concentration(rng.sample(f, n))
        cg = concentration(rng.sample(g, n))
        out.append(tuple(a - b for a, b in zip(cf, cg)))
    res = []
    for i in range(3):
        v = sorted(x[i] for x in out)
        res.append((sum(v) / len(v), v[int(0.025 * len(v))], v[int(0.975 * len(v)) - 1]))
    return res


def forme_of_cury():
    text = (ROOT / "data/controls/forme-of-cury/pg8102.txt").read_bytes().decode("latin-1").replace("\r", "")
    heading = re.compile(r"^[A-Z][A-Z0-9 \[\]'.,&;:-]*\.\s+[IVXLC]+\.\s*$")
    recipes, cur, in_notes = [], None, False
    for line in text.split("\n"):
        if heading.match(line.strip()):
            if cur:
                recipes.append(" ".join(cur))
            cur, in_notes = [], False
        elif line.lstrip().startswith("["):
            in_notes = True  # footnotes run to the next heading, including their continuation lines
        elif cur is not None and line.strip() and not in_notes:
            cur.append(line.strip())
    if cur:
        recipes.append(" ".join(cur))
    final, inner = {}, {}
    for i, body in enumerate(recipes):
        body = re.sub(r"\[[0-9]+\]", "", body)
        sents = [s for s in re.split(r"\.", body) if re.search(r"[A-Za-z]", s)]
        words = [[w for w in re.findall(r"[A-Za-z\u00c0-\u00ff]+", s.lower())] for s in sents]
        words = [w for w in words if w]
        if len(words) < 2:
            continue
        final[i] = [words[-1][-1]]
        inner[i] = [w[-1] for w in words[:-1]]
    return final, inner, len(recipes)


def part_c(rng):
    final, inner = defaultdict(list), defaultdict(list)
    for r in vms_corpus.lines("ZL"):
        if not ((r["illustration"] == "S" and r["quire"] == "20") or r["illustration"] == "P"):
            continue
        toks = [t["text"] for t in r["tokens"] if t["clean"]]
        if not toks:
            continue
        (final if r["par_end"] else inner)[r["page"]].append(toks[-1])
    rows = []
    names = ("top-1 share", "top-5 share", "entropy bits")
    res = compare(final, inner, rng)
    nf, ni = sum(map(len, final.values())), sum(map(len, inner.values()))
    for name, (m, lo, hi) in zip(names, res):
        rows.append(("C", f"MS 408 paragraph-final minus inner-line-final, {name}", nf, ni, round(m, 4), f"[{lo:.4f}, {hi:.4f}]"))
    ff, fi, nrec = forme_of_cury()
    res = compare(ff, fi, rng)
    for name, (m, lo, hi) in zip(names, res):
        rows.append(("C", f"Forme of Cury recipe-final minus inner-sentence-final, {name}", sum(map(len, ff.values())), sum(map(len, fi.values())), round(m, 4), f"[{lo:.4f}, {hi:.4f}]"))
    top_f = Counter(t for v in final.values() for t in v).most_common(5)
    top_c = Counter(t for v in ff.values() for t in v).most_common(5)
    rows.append(("C", "MS 408 top paragraph-final tokens", str(top_f), "", "", ""))
    rows.append(("C", f"Forme of Cury top recipe-final words ({nrec} recipes parsed)", str(top_c), "", "", ""))
    return rows


def main():
    rng = random.Random(SEED)
    rows = part_a(rng) + part_b(rng) + part_c(rng)
    with (OUT / "period-practice.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["part", "statistic", "v1", "v2", "v3", "v4"])
        w.writerows(rows)
    for r in rows:
        if r[0] != "A-type":
            print(r)


if __name__ == "__main__":
    main()
