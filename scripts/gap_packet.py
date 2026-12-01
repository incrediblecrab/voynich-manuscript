"""Create anonymous Yale ink crops and a separate locator key. Does not measure or score either group."""

import csv
import hashlib
import json
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from build_indexes import DATA, OUT, write_table
from gap_assets import STUDY
from gap_register import MIN_LOCAL, local_support, table, yale_pixels

TILES = STUDY / 'tiles'
PLATES = STUDY / 'plates'
SCALE = 1.6
WIDTH, HEIGHT = 81, 41
DEVELOPMENT_QUIRE = '4'


def box_center(words, left, right):
    if right != left+1:
        raise ValueError('word index discontinuity')
    _,x1,y1,w1,h1 = words[left]; _,x2,y2,w2,h2 = words[right]
    top = max(y1,y2); bot = min(y1+h1,y2+h2)
    if min(w1,w2,h1,h2) <= 0 or x2<=x1 or bot-top < 0.25*min(h1,h2):
        raise ValueError('invalid locator geometry')
    return np.array([(x1+w1+x2)/2, max(top,bot-min(h1,h2)/4)])


def sample(photo, view_to_pdf, center):
    yy,xx=np.indices((HEIGHT,WIDTH),dtype=np.float32)
    vx=center[0]+(xx-(WIDTH-1)/2)/SCALE; vy=center[1]+(yy-(HEIGHT-1)/2)/SCALE
    a=np.asarray(view_to_pdf)
    px=(a[0,0]*vx+a[0,1]*vy+a[0,2]).astype(np.float32); py=(a[1,0]*vx+a[1,1]*vy+a[1,2]).astype(np.float32)
    if px.min()<0 or py.min()<0 or px.max()>=photo.shape[1]-1 or py.max()>=photo.shape[0]-1:
        return None
    return Image.fromarray(cv2.remap(photo,px,py,interpolation=cv2.INTER_LINEAR))


def tile_id(locus,offset):
    return hashlib.sha256(f'coordinate-pilot-408/{locus}/{offset}'.encode()).hexdigest()[:12]


def make_plates(ids):
    PLATES.mkdir(exist_ok=True)
    # The first 24 tiles outside development form the pre-outcome technical review; all IDs sorted by opaque digest.
    for number,start in enumerate(range(0,len(ids),12),1):
        selected=ids[start:start+12]; plate=Image.new('RGB',(800,4*166),(245,245,243)); draw=ImageDraw.Draw(plate)
        font=ImageFont.load_default(size=17)
        for i,k in enumerate(selected):
            ox=10+(i%3)*264; oy=6+(i//3)*166
            draw.text((ox,oy),k,fill='black',font=font)
            with Image.open(TILES / (k+'.png')) as im:
                plate.paste(im.resize((243,123),Image.Resampling.NEAREST),(ox,oy+27))
            cx=ox+121
            draw.polygon([(cx-3,oy+20),(cx+3,oy+20),(cx,oy+26)],fill='#00556b')
            draw.polygon([(cx,oy+151),(cx-3,oy+157),(cx+3,oy+157)],fill='#00556b')
        plate.save(PLATES / f'plate-{number:02d}.png')
    return len(range(0,len(ids),12))


def main():
    pages=table(OUT/'pages.csv','ivtff_page');canvases=table(OUT/'canvases.csv','image_oid')
    reg=json.loads((STUDY/'registration.json').read_bytes())
    pdf=PdfReader(DATA/'yale/ms408-facsimile.pdf')
    @lru_cache(maxsize=3)
    def photo(oid):
        return yale_pixels(pdf,canvases[oid])
    @lru_cache(maxsize=3)
    def boxes(page):
        return json.loads((STUDY/'boxes'/f'{page}.js').read_bytes())[1]
    TILES.mkdir(exist_ok=True)
    columns=('pair','role','tile_id','page','locus','offset','direction','quire','bifolium','canvas_oid','status','v_left','v_right','view_x','view_y','local_support','native_center_x','native_center_y')
    rows=[]; ids=set(); review=[]
    with (OUT/'gap-joins.csv').open() as f:
        for j in csv.DictReader(f):
            page,locus,offset=j['page'],j['locus'],j['offset'];p=pages[page];a=reg[page];oid=a['canvas_oid']
            for role in ('case','control'):
                at=offset if role=='case' else j['control_offset']
                row=dict(pair=f'{locus}/{offset}',role=role,page=page,locus=locus,offset=at,direction=j['direction'],quire=p['quire'],bifolium=p['bifolium_in_quire'],canvas_oid=oid,status=j['status'])
                rows.append(row)
                if j['status']!='ok':continue
                if a['status']!='ok':
                    row['status']=a['status'];continue
                l,r=int(j[f'{role}_left']),int(j[f'{role}_right']);center=box_center(boxes(page),l,r); nearby=local_support(a,center)
                row.update(v_left=l,v_right=r,view_x=round(center[0],3),view_y=round(center[1],3),local_support=nearby)
                pix=np.asarray(a['view_to_pdf'])@np.append(center,1); native=pix*np.array([int(canvases[oid][k]) for k in ('width_px','height_px')])/a['pdf_wh']
                row.update(native_center_x=round(native[0],2),native_center_y=round(native[1],2))
                if nearby<MIN_LOCAL:
                    row['status']='too_few_local_checkpoints';continue
                tile=sample(photo(oid),a['view_to_pdf'],center)
                if tile is None:
                    row['status']='outside_scan';continue
                k=tile_id(locus,at)
                if k in ids:raise ValueError(f'reused location: {k}')
                row.update(status='ok',tile_id=k);ids.add(k);tile.save(TILES / (k+'.png'))
                if row['quire']!=DEVELOPMENT_QUIRE:review.append(k)
    write_table('gap-key.csv',columns,([row.get(c,'') for c in columns] for row in rows))
    if ids!={p.stem for p in TILES.glob('*.png')}:
        raise ValueError('tile directory includes stale images; review before rerun')
    n=make_plates(sorted(review))
    if n!=len(list(PLATES.glob('plate-*.png'))):raise ValueError('stale review plates')
    print(f'{len(ids)} anonymized crops; {len(review)} non-development; {n} plates')


if __name__=='__main__':
    main()
