"""Grade completeness, positive controls and repeatability before reporting any editorial-group contrast."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from build_indexes import OUT
from gap_reader_packet import READER

CHOICES={'left','right','tie','uncertain'}


def load(path):
    with path.open(encoding='utf-8-sig', newline='') as f:return list(csv.DictReader(f))


def score(responses):
    specs=load(READER/'key.csv');labels={r['id']:r for r in specs};answers={};seen=set()
    for r in responses:
        k=r['id'].strip();v=r['choice'].strip().lower()
        if k not in labels or k in seen or v not in CHOICES:raise ValueError(f'unknown or duplicate response: {r}')
        answers[k]=v;seen.add(k)
    if seen!=set(labels):raise ValueError(f'missing {len(set(labels)-seen)} required responses')
    physical={r['pair']: (r['quire'],r['bifolium']) for r in load(OUT/'gap-key.csv')}
    controls=Counter();totals=Counter();by_pair={};direct=Counter();by_sheet=defaultdict(Counter)
    for k,j in labels.items():
        v=answers[k];kind=j['kind'];totals[kind]+=1
        if kind in ('identical','calibration'):
            controls[kind]+=v==j['agreed_or_control_expected'];continue
        role=v if v in ('tie','uncertain') else 'agreed' if v==j['agreed_or_control_expected'] else 'disputed'
        by_pair[(kind,j['pair'])]=role
        if kind=='real':direct[role]+=1;by_sheet[physical[j['pair']]][role]+=1
    for (kind,p),v in by_pair.items():
        if kind=='repeat':controls['repeat']+=v!='uncertain' and v==by_pair['real',p]
    passed=controls['calibration']==totals['calibration']==4 and controls['identical']>=3 and controls['repeat']>=4
    majority=Counter('agreed' if v['agreed']>v['disputed'] else 'disputed' if v['disputed']>v['agreed'] else 'no_majority' for v in by_sheet.values())
    return {'controls_correct':dict(controls),'trial_counts':dict(totals),'passes_quality_gates':passed,'real_descriptive_counts':dict(direct),'sheet_majorities':dict(majority)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('responses',type=Path);parsed=parser.parse_args();print(json.dumps(score(load(parsed.responses)),indent=2,sort_keys=True))
