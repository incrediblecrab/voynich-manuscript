"""Prepare prediction-only input. Do not open the original-spaced ciphertext, plaintext, or gold decoder output."""

import csv
import gzip
import hashlib
import io
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_indexes import OUT,ROOT,DATA
from check_naibbe_patch import load,split_level,bare,readings


def first_printed(output):
    if output=='[?]':return '[?]'
    first=split_level(bare(output),'|')[0].removesuffix('*')
    return ''.join(split_level(bare(p),'|')[0] for p in split_level(first,' '))


def main():
    import pandas as pd
    src=DATA/'controls/naibbe';patch=ROOT/'contributions/naibbe-compound-halves.patch';path=OUT/'naibbe-blind-lattice.csv.gz';count=0
    with tempfile.TemporaryDirectory() as td:
        w=Path(td);target=w/'decrypt_naibbe.py';shutil.copyfile(src/'decrypt_naibbe.py',target);subprocess.run(['git','apply','--check',str(patch)],cwd=w,check=True);subprocess.run(['git','apply',str(patch)],cwd=w,check=True)
        mod=load(target,'naibbe_blind_lattice');assert mod.BASIC is True and mod.MARK_COMPOUND is True;maps=mod.build_reverse_mappings(pd.read_csv(src/'references/naibbe_tables.csv'))
        @lru_cache(maxsize=None)
        def candidate(t):
            printed=mod.decrypt_naibbe_token(t,*maps,basic=True);vals,_=readings(printed);default=first_printed(printed)
            if vals and default not in vals or (not vals and default!='[?]'):raise ValueError('printed default is not an allowed candidate')
            return '|'.join(sorted(vals)),default
        with path.open('wb') as f, gzip.GzipFile(filename='',mode='wb',fileobj=f,mtime=0) as g, io.TextIOWrapper(g,encoding='utf-8',newline='') as h:
            wr=csv.writer(h,lineterminator='\n');wr.writerow(('line_1based','displayed_index_1based','displayed','candidates','default_choice'))
            for i,line in enumerate((src/'encrypted/nathist_output_ciphertext_respaced.txt').read_text(encoding='utf-8').splitlines(),1):
                for j,t in enumerate(line.split(),1):wr.writerow((i,j,t,*candidate(t)));count+=1
    print(count,'blind lattice slots;',hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=='__main__':main()
