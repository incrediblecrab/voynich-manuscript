"""Leave-one-sheet-out ink-free diagnostic, fitted only on other sheets' positive/negative controls."""

import json
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
from statistics import median

from build_indexes import OUT, write_table
from hidden_split_packet import ROOT
from hidden_split_score import CLASSES, balanced, count_by_class, records, score


def aspect(site):
    return Fraction(site['width'])/Fraction(site['height'])


def train(controls):
    if {s['kind'] for s in controls} != set(CLASSES):return None
    cut=median([Decimal(s['reference_pct']) for s in controls if s['kind']=='positive'])
    ratios=[aspect(s) for s in controls]; cuts=sorted(set(ratios)) + [max(ratios)+1]
    result=[]
    for threshold in cuts:
        pred={s['site_id']:cut if v>=threshold else 'none' for s,v in zip(controls,ratios)}
        result.append((balanced(count_by_class(controls,pred)),threshold))
    return max(result)[1],cut


def evaluate(sites):
    controls=[s for s in sites if s['kind'] in CLASSES]
    groups=defaultdict(list)
    for s in controls:groups[(s['quire'],s['bifolium'])].append(s)
    rows=[]; predictions={};scored=[]
    for (q,b),test in sorted(groups.items()):
        calibration=[s for s in controls if (s['quire'],s['bifolium'])!=(q,b)]
        fit=train(calibration)
        for s in test:
            if fit is None:
                rows.append((s['site_id'],q,b,s['kind'],len(calibration),'','','','missing_training_class'));continue
            threshold,typical=fit;v=typical if aspect(s)>=threshold else 'none'
            predictions[s['site_id']]=v;scored.append(s)
            rows.append((s['site_id'],q,b,s['kind'],len(calibration),float(threshold),str(typical),str(v),'scored'))
    out=score(scored,predictions);out['eligible_controls']=len(controls);out['scored_controls']=len(scored);out['missing_training_class']=len(controls)-len(scored)
    return rows,out


if __name__=='__main__':
    rows,out=evaluate(records(OUT/'hidden-split-sites.csv'))
    write_table('hidden-split-geometry.csv',('site_id','quire','bifolium','kind','training_controls','minimum_aspect','typical_cut_pct','prediction','status'),rows)
    (ROOT/'shape-summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print('geometry-only:',out['balanced_score'],out['scored_controls'],'/',out['eligible_controls'])
