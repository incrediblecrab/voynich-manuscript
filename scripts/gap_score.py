"""Measure anonymous tiles, then join the measurement table to the sealed-off role key for analysis."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from statistics import mean, median

import numpy as np
from PIL import Image

from build_indexes import OUT, write_table
from gap_assets import STUDY
from gap_ink import measure
from gap_packet import DEVELOPMENT_QUIRE, TILES

OFFSETS=(-8,0,8)


def measure_blind():
    rows=[]
    for path in sorted(TILES.glob('*.png')):
        with Image.open(path) as image:
            for offset in OFFSETS:
                rows.append(dict(tile_id=path.stem,offset=offset,**measure(image,offset)))
    if not rows:raise ValueError('no anonymous tiles')
    columns=('tile_id','offset','status','gap_px','left_px','right_px','threshold','reason')
    write_table('gap-blind-scores.csv',columns,([r[c] for c in columns] for r in rows))
    print(f'Measured {len(rows)//len(OFFSETS)} anonymous tiles at {len(OFFSETS)} thresholds')


def read(name):
    with (OUT/name).open() as f:
        return list(csv.DictReader(f))


def describe(pairs):
    sheet_diffs=defaultdict(list)
    for sheet,case,ctrl in pairs:
        sheet_diffs[sheet].append(ctrl-case)
    avgs=np.array([mean(v) for _,v in sorted(sheet_diffs.items())]); m=len(avgs)
    if m==0:return {'pairs':0,'sheets':0}
    result={'pairs':len(pairs),'sheets':m,'mean_agreed_minus_disputed_px':float(avgs.mean()),'sheets_positive':int((avgs>0).sum()),'sheets_zero':int((avgs==0).sum()),'sheets_negative':int((avgs<0).sum()),'pair_weighted_median_disputed_px':median(v[1] for v in pairs),'pair_weighted_median_agreed_px':median(v[2] for v in pairs)}
    if m>1:result['leave_one_sheet_out_range']=list(map(float,np.percentile((avgs.sum()-avgs)/(m-1),[0,100])))
    if m>=10:
        samp=np.random.default_rng(20261128).choice(avgs,size=(10000,m),replace=True).mean(axis=1)
        result['cluster_percentile_95']=list(map(float,np.percentile(samp,[2.5,97.5])))
    return result


def analyze():
    rows=read('gap-key.csv'); measurements={(r['tile_id'],int(r['offset'])):r for r in read('gap-blind-scores.csv')}
    by_pair=defaultdict(dict);pipeline=defaultdict(Counter);roles=defaultdict(Counter); reasons=defaultdict(Counter);locations=[]
    for r in rows:
        if r['quire']==DEVELOPMENT_QUIRE:continue
        role=r['role'];pipeline[role][r['status']]+=1
        if role in by_pair[r['pair']]:raise ValueError('duplicate pair role')
        by_pair[r['pair']][role]=r
        if r['status']!='ok':continue
        for off in OFFSETS:
            m=measurements[r['tile_id'],off];reasons[f'{role}/{off}'][m['reason'] or m['status']]+=1
            if off==0:
                roles[role][m['status']]+=1
    matched={off:{} for off in OFFSETS}; sheets={}
    for k,v in by_pair.items():
        if set(v)!={'case','control'}:raise ValueError('not a complete role ledger')
        a,b=v['case'],v['control'];sheet=a['quire']+'/'+a['bifolium'];sheets[k]=sheet
        for off in OFFSETS:
            def score(r):
                if r['status']!='ok':return None
                g=measurements[r['tile_id'],off]['gap_px'];return float(g) if g!='' else None
            c,t=score(a),score(b)
            if c is not None and t is not None:matched[off][k]=(sheet,c,t)
            locations.append((k,sheet,a['direction'],off,c,t,None if c is None or t is None else t-c))
    common=set.intersection(*(set(g) for g in matched.values()))
    summary={'development_quire_excluded':DEVELOPMENT_QUIRE,'nondevelopment_pairs_attempted':len(by_pair),'localization_by_role':pipeline,'primary_tile_status':roles,'measurement_by_role_and_offset':reasons,'results':{str(off):{'available':describe(list(matched[off].values())),'same_pairs_all_thresholds':describe([matched[off][k] for k in sorted(common)])} for off in OFFSETS}}
    write_table('gap-pairs.csv',('pair','sheet','direction','threshold_offset','disputed_px','agreed_px','agreed_minus_disputed_px'),locations)
    (OUT/'gap-summary.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    print(json.dumps({str(i):summary['results'][str(i)]['available'] for i in OFFSETS},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',choices=['measure','analyze']);args=p.parse_args()
    if args.stage=='measure':measure_blind()
    else:analyze()
