"""Metadata-only design audit: which subjects can be contrasted without changing sheet/hand/register?

Exploratory census, not a significance test or an evaluation of topic models. A cell of the saturated
conditioning design has direct evidence for a contrast only when both subject labels occur in it.
"""

import csv
import itertools
from collections import Counter, defaultdict

from build_indexes import OUT, write_table

SUBJECTS = frozenset('HAZBCPS')  # T is a distinct negative comparison: no illustrated subject.


def study(rows, audit, text_rule, block_register=True):
    groups = defaultdict(list);exclusions=Counter()
    for r in rows:
        page=r['ivtff_page'];hand=r['davis_hand'];register=r['currier'];label=r['illustration']
        if hand not in {'1','2','3','4','5'}:exclusions['unassigned_or_mixed_hand']+=1;continue
        if block_register and register not in {'A','B'}:exclusions['unassigned_register']+=1;continue
        if not block_register:register='not_conditioned'
        if label not in SUBJECTS|{'T'}:exclusions['other_label']+=1;continue
        if text_rule and not int(audit[page][text_rule]):exclusions['no_eligible_text']+=1;continue
        groups[hand,register,r['quire'],r['bifolium_in_quire']].append((label,page))
    return groups,exclusions


def compare(groups):
    group_rows=[];pair_rows=[]
    for unit in ('sheet','quire','unblocked'):
        merged=defaultdict(list)
        for (h,r,q,b),values in groups.items():
            uid=(h,r,q,b) if unit=='sheet' else (h,r,q,'') if unit=='quire' else (h,r,'','')
            merged[uid].extend((label,page,q+'/'+b) for label,page in values)
        pair_counts=defaultdict(list)
        for (h,r,q,b),values in sorted(merged.items()):
            labels=sorted({l for l,_,_ in values})
            n_sheets={l:len({s for k,_,s in values if k==l}) for l in labels}
            group_rows.append((unit,h,r,q,b,len(values),len({s for _,_,s in values}),len(labels),len(set(labels)&SUBJECTS),';'.join(labels),';'.join(f'{l}:{n_sheets[l]}' for l in labels),';'.join(p for _,p,_ in values)))
            for x,y in itertools.combinations(labels,2):pair_counts[x,y].append((n_sheets[x],n_sheets[y],(h,r,q,b)))
        for x,y in itertools.combinations(sorted(SUBJECTS|{'T'}),2):
            cells=pair_counts[x,y]
            pair_rows.append((unit,x,y,len(cells),sum(min(a,b)>=2 for a,b,_ in cells),';'.join('/'.join(k for k in key if k) for _,_,key in cells)))
    return group_rows,pair_rows


def main():
    with (OUT/'pages.csv').open() as f:pages=list(csv.DictReader(f))
    with (OUT/'boundary-audit.csv').open() as f:audit={r['ivtff_page']:r for r in csv.DictReader(f)}
    strata=[];pairs=[];selection=[]
    for policy,field in [('all_page_headers',None),('any_shared_P','shared_exact_P_loci'),('strict_plain_P','retained_plain_P_loci'),('hand_only_shared_P','shared_exact_P_loci')]:
        g,x=study(pages,audit,field,block_register=(policy!='hand_only_shared_P'));n=sum(map(len,g.values()));assert len(pages)==n+sum(x.values());cs,ps=compare(g)
        selection.append((policy,len(pages),n,x['unassigned_or_mixed_hand'],x['unassigned_register'],x['other_label'],x['no_eligible_text']))
        strata.extend((policy,*r) for r in cs);pairs.extend((policy,*r) for r in ps)
        for unit in ('sheet','quire','unblocked'):
            rows=[r for r in cs if r[0]==unit];print(policy,unit,'cells',len(rows),'mixed including text-only',sum(r[7]>1 for r in rows),'mixed illustrated',sum(r[8]>1 for r in rows))
    write_table('section-overlap-populations.csv',('policy','page_headers','eligible_panels','unassigned_or_mixed_hand','unassigned_register_after_hand_filter','other_label','no_eligible_text'),selection)
    write_table('section-overlap-cells.csv',('policy','blocking','hand','currier','quire','bifolium','panels','sheets','classes','illustrated_classes','labels','sheets_per_label','panel_ids'),strata)
    write_table('section-overlap-contrasts.csv',('policy','blocking','class_a','class_b','mixed_cells','cells_with_two_or_more_sheets_per_class','cell_ids'),pairs)


if __name__=='__main__':main()
