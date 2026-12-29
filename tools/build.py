"""Build the reader's browser map and the self-contained portable HTML.

Requires only Python 3.10+ and the repository. The compressed layers are stored
once, in small groups; the web app only reads groups visible in the viewport.
Run --unpack-to work/tiles for editable layers. Use --pack-from work/tiles to
apply changes. A layer regenerated under data/mobile/ takes precedence over a
fallback input supplied to --pack-from. Metadata remains in data/mobile/.
"""
from base64 import a85encode,b64encode,b64decode
from pathlib import Path
from hashlib import sha256
from itertools import groupby
from contextlib import contextmanager
from uuid import uuid4
from math import floor
import argparse,json,re,zlib

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'src'
DATA=ROOT/'data'
MOBILE=DATA/'mobile'
PACKS=DATA/'packs'
INDEX=DATA/'pack-index.json'
EMBED={'world_0_0','water_0_0'}
SITE='https://ekko82.github.io/aztec-immortal-map/'
def jread(path):
    return json.loads(path.read_bytes())
def text(path):
    return path.read_text(encoding='utf-8-sig')
def compact(data):
    return json.dumps(data,separators=(',',':'),ensure_ascii=False)
def travel_block(block):
    # A fixed-width Ascii85 group is four bytes in five ASCII characters.
    # 'v' is outside the digit range !..u. Script text must never contain '<'.
    text = a85encode(block).replace(b'z', b'!!!!!').replace(b'<', b'v')
    return '~' + text.decode('ascii')


def payload(obj):
    raw=compact(obj).encode()
    enc=zlib.compressobj(9,zlib.DEFLATED,-15)
    return b64encode(len(raw).to_bytes(4,'little')+enc.compress(raw)+enc.flush()).decode()
def records():
    for name in jread(MOBILE/'scales.json'):
        for r in jread(MOBILE/name/'index.json'):
            code='_'.join(map(str,r[:-2]))
            z=r[2] if name=='river' and len(r)==5 else 0
            half=1 if z==8 else .5 if z==10 else 2.5
            yield name,code,r[0]+half,r[1]+half,z
    for x,y,d,*_ in jread(MOBILE/'mesh/index.json'):
        yield 'mesh',f'{x:g}_{y:g}_{d:g}',x+d/2,y+d/2,0 if d>=2.5 else 1 if d>=1 else 2 if d>=.5 else 3
    for x,y,n,*_ in jread(MOBILE/'ocean/index.json'):
        yield 'ocean',f'{x}_{y}_{n}',(x+.5)*11.25-180,180-(y+.5)*11.25,n
    for i,_,_,x,y,w,h,*_ in jread(MOBILE/'basin/index.json'):
        yield 'basin',str(i),(x+w)/2,(y+h)/2,0
    for lake in jread(DATA/'great-lakes.json')['lakes']:
        yield 'survey',str(lake['id']),lake['w'],lake['s'],lake['id']

def order(row):
    name,k,x,y,z=row
    # Sort nearby tiles together. Separate levels so a low zoom view never
    # requests fine valley relief. Group the opening region independently.
    base=(name,z)
    if name=='mesh' and z>=1 and 113<=x<121 and 32<=y<39:
        # Keep independently updated relief out of other regions' cached packs.
        return (*base,2,floor(x/3),floor(y/3),y,x)
    if name in ('mesh','river','coast','basin'):
        if -106<=x< -95 and 14<=y<25:
            return (*base,0,floor((x+100)/3),floor((y-19)/3),y,x)
    size=4 if name=='mesh' and z>=2 else 10 if name!='ocean' else 23
    return (*base,1,floor(x/size),floor(y/size),y,x)

def opening():
    # A direct link to a distant port doesn't need Mexico's detailed relief.
    # Keep only the small shoreline, lake and overview water blocks inline.
    keys=set(jread(DATA/'initial-keys.json'))
    inline={k for k in keys if k.startswith(('coast_','basin_')) or
            (k.startswith('ocean_') and k.endswith('_32'))}
    return inline,keys-inline

def chunks(entries,limit):
    batch=[]
    size=0
    for key,b in entries:
        if size>36000 and size+len(b)>limit:
            yield batch
            batch=[]
            size=0
        batch.append((key,b))
        size+=len(b)
    if batch:yield batch

def pack(fromdir):
    PACKS.mkdir(exist_ok=True)
    manifest={}
    _,deferred=opening()
    first={}
    surveys={str(l['id']):b64decode(l['grid']) for l in jread(DATA/'great-lakes.json')['lakes']}
    def read(group):
        for name,k,*_ in group:
            path=MOBILE/name/(k+'.bin')
            if not path.is_file():path=fromdir/name/(k+'.bin')
            yield name+'_'+k,surveys[k] if name=='survey' else path.read_bytes()
    def write(parts):
        if not parts:return
        body=b''.join(b for _,b in parts)
        name=parts[0][0].split('_')[0]+'-'+sha256(body).hexdigest()[:16]
        if name in manifest:
            name+='-'+str(len(manifest))
        path=PACKS/(name+'.bin')
        if not path.exists():path.write_bytes(body)
        manifest[name]=[(key,len(b)) for key,b in parts]
    for (name,level,_),group in groupby(sorted(records(),key=order),lambda row:order(row)[:3]):
        # Split after choosing boundaries to preserve the URLs of unrelated
        # packs already cached by readers.
        limit=115000 if name in ('river','basin','coast','ocean') else 203000
        for parts in chunks(read(group),limit):
            rest=[]
            for key,b in parts:
                if key in deferred:first.setdefault((name,level),[]).append((key,b))
                else:rest.append((key,b))
            write(rest)
    for entries in first.values():
        for parts in chunks(entries,235000):write(parts)
    INDEX.write_text(compact(manifest)+'\n',encoding='utf8',newline='\n')
    print(len(manifest),'asset groups. Retired files, if any, can be removed after review.')
    for p in PACKS.glob('*.bin'):
        if p.stem not in manifest:print('Unreferenced',p.name)

def assets(index):
    for name,parts in index.items():
        b=(PACKS/(name+'.bin')).read_bytes()
        if not name.split('-')[1]==sha256(b).hexdigest()[:16]:raise ValueError(name)
        offset=0
        for key,size in parts:
            yield key,b[offset:offset+size]
            offset+=size
        if offset!=len(b):raise ValueError('Bad length in '+name)
def unpack(dest):
    for key,b in assets(jread(INDEX)):
        layer,k=key.split('_',1)
        folder=dest/layer
        folder.mkdir(parents=True,exist_ok=True)
        (folder/(k+'.bin')).write_bytes(b)
def metadata():
    from huanghuai import river_variants
    data=jread(DATA/'story.json')
    data['gazetteer']=jread(DATA/'gazetteer.json')
    data['mentions']=jread(DATA/'mentions.json')
    data['reading']=jread(DATA/'reading.json')
    data['chronology']=jread(DATA/'chronology.json')
    data['huang']=jread(DATA/'huanghuai.json')
    data['figures']=jread(DATA/'author-views.json')
    data['countyRoads']=jread(DATA/'county-roads.json')
    traces=jread(DATA/'kingdom-paths.json')
    for road in jread(DATA/'kingdom-roads.json'):
        data['countyRoads'].append({**road, 'path':traces.pop(road['id'])})
    if traces:raise ValueError('Unexpected road geometry')
    data['modernReaches']=river_variants(jread(INDEX), assets, data['huang'])
    data['runoff']=jread(DATA/'karst-runoff.json')
    data['landmarks']=jread(DATA/'landmarks.json')
    data['downstream']=jread(DATA/'downstream.json')
    data['territories']=jread(DATA/'territories.json')
    nav=jread(DATA/'navigation.json')
    for i,path in (nav['sea']|nav['roads']).items():data['routes'][int(i)]['path']=path
    data['dikes']=nav['dikes']
    for key,name in [('guides','guides'),('valley','valley'),('riverExtents','river-extents'),('modern','modern')]:
        data[key]=jread(DATA/(name+'.json'))
    data['license']=text(ROOT/'licenses/GSHHG-license.txt')
    data['scales']=jread(MOBILE/'scales.json')
    # The trailing byte length belongs to the packer. File requests use
    # the group manifest, and the portable reader uses embedded blocks.
    data['mesh']=[r[:-1] for r in jread(MOBILE/'mesh/index.json')]
    data['tiles']=[];data['dem']=[]
    data['ocean']=[r[:-1] for r in jread(MOBILE/'ocean/index.json')]
    data['basins']=[r[:-1] for r in jread(MOBILE/'basin/index.json')]
    data['lakes']=[{k:v for k,v in lake.items() if k!='grid'} for lake in jread(DATA/'great-lakes.json')['lakes']]
    data['channels']=jread(DATA/'great-lakes-channels.json')
    detail={tuple(row[:3]):row[3] for row in jread(DATA/'terrain-detail.json')['patches']}
    data['detail']=[detail.pop(tuple(r[:3]),0) for r in data['mesh']]
    if detail:raise ValueError('Terrain source with no mesh')
    # The river keys are already present in riverExtents. Only the coast
    # grid needs a separate lookup of populated cells.
    data['vector']={'coast':['_'.join(map(str,row[:-2])) for row in jread(MOBILE/'coast/index.json')]}
    return data

def pack_guides(data):
    """Delta-code five-decimal route vertices without changing a coordinate.

    data/navigation.json contains control points. Only the finished lines
    are used by the reader. Keep the editable originals outside the bundle.
    """
    guides=data['guides']
    if len(data['routes'])!=len(guides['routes']):raise ValueError('Regenerate guides')
    paths=[p for r in guides['routes'] for p in r['path']]
    paths.extend(guides['roads'])
    paths.extend(r['path'] for r in data['countyRoads'])
    paths.extend(p for r in guides['aux'] for p in r['p'])
    for path in paths:
        deltas=[]
        x=y=0
        for lon,lat in path:
            a,b=round(lon*100000),round(lat*100000)
            if a/100000!=lon or b/100000!=lat:raise ValueError('Unexpected route precision')
            deltas.extend((a-x,b-y))
            x,y=a,b
        path[:]=deltas
    for route in data['routes']:route.pop('path',None)
    # River geometry has its own integer grid (1/10,000 degree). Only
    # store differences here, without rounding the original bank crossings.
    for reach in data['downstream'].values():
        path=reach['coords']
        reach['coords']=[v for (x,y),(a,b) in zip([(0,0)]+path,path) for v in (a-x,b-y)]

def split_water(raw):
    # The editable packet keeps its stable ring order for the geography tools.
    # The browser needs modern shores only when comparing the two periods.
    from vectors import decode, encode
    west,modern,east=[],[],[]
    for mode,points in decode(raw):
        if mode in (2,4):
            modern.append((mode,points))
            continue
        # Keep an entire lake, including all its islands, on one side.
        # No water ring in this edition crosses Greenwich.
        lo,hi=min(points)[0],max(points)[0]
        if lo<0<hi:raise ValueError('Choose a split outside this water body')
        (east if lo>=0 else west).append((mode,points))
    return encode(west),encode(modern),encode(east)


def index_columns(rows, scales):
    """Store consecutive grid offsets as small exact integers."""
    out=[]
    for values, scale in zip(zip(*rows,strict=True), scales, strict=True):
        if not scale:
            out.append(list(values))
            continue
        column=[]
        last=0
        for v in values:
            value=round(v*scale)
            if value/scale!=v:raise ValueError(f'Grid precision too low for {v}')
            column.append(value-last)
            last=value
        out.append(column)
    return out


def address_keys(data):
    # Both arrays are already decoded when the web loader starts.
    # Refer to their positions rather than storing thousands of names twice.
    keys=['mesh_'+'_'.join(f'{x:g}' for x in row[:3]) for row in data['mesh']]
    keys.extend('river_'+k for k in data['riverExtents'])
    return {key:i for i,key in enumerate(keys)}


def pack_manifest(groups,keys):
    packed={}
    for group,parts in groups.items():
        ids=[]
        previous=0
        for k,n in parts:
            if k in keys:
                k,previous=keys[k]-previous,keys[k]
            ids.append([k,n])
        packed[group]=ids
    return payload(packed)


def pack_indexes(data):
    # Reuse the stable place and dictionary order instead of storing over a
    # thousand duplicate string keys. The browser restores the same mapping.
    keys=[str(p['index']) for p in data['P']]+[t['id'] for t in data['gazetteer']]
    mentions=data['mentions']
    if mentions.keys()-set(keys):raise ValueError('Orphan chapter mention')
    data['mentions']=[mentions.get(k,'') for k in keys]
    # Eighth-degree mesh boundaries and 1e-4 degree river bounds
    # already use these grids in the source; no vertices are resampled.
    data['mesh']=index_columns(data['mesh'],(8,8,8,None,None,None,None))
    bounds=[[*map(int,k.split('_')),*box] for k,box in data['riverExtents'].items()]
    data['riverExtents']=index_columns(bounds,(1,1,1,10000,10000,10000,10000))


def reader_sections(data):
    """Front-load the searchable fields without adding a second catalogue."""
    groups = {
        'P': ('t', 'v', 'n', 'aliases', 'basis', 'group'),
        'gazetteer': ('name', 'region', 'chapters', 'aliases', 'type', 'id', 'unlocated', 'encounters'),
        'landmarks': ('name', 'en', 'aliases', 'group', 'id', 'type'),
    }
    names,notes,rest = {},{},dict(data)
    for key,fields in groups.items():
        names[key],notes[key],rest[key] = [],[],[]
        for item in data[key]:
            tail = item.copy()
            face = {k:tail.pop(k) for k in fields if k in tail}
            body = {k:tail.pop(k) for k in ('info','note') if k in tail}
            assert {**face,**body,**tail} == item
            names[key].append(face)
            notes[key].append(body)
            rest[key].append(tail)
    names['mentions'] = rest.pop('mentions')
    notes['clues'] = rest.pop('clues')
    rest['reading'] = dict(rest['reading'])
    names['forms'] = rest['reading'].pop('aliases')
    for key in ('scenes', 'partFocus'):
        notes[key] = rest['reading'].pop(key)
    # Keep each repeated chapter's own heading, in reading order.
    names['parts'] = {k:[t for t,refs in pair] for k,pair in data['reading']['parts'].items()}
    return {key:payload(obj) for key,obj in [('lookups',names),('briefs',notes),('data',rest)]}


@contextmanager
def write_page(path):
    # A reader can open the previous file while the next one is being built.
    # Close the complete page before swapping it in, including on Windows.
    # Create the file in the destination folder. A private temporary
    # directory can give the moved page owner-only permissions on Windows.
    staged=path.with_name('.'+path.name+'.'+uuid4().hex+'.tmp')
    stream=staged.open('x',encoding='utf8',newline='\n')
    try:
        with stream:
            yield stream
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def build():
    data=metadata()
    # Keep the exact fit of every itinerary even when only the stations
    # have arrived. World copies are chosen relative to the first vertex.
    for route in data['guides']['routes']:
        line=[p for leg in route['path'] for p in leg]
        if not line:continue
        start=line[0][0]
        def west(p):
            return p[0]+360*floor((start-p[0])/360+.5)
        route['extent']=[line[0],min(line,key=west),max(line,key=west),
                         min(line,key=lambda p:p[1]),max(line,key=lambda p:p[1])]
    pack_guides(data)
    tracks=b64decode(payload([r.pop('path') for r in data['guides']['routes']]))
    cities=b64decode(payload(data.pop('modern')))
    index=jread(INDEX)
    expected={name+'_'+k for name,k,*_ in records()}
    keys=[key for parts in index.values() for key,_ in parts]
    if set(keys)!=expected or len(keys)!=len(expected):raise ValueError('Repack the updated layers first')
    vendor=SRC/'vendor'
    js='/* Original atlas code only. Third-party material retains its own terms.\n'+text(ROOT/'LICENSE')+'\n*/\n'
    js+='/* tiny-inflate 1.0.3\n'+text(vendor/'tiny-inflate.LICENSE')+'*/\n'
    js+='const atlasInflate=(()=>{\n'+text(vendor/'tiny-inflate.js').replace('module.exports = tinf_uncompress;','return tinf_uncompress;')+'\n})();\n'
    own='\n'.join(text(SRC/(name+'.js')) for name in ['core','packs','mesh','depth','geo','labels','icons','credits','reader','names','ui','landmarks','territories','huanghuai','roads','chapters','author','share','interaction'])
    chapter_number=text(SRC/'chapter-number.js').rstrip()
    name_keys=text(SRC/'name-key.js').rstrip()
    horse_scenes=text(SRC/'horse-scenes.js').rstrip()
    own=own.replace('// @chapter-number',chapter_number).replace('// @name-keys',name_keys)
    own=own.replace('// @horse-scenes',horse_scenes)
    # Compact only our single-line source. Keep the licenses, vendor files,
    # inline site markers, and the line breaks used by JavaScript intact.
    lines=own.splitlines()
    if not any(('`' in line or line.endswith('\\')) and
               not line.lstrip().startswith('//') for line in lines):
        own='\n'.join(line.lstrip() for line in lines
                      if line.strip() and not line.lstrip().startswith('//'))
    codec=js+text(SRC/'directory.js')
    js+=own
    assert '</script' not in js.lower()
    counts=f"{len(data['P'])} 处地点　{len(data['routes'])} 条路线　{sum(len(r['pts']) for r in data['routes'])} 站"
    title='阿兹特克的永生者 · 交互式历史地图'
    desc='跟着挥剑斩云梦的小说，从特斯科科湖、钦聪灿到玛雅和北太平洋。按章节查地名，沿剧情路线逐站阅读。'
    head=('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
          '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
          '<meta name="theme-color" content="#e8f1e1"><meta name="referrer" content="no-referrer">'
          '<meta name="description" content="'+desc+'"><meta property="og:title" content="'+title+'">'
          '<meta property="og:description" content="'+desc+'"><meta property="og:image" content="'+SITE+'docs/preview.png">'
          '<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 32 32\'%3E%3Cpath fill=\'%23cb3931\' d=\'M16 31S4 18 4 12a12 12 0 1 1 24 0C28 18 16 31 16 31\'/%3E%3Ccircle fill=\'white\' cx=\'16\' cy=\'12\' r=\'5\'/%3E%3C/svg%3E">'
          '<title>'+title+'</title><style>'+text(SRC/'style.css')+'</style></head><body>\n')
    splash=text(SRC/'preview.html').replace('{{counts}}',counts).replace('{{version}}',str(data['version']))
    # Keep the station text available while the larger vector data is in
    # transit. The same inert data accompanies a saved portable copy.
    journeys=[]
    for r in data['routes']:
        stops=[[data['P'][n]['t'],*e] for n,e in zip(r['pts'],r.pop('episodes'),strict=True)]
        journeys.append([r['title'],stops,r.get('turn')])
    cards='<script type="application/json" id="journeys">'+compact(journeys).replace('<','\\u003c')+'</script>'
    common=head+splash+'\n<template id="shell">'+text(SRC/'shell.html')+cards+'</template>\n'
    keys=address_keys(data)
    pack_indexes(data)
    encoded=payload(data)
    common+='<script type="application/x-atlas-deflate" id="data">'+encoded+'</script>\n'
    common+='<script type="application/json" id="state">null</script>\n'
    tail='<script id="logic">(()=>{\n"use strict";\n'+js+'\n})();</script>\n</body></html>'
    # Only the website needs a preloaded first viewport. A portable copy
    # already addresses every data block locally, without a website cache.
    initial,deferred=opening()
    local_tail=''.join(line for line in tail.splitlines(keepends=True) if not line.rstrip().endswith('// @site'))
    local_tail=re.sub(r'/\*@site\*/.*?/\*@end\*/','',local_tail)
    # The website may read just the visible interval of a packed file.
    # The portable edition decodes individual inline blocks.
    web_js=text(SRC/'ranges.js')+'\n'+own.replace('/*@site*/','').replace('/*@end*/','')
    web=ROOT/'index.html'
    offline=ROOT/'dist/aztec-immortal-map.html'
    offline.parent.mkdir(exist_ok=True)
    with write_page(web) as wp,write_page(offline) as op:
        remote={group:parts for group,parts in index.items() if parts[0][0] not in EMBED}
        blocks=dict(assets(index))
        blocks['water_0_0'],today,east=split_water(blocks['water_0_0'])
        extras={'water_1_0':today,'water_2_0':east,'tracks_0_0':tracks,'cities_0_0':cities}
        for key,block in extras.items():
            overlay='overlays/'+key.split('_')[0]+'-'+sha256(block).hexdigest()[:16]
            file=DATA/(overlay+'.bin')
            file.parent.mkdir(exist_ok=True)
            if not file.exists() or file.read_bytes()!=block:file.write_bytes(block)
            remote[overlay]=[(key,len(block))]
        manifest=pack_manifest(remote,keys)
        # Stream the first chapter cards before the much larger base map.
        # The portable HTML and its no-script file preview stay unchanged.
        sections=reader_sections(data)
        total=sum(map(len,sections.values()))+len(manifest)+sum(1+(5*len(blocks[k])+3)//4 for k in EMBED)
        pos,r=next((i,r) for i,r in enumerate(data['routes']) if r.get('series')=='黑狼东征玛雅')
        entry=(text(SRC/'entry.html').replace('// @chapter-number',chapter_number)
               .replace('{{total}}',str(total)).replace('{{version}}',str(data['version']))
               .replace('{{counts}}',counts).replace('{{number}}',str(pos+1)))
        op.write(common)
        # Start station search before downloading the name index and prose.
        entry=entry.replace('// @locations',text(SRC/'entry-places.js')).replace('// @name-keys',name_keys)
        entry=entry.replace('// @horse-scenes',horse_scenes)
        prefix=common.split('<script type="application/x-atlas-deflate" id="data">',1)[0]
        # Keep the hosted counter outside the saved map and its logic script.
        usage=text(SRC/'visits.js')
        assert '</script' not in usage.lower()
        wp.write(prefix+'<script id="atlas-codec">'+codec+'</script>\n'+entry)
        wp.write('<script id="site-usage">'+usage+'</script>\n')
        for key,content in sections.items():
            wp.write('<script type="application/x-atlas-deflate" id="'+key+'">'+content+'</script>\n')
            if key!='data':
                wp.write('<script>document.getElementById("reader-start").receive("'+key+'")</script>\n')
        wp.write('<script type="application/json" id="state">null</script>\n')
        wp.write('<script type="application/x-atlas-deflate" id="packs">'+manifest+'</script>\n')
        if not (initial|deferred).issubset(expected):raise ValueError('Missing opening tiles')
        wp.write('<script type="application/json" id="initial">'+compact(sorted(initial))+'</script>\n')
        batches=[[],[]]
        # Keep the portable HTML byte-for-byte stable across web regrouping.
        for name,key,*_ in sorted(records(),key=order):
            k=name+'_'+key
            b=blocks.pop(k)
            # Share the same inert text format for the overview and every offline tile.
            line='<script type="text/x-map" id="'+k+'">'+travel_block(b)+'</script>\n'
            op.write(line)
            if k in EMBED:wp.write(line)
            elif k in initial:
                stage=1 if k.startswith('ocean_') else 0
                batches[stage].append('<script type="application/x-atlas-first" id="first_'+k+'">'+b64encode(b).decode()+'</script>\n')
        for key,block in extras.items():
            op.write('<script type="text/x-map" id="'+key+'">'+travel_block(block)+'</script>\n')
        wp.write(tail.replace(js,web_js,1).removesuffix('</body></html>'))
        print('Viewer available after',wp.tell(),'HTML bytes')
        for batch in batches:
            wp.writelines(batch)
            wp.write('<script>document.dispatchEvent(new Event("atlas-tiles"))</script>\n')
        wp.write('</body></html>');op.write(local_tail)
    print(counts,len(keys),'blocks')
    for p in (web,offline):print(p.name,p.stat().st_size,'bytes')
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    action=cli.add_mutually_exclusive_group()
    action.add_argument('--pack-from',type=Path)
    action.add_argument('--unpack-to',type=Path)
    args=cli.parse_args()
    if args.unpack_to:unpack(args.unpack_to)
    else:
        if args.pack_from:pack(args.pack_from)
        build()
