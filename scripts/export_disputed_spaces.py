"""Export coequal editorial readings on full, unpartitioned Yale word regions. No model predictions or estimated cut coordinates."""

import csv
import gzip
import json
from collections import defaultdict
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from xml.etree import ElementTree as ET

from build_indexes import DATA, EDITIONS, OUT, ROOT, plain_payload, read_edition, write_table
from compare_boundaries import boundary_positions
from gap_assets import STUDY
from gap_join import find_runs, read_runtime

CONTEXT='http://www.w3.org/ns/anno.jsonld'
DCT='http://purl.org/dc/terms/'
SVG='http://www.w3.org/2000/svg'
ET.register_namespace('',SVG)


def uid(key):return uuid5(NAMESPACE_URL,'https://collections.library.yale.edu/catalog/2002046#local-edition-comparison-v1/'+key).urn


def segment(payload,begin,end):
    """Half-open offsets in the dot-free EVA locus. Keep real internal dividers, never add endpoint dots."""
    text=plain_payload(payload)
    if text is None:raise ValueError('annotated or uncertain payload is outside this export')
    words=text.split('.'); letters=''.join(words)
    if not 0<=begin<end<=len(letters):raise ValueError('range outside locus')
    offs=set(); start=0
    for w in words[:-1]:start+=len(w);offs.add(start)
    value=''.join((('.' if begin<p and p in offs else '')+letters[p]) for p in range(begin,end))
    return value,('locus_start' if begin==0 else 'dot' if begin in offs else 'no_dot'),('locus_end' if end==len(letters) else 'dot' if end in offs else 'no_dot')


def selector(box,canvas):
    w,h=int(canvas['width_px']),int(canvas['height_px']);pts=[]
    for i in range(4):
        x,y=(box[f'native_{a}{i}'] for a in 'xy')
        if not (0<=float(x)<=w and 0<=float(y)<=h):raise ValueError('not an in-frame native location')
        pts.append(f'{x},{y}')
    svg=ET.Element(f'{{{SVG}}}svg',{'viewBox':f'0 0 {w} {h}','width':str(w),'height':str(h)})
    ET.SubElement(svg,f'{{{SVG}}}polygon',points=' '.join(pts))
    return {'type':'SpecificResource','source':canvas['canvas_url'],'selector':{'type':'SvgSelector','value':ET.tostring(svg,encoding='unicode')}}


def rows(path):
    with path.open() as f:return list(csv.DictReader(f))


def build():
    targets=[r for r in rows(OUT/'hidden-split-sites.csv') if r['kind']=='target'];off=defaultdict(set)
    for r in rows(OUT/'hidden-split-offsets.csv'):
        if r['status']=='ok':off[r['target_id']].add((r['locus'],int(r['offset'])))
    if len(targets)!=len(off):raise ValueError('target or offset missing')
    wanted={(r['page'],r['viewer_indices']) for r in targets}
    with gzip.open(DATA/'atlas/words.csv.gz','rt') as f:boxes={(r['ivtff_page'],r['viewer_index']):r for r in csv.DictReader(f) if (r['ivtff_page'],r['viewer_index']) in wanted}
    canvases={r['image_oid']:r for r in rows(OUT/'canvases.csv')}
    refs={c:read_edition(EDITIONS[c])[2] for c in ('IT','ZL')}
    with (ROOT/'sources.tsv').open() as f:sources={r['id']:r['url'] for r in csv.DictReader(f,delimiter='\t')}
    geometry_sources={r['page']:r['url'] for r in rows(STUDY/'assets.csv') if r['kind']=='boxes'}
    annotations=[];ledger=[]
    for t in sorted(targets,key=lambda r:(r['page'],int(r['viewer_indices']))):
        page,loc,ix=t['page'],t['locus'],int(t['viewer_indices']);v=read_runtime(STUDY/'boxes'/f'{page}.js'); box=boxes[page,str(ix)];canvas=canvases[t['canvas_oid']]
        if box['status']!='accepted' or box['canvas_oid']!=t['canvas_oid'] or t['reference_pct']!='':raise ValueError('expected an accepted whole box without a reference cut')
        payloads={c:refs[c][loc][2] for c in refs};letters={plain_payload(vv).replace('.','') for vv in payloads.values()}
        if len(letters)!=1:raise ValueError('editions disagree on letters')
        stream,=letters; match,=find_runs(stream,v); first,last=match
        if not first<=ix<last:raise ValueError('index outside matched line')
        begin=sum(len(word.text) for word in v[first:ix]);end=begin+len(v[ix].text)
        if stream[begin:end]!=box['text']:raise ValueError('source string and viewer region disagree')
        bounds=off[t['site_id']]
        if not all(l==loc and begin<o<end for l,o in bounds):raise ValueError('dispute not strictly inside this box')
        body=[];versions={}
        for c,raw in payloads.items():
            value,left,right=segment(raw,begin,end);versions[c]=value
            body.append({'type':'TextualBody','value':value,'format':'text/plain','label':f'{EDITIONS[c]} / {loc}',DCT+'source':{'id':sources[c.lower()]},DCT+'description':f'EVA substring; boundaries at edges of selected box: left={left}, right={right}. Source locus {loc}; 0-based half-open EVA letter interval [{begin},{end}).'})
        split_offsets=boundary_positions(versions['ZL'])-boundary_positions(versions['IT'])
        if {begin+k for k in split_offsets}!={o for _,o in bounds}:raise ValueError('exported readings changed the disputed offsets')
        geom=selector(box,canvas);ident=uid(t['site_id']); annotations.append({'id':ident,'type':'Annotation','motivation':'describing','label':f'{loc}, viewer word {ix}: disputed spacing','body':body,'target':geom,DCT+'source':{'id':geometry_sources[page]},DCT+'description':'The polygon locates the entire viewer word on the Yale canvas; no pixel position, lexical decision, or translation is assigned to any disputed boundary.'})
        ledger.append((ident,t['site_id'],page,loc,ix,t['canvas_oid'],begin,end,';'.join(str(o) for _,o in sorted(bounds)),versions['IT'],versions['ZL']))
    cid=uid('collection');pid=uid('page');doc={'@context':CONTEXT,'id':cid,'type':'AnnotationCollection','label':'Beinecke MS 408: two reported readings at disputed spaces; approximate whole-word regions, not split locations','total':len(annotations),'first':{'id':pid,'type':'AnnotationPage','partOf':cid,'startIndex':0,'items':annotations},'last':pid}
    return doc,ledger


def main():
    collection,ledger=build();out=ROOT/'contributions/disputed-spaces.jsonld';out.write_text(json.dumps(collection,ensure_ascii=False,indent=2)+'\n')
    write_table('disputed-space-export.csv',('annotation_id','site_id','page','locus','viewer_index','canvas_oid','start_EVA0','end_EVA0','ZL_only_after_letter_offsets','IT_EVA_slice','ZL_EVA_slice'),ledger)
    print(len(ledger),'whole-word polygons;',sum(len(r[-3].split(';')) for r in ledger),'disputed offsets; no image files or pixel cut predictions in export')


if __name__=='__main__':main()
