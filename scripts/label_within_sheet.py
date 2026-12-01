"""Post-hoc specificity check: do labels distinguish panels of the same sheet? No new words are matched."""

import csv
import itertools
from collections import defaultdict
from statistics import mean

from build_indexes import OUT, write_table
from label_recurrence import EPS


def evaluate(matrix):
    groups=defaultdict(set);scores={}
    for r in matrix:
        if r['prose_sheet']!=r['query_sheet']:continue
        groups[r['query_sheet']].add(r['query_page']);scores[r['query_page'],r['prose_page']]=float(r['expected_fraction_found'])
    info=[]; options=[]; pan=[]
    for sheet,pages in sorted(groups.items()):
        keys=sorted(pages)
        if len(keys)<2:continue
        diag=mean(scores[k,k] for k in keys);other=mean(scores[i,j] for i in keys for j in keys if i!=j)
        options.append([mean(scores[i,j] for i,j in zip(keys,a)) for a in itertools.permutations(keys)]);info.append((sheet,len(keys),diag,other,100*(diag-other)));pan.extend(keys)
    if not info:return [],{'sheets_total':len(groups),'eligible_sheets':0,'panels':0,'status':'no_multipanel_sheets'}
    observed=mean(i[2] for i in info);alternative=mean(i[3] for i in info);assignment=[mean(a) for a in itertools.product(*options)];ge=sum(v>=observed-EPS for v in assignment)
    return info,dict(sheets_total=len(groups),eligible_sheets=len(options),panels=len(pan),own_probability=observed,other_panels_on_same_sheet=alternative,excess_pp=100*(observed-alternative),assignments_at_least_observed=ge,assignments=len(assignment),reference_tail=ge/len(assignment),status='exploratory')


def main():
    groups=defaultdict(list)
    with (OUT/'label-matrix.csv').open() as f:
        for r in csv.DictReader(f):groups[tuple(r[k] for k in ('quire','illustration','currier','hand','edition'))].append(r)
    sheets=[];results=[]
    for key,m in sorted(groups.items()):
        rows,s=evaluate(m);sheets.extend((*key,*r) for r in rows);results.append((key,s));print(key,s)
    cols=('quire','illustration','currier','hand','edition');stats=('sheets_total','eligible_sheets','panels','own_probability','other_panels_on_same_sheet','excess_pp','assignments_at_least_observed','assignments','reference_tail','status')
    write_table('label-within-sheet.csv',(*cols,*stats),[(*k,*(r.get(f,'') for f in stats)) for k,r in results]);write_table('label-within-sheet-blocks.csv',(*cols,'sheet','panels','own_probability','other_panels_on_same_sheet','excess_pp'),sheets)


if __name__=='__main__':main()
