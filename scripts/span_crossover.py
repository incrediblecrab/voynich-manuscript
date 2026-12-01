"""Cross training policy with test policy; report held-out sheet leverage. Exploratory, not an independent replication."""

from itertools import product
from statistics import mean

from build_indexes import EDITIONS, read_edition, write_table
from page_transfer import EDITION_CODES, STRATA, fmt
from span_transfer import POLICIES, analyze, select


def omit_range(sheets):
    groups={s:{r['sheet']:r['corrected'] for r in sheets if r['split']==s and r['corrected'] is not None} for s in ('near','far')}
    near,far=groups.values()
    if len(near)<2 or len(far)<2:return (None,None,None)
    contrasts=[mean(far.values())-mean(v for k,v in near.items() if k!=sheet) for sheet in near]
    contrasts.extend(mean(v for k,v in far.items() if k!=sheet)-mean(near.values()) for sheet in far)
    return min(contrasts),max(contrasts),len(contrasts)


def main():
    records,_,_=select({c:read_edition(EDITIONS[c]) for c in EDITION_CODES});rows=[]
    for code,stratum,train_policy,test_policy in product(EDITION_CODES,STRATA.values(),POLICIES,POLICIES):
        training=[r for r in records[train_policy][code] if r['stratum']==stratum and r['split']=='train']
        testing=[r for r in records[test_policy][code] if r['stratum']==stratum and r['split']!='train']
        result=analyze(training+testing);bounds=omit_range(result['sheets'])
        d=result['bands'].get('far_minus_near',{}).get('corrected')
        rows.append((code,stratum,train_policy,test_policy,result['status'],fmt(d),fmt(bounds[0]),fmt(bounds[1]),bounds[2]))
    write_table('span-crossover.csv',('edition','stratum','train_policy','test_policy','status','far_minus_near_bits','one_omitted_min_bits','one_omitted_max_bits','heldout_sheets'),rows)
    for r in rows:
        if r[5]:print(*r,sep=' | ')


if __name__=='__main__':main()
