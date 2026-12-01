"""Matched-budget early-to-later predictability in texts of known origin. Not a classifier of MS 408."""

import csv
import hashlib
import itertools
import math
import random
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from build_indexes import DATA, ROOT, write_table
from page_transfer import PSEUDOCOUNT
from span_transfer import expected_run_score

BUDGET = 256
PAIR_LINES = 8
UNKNOWN = '\x00'  # normalized runs can contain only alphabetic codepoints
CONTROLS = DATA/'controls'


def runs(line):
    letters=[];out=[]
    for char in unicodedata.normalize('NFC',line.lower()):
        if char.isalpha():letters.append(char)
        elif not char.isspace():
            if len(letters)>=2:out.append(''.join(letters))
            letters=[]
    if len(letters)>=2:out.append(''.join(letters))
    return out


def select_budget(lines,budget=BUDGET,back=False,min_line=0):
    """Use exactly budget within-run edges or return incomplete. Never reverse an edge's orientation."""
    if budget<=0:raise ValueError('nonpositive budget')
    selected=[];remaining=budget
    indices=range(len(lines)-1,min_line-1,-1) if back else range(min_line,len(lines))
    for i in indices:
        for r in (reversed(lines[i]) if back else lines[i]):
            count=min(remaining,len(r)-1)
            if count<=0:continue
            selected.append((i+1, r[-(count+1):] if back else r[:count+1]));remaining-=count
            if not remaining:return (selected[::-1] if back else selected),True
    return (selected[::-1] if back else selected),False


def evaluate(train,test):
    seen={a for _,s in train for a in s};alph=len(seen)+1;counts=Counter((a,b) for _,s in train for a,b in zip(s,s[1:]))
    prev=Counter();nxt=Counter()
    for (a,b),c in counts.items():prev[a]+=c;nxt[b]+=c
    n=counts.total()
    if not n:raise ValueError('empty training data')
    sm=PSEUDOCOUNT*alph
    def unigram(b):return (nxt[b]+PSEUDOCOUNT)/(n+sm)
    def conditional(a,b):return (counts[a,b]+PSEUDOCOUNT)/(prev[a]+sm)
    def gain(a,b):return math.log2(conditional(a,b)/unigram(b))
    mapped=[s.translate({ord(x):UNKNOWN for x in set(s)-seen}) for _,s in test];test_pairs=Counter((a,b) for s in mapped for a,b in zip(s,s[1:]));d=test_pairs.total()
    if not d:raise ValueError('empty test data')
    uncond=-math.fsum(c*math.log2(unigram(b)) for (a,b),c in test_pairs.items())/d;cond=-math.fsum(c*math.log2(conditional(a,b)) for (a,b),c in test_pairs.items())/d;g=uncond-cond
    exp=math.fsum(expected_run_score(s,gain) for s in mapped)/d
    return dict(train_transitions=n,test_transitions=d,train_symbols=len(seen),test_unseen_next=sum(k for (a,b),k in test_pairs.items() if b==UNKNOWN),test_unseen_prev=sum(k for (a,b),k in test_pairs.items() if a==UNKNOWN),unconditional_loss_bits=uncond,conditional_loss_bits=cond,gain_bits=g,expected_shuffled_gain_bits=exp,corrected_gain_bits=g-exp)


def base(kind,name,lines,horizon):return dict(kind=kind,document=name,horizon=horizon,source_lines=len(lines),available_transitions=sum(len(r)-1 for line in lines for r in line))


def score_or_reject(row,train,test,reason):
    ti=sorted({i for i,_ in train});vi=sorted({i for i,_ in test});row.update(train_lines=';'.join(map(str,ti)),test_lines=';'.join(map(str,vi)),selected_train=sum(len(s)-1 for _,s in train),selected_test=sum(len(s)-1 for _,s in test))
    if not reason and (not ti or not vi or max(ti)>=min(vi)):reason='overlapping_source_lines'
    row['status']=reason or 'ok'
    if not reason:row.update(evaluate(train,test))
    return row


def fixed_windows(kind,name,lines):
    training,ok=select_budget(lines);last=max((i for i,_ in training),default=0)
    for horizon,back,after in [('last',True,0),('next',False,last)]:
        test,full=select_budget(lines,back=back,min_line=after)
        reason='too_short_train' if not ok else 'too_short_test' if not full else ''
        yield score_or_reject(base(kind,name,lines,horizon),training,test,reason)


def paired_windows(versions):
    lengths={len(v) for v in versions.values()}
    if len(lengths)!=1:raise ValueError('mismatched source lines in historically paired sample')
    shared=[i for i in range(next(iter(lengths))) if all(v[i] for v in versions.values())];a,b=shared[:PAIR_LINES],shared[PAIR_LINES:2*PAIR_LINES]
    for name,v in versions.items():
        train=[(i+1,s) for i in a for s in v[i]];test=[(i+1,s) for i in b for s in v[i]]
        yield score_or_reject(base('naibbe_pair',name,v,'same_source_lines'),train,test,'' if len(b)==PAIR_LINES else 'insufficient_paired_lines')


def parse(raw):return [runs(s) for s in raw.decode('utf-8-sig').splitlines()]


def collect():
    allrows=[]
    def add(kind,name,ls):allrows.extend(fixed_windows(kind,name,ls))
    rng=random.Random(4082026); add('synthetic','alternating_no_message',[['ab'*20] for _ in range(32)]);add('synthetic','independent_five_letters',[[''.join(rng.choices('abcde',k=40))] for _ in range(32)])
    with ZipFile(CONTROLS/'gibberish_transcriptions.zip') as z:
        for name in sorted(z.namelist()):
            if name.endswith('.txt'):add('human_nonsense',Path(name).stem,parse(z.read(name)))
    with (CONTROLS/'historical-works/members.csv').open() as f:
        for row in csv.DictReader(f):
            raw=(ROOT/row['local_file']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('changed historical source: '+row['local_file'])
            add('reference_prose',Path(row['archive_member']).stem,parse(raw))
    d=CONTROLS/'naibbe';versions={name:parse((d/source).read_bytes()) for name,source in [('normalized_pliny','respaced_plaintext/nathist_pre_encryption_respaced_plaintext.txt'),('naibbe_cipher','encrypted/nathist_output_ciphertext.txt')]}
    for name,v in versions.items():add('naibbe_pair',name,v)
    return allrows+list(paired_windows(versions))


def main():
    rows=collect();cols=('kind','document','horizon','status','source_lines','available_transitions','train_lines','test_lines','selected_train','selected_test','train_transitions','test_transitions','train_symbols','test_unseen_next','test_unseen_prev','unconditional_loss_bits','conditional_loss_bits','gain_bits','expected_shuffled_gain_bits','corrected_gain_bits')
    write_table('known-origin-documents.csv',cols,([r.get(k,'') for k in cols] for r in rows))
    out=[];ranks=[]
    for horizon in ('last','next'):
        sides={}
        for kind in ('human_nonsense','reference_prose'):
            a=[r for r in rows if (r['horizon'],r['kind'])==(horizon,kind)];ok=[r for r in a if r['status']=='ok'];vals=[r['gain_bits'] for r in ok];sides[kind]=vals
            out.append((horizon,kind,len(a),len(ok),len(a)-len(ok),sum(v>0 for v in vals),min(vals,default=None),median(vals) if vals else None,max(vals,default=None),sum(r['corrected_gain_bits']>0 for r in ok)))
        p=sides['reference_prose'];n=sides['human_nonsense'];pairs=list(itertools.product(p,n));wins=sum(x>y for x,y in pairs);ties=sum(x==y for x,y in pairs);ranks.append((horizon,len(p),len(n),len(pairs),wins,ties,(wins+.5*ties)/len(pairs) if pairs else None))
    write_table('known-origin-groups.csv',('horizon','kind','documents','scored','excluded','positive_gain','min_gain_bits','median_gain_bits','max_gain_bits','positive_corrected_gain'),out)
    write_table('known-origin-ranks.csv',('horizon','prose_works','nonsense_works','comparisons','prose_greater','ties','prose_above_nonsense_auc'),ranks)
    for r in out+ranks:print(*r,sep=' | ')
    for r in rows:
        if r['kind'] in ('naibbe_pair','synthetic'):print(r['kind'],r['document'],r['horizon'],r['status'],r.get('gain_bits'),r.get('corrected_gain_bits'))


if __name__=='__main__':main()
