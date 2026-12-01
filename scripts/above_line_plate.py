"""Draw four traceable examples of the physical word-above relation from the original atlas and Yale scan."""

import base64
import csv
import gzip
import hashlib
import io
from math import ceil, floor
from xml.etree import ElementTree as ET

from PIL import Image
from pypdf import PdfReader

from build_indexes import DATA, OUT
from gap_register import table, yale_pixels

SVG='http://www.w3.org/2000/svg';ET.register_namespace('',SVG)

def draw(parent, tag, **attrs):return ET.SubElement(parent,'{'+SVG+'}'+tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})
def label(parent,x,y,text,**attrs):draw(parent,'text',x=x,y=y,**attrs).text=text

def main():
    with (OUT/'above-line-edges.csv').open() as f:edges=[r for r in csv.DictReader(f) if r['population']=='agreeing']
    picks=[]
    for q in ('13','20'):
        for similar in (True,False):
            v=[r for r in edges if r['quire']==q and (int(r['distance_class'])<=1)==similar]
            picks.append(min(v,key=lambda r:hashlib.sha256(('/'.join(['vertical-plate-v1',r['page'],r['upper_viewer_index'],r['lower_viewer_index']])).encode()).digest()))
    wanted={(r['page'],r[k]) for r in picks for k in ('upper_viewer_index','lower_viewer_index')}
    with gzip.open(DATA/'atlas/words.csv.gz','rt') as f:words={(r['ivtff_page'],r['viewer_index']):r for r in csv.DictReader(f) if (r['ivtff_page'],r['viewer_index']) in wanted}
    canvases=table(OUT/'canvases.csv','image_oid');pdf=PdfReader(DATA/'yale/ms408-facsimile.pdf')
    doc=ET.Element('{'+SVG+'}svg',{'viewBox':'0 0 820 586','width':'820','height':'586','font-family':'Arial, sans-serif','role':'img','aria-labelledby':'title desc'})
    draw(doc,'title',id='title').text='Which manuscript word is physically above another?';draw(doc,'desc',id='desc').text='Selected examples of similar and dissimilar upper and lower words. Boxes are word locators, not ink outlines.'
    draw(doc,'rect',width=820,height=586,fill='#f7f5ef');label(doc,20,30,'Words on adjacent manuscript lines',font_size=24);label(doc,20,56,'One similar and one dissimilar pair per gathering, chosen by hash within those groups.',font_size=15)
    for n,r in enumerate(picks):
        x=17+(n%2)*395;y=83+(n//2)*226;page=r['page'];records=[words[page,r[k]] for k in ('upper_viewer_index','lower_viewer_index')]
        if [a['text'] for a in records]!=[r['upper_word'],r['lower_word']] or any(a['status']!='accepted' for a in records):raise ValueError('word mismatch')
        oid=records[0]['canvas_oid'];assert records[1]['canvas_oid']==oid;c=canvases[oid]; im=Image.fromarray(yale_pixels(pdf,c));sx=im.width/int(c['width_px']);sy=im.height/int(c['height_px']);polys=[[(float(a[f'native_x{i}'])*sx,float(a[f'native_y{i}'])*sy) for i in range(4)] for a in records];points=polys[0]+polys[1];xs,ys=zip(*points)
        left=max(0,floor(min(xs))-28);top=max(0,floor(min(ys))-20);right=min(im.width,ceil(max(xs))+28);bottom=min(im.height,ceil(max(ys))+20);width,height=right-left,bottom-top;crop=im.crop((left,top,right,bottom));buf=io.BytesIO();crop.save(buf,format='PNG');uri='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode();panel=draw(doc,'a',href=f"../atlas/pages/{page}.html#word-{r['lower_viewer_index']}")
        label(panel,x,y,f"{page}   ·   lines {r['upper_locus'].split('.')[1].split(',')[0]} and {r['lower_locus'].split('.')[1].split(',')[0]}",font_size=17,font_weight='bold');v=draw(panel,'svg',x=x,y=y+9,width=370,height=153,viewBox=f'{left} {top} {width} {height}',preserveAspectRatio='xMinYMid meet');draw(v,'image',x=left,y=top,width=width,height=height,href=uri)
        for poly,color in zip(polys,('#1c6b6d','#a0401d')):draw(v,'polygon',points=' '.join(f'{a:.3f},{b:.3f}' for a,b in poly),fill='none',stroke=color,stroke_width=1.5)
        label(panel,x,y+184,f"Above: {r['upper_word']}    Below: {r['lower_word']}",font_size=15);label(panel,x,y+205,('identical' if r['distance_class']=='0' else 'one edit' if r['distance_class']=='1' else 'more than one edit'),font_size=13,fill='#4e5950')
    label(doc,20,553,'Click a pair to locate it on the page. These are examples of the selection rule, not evidence of copying.',font_size=15);label(doc,20,575,'Source: Yale University, Beinecke Rare Book and Manuscript Library, MS 408. Approximate public viewer boxes.',font_size=13)
    ET.ElementTree(doc).write(DATA/'spatial/above-line-examples.svg',encoding='utf-8',xml_declaration=True)
    print([(r['page'],r['upper_word'],r['lower_word'],r['distance_class']) for r in picks])


if __name__=='__main__':main()
