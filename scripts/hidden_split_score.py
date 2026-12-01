"""Score blinded cut estimates solely on reference controls. Real target cut coordinates are unknown."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
from statistics import median

from build_indexes import OUT
from hidden_split_packet import ROOT

METHODS = ('midpoint', 'no_cut', 'pixel')
CLASSES = ('positive', 'negative')
MIN_CONTROLS, MIN_SHEETS = 20, 5
TOLERANCE = Decimal('10')
MIN_CLASS_RATE, MIN_ADVANTAGE = Fraction(7, 10), Fraction(1, 10)


def records(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def pick(value):
    v = value.strip().lower()
    if v in {'none', 'uncertain'}:
        return v
    try:
        x = Decimal(v)
    except InvalidOperation as exc:
        raise ValueError(f'not a ruler estimate: {value!r}') from exc
    if not x.is_finite() or not 0 <= x <= 100:
        raise ValueError(f'out of range: {value!r}')
    return x


def predictions(rows, column, expected):
    answer = {}
    for r in rows:
        k = r['id'].strip()
        if k not in expected or k in answer:
            raise ValueError('unknown or duplicate prediction id: ' + k)
        answer[k] = pick(r[column])
    if set(answer) != expected:
        raise ValueError(f'missing {len(expected - set(answer))} trial responses')
    return answer


def correct(site, value):
    if site['kind'] == 'positive':
        return isinstance(value, Decimal) and abs(value - Decimal(site['reference_pct'])) <= TOLERANCE
    if site['kind'] == 'negative':
        return value == 'none'
    raise ValueError('a disputed site has no known correct position')


def count_by_class(sites, pred):
    bins = {c: Counter(correct=0, total=0, numeric=0, none=0, uncertain=0) for c in CLASSES}
    for s in sites:
        if s['kind'] == 'target':continue
        t = bins[s['kind']]; v = pred[s['site_id']]
        t['total'] += 1; t['correct'] += correct(s, v)
        t['numeric' if isinstance(v, Decimal) else v] += 1
    return bins


def rates(bins):
    return {k: (Fraction(b['correct'],b['total']) if b['total'] else None) for k,b in bins.items()}


def balanced(bins):
    r = rates(bins)
    return None if None in r.values() else (r['positive'] + r['negative'])/2


def score(sites, estimates):
    bins = count_by_class(sites, estimates)
    sheets = defaultdict(list)
    for s in sites:
        if s['kind'] in CLASSES:
            sheets[(s['quire'],s['bifolium'])].append(s)
    counts = {k:len({(s['quire'],s['bifolium']) for s in sites if s['kind'] == k}) for k in CLASSES}
    bal = balanced(bins)
    return {'classes': bins, 'balanced_score': None if bal is None else float(bal), 'sheets_per_class':counts, 'by_sheet': {f'{q}/{b}':count_by_class(rows,estimates) for (q,b),rows in sorted(sheets.items())}}


def gate(report, comparators):
    bins = report['classes'];r = rates(bins);bal = balanced(bins)
    if not comparators or set(comparators)!=set(METHODS):raise ValueError('three fixed baselines required')
    ref = [balanced(v['classes']) for v in comparators.values()]
    conditions = {'class_counts':all(bins[k]['total'] >= MIN_CONTROLS for k in CLASSES),'sheet_counts':min(report['sheets_per_class'].values()) >= MIN_SHEETS,'both_class_rates':all(x is not None and x >= MIN_CLASS_RATE for x in r.values()),'beats_each_baseline_by_margin':bal is not None and all(x is not None and bal-x >= MIN_ADVANTAGE for x in ref)}
    return {'passes':all(conditions.values()),'conditions':conditions}


def size_diagnostic(sites):
    result={}
    for field in ('width','eva_length','aspect'):
        def val(s):return float(s['width']) / float(s['height']) if field=='aspect' else float(s[field])
        p,n=([val(s) for s in sites if s['kind']==k] for k in CLASSES)
        result[field]={'positive_median':median(p) if p else None,'negative_median':median(n) if n else None,'auc_larger_means_positive':sum((a>b)+.5*(a==b) for a in p for b in n)/(len(p)*len(n)) if p and n else None}
    return result


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--reader',type=Path,help='CSV with id,choice, all blind trials exactly once');args=a.parse_args()
    sites=records(OUT/'hidden-split-sites.csv');ids={s['site_id'] for s in sites};base=records(ROOT/'baselines.csv')
    if not sites or len(ids)!=len(sites):raise ValueError('expected nonempty unique trials')
    if any((s['kind']=='positive') != bool(s['reference_pct']) or s['kind'] not in (*CLASSES,'target') or s['quire']=='4' for s in sites):raise ValueError('ineligible site or unsolicited reference')
    fixed={m:score(sites,predictions(base,m,ids)) for m in METHODS}
    if not args.reader:
        output={'baseline_controls':fixed,'selection_geometry':size_diagnostic(sites),'trial_counts':Counter(s['kind'] for s in sites)}
    else:
        answers=predictions(records(args.reader),'choice',ids);report=score(sites,answers);g=gate(report,fixed)
        candidates={s['site_id']:str(answers[s['site_id']]) for s in sites if s['kind']=='target'} if g['passes'] else None
        output={'reader_controls':report,'gate':g,'target_candidates_not_reference':candidates}
    print(json.dumps(output,indent=2,sort_keys=True))


if __name__=='__main__':main()
