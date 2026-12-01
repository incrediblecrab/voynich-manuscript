"""Produce blinded side-by-side plates for a model-reader sensitivity check; rendering uses no measured gap values."""

import csv
import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build_indexes import OUT
from gap_assets import STUDY
from gap_packet import DEVELOPMENT_QUIRE, TILES

READER = STUDY / 'reader'


def opaque(s):
    return hashlib.sha256(('reader-408-a/'+s).encode()).hexdigest()


def synthetic(gap, variant):
    # Visually simple ink-to-ink calibration, not manufactured medieval writing.
    im=Image.new('L',(81,41),205+variant*3); d=ImageDraw.Draw(im); lo=40-gap//2; hi=lo+gap
    d.line([(4,18),(14,26),(22,15),(lo-2,24)],fill=77,width=3)
    d.rectangle((lo-4,10,lo-1,31),fill=74);d.rectangle((hi,12,hi+3,31),fill=78)
    d.line([(hi+3,15),(hi+10,25),(hi+17,19),(76,24)],fill=77,width=3)
    return im


def main():
    plates=READER/'plates';plates.mkdir(exist_ok=True,parents=True)
    pairs={}
    with (OUT/'gap-key.csv').open() as f:
        for r in csv.DictReader(f):
            if r['quire']!=DEVELOPMENT_QUIRE and r['status']=='ok':
                pairs.setdefault(r['pair'],{})[r['role']]=r['tile_id']
    complete=sorted((k for k,v in pairs.items() if set(v)=={'case','control'}),key=opaque)
    specs=[]
    def add(kind,k,a,b,truth):
        code=opaque(kind+'/'+k); rev=(int(opaque(k+'order')[:8],16)%2==1) ^ (kind=='repeat')
        if rev:a,b=b,a
        target=({'left':'right','right':'left'}.get(truth,truth)) if rev else truth
        specs.append((code[:12],kind,k,a,b,target))
    for k in complete:
        add('real',k,pairs[k]['case'],pairs[k]['control'],'right')
    for k in complete[:6]:add('repeat',k,pairs[k]['case'],pairs[k]['control'],'right')
    for k in complete[6:10]:add('identical',k,pairs[k]['case'],pairs[k]['case'],'tie')
    for i in range(4):add('calibration',str(i),f'synthetic:{3+i}:{i}',f'synthetic:{15+i}:{i}','right')
    specs.sort()
    if len({s[0] for s in specs})!=len(specs):raise ValueError('reader id collision')
    with (READER/'key.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(('id','kind','pair','left','right','agreed_or_control_expected'));w.writerows(specs)
    def load(s):
        if s.startswith('synthetic:'):
            _,width,n=s.split(':');return synthetic(int(width),int(n))
        with Image.open(TILES/(s+'.png')) as im:return im.copy()
    font=ImageFont.load_default(size=17);ncol=2; per_plate=8
    for n,start in enumerate(range(0,len(specs),per_plate),1):
        sheet=Image.new('RGB',(960,496),'#f4f3ef');d=ImageDraw.Draw(sheet)
        for i,(ident,_,_,left,right,_) in enumerate(specs[start:start+per_plate]):
            x=(i%ncol)*480+8;y=(i//ncol)*124+2; d.text((x,y),ident,font=font,fill='black')
            for j,s in enumerate((left,right)):
                ox=x+22+j*212;oy=y+26;im=load(s);sheet.paste(im.resize((162,82),Image.Resampling.NEAREST),(ox,oy));cx=ox+81
                d.polygon([(cx-3,oy-5),(cx+3,oy-5),(cx,oy-1)],fill='#00556b');d.polygon([(cx,oy+82),(cx-3,oy+87),(cx+3,oy+87)],fill='#00556b')
        sheet.save(plates/f'sheet-{n:02d}.png')
    print(len(complete),'complete matched original pairs;',len(specs),'blinded trials')


if __name__=='__main__':main()
