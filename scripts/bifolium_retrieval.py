"""Can literal word overlap retrieve conjoint inner pages? Fixed-size exact rarefaction and assignment null."""

import csv
import itertools
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from statistics import mean

from build_indexes import OUT, EDITIONS, plain_payload, read_edition, write_table

RAREFACTION = 40
TAGS = {'13': ('B','B','2'), '20': ('S','B','3')}
TIE_EPS = 1e-12
MIN_SHEETS = 4


@lru_cache(maxsize=16384)
def survival(population, freq, take):
    """P(draw count >= k) for k=1..min(take,freq), drawing occurrences without replacement."""
    if not 0 <= freq <= population or not 1 <= take <= population:raise ValueError('bad hypergeometric parameters')
    largest=min(freq,take); den=math.comb(population,take); tally=0;vals=[]
    for k in range(largest,0,-1):
        if take-k<=population-freq:tally+=math.comb(freq,k)*math.comb(population-freq,take-k)
        vals.append(tally/den)
    return tuple(reversed(vals))


def overlap(a,b,take=RAREFACTION):
    n,m=sum(a.values()),sum(b.values())
    if min(n,m)<take:raise ValueError('not enough tokens; never replace the sample with a smaller one')
    return math.fsum(x*y for k in sorted(a.keys()&b.keys()) for x,y in zip(survival(n,a[k],take),survival(m,b[k],take)))/take


def retrieval(matrix):
    n=len(matrix)
    if n<MIN_SHEETS:return {'status':'insufficient_pairs','sheets':n}
    if any(len(r)!=n for r in matrix):raise ValueError('matrix is not square')
    diag=mean(matrix[i][i] for i in range(n)); other=mean(matrix[i][j] for i in range(n) for j in range(n) if i!=j)
    rank=[];top=[]
    for i,r in enumerate(matrix):
        value=r[i];equal=sum(abs(value-x)<=TIE_EPS for x in r);above=sum(x>value+TIE_EPS for x in r)
        rank.append(1+above+(equal-1)/2);top.append(0 if above else 1/equal)
    permuted=[mean(matrix[i][j] for i,j in enumerate(assign)) for assign in itertools.permutations(range(n))];ge=sum(v>=diag-TIE_EPS for v in permuted)
    return dict(status='ok',sheets=n,observed_mean=diag,offdiagonal_mean=other,excess=diag-other,true_top_credit=sum(top),chance_top_credit=1.,mean_true_rank=mean(rank),assignments_at_least_physical=ge,assignments=len(permuted),tail=ge/len(permuted))


def page_bags():
    _,_,zl=read_edition(EDITIONS['ZL']);_,_,it=read_edition(EDITIONS['IT']);bags={c:defaultdict(Counter) for c in ('ZL','IT')}
    for key in sorted(zl.keys()&it.keys()):
        p,z,t=zl[key];q,i,u=it[key]
        if p!=q or z!='P' or i!='P':continue
        a,b=plain_payload(t),plain_payload(u)
        if a is not None and b is not None:
            bags['ZL'][p].update(a.split('.'));bags['IT'][p].update(b.split('.'))
    return bags


def main():
    with (OUT/'pages.csv').open() as f:pages={r['ivtff_page']:r for r in csv.DictReader(f)}
    by_sheet=defaultdict(list)
    for p,r in pages.items():
        if r['quire'] in TAGS:by_sheet[r['quire'],r['bifolium_in_quire']].append(p)
    bags=page_bags();candidates=defaultdict(list);ledger=[]
    for (q,s),physical in sorted(by_sheet.items(),key=lambda z:(int(z[0][0]),int(z[0][1]))):
        names=[re.fullmatch(r'f(\d+)[rv]',p) for p in physical];leaves=sorted({int(m[1]) for m in names if m});left=right='';counts=[]
        if len(leaves)!=2 or not all(names):status='not_two_numbered_leaves'
        else:
            left=f'f{leaves[0]}v';right=f'f{leaves[1]}r'
            if left not in physical or right not in physical:status='missing_inner_face'
            else:
                counts=[sum(bags[c][side].values()) for c in ('ZL','IT') for side in (left,right)]
                tags=[tuple(pages[side][k] for k in ('illustration','currier','davis_hand')) for side in (left,right)]
                if any(t!=TAGS[q] for t in tags):status='unmatched_page_tags'
                elif min(counts)<RAREFACTION:status='insufficient_tokens'
                else:
                    status='eligible';candidates[q].append((s,left,right))
        ledger.append((q,s,';'.join(physical),left,right,status,*(counts or ['']*4)))
    write_table('bifolium-candidates.csv',('quire','sheet','all_page_ids','left_verso','right_recto','status','ZL_left_tokens','ZL_right_tokens','IT_left_tokens','IT_right_tokens'),ledger)
    matrix_rows=[];scores=[];ranks=[]
    for q in TAGS:
        opts=candidates[q];inner=max(int(s) for quire,s in by_sheet if quire==q)
        for c in ('ZL','IT'):
            all_vals=[[overlap(bags[c][lp],bags[c][rp]) for _,_,rp in opts] for _,lp,_ in opts]
            for i,(sid,lp,_) in enumerate(opts):
                for j,(other,_,rp) in enumerate(opts):matrix_rows.append((q,c,sid,lp,other,rp,int(i==j),all_vals[i][j]))
            analyses={'all':list(range(len(opts))),'omit_current_center':[i for i,(s,_,_) in enumerate(opts) if int(s)!=inner]}
            if q=='13':analyses['omit_public_f78v_join']=[i for i,(_,lp,_) in enumerate(opts) if lp!='f78v']
            for label,idx in analyses.items():
                mat=[[all_vals[i][j] for j in idx] for i in idx];result=retrieval(mat);scores.append(dict(quire=q,edition=c,selection=label,**result))
                for a,i in enumerate(idx):
                    if not mat:continue
                    row=mat[a];equal=sum(abs(v-row[a])<=TIE_EPS for v in row);above=sum(v>row[a]+TIE_EPS for v in row)
                    ranks.append((q,c,label,*opts[i],len(idx),1+above+(equal-1)/2,';'.join(opts[j][2] for j,v in zip(idx,row) if max(row)-v<=TIE_EPS)))
    write_table('bifolium-matrix.csv',('quire','edition','left_sheet','left_verso','right_sheet','right_recto','is_conjoint','overlap'),matrix_rows)
    write_table('bifolium-ranks.csv',('quire','edition','selection','sheet','left_verso','physical_recto','options','physical_midrank','top_scoring_rectos'),ranks)
    cols=('quire','edition','selection','status','sheets','observed_mean','offdiagonal_mean','excess','true_top_credit','chance_top_credit','mean_true_rank','assignments_at_least_physical','assignments','tail')
    write_table('bifolium-results.csv',cols,([r.get(k,'') for k in cols] for r in scores))
    for s in scores:print(s['quire'],s['edition'],s['selection'],s['status'],s.get('sheets'),s.get('excess'),s.get('tail'))


if __name__=='__main__':main()
