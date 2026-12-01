"""Can an agreed single-token L inscription retrieve P text from its panel, among matched physical sheets?"""

import csv
import itertools
from collections import Counter, defaultdict
from statistics import mean

from bifolium_retrieval import survival
from build_indexes import EDITIONS, OUT, plain_payload, read_edition, write_table

ED = ('ZL','IT')
TAKE = 20
MIN_SHEETS = 4
BUDGETS = (1,TAKE,40)
EPS = 1e-12


def corpus():
    with (OUT/'pages.csv').open() as f:index=list(csv.DictReader(f))
    eds={c:read_edition(EDITIONS[c]) for c in ED}; panels={}; labels=[];prose=[]
    for r in index:
        p=r['ivtff_page'];z,i=(eds[c][1].get(p) for c in ED)
        status='missing_edition' if z is None or i is None else 'tags_disagree' if any(z.get(t)!=i.get(t) for t in 'QBIHL') else 'ok'
        panels[p]=dict(page=p,block=tuple(r[t] for t in ('quire','illustration','currier','davis_hand')),sheet=r['bifolium_in_quire'],meta=status,counts=Counter(),labels=set(),bags={c:Counter() for c in ED})
    zl,it=(eds[c][2] for c in ED)
    for k in sorted(zl.keys()&it.keys()):
        page,kind,z=zl[k];q,j,i=it[k]; v=panels[page]
        if kind not in ('L','P') or kind!=j or page!=q:continue
        v['counts']['shared_'+kind]+=1
        if v['meta']!='ok':continue
        a,b=plain_payload(z),plain_payload(i)
        if a is None or b is None:continue
        v['counts']['plain_'+kind]+=1
        if kind=='L':
            if a!=b or '.' in a:continue
            v['labels'].add(a);v['counts']['agreed_one_L']+=1;labels.append((page,k,a))
        else:
            for code,s in zip(ED,(a,b)):
                v['bags'][code].update(s.split('.'));prose.append((page,k,code,s))
    return list(panels.values()),labels,prose


def score(types,bag,n=TAKE):
    if not types or bag.total()<n:raise ValueError('insufficient label or prose material')
    total=bag.total()
    return sum(survival(total,bag[t],n)[0] if bag[t] else 0. for t in sorted(types))/len(types)


def analyze(panels,edition,n=TAKE):
    by_sheet=defaultdict(list)
    for p in panels:by_sheet[p['sheet']].append(p)
    if len(by_sheet)<MIN_SHEETS:return None
    pooled=sum((p['bags'][edition] for p in panels),Counter());out=[];matrix=[];details=[]
    for p in panels:
        typ=p['labels'];scores=defaultdict(list);own=None
        for q in panels:
            vals=score(typ,q['bags'][edition],n)
            if q['page']==p['page']:own=vals
            if q['sheet']!=p['sheet']:scores[q['sheet']].append(vals)
            matrix.append((p['page'],p['sheet'],q['page'],q['sheet'],len(typ),q['bags'][edition].total(),sum(t in q['bags'][edition] for t in typ),vals))
        for t in sorted(typ):details.append((p['page'],p['sheet'],t,p['bags'][edition][t],pooled[t],';'.join(sorted(q['page'] for q in panels if t in q['bags'][edition]))))
        other=mean(mean(s) for s in scores.values());out.append(dict(page=p['page'],sheet=p['sheet'],types=len(typ),own=own,other=other,excess=own-other,attested_types=sum(t in pooled for t in typ),own_types=sum(t in p['bags'][edition] for t in typ)))
    idx=sorted(by_sheet);sheetrows=[];unions=[];bags=[]
    for s in idx:
        subset=[r for r in out if r['sheet']==s];sheetrows.append((s,len(subset),mean(r['own'] for r in subset),mean(r['other'] for r in subset),mean(r['excess'] for r in subset)));unions.append(set.union(*(p['labels'] for p in by_sheet[s])));bags.append(sum((p['bags'][edition] for p in by_sheet[s]),Counter()))
    mat=[[score(u,b,n) for b in bags] for u in unions];diag=mean(mat[i][i] for i in range(len(idx)));assigned=[mean(mat[i][j] for i,j in enumerate(a)) for a in itertools.permutations(range(len(idx)))];ge=sum(v>=diag-EPS for v in assigned)
    attested=sum(r['attested_types']>0 for r in out);positive=sum(r[4]>EPS for r in sheetrows);excess=mean(r[4] for r in sheetrows);warrant=bool(excess>EPS and 2*positive>len(idx) and 2*attested>=len(out))
    summary=(len(out),len(idx),len(set.union(*unions)),sum(r['types'] for r in out),sum(r['own_types'] for r in out),attested,mean(r[2] for r in sheetrows),mean(r[3] for r in sheetrows),100*excess,positive,diag,ge,len(assigned),ge/len(assigned),warrant)
    smatrix=[(s,t,mat[i][j]) for i,s in enumerate(idx) for j,t in enumerate(idx)]
    return summary,out,sheetrows,matrix,details,smatrix


def main():
    panels,labels,prose=corpus();census=[];blocks=[];members=defaultdict(list);summary=[];panelout=[];sheets=[];matrix=[];detail=[];smat=[]
    for v in panels:
        matches=[bool(v['labels']) and min(v['bags'][c].total() for c in ED)>=n and v['meta']=='ok' for n in BUDGETS];b=v['block'];c=v['counts']
        census.append((v['page'],*b,v['sheet'],v['meta'],c['shared_L'],c['plain_L'],c['agreed_one_L'],len(v['labels']),c['shared_P'],c['plain_P'],*(v['bags'][i].total() for i in ED),*(int(t) for t in matches)))
        for n,ok in zip(BUDGETS,matches):
            if ok:members[(n,b)].append(v)
    keys=('quire','illustration','currier','hand');write_table('label-panel-census.csv',('page',*keys,'sheet','metadata_status','shared_L','plain_L','agreed_single_L','distinct_query_types','shared_P','plain_P','ZL_P_tokens','IT_P_tokens',*(f'opportunity_{n}' for n in BUDGETS)),census)
    write_table('label-query-loci.csv',('page','locus','agreed_EVA_token'),labels);write_table('label-prose-loci.csv',('page','locus','edition','plain_EVA_payload'),prose)
    for (n,b),v in sorted(members.items()):
        cnt=len({t['sheet'] for t in v});why='eligible'
        if b[2] not in ('A','B') or b[3] not in {'1','2','3','4','5'} or b[1]=='T':why='unmatched_tags_or_text_only'
        elif cnt<MIN_SHEETS:why='too_few_sheets'
        blocks.append((n,*b,len(v),cnt,why,';'.join(t['page'] for t in v)))
        if n!=TAKE or why!='eligible':continue
        for e in ED:
            s,po,sh,ma,de,sm=analyze(v,e);head=(*b,e);summary.append((*head,*s));panelout.extend((*head,r['page'],r['sheet'],r['types'],r['own_types'],r['attested_types'],r['own'],r['other'],100*r['excess']) for r in po);sheets.extend((*head,*r) for r in sh);matrix.extend((*head,*r) for r in ma);detail.extend((*head,*r) for r in de);smat.extend((*head,*r) for r in sm)
    write_table('label-blocks.csv',('min_tokens',*keys,'panels','sheets','status','page_ids'),blocks)
    cols=(*keys,'edition');write_table('label-summary.csv',(*cols,'panels','sheets','distinct_label_types','panel_type_queries','own_panel_exact_types','panels_with_pool_attestation','own_probability','other_sheet_panel_probability','difference_pp','positive_sheets','pooled_sheet_diagonal','assignments_at_least_physical','assignments','reference_tail','single_edition_conditions_met'),summary)
    write_table('label-panel-scores.csv',(*cols,'page','sheet','type_queries','own_types','types_found_in_pool','own','other_sheet_panel_mean','difference_pp'),panelout)
    write_table('label-sheet-scores.csv',(*cols,'sheet','panels','own','other_sheet_panel_mean','difference_probability'),sheets)
    write_table('label-matrix.csv',(*cols,'query_page','query_sheet','prose_page','prose_sheet','query_types','prose_tokens','exact_type_hits','expected_fraction_found'),matrix)
    write_table('label-occurrences.csv',(*cols,'query_page','query_sheet','label','own_prose_count','pool_prose_count','attested_prose_pages'),detail)
    write_table('label-sheet-matrix.csv',(*cols,'query_sheet','prose_sheet','pooled_overlap_probability'),smat)
    for r in summary:print(*r,sep=' | ')


if __name__=='__main__':main()
