"""Frozen closed-vocabulary word-image benchmark; none of the reference labels are translations."""

import csv
import hashlib
import math
from functools import lru_cache
from statistics import mean

import numpy as np
from PIL import Image

from build_indexes import OUT, DATA, write_table

PAIRS={'single_vs_double_i':('dain','daiin'),'distinct_control':('chedy','daiin')}
GROUPS=('herbal_A1','bathing_B2','starred_B3')
K=3
MIN_TRAIN_SHEETS=2
MIN_SCORED_SHEETS=4
ATOL=1e-12


def descriptor(image):
    g=np.asarray(image.convert('L'),dtype=float)
    if g.shape!=(32,64):raise ValueError('expected standard registered unpadded 64x32 crop')
    dark=np.maximum(np.percentile(g,90)-g,0.)
    small=dark.reshape(8,4,16,4).mean(axis=(1,3)).ravel();norm=np.linalg.norm(small)
    return small/norm if norm else None


def choose(scores):
    if any(v is None or not np.isfinite(v) for v in scores):return 'failed'
    if abs(scores[0]-scores[1])<=ATOL:return 'tie'
    return 'first' if scores[0]>scores[1] else 'second'


def credit(choice,truth,labels):
    if choice=='tie':return .5
    return float(choice==('first' if truth==labels[0] else 'second'))


def geometry_model(train):
    all_geom=np.array([v['geom'] for v in train]);mu=all_geom.mean(axis=0);sd=all_geom.std(axis=0);sd[sd==0]=1
    return mu,sd


def sheet(row):return row['quire'],row['bifolium']


@lru_cache(maxsize=256)
def rank_weights(n, m, k):
    """Probability of occupying a top-k seat in a uniform m-of-n draw, divided by k; best first."""
    if not 1<=k<=m<=n:raise ValueError('invalid exemplar counts')
    den=math.comb(n,m)*k
    return tuple(sum(math.comb(i,j)*math.comb(n-1-i,m-1-j) for j in range(min(i,k-1)+1) if m-1-j<=n-1-i)/den for i in range(n))


def class_score(similarities, equal_count=None):
    ranking=np.sort(similarities)[::-1]
    if equal_count is None or equal_count==len(ranking):return ranking[:K].mean()
    return np.dot(rank_weights(len(ranking),equal_count,K),ranking)


def evaluate_group(rows,labels,balanced_pool=False):
    rows=[r for r in rows if r['label'] in labels]
    folds=[];preds=[]
    for key in sorted({sheet(r) for r in rows}):
        train=[r for r in rows if sheet(r)!=key];test=[r for r in rows if sheet(r)==key]
        if set(r['pixel_id'] for r in train)&set(r['pixel_id'] for r in test):raise ValueError('pixel-identical train/test leak')
        if {r['canvas_oid'] for r in train if r.get('canvas_oid')} & {r['canvas_oid'] for r in test if r.get('canvas_oid')}:raise ValueError('canvas shared across train and test sheets')
        # Valid geometry is supplied even for a failed ink descriptor. Failing ink predictions remain in the denominator.
        tr=[ [r for r in train if r['label']==lab] for lab in labels ];ct=[sum(v['label']==lab for v in test) for lab in labels];status='ok'
        if min(ct)==0:status='test_missing_class'
        elif min(map(len,tr))<K:status='too_few_training_examples'
        elif any(len({sheet(r) for r in sub})<MIN_TRAIN_SHEETS for sub in tr):status='too_few_training_sheets'
        credits={p:[0.,0.] for p in ('ink','geometry')};ink_fails=0
        if status=='ok':
            mu,sd=geometry_model(train)
            gs=[np.array([(r['geom']-mu)/sd for r in sub]) for sub in tr]
            inks=[np.array([r['ink'] for r in sub if r['ink'] is not None]) for sub in tr]
        for r in test:
            if status!='ok':
                preds.append((r['id'],*key,r['label'],status,'','','','','',''));continue
            v=(r['geom']-mu)/sd; m=min(map(len,tr)) if balanced_pool else None
            geom_scores=[class_score(-np.linalg.norm(arr-v,axis=1),m) for arr in gs]
            ink_scores=[None if r['ink'] is None or len(arr)<(m or K) else class_score(arr @ r['ink'],m) for arr in inks]
            ci,cg=choose(ink_scores),choose(geom_scores);ix=labels.index(r['label']);ink_fails+=ci=='failed'
            credits['ink'][ix]+=credit(ci,r['label'],labels);credits['geometry'][ix]+=credit(cg,r['label'],labels)
            def decoded(value):return labels[0] if value=='first' else labels[1] if value=='second' else value
            preds.append((r['id'],*key,r['label'],status,decoded(ci),decoded(cg),*ink_scores,*geom_scores))
        b={p:mean(v[i]/ct[i] for i in range(2)) if status=='ok' else None for p,v in credits.items()}
        folds.append(dict(quire=key[0],bifolium=key[1],status=status,train_a=len(tr[0]),train_b=len(tr[1]),sheets_a=len({sheet(r) for r in tr[0]}),sheets_b=len({sheet(r) for r in tr[1]}),test_a=ct[0],test_b=ct[1],ink_failed=ink_fails,ink_credit_a=credits['ink'][0] if status=='ok' else None,ink_credit_b=credits['ink'][1] if status=='ok' else None,geom_credit_a=credits['geometry'][0] if status=='ok' else None,geom_credit_b=credits['geometry'][1] if status=='ok' else None,ink_bal=b['ink'],geom_bal=b['geometry']))
    return folds,preds


def run(balanced_pool=False):
    prefix='minim-balanced-' if balanced_pool else 'minim-'
    root=DATA/'minim/tiles';rows=[];seen=set()
    with (OUT/'minim-tokens.csv').open() as f:
        for m in csv.DictReader(f):
            if m['status']!='kept':continue
            p=root/(m['id']+'.png')
            with Image.open(p) as im:
                if im.mode!='L' or im.size!=(64,32):raise ValueError(f'wrong image representation: {p.name}')
                pid=hashlib.sha256(im.tobytes()).hexdigest();ink=descriptor(im)
            if m['pixel_sha256']!=pid or hashlib.sha256(p.read_bytes()).hexdigest()!=m['tile_sha256']:raise ValueError('tile differs from extraction manifest')
            if pid in seen:raise ValueError('duplicate pixel raster within benchmark')
            seen.add(pid);w,h=(float(m[k]) for k in ('width','height'))
            if min(w,h)<=0:raise ValueError('nonpositive geometry')
            rows.append(dict(m,ink=ink,geom=np.log(np.array([w,h])),pixel_id=pid))
    fold_out=[];pred_out=[];summary=[]
    for g in GROUPS:
        for task,labs in PAIRS.items():
            sub=[r for r in rows if r['group']==g and r['label'] in labs];folds,preds=evaluate_group(sub,labs,balanced_pool)
            fold_out.extend(dict(group=g,task=task,label_a=labs[0],label_b=labs[1],**r) for r in folds)
            pred_out.extend((g,task,*r) for r in preds)
            valid=[r for r in folds if r['status']=='ok']; a=mean(r['ink_bal'] for r in valid) if valid else None;b=mean(r['geom_bal'] for r in valid) if valid else None
            verdict='insufficient_sheets' if len(valid)<MIN_SCORED_SHEETS else ('reported_easier_control' if task!='single_vs_double_i' else ('passes' if a>=.75 and a-b>=.10 else 'does_not_pass'))
            if balanced_pool:verdict='exploratory_not_primary' if valid else 'insufficient_sheets'
            summary.append((g,task,*labs,len(sub),len(folds),len(valid),sum(r['test_a'] for r in valid),sum(r['test_b'] for r in valid),a,b,None if a is None else a-b,verdict))
    cols=('group','task','label_a','label_b','quire','bifolium','status','train_a','train_b','sheets_a','sheets_b','test_a','test_b','ink_failed','ink_credit_a','ink_credit_b','geom_credit_a','geom_credit_b','ink_bal','geom_bal')
    write_table(prefix+'folds.csv',cols,([r[c] for c in cols] for r in fold_out))
    write_table(prefix+'predictions.csv',('group','task','id','quire','bifolium','truth','status','ink_choice','geometry_choice','ink_score_a','ink_score_b','geometry_score_a','geometry_score_b'),pred_out)
    write_table(prefix+'summary.csv',('group','task','label_a','label_b','available_instances','candidate_sheets','scored_sheets','test_a','test_b','ink_bal','geometry_bal','ink_minus_geometry','verdict'),summary)
    for r in summary:print(*r,sep=' | ')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--balanced-pool',action='store_true',help='separate, post-hoc equal-training-count diagnostic')
    run(parser.parse_args().balanced_pool)
