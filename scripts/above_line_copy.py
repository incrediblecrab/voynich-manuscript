"""Literal repeat/one-edit excess for the word above, using coordinates and a line/length-preserving null."""

import csv
import gzip
from collections import Counter, defaultdict
from statistics import mean, median

from build_indexes import DATA, EDITIONS, LOCUS, OUT, plain_payload, read_edition, write_table
from copy_neighbors import FROZEN_QUIRES, MAX_TOKENS, MIN_TOKENS, POLICIES, distance_class
from gap_assets import STUDY
from gap_join import read_runtime
from hidden_split_select import whole_token_runs

POPULATIONS = ('agreeing', 'IT_only')  # The latter uses IT, not the set difference from the first population.


def compared_lines(page, it_loci, zl_loci, words, population):
    if population not in POPULATIONS:raise ValueError('unknown population')
    tally=Counter();candidates={};claims=Counter()
    for key,(p,kind,raw) in it_loci.items():
        if p!=page or kind!='P':continue
        m=LOCUS.fullmatch(key)
        if m is None or m[3] not in ('@','+') or m[5]!='0':continue
        tally['ordinary_P0']+=1; s=plain_payload(raw)
        if s is None:continue
        tally['IT_plain']+=1
        if population=='agreeing' and (key not in zl_loci or plain_payload(zl_loci[key][2])!=s):continue
        tally['eligible_reading']+=1; tokens=s.split('.');starts=whole_token_runs(tokens,words)
        if len(starts)!=1:continue
        a=starts[0];indices=tuple(range(a,a+len(tokens)));claims.update(indices)
        candidates[key]=dict(key=key,num=int(m[2]),opening=m[3],new='<%>' in raw,end='<$>' in raw,tokens=tokens,indices=indices)
    tally['unique_sequence']=len(candidates);lines={};duplicate_numbers=set()
    for key,v in candidates.items():
        if any(claims[i]>1 for i in v['indices']):continue
        tally['uncontested_indices']+=1
        if not MIN_TOKENS<=len(v['tokens'])<=MAX_TOKENS:continue
        tally['length_ok']+=1;boxes=[words[i] for i in v['indices']];xs=[w.x+w.w/2 for w in boxes]
        if any(w.w<=0 or w.h<=0 for w in boxes) or any(b<=a for a,b in zip(xs,xs[1:])):continue
        n=v['num'];v['boxes']=boxes
        if n in lines:duplicate_numbers.add(n)
        lines[n]=v
    for n in duplicate_numbers:del lines[n]
    tally['eligible_line']=len(lines)
    return lines,tally


def line_pairs(lines):
    for n,lower in lines.items():
        if lower['opening']!='+' or lower['new'] or n-1 not in lines:continue
        upper=lines[n-1]
        if upper['end']:continue
        yield upper,lower


def above_neighbors(upper,lower,accepted,tally):
    u,l=upper['boxes'],lower['boxes'];uy=[w.y+w.h/2 for w in u];ly=[w.y+w.h/2 for w in l]
    if median(ly)<=median(uy):return
    tally['line_pairs_y_ordered']+=1
    maxdy=3*median(w.h for w in u+l)
    for j,w in enumerate(l):
        tally['potential_lower_slots']+=1;lx=w.x+w.w/2
        covering=[i for i,v in enumerate(u) if v.x<=lx<v.x+v.w]
        if not covering:continue
        tally['horizontally_covered']+=1
        i=min(covering,key=lambda k:(abs(u[k].x+u[k].w/2-lx),upper['indices'][k]))
        if upper['indices'][i] not in accepted or lower['indices'][j] not in accepted:continue
        tally['both_boxes_accepted']+=1;dy=ly[j]-uy[i]
        if not 0<dy<=maxdy:continue
        tally['eligible_vertical_pairs']+=1
        yield i,j,(u[i].x+u[i].w/2,uy[i],lx,ly[j])


def expected(upper, slot, lower_word, policy):
    if policy not in POLICIES:raise ValueError('unknown null')
    if slot in (0,len(upper)-1):pool=[upper[slot]]
    else:pool=[w for w in upper[1:-1] if policy=='interior' or len(w)==len(upper[slot])]
    d=Counter(distance_class(w,lower_word) for w in pool)
    return d[0]/len(pool),d[1]/len(pool),len(set(pool))>1


def main():
    with (OUT/'pages.csv').open() as f:pages=list(csv.DictReader(f))
    with gzip.open(DATA/'atlas/words.csv.gz','rt') as f:
        accepted=defaultdict(set)
        for r in csv.DictReader(f):
            if r['status']=='accepted':accepted[r['ivtff_page']].add(int(r['viewer_index']))
    it,zl=[read_edition(EDITIONS[c])[2] for c in ('IT','ZL')];edges=[];coverage=[];counts=defaultdict(Counter)
    stages=('ordinary_P0','IT_plain','eligible_reading','unique_sequence','uncontested_indices','length_ok','eligible_line','consecutive_line_pairs','line_pairs_y_ordered','potential_lower_slots','horizontally_covered','both_boxes_accepted','eligible_vertical_pairs')
    for p in pages:
        q=int(p['quire']);page=p['ivtff_page'];sheet=p['bifolium_in_quire']
        if q not in FROZEN_QUIRES:continue
        source=STUDY/'boxes'/f'{page}.js';words=read_runtime(source) if source.is_file() else []
        for pop in POPULATIONS:
            lines,t=compared_lines(page,it,zl,words,pop)
            for upper,lower in line_pairs(lines):
                t['consecutive_line_pairs']+=1
                for i,j,xy in above_neighbors(upper,lower,accepted[page],t):
                    up,dn=upper['tokens'][i],lower['tokens'][j];d=distance_class(up,dn)
                    row=[pop,q,sheet,page,upper['key'],lower['key'],upper['indices'][i],lower['indices'][j],*xy,i,j,up,dn,d]
                    for policy in POLICIES:
                        eq,one,movable=expected(upper['tokens'],i,dn,policy);a=counts[(pop,q,sheet,policy)];a.update(n=1,exact=int(d==0),one=int(d==1),e_exact=eq,e_one=one,movable=int(movable));row.extend((eq,one,int(movable)))
                    edges.append(row)
            coverage.append((pop,q,sheet,page,int(source.exists()),*(t[k] for k in stages)))
    col=('population','quire','bifolium','page','upper_locus','lower_locus','upper_viewer_index','lower_viewer_index','upper_x','upper_y','lower_x','lower_y','upper_slot','lower_slot','upper_word','lower_word','distance_class')
    write_table('above-line-edges.csv',(*col,*(p+'_'+k for p in POLICIES for k in ('expected_exact','expected_one','movable'))),edges)
    write_table('above-line-coverage.csv',('population','quire','bifolium','page','runtime_present',*stages),coverage)
    by=defaultdict(list);sheets=[]
    for (pop,q,sheet,p),a in sorted(counts.items()):
        n=a['n'];obs=100*(a['exact']+a['one'])/n;exp=100*(a['e_exact']+a['e_one'])/n;ex=100*(a['exact']-a['e_exact'])/n
        sheets.append((pop,q,sheet,p,n,a['movable'],a['exact'],a['one'],a['e_exact'],a['e_one'],obs,exp,obs-exp,ex));by[pop,q,p].append((n,a['movable'],obs,exp,obs-exp,ex))
    write_table('above-line-sheets.csv',('population','quire','bifolium','null','edges','movable','exact','one_edit','expected_exact','expected_one_edit','observed_pct','expected_pct','excess_pp','exact_excess_pp'),sheets)
    bands=[]
    for pop in POPULATIONS:
        for q in sorted(FROZEN_QUIRES):
            for pol in POLICIES:
                v=by[pop,q,pol];n=sum(i[0] for i in v);free=sum(i[1] for i in v);status='adequate' if len(v)>=3 and n>=100 and free*3>=n else 'insufficient_support'
                diffs=[i[4] for i in v];drop=[mean(diffs[:k]+diffs[k+1:]) for k in range(len(diffs))] if len(diffs)>1 else []
                bands.append((pop,q,pol,len(v),n,free,*(mean(i[k] for i in v) if v else None for k in range(2,6)),min(drop,default=None),max(drop,default=None),status))
    write_table('above-line-bands.csv',('population','quire','null','sheets','edges','movable','observed_pct','expected_pct','excess_pp','exact_excess_pp','omit_one_min_pp','omit_one_max_pp','support_status'),bands)
    for r in bands:print(*r,sep=' | ')


if __name__=='__main__':main()
