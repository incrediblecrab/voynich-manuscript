"""Locate the three occurrences of the viewer token okal on f82r; which ones entered the panel comparison?"""

import base64
import csv
import gzip
import io
from math import ceil, floor
from xml.etree import ElementTree as ET

from PIL import Image
from pypdf import PdfReader

from build_indexes import DATA, EDITIONS, OUT, plain_payload, read_edition
from gap_join import read_runtime
from gap_register import table
from hidden_split_select import whole_token_runs

SVG='http://www.w3.org/2000/svg';ET.register_namespace('',SVG)

def add(parent,tag,**attrs):return ET.SubElement(parent,'{'+SVG+'}'+tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})
def text(parent,x,y,value,**attrs):add(parent,'text',x=x,y=y,**attrs).text=value

def uri(im,fmt):
    out=io.BytesIO();im.save(out,format=fmt);return 'data:image/'+fmt.lower()+';base64,'+base64.b64encode(out.getvalue()).decode('ascii')

def main():
    page='f82r';label='okal';editions={c:read_edition(EDITIONS[c])[2] for c in ('IT','ZL')};it,zl=editions.values();words=read_runtime(DATA/f'gap-study/boxes/{page}.js');refs=[]
    for key in ('f82r.6,+P0','f82r.12,+P0'):
        tokens=plain_payload(it[key][2]).split('.');start,=whole_token_runs(tokens,words);index=start+tokens.index(label);status='included' if plain_payload(zl[key][2]) is not None else 'excluded';refs.append((key,index,'Paragraph: '+status))
    pair=[it[k][2] for k in ('f82r.36,@Ln','f82r.37,@Ln')];assert pair[0]==zl['f82r.36,@Ln'][2]==label;index,=whole_token_runs(pair,words);refs.append(('f82r.36,@Ln',index,'Label: included'))
    assert {ix for _,ix,_ in refs}=={i for i,w in enumerate(words) if w.text==label}
    with gzip.open(DATA/'atlas/words.csv.gz','rt') as f:matches={int(r['viewer_index']):r for r in csv.DictReader(f) if r['ivtff_page']==page and r['text']==label}
    canvases=table(OUT/'canvases.csv','image_oid');oid,={r['canvas_oid'] for r in matches.values()};c=canvases[oid];pdf=PdfReader(DATA/'yale/ms408-facsimile.pdf');im=pdf.pages[int(c['pdf_page'])-1].images[0].image.convert('RGB')
    native=(int(c['width_px']),int(c['height_px']));corpus_row=next(r for r in csv.DictReader((OUT/'label-occurrences.csv').open()) if (r['query_page'],r['label'],r['edition'])==(page,label,'IT'));assert int(corpus_row['own_prose_count'])==1
    doc=ET.Element('{'+SVG+'}svg',{'viewBox':'0 0 920 630','width':'920','height':'630','font-family':'Arial, sans-serif','role':'img','aria-labelledby':'title desc'});add(doc,'title',id='title').text='One spelling in two kinds of writing on f82r';add(doc,'desc',id='desc').text='Yale scan showing a repeated okal inscription in paragraphs and below the running text in the bathing illustration.';add(doc,'rect',width=920,height=630,fill='#f7f5ef')
    text(doc,18,31,'Where does okal recur on folio 82r?',font_size=25,fill='#21392e');text(doc,18,58,'The viewer records three instances. Only one paragraph occurrence passed the two-edition line filter.',font_size=16)
    x,y=18,78;fac=min(440/im.width,490/im.height);small=im.copy();small.thumbnail((int(im.width*fac),int(im.height*fac)));add(doc,'image',x=x,y=y,width=im.width*fac,height=im.height*fac,href=uri(small,'JPEG'))
    for i,(key,ix,role) in enumerate(refs):
        r=matches[ix];assert r['status']=='accepted';p=[(float(r[f'native_x{k}'])*im.width/native[0],float(r[f'native_y{k}'])*im.height/native[1]) for k in range(4)];color=['#00635d','#8a6030','#8c3424'][i];link=add(doc,'a',href=f'../atlas/pages/f82r.html#word-{ix}');add(link,'title').text=f'{key}: {role}; viewer index {ix}'
        add(link,'polygon',points=' '.join(f'{x+a*fac:.3f},{y+b*fac:.3f}' for a,b in p),fill='none',stroke=color,stroke_width=2)
        xs,ys=zip(*p);box=(max(0,floor(min(xs))-95),max(0,floor(min(ys))-40),min(im.width,ceil(max(xs))+95),min(im.height,ceil(max(ys))+40));xo,yo=448,101+i*154
        text(link,xo,yo,role+'   /   '+key,font_size=17,font_weight='bold',fill=color);w,h=box[2]-box[0],box[3]-box[1];thumb=im.crop(box);v=add(link,'svg',x=xo,y=yo+8,width=430,height=111,viewBox=f'{box[0]} {box[1]} {w} {h}',preserveAspectRatio='xMinYMid meet');add(v,'image',x=box[0],y=box[1],width=w,height=h,href=uri(thumb,'PNG'));add(v,'polygon',points=' '.join(f'{a:.3f},{b:.3f}' for a,b in p),fill='none',stroke=color,stroke_width=2)
    text(doc,18,594,'A repeated spelling is not an identification of a figure, ingredient, or action. Click a detail to open its atlas record.',font_size=15);text(doc,18,616,f'Yale University, Beinecke Rare Book and Manuscript Library, MS 408, f82r. Image {oid}.',font_size=14)
    ET.ElementTree(doc).write(DATA/'spatial/f82r-label-recurrence.svg',encoding='utf-8',xml_declaration=True);print(refs)


if __name__=='__main__':main()
