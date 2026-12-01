"""Blind presentation and fixed baselines for hidden word divisions. No cut coordinate is used to render a tile."""

import csv
import hashlib
import json
import math
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from build_indexes import DATA, OUT
from gap_assets import STUDY
from gap_ink import otsu_threshold
from gap_register import table, yale_pixels
from hidden_split_select import PAD_FRACTION as PAD

ROOT = STUDY / 'hidden-split'
FRAME_W, FRAME_H = 252, 104


def geometry_tile(photo, affine, rect):
    """Use one isotropic viewer-to-output scale; no stretching or clamping at the photograph edge."""
    x,y,w,h=rect
    if not all(math.isfinite(a) for a in rect) or min(w,h)<=0:raise ValueError('invalid trial rectangle')
    scale=min(FRAME_W/((1+2*PAD)*w),FRAME_H/((1+2*PAD)*h)); yy,xx=np.indices((FRAME_H,FRAME_W),dtype=np.float64)
    vx=x+w/2+(xx+.5-FRAME_W/2)/scale;vy=y+h/2+(yy+.5-FRAME_H/2)/scale
    mask=(vx>=x-PAD*w)&(vx<=x+(1+PAD)*w)&(vy>=y-PAD*h)&(vy<=y+(1+PAD)*h)
    a=np.asarray(affine);px=a[0,0]*vx+a[0,1]*vy+a[0,2];py=a[1,0]*vx+a[1,1]*vy+a[1,2]
    if np.any((px[mask]<0)|(py[mask]<0)|(px[mask]>=photo.shape[1]-1)|(py[mask]>=photo.shape[0]-1)):
        raise ValueError('a source crop crossed the PDF image border')
    tile=cv2.remap(photo,px.astype('float32'),py.astype('float32'),cv2.INTER_LINEAR);tile[~mask]=222
    return Image.fromarray(tile),(FRAME_W/2-w*scale/2,FRAME_H/2-h*scale/2,FRAME_W/2+w*scale/2,FRAME_H/2+h*scale/2)


def widest_gap(tile,box):
    """Return percent of unpadded width, or None. Same raster visible to readers, never metadata/labels."""
    arr=np.asarray(tile.convert('L'));left,top,right,bottom=box
    xs=np.arange(arr.shape[1])+.5;ys=np.arange(arr.shape[0])+.5
    ix=np.flatnonzero((xs>=left)&(xs<right));iy=np.flatnonzero((ys>=top)&(ys<bottom));height=bottom-top
    if len(ix)<3 or len(iy)<2:return None
    # The exact Otsu cross-products need unbounded Python integers, not NumPy int64.
    t=otsu_threshold(np.bincount(arr[np.ix_(iy,ix)].ravel(),minlength=256).tolist())
    if t is None:return None
    body=np.flatnonzero((ys>=top+height/4)&(ys<bottom-height/4));dark=np.sum(arr[np.ix_(body,ix)]<=t,axis=0)>=max(1,math.ceil(.1*len(body)))
    edges=np.diff(np.r_[False,~dark,False].astype(int)); candidates=[]
    for i,j in zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1)):
        # [i,j) covers a whole light run; require two consecutive ink columns on each side.
        if i<2 or j+2>len(dark) or not dark[i-2:i].all() or not dark[j:j+2].all():continue
        lo=(ix[i]-left)/(right-left);hi=(ix[j-1]+1-left)/(right-left)
        if lo<.15 or hi>.85 or hi-lo<.1:continue
        pct=50*(lo+hi);candidates.append((-(j-i),abs(pct-50),pct))
    return min(candidates)[2] if candidates else None


def annotate(tile,box,ident):
    slot=Image.new('RGB',(FRAME_W+12,FRAME_H+65),'#f4f3ef'); d=ImageDraw.Draw(slot);tile_x,tile_y=6,23;slot.paste(tile,(tile_x,tile_y));font=ImageFont.load_default(size=13);d.text((6,3),ident,font=font,fill='#182c32');l,_,r,_=box;by=tile_y+FRAME_H+2;d.line((l+tile_x,by,r+tile_x,by),fill='#16464d',width=1)
    for pct in range(0,101,10):
        x=l+tile_x+(r-l)*pct/100;d.line((x,by,x,by+(7 if pct%50==0 else 4)),fill='#16464d');
        if pct%50==0:d.text((x,by+9),str(pct),anchor='mt',font=font,fill='#182c32')
    return slot


def build():
    with (OUT/'hidden-split-sites.csv').open() as f:sites=list(csv.DictReader(f));
    if not sites:raise ValueError('no trials; do not generate empty reader plates')
    tmp=ROOT/'plates';tmp.mkdir(exist_ok=True,parents=True);pdf=PdfReader(DATA/'yale/ms408-facsimile.pdf');regs=json.loads((STUDY/'registration.json').read_bytes()); canvases=table(OUT/'canvases.csv','image_oid')
    @lru_cache(maxsize=3)
    def gray(oid):return yale_pixels(pdf,canvases[oid])
    predictions=[];slots={}
    for row in sorted(sites,key=lambda r:r['page']):
        page,oid,ident=row['page'],row['canvas_oid'],row['site_id'];geom=regs[page]
        if oid!=geom['canvas_oid'] or geom['status']!='ok' or ident in slots:raise ValueError('trial identity mismatch')
        rect=[float(row[k]) for k in ('left','top','width','height')];tile,b=geometry_tile(gray(oid),geom['view_to_pdf'],rect)
        cut=widest_gap(tile,b);predictions.append((ident,'none' if cut is None else round(cut,4),50,'none'));slots[ident]=annotate(tile,b,ident)
    ordered=sorted(slots,key=lambda k:hashlib.sha256(('split-order-v1/'+k).encode()).hexdigest());w,h=next(iter(slots.values())).size
    for n,start in enumerate(range(0,len(ordered),9),1):
        sheet=Image.new('RGB',(w*3,h*3),'#f4f3ef')
        for i,k in enumerate(ordered[start:start+9]):sheet.paste(slots[k],(i%3*w,i//3*h))
        sheet.save(tmp/f'sheet-{n:02d}.png')
    if len(list(tmp.glob('sheet-*.png')))!=math.ceil(len(ordered)/9):raise ValueError('stale reader plates; inspect before reuse')
    with (ROOT/'baselines.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(('id','pixel','midpoint','no_cut'));writer.writerows(sorted(predictions))
    print(len(ordered),'image tiles on',math.ceil(len(ordered)/9),'blind plates')


if __name__=='__main__':build()
