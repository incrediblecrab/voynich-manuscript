"""Known-key/known-Latin calibration on Greshko's published sample. Never attempts to read MS 408."""

import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import median

from build_indexes import DATA, OUT, ROOT, write_table

SRC=DATA/'controls/naibbe'
OUTCOMES=('empty','unique_correct','ambiguous_contains_truth','wrong_singleton','ambiguous_missing_truth')


class Codebook:
    def __init__(self,rows):
        self.maps={k:defaultdict(set) for k in ('unigram','prefix','suffix')}
        for r in rows:
            role,_,letter=r['code'].split('_');glyph=r['glyphs']
            if role not in self.maps or not glyph or len(letter)!=1:raise ValueError(f'bad key entry {r}')
            self.maps[role][glyph].add(letter)

    @lru_cache(maxsize=16384)
    def atomic(self,token):
        uni=self.maps['unigram'].get(token)
        if uni:return frozenset(uni)
        out=set()
        for i in range(1,len(token)):
            for a in self.maps['prefix'].get(token[:i],()):
                for b in self.maps['suffix'].get(token[i:],()):out.add(a+b)
        return frozenset(out)

    @lru_cache(maxsize=16384)
    def at_most_two(self,token):
        s=set(self.atomic(token))
        for i in range(1,len(token)):
            for a in self.atomic(token[:i]):
                for b in self.atomic(token[i:]):s.add(a+b)
        return frozenset(s)


def align(original,shown):
    if ''.join(original)!=''.join(shown):raise ValueError('cipher letters changed across spacing versions')
    i=0;groups=[]
    for t in shown:
        start=i;size=0
        while size<len(t) and i<len(original):size+=len(original[i]);i+=1
        if size!=len(t) or ''.join(original[start:i])!=t:raise ValueError('not a deletion-only space change')
        groups.append((start,i))
    if i!=len(original):raise ValueError('unconsumed original token')
    return groups


def classify(options,gold):
    if not options:return 'empty'
    if len(options)==1:return 'unique_correct' if gold in options else 'wrong_singleton'
    return 'ambiguous_contains_truth' if gold in options else 'ambiguous_missing_truth'


def main():
    with (SRC/'inputs.csv').open() as f:
        for r in csv.DictReader(f):
            if hashlib.sha256((ROOT/r['local_path']).read_bytes()).hexdigest()!=r['sha256']:raise ValueError('pinned control has changed: '+r['local_path'])
    with (SRC/'references/naibbe_tables.csv').open(encoding='utf-8-sig',newline='') as f:book=Codebook(csv.DictReader(f))
    def lines(name):return [s.split() for s in (SRC/name).read_text(encoding='utf-8-sig').splitlines()]
    plain=lines('respaced_plaintext/nathist_pre_encryption_respaced_plaintext.txt');orig=lines('encrypted/nathist_output_ciphertext.txt');loss=lines('encrypted/nathist_output_ciphertext_respaced.txt')
    if len({len(plain),len(orig),len(loss)})!=1:raise ValueError('line count changed')
    tallies=defaultdict(Counter);sizes=defaultdict(list);types=defaultdict(set);linecounts=defaultdict(set);detail=[]
    def add(version,policy,merge,line,i,j,token,reading,options):
        result=classify(options,reading)
        for kind in (merge,'all'):
            key=version,policy,kind;tallies[key][result]+=1;sizes[key].append(len(options));types[key].add(token);linecounts[key].add(line)
        detail.append((version,policy,merge,line,i+1,j,token,reading,len(options),result,'|'.join(sorted(options))))
    omitted=[]
    for n,(gold,raw,lost) in enumerate(zip(plain,orig,loss),1):
        if len(gold)!=len(raw) or any(len(w) not in (1,2) or not w.isascii() or not w.isalpha() for w in gold):raise ValueError(f'misaligned gold groups at line {n}')
        for version,tokens in (('original',raw),('space_loss',lost)):
            for t,(i,j) in zip(tokens,align(raw,tokens)):
                merge='unchanged' if j-i==1 else 'two_groups' if j-i==2 else 'more_than_two'; true=''.join(gold[i:j])
                for policy,func in (('atomic',book.atomic),('at_most_two',book.at_most_two)):add(version,policy,merge,n,i,j,t,true,func(t))
        if len(gold)<2:omitted.append((n,len(gold)));continue
        for i,t in enumerate(raw):add('rotated_gold','atomic','unchanged',n,i,i+1,t,gold[(i+1)%len(gold)],book.atomic(t))
    cols=('version','policy','ancestry','nonempty_lines','displayed_tokens','distinct_tokens','median_candidates','max_candidates',*OUTCOMES)
    out=[]
    for (ver,pol,cat),c in sorted(tallies.items()):
        key=ver,pol,cat;v=sizes[key];assert c.total()==len(v)
        out.append((ver,pol,cat,len(linecounts[key]),len(v),len(types[key]),median(v),max(v),*(c[s] for s in OUTCOMES)))
    write_table('naibbe-recovery.csv',cols,out)
    with (OUT/'naibbe-token-audit.csv.gz').open('wb') as f:
        with gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0) as g:
            with io.TextIOWrapper(g,encoding='utf-8',newline='') as h:
                w=csv.writer(h,lineterminator='\n');w.writerow(('version','policy','ancestry','line_1based','first_source_token_1based','last_source_token_1based','displayed_token','reference_letters','candidate_count','outcome','letter_candidates'));w.writerows(detail)
    counts=Counter(j-i for a,b in zip(orig,loss) for i,j in align(a,b));stats=dict(source_lines=len(orig),blank_original_lines=sum(not r for r in orig),original_tokens=sum(map(len,orig)),displayed_tokens_after_space_loss=sum(map(len,loss)),displayed_ancestry=dict(sorted(counts.items())),rotated_control_excluded_lines=len(omitted),rotated_control_excluded_tokens=sum(k for _,k in omitted),normalized_plaintext_letters=sum(len(w) for line in plain for w in line),nonempty_original_lines=sum(bool(r) for r in orig),normalized_plaintext_sha256=hashlib.sha256('\n'.join(''.join(line) for line in plain).encode()).hexdigest())
    (OUT/'naibbe-corpus.json').write_text(json.dumps(stats,indent=2,sort_keys=True)+'\n');print(stats)
    for row in out:
        if row[2]=='all':print(row)


if __name__=='__main__':main()
