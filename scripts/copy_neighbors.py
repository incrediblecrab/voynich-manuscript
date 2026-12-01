"""Local-copy prediction versus exact, endpoint-preserving reorderings. See COPY-PROTOCOL.md."""

import argparse
import csv
import itertools
import random
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from build_indexes import DATA, OUT, EDITIONS, plain_payload, quire_number, read_edition, write_table

FROZEN_QUIRES = {13, 20}
MIN_TOKENS, MAX_TOKENS = 4, 16
POLICIES = ('interior', 'same_length')
DOCUMENT_CAP = 64
ROOT_SEED = 4082026


@lru_cache(maxsize=16384)
def distance_class(a, b):
    """0 exact, 1 exactly one insertion/deletion/substitution, 2 all other distances."""
    if a == b:
        return 0
    if len(a) == len(b):
        return 1 if sum(x != y for x, y in zip(a, b)) == 1 else 2
    if len(a) > len(b):
        a, b = b, a
    if len(b) != len(a) + 1:
        return 2
    i = next((i for i in range(len(a)) if a[i] != b[i]), len(a))
    return 1 if a[i:] == b[i + 1:] else 2


def class_counts(tokens):
    return Counter(distance_class(a, b) for a, b in zip(tokens, tokens[1:]))


def expectation(tokens, policy):
    """Expected counts in classes 0,1 and number of edges having >1 attainable ordered spelling pair."""
    if policy not in POLICIES:
        raise ValueError(f'unknown policy: {policy}')
    n = len(tokens)
    keys = ['first'] + [len(t) if policy == 'same_length' else 'inside' for t in tokens[1:-1]] + ['last']
    groups = defaultdict(list)
    for i, g in enumerate(keys):
        groups[g].append(i)
    sums = [0., 0.]; movable = 0
    for a, b in zip(keys, keys[1:]):
        opts = [(tokens[i], tokens[j]) for i in groups[a] for j in groups[b] if i != j]
        if not opts:
            raise AssertionError('no possible adjacent pair')
        counts = Counter(distance_class(x, y) for x, y in opts)
        movable += len(set(opts)) > 1
        for k in (0, 1): sums[k] += counts[k] / len(opts)
    return *sums, movable


def evaluate(lines):
    totals = {k: Counter() for k in POLICIES}
    for token_line in lines:
        if not MIN_TOKENS <= len(token_line) <= MAX_TOKENS: raise ValueError('unsupported line length')
        c = class_counts(token_line)
        for p, t in totals.items():
            eq, one, movable = expectation(token_line, p)
            t.update(lines=1, edges=len(token_line)-1, observed_exact=c[0], observed_one=c[1], expected_exact=eq, expected_one=one, movable_edges=movable)
    for t in totals.values():
        for k in ('lines','edges','observed_exact','observed_one','expected_exact','expected_one','movable_edges'):t.setdefault(k,0)
        den=t['edges'];t['similar_excess_pp']=100*(t['observed_exact']+t['observed_one']-t['expected_exact']-t['expected_one'])/den if den else None
        t['exact_excess_pp']=100*(t['observed_exact']-t['expected_exact'])/den if den else None
    return totals


def control_lines(raw):
    def clean(token):
        token=unicodedata.normalize('NFC',token.lower())
        i,j=0,len(token)
        while i<j and not token[i].isalpha():i+=1
        while j>i and not token[j-1].isalpha():j-=1
        t=token[i:j];return t if t.isalpha() else None
    retained=[]; source=raw.decode('utf-8-sig').splitlines()
    for line in source:
        toks=[clean(t) for t in line.split()]
        if MIN_TOKENS<=len(toks)<=MAX_TOKENS and all(toks):retained.append(toks)
    return retained[:DOCUMENT_CAP],len(source),len(retained)


def synthetic(rng, plant):
    alphabet='abcde'; rows=[]
    def word():return ''.join(rng.choices(alphabet,k=4))
    for _ in range(200):
        row=[]
        for _ in range(4):
            a=word();b=a[:-1]+rng.choice(alphabet.replace(a[-1],'')) if plant else word();row.extend((a,b))
        rows.append(row)
    return rows


MEASURES=('lines','edges','movable_edges','observed_exact','observed_one','expected_exact','expected_one','exact_excess_pp','similar_excess_pp')

def format_rows(result):
    return [(p,*(t[key] for key in MEASURES)) for p,t in result.items()]


def controls():
    src=DATA/'controls'; rows=[];rng=random.Random(ROOT_SEED)
    def add(typ,name,lines,raw,total):
        for r in format_rows(evaluate(lines)):
            rows.append((typ,name,raw,total,*r))
    for plant in (True,False):
        add('synthetic','copy_with_substitution' if plant else 'independent_letters',synthetic(rng,plant),200,200)
    with ZipFile(src/'gibberish_transcriptions.zip') as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith('.txt'):continue
            lines,raw,total=control_lines(archive.read(name));add('nonsense',Path(name).stem,lines,raw,total)
    for name in ('kjv','leechbook'):
        lines,raw,total=control_lines((src/(name+'.txt')).read_bytes());add('meaningful',name,lines,raw,total)
    write_table('copy-controls.csv',('kind','document','source_lines','eligible_before_cap','policy',*MEASURES),rows)
    for row in rows:
        if row[0]!='nonsense' and row[4]=='same_length':print(row[0],row[1],row[-1])


def manuscript():
    eds={c:read_edition(EDITIONS[c]) for c in ('ZL','IT')}; pz,lz=eds['ZL'][1:];pi,li=eds['IT'][1:]
    grouped=defaultdict(list);counts=Counter();lines=[]
    for k in sorted(lz.keys() & li.keys()):
        page,kind,z=lz[k];jpage,jkind,i=li[k]
        if kind!='P' or jkind!='P' or jpage!=page:continue
        q=quire_number(pz[page]['Q']);bif=pz[page]['B']
        if q not in FROZEN_QUIRES:continue
        if (pi[page]['Q'],pi[page]['B'])!=(pz[page]['Q'],bif):raise ValueError(f'sheet disagreement: {page}')
        counts[(q,'shared')]+=1
        a,t=map(plain_payload,(z,i))
        if a is None or t is None:continue
        counts[(q,'plain')]+=1
        za,it=a.split('.'),t.split('.')
        if not all(MIN_TOKENS<=len(v)<=MAX_TOKENS for v in (za,it)):continue
        counts[(q,'selected')]+=1
        for c,tokens in (('ZL',za),('IT',it)):
            grouped[c,q,bif].append(tokens);lines.append((c,q,bif,k,len(tokens)))
    write_table('copy-loci.csv',('edition','quire','bifolium','locus','tokens'),lines)
    sheets=[];bands=defaultdict(list)
    for (c,q,b),sample in sorted(grouped.items()):
        result=evaluate(sample)
        for r in format_rows(result):sheets.append((c,q,b,*r))
        for p,t in result.items():bands[c,q,p].append(t)
    write_table('copy-sheets.csv',('edition','quire','bifolium','policy',*MEASURES),sheets)
    out=[]
    for (c,q,p),v in sorted(bands.items()):
        avg=mean(t['similar_excess_pp'] for t in v); exact=mean(t['exact_excess_pp'] for t in v)
        out.append((c,q,p,counts[q,'shared'],counts[q,'plain'],counts[q,'selected'],len(v),sum(t['edges'] for t in v),sum(t['movable_edges'] for t in v),sum(t['similar_excess_pp']>0 for t in v),exact,avg))
        print(f'{c} q{q} {p}: {avg:+.4f} pp across {len(v)} sheets; exact-repeat component {exact:+.4f} pp')
    write_table('copy-bands.csv',('edition','quire','policy','shared_P','plain_both_P','eligible_P','sheets','edges','movable_edges','sheets_positive','equal_sheet_exact_excess_pp','equal_sheet_similar_excess_pp'),out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['controls','manuscript']);args=p.parse_args();OUT.mkdir(exist_ok=True)
    (controls if args.stage=='controls' else manuscript)()
