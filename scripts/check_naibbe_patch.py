"""Apply the local candidate patch in a disposable directory; compare it with Greshko’s original on known data."""

import argparse
import csv
import hashlib
import importlib.util
import itertools
import json
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from build_indexes import OUT, ROOT, write_table
from naibbe_control import SRC, align


def split_level(s,sep):
    out=[];depth=0;start=0
    for i,c in enumerate(s):
        if c=='(':depth+=1
        elif c==')':depth-=1
        if depth<0:raise ValueError('bad parentheses: '+s)
        if depth==0 and c==sep:out.append(s[start:i]);start=i+1
    if depth:raise ValueError('unbalanced parentheses: '+s)
    return out+[s[start:]]


def bare(s):
    if s.startswith('(') and s.endswith(')'):
        depth=0
        for i,c in enumerate(s):
            depth+=(c=='(')-(c==')')
            if not depth and i!=len(s)-1:return s
        if depth==0:return s[1:-1]
    return s


@lru_cache(maxsize=16384)
def readings(output):
    if output=='[?]':return frozenset(),frozenset()
    resolved=set();preferred=set()
    for choice in split_level(bare(output),'|'):
        starred=choice.endswith('*');parts=split_level(choice.removesuffix('*'),' ')
        options=[split_level(bare(p),'|') for p in parts]
        if not all(s.isascii() and s.isalpha() for choices in options for s in choices):raise ValueError('unexpected decoder notation: '+output)
        vals={''.join(x) for x in itertools.product(*options)};resolved.update(vals)
        if starred:preferred.update(vals)
    return frozenset(resolved),frozenset(preferred)


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def compare(base,new,pmaps):
    def texts(p):return [s.split() for s in (SRC/p).read_text().splitlines()]
    raw=texts('encrypted/nathist_output_ciphertext.txt'); merged=texts('encrypted/nathist_output_ciphertext_respaced.txt');gold=texts('respaced_plaintext/nathist_pre_encryption_respaced_plaintext.txt');assert len(raw)==len(merged)==len(gold)
    summary=[];changed=[];examples={}
    for mode in (True,False):
        old_token=lru_cache(None)(lambda w:base.decrypt_naibbe_token(w,*pmaps,basic=mode));new_token=lru_cache(None)(lambda w:new.decrypt_naibbe_token(w,*pmaps,basic=mode));totals=defaultdict(Counter)
        for n,(r,m,g) in enumerate(zip(raw,merged,gold),1):
            if len(r)!=len(g):raise ValueError(f'line {n} misaligned')
            for k,(token,(i,j)) in enumerate(zip(m,align(r,m)),1):
                ans=''.join(g[i:j]);a,b=old_token(token),new_token(token);ao,ap=readings(a);bo,bp=readings(b);kind='unchanged' if j-i==1 else 'two' if j-i==2 else 'more_than_two';t=totals[kind];t['tokens']+=1
                if not ao.issubset(bo):raise ValueError('the patch removed a previously printed option')
                t['same_output']+=a==b;t['changed_output']+=a!=b;t['unknown_before']+=not ao;t['unknown_after']+=not bo;t['old_contains_truth']+=ans in ao;t['new_contains_truth']+=ans in bo;t['old_unique_correct']+=ao=={ans};t['new_unique_correct']+=bo=={ans};t['old_nonempty_missing_truth']+=bool(ao) and ans not in ao;t['new_nonempty_missing_truth']+=bool(bo) and ans not in bo;t['unknown_to_true_singleton']+=not ao and bo=={ans};t['unknown_to_ambiguous_contains_truth']+=not ao and len(bo)>1 and ans in bo;t['formerly_single_now_ambiguous']+=len(ao)==1 and len(bo)>1;t['previously_starred_true_now_starred_wrong']+=ans in ap and bool(bp) and ans not in bp;t['newly_rescued_with_starred_wrong']+=not ao and ans in bo and bool(bp) and ans not in bp;t['starred_after']+=bool(bp);t['starred_after_contains_truth']+=ans in bp
                if a!=b:
                    changed.append((mode,n,k,i+1,j,token,' '.join(g[i:j]),a,b));examples.setdefault((mode,'rescued' if not ao else 'changed_preference' if ans in ap and ans not in bp else 'more_options'),(n,k,token,ans,a,b))
        for cat,t in sorted(totals.items()):summary.append(dict(basic=mode,ancestry=cat,**t))
    return summary,changed,examples


def main():
    patch=ROOT/'contributions/naibbe-compound-halves.patch';original=SRC/'decrypt_naibbe.py'
    with (SRC/'inputs.csv').open() as f:
        for v in csv.DictReader(f):
            if hashlib.sha256((ROOT/v['local_path']).read_bytes()).hexdigest()!=v['sha256']:raise ValueError('input digest mismatch')
    with tempfile.TemporaryDirectory() as td:
        w=Path(td);target=w/'decrypt_naibbe.py';shutil.copyfile(original,target)
        subprocess.run(['git','apply','--check',str(patch)],cwd=w,check=True);subprocess.run(['git','apply',str(patch)],cwd=w,check=True)
        subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],cwd=w,check=True)
        old=load(original,'naibbe_reference');new=load(target,'naibbe_patch');assert old.BASIC==new.BASIC==old.MARK_COMPOUND==new.MARK_COMPOUND==True
        import pandas as pd
        pmaps=old.build_reverse_mappings(pd.read_csv(SRC/'references/naibbe_tables.csv'));assert pmaps==new.build_reverse_mappings(pd.read_csv(SRC/'references/naibbe_tables.csv'))
        for mod in (old,new):
            out=w/'recovered.txt';mod.decrypt_naibbe_file(input_path=SRC/'encrypted/nathist_output_ciphertext.txt',output_path=out,glyph_table_path=SRC/'references/naibbe_tables.csv',basic=True)
            if out.read_bytes()!=(SRC/'decrypted/nathist_output_ciphertext_decrypted.txt').read_bytes():raise ValueError('published intact decoding changed')
        summary,changed,examples=compare(old,new,pmaps)
    cols=tuple(summary[0]);write_table('naibbe-patch-impact.csv',cols,([r[c] for c in cols] for r in summary));write_table('naibbe-patch-changed.csv',('basic','line_1based','displayed_index_1based','first_input_index_1based','last_input_index_1based','displayed','gold_groups','original_response','patched_response'),changed)
    print('both intact outputs equal the published file; patch sha256',hashlib.sha256(patch.read_bytes()).hexdigest());print(json.dumps(summary,indent=2));print('examples',examples)


if __name__=='__main__':main()
