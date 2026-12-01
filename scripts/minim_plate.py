"""Make an offline example plate without consulting predictions. Each picture links to its original atlas record."""

import base64
import csv
import hashlib
from xml.etree import ElementTree as ET

from build_indexes import OUT, DATA

SVG='http://www.w3.org/2000/svg'
ET.register_namespace('',SVG)


def add(parent,tag,**attrs):return ET.SubElement(parent,'{'+SVG+'}'+tag,{k.replace('_','-'):str(v) for k,v in attrs.items()})
def text(parent,x,y,value,**attrs):add(parent,'text',x=x,y=y,**attrs).text=value


def main():
    with (OUT/'minim-tokens.csv').open() as f:rows=[r for r in csv.DictReader(f) if r['status']=='kept']
    root=ET.Element('{'+SVG+'}svg',{'viewBox':'0 0 760 571','width':'760','height':'571','font-family':'Arial, sans-serif','role':'img','aria-labelledby':'title desc'})
    add(root,'title',id='title').text='Two manuscript word comparisons, six distinct physical samples per comparison'
    add(root,'desc',id='desc').text='Four rows with three independently selected examples from distinct folded sheets within each row. Each word links to its atlas record. Crops are normalized to the same size, not scale.'
    add(root,'rect',width=760,height=571,fill='#f7f5ef');text(root,22,32,'Which differences survive on another folded sheet?',font_size=25,fill='#21392e')
    text(root,22,59,'IT and ZL agree on each label. Click a crop to see the word on the Yale photograph.',font_size=16)
    used=[]
    for i,(group,label,display) in enumerate([('herbal_A1','dain','Herbal, hand 1'),('herbal_A1','daiin','Herbal, hand 1'),('starred_B3','chedy','Starred, hand 3'),('starred_B3','daiin','Starred, hand 3')]):
        y=82+i*112;sub=sorted((r for r in rows if (r['group'],r['label'])==(group,label)),key=lambda r:hashlib.sha256(('word-plate-v1/'+r['id']).encode()).digest());taken=set()
        text(root,22,y+34,label,font_size=22,font_family='monospace');text(root,22,y+58,display,font_size=14)
        for r in sub:
            if r['sheet'] in taken:continue
            j=len(taken);taken.add(r['sheet']);x=170+j*192;link=add(root,'a',href=f"../atlas/pages/{r['page']}.html#word-{r['viewer_index']}")
            add(link,'title').text=f"{r['locus']}, {label}, viewer index {r['viewer_index']}"
            raw=(DATA/'minim/tiles'/(r['id']+'.png')).read_bytes();assert hashlib.sha256(raw).hexdigest()==r['tile_sha256']
            add(link,'image',x=x,y=y,width=152,height=76,href='data:image/png;base64,'+base64.b64encode(raw).decode());text(link,x,y+94,r['page']+'   /   '+r['sheet'],font_size=13,fill='#244d43');used.append(r['id'])
            if len(taken)==3:break
        if len(taken)!=3:raise ValueError(f'not enough distinct sheets for {group} / {label}')
    text(root,22,544,'Yale, Beinecke MS 408. Each 64 × 32 crop is enlarged; dimensions are not physical measurements.',font_size=14)
    ET.ElementTree(root).write(DATA/'minim/word-examples.svg',encoding='utf-8',xml_declaration=True)
    print(len(used),'labeled crops, selected without classifier results, each linked to its word record')


if __name__=='__main__':main()
