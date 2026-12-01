"""Join sealed choices to known Latin ONLY after checking the prediction digest. Never fits or tunes a predictor."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from build_indexes import OUT, write_table
from naibbe_control import SRC, align

METHODS=('default','unigram','forward','reversed')
PRIMARY='ambiguous_same_length'


def class_name(options):
    if not options:return 'empty'
    if len(options)==1:return 'singleton'
    return PRIMARY if len({len(v) for v in options})==1 else 'ambiguous_variable_length'


def keyed(path):
    required_ident={'line_1based','displayed_index_1based','displayed'}
    with gzip.open(path,'rt',encoding='utf-8',newline='') as f:
        src=csv.DictReader(f)
        if not required_ident<=set(src.fieldnames or []):raise ValueError('missing ciphertext coordinate')
        rows={}
        for r in src:
            k=int(r['line_1based']),int(r['displayed_index_1based'])
            if k in rows:raise ValueError(f'duplicate lattice slot {k}')
            rows[k]=r
    return rows


def sealed_inputs(pred_path,expected):
    # Do not open the plaintext or original ciphertext in this function.
    if hashlib.sha256(pred_path.read_bytes()).hexdigest()!=expected:raise ValueError('prediction hash differs from pre-reference seal')
    lattice=keyed(OUT/'naibbe-blind-lattice.csv.gz');pred=keyed(pred_path)
    if pred.keys()!=lattice.keys():raise ValueError('prediction coverage mismatch')
    for k,r in lattice.items():
        options=set(r['candidates'].split('|')) if r['candidates'] else {'[?]'};p=pred[k]
        if p['displayed']!=r['displayed'] or p['default_choice']!=r['default_choice'] or any(p[m+'_choice'] not in options for m in METHODS):raise ValueError(f'not a sealed candidate choice: {k}')
    return lattice,pred


def reference():
    def texts(path):return [z.split() for z in (SRC/path).read_text(encoding='utf-8').splitlines()]
    plain=texts('respaced_plaintext/nathist_pre_encryption_respaced_plaintext.txt');raw=texts('encrypted/nathist_output_ciphertext.txt');lost=texts('encrypted/nathist_output_ciphertext_respaced.txt')
    if len({len(plain),len(raw),len(lost)})!=1:raise ValueError('input line mismatch')
    out={};skipped=Counter()
    for n,(g,r,t) in enumerate(zip(plain,raw,lost),1):
        if len(g)!=len(r):raise ValueError(f'bad reference groups: {n}')
        pairs=align(r,t);truth=[''.join(g[a:b]) for a,b in pairs]
        if len(t)<2:skipped['lines']+=1;skipped['tokens']+=len(t)
        for i,val in enumerate(t):out[n,i+1]=(val,truth[i],truth[(i+1)%len(t)] if len(t)>=2 else None,pairs[i][1]-pairs[i][0])
    return out,skipped


def evaluate(lattice,pred,gold):
    if gold.keys()!=lattice.keys():raise ValueError('reference does not cover exactly the sealed lattice')
    tallies=defaultdict(Counter);lines=defaultdict(set);changed_lines=defaultdict(set);detail=[]
    for k,l in lattice.items():
        displayed,truth,rot,ancestry=gold[k];choices={m:pred[k][m+'_choice'] for m in METHODS};opts=set(l['candidates'].split('|')) if l['candidates'] else set();cat=class_name(opts)
        if l['displayed']!=displayed:raise ValueError('reference is for another ciphertext token')
        detail.append((*k,displayed,ancestry,cat,len(opts),truth,rot,truth in opts,*(choices[m] for m in METHODS)))
        for version,w in (('aligned',truth),('rotated',rot)):
            if w is None:continue
            for scope in (cat,'all'):
                for m,guess in choices.items():
                    key=version,scope,m;res=tallies[key];lines[key].add(k[0]);hit=(guess==w);base=(choices['default']==w)
                    res.update(tokens=1,truth_in_set=int(w in opts),top_correct=int(hit),same_choice_as_default=int(guess==choices['default']),corrected_default=int(hit and not base),lost_default=int(base and not hit))
                    if guess!=choices['default']:changed_lines[key].add(k[0])
    rows=[]
    for (v,s,m),c in sorted(tallies.items()):
        key=v,s,m;rows.append((v,s,m,c['tokens'],len(lines[key]),c['truth_in_set'],c['tokens']-c['truth_in_set'],c['top_correct'],c['top_correct']/c['tokens'],c['same_choice_as_default'],c['corrected_default'],c['lost_default'],len(changed_lines[key])))
    primary={m:c for (v,s,m),c in tallies.items() if v=='aligned' and s==PRIMARY};n=primary.get('forward',{}).get('tokens',0)
    criteria={'at_least_100':n>=100}
    for m in ('default','unigram','reversed'):
        criteria['five_pp_above_'+m]=bool(n) and Fraction(primary['forward']['top_correct']-primary[m]['top_correct'],n)>=Fraction(1,20)
    return rows,detail,criteria


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--expected-sha',required=True,help='prediction sha256 established before joining the gold');args=ap.parse_args()
    pred_path=OUT/'latin-blind-predictions.csv.gz';lattice,p=sealed_inputs(pred_path,args.expected_sha);gold,skip=reference();rows,detail,crit=evaluate(lattice,p,gold)
    write_table('latin-ranking-scores.csv',('reference','population','method','tokens','nonempty_lines','truth_in_candidates','truth_missing','top_correct','accuracy','same_choice_as_default','corrected_default','lost_default','lines_with_changed_choice'),rows)
    write_table('latin-ranking-audit.csv',('line_1based','displayed_index_1based','displayed','source_group_count','population','candidate_count','true_letters','rotated_letters','truth_in_set',*(m+'_choice' for m in METHODS)),detail)
    result={'frozen_prediction_sha256':args.expected_sha,'criteria':crit,'passes_primary':all(crit.values()),'rotated_omissions':dict(skip)};(OUT/'latin-ranking-decision.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(result)
    for r in rows:
        if r[1]==PRIMARY:print(*r,sep=' | ')


if __name__=='__main__':main()
