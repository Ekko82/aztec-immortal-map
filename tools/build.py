"""Build the reader's browser map and the self-contained portable HTML.

Requires only Python 3.10+ and the repository. The compressed layers are stored
once in small groups. Visible data loads first, then nearby zoom levels.
Run --unpack-to work/tiles for editable layers. Use --pack-from work/tiles to
apply changes. A layer regenerated under data/mobile/ takes precedence over a
fallback input supplied to --pack-from. Metadata remains in data/mobile/.
"""
from base64 import a85encode,b64encode,b64decode
from pathlib import Path
from hashlib import sha256
from itertools import groupby
import portable_tiles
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
EMBED={'water_0_0'}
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
def ground_rims(spec,mesh):
    # terrain_detail.Sources.patch supplies full ground classes only on
    # sheets starting at 48 N or above. On other detail sheets the optional
    # byte stream exists solely for ties to a previously surveyed neighbour.
    blocks=spec.get('legacyRims',{})
    cover=spec.get('edgeCover',{})
    out={}
    for x,y,s,n,*_ in mesh:
        if y>=48:continue
        k=f'{x:g}_{y:g}_{s:g}'
        if k not in blocks and k not in cover:continue
        sides=0
        for edge,(_,land) in cover.get(k,{}).items():
            if land and any(land):
                sides|={'north':1,'south':2,'west':4,'east':8}[edge]
        if sides:out[k]=sides
        for j,i,_,_,c in blocks.get(k,()):
            if not c:continue
            # A single coloured corner is not an observed face.
            if 0<i<n:sides|=1 if j==0 else 2
            if 0<j<n:sides|=4 if i==0 else 8
            out[k]=sides
    return out

def metadata():
    from huanghuai import river_variants
    data=jread(DATA/'story.json')
    data['gazetteer']=jread(DATA/'gazetteer.json')
    data['history']=jread(DATA/'history.json')
    # Group related entries within the same Deflate window. The sort is
    # stable within each region and doesn't change place or reference IDs.
    cards=data['history']['cards']
    data['history']['cards']=dict(sorted(cards.items(),key=lambda item:item[1]['region']))
    data['beijing']=jread(DATA/'beijing.json')
    data['cityWater']=jread(DATA/'city-water.json')
    data['syllables']=jread(DATA/'readings.json')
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
    data['riverVisibility']=jread(DATA/'river-visibility.json')
    data['plateau']=jread(DATA/'plateau.json')
    data['plateauHeads']=jread(DATA/'plateau-heads.json')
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
    data['outline']=outline()
    # The trailing byte length belongs to the packer. File requests use
    # the group manifest, and the portable reader uses embedded blocks.
    data['mesh']=[r[:-1] for r in jread(MOBILE/'mesh/index.json')]
    data['tiles']=[];data['dem']=[]
    data['ocean']=[r[:-1] for r in jread(MOBILE/'ocean/index.json')]
    data['basins']=[r[:-1] for r in jread(MOBILE/'basin/index.json')]
    data['lakes']=[{k:v for k,v in lake.items() if k!='grid'} for lake in jread(DATA/'great-lakes.json')['lakes']]
    data['channels']=jread(DATA/'great-lakes-channels.json')
    terrain=jread(DATA/'terrain-detail.json')
    data['groundRims']=ground_rims(terrain,data['mesh'])
    detail={tuple(row[:3]):row[3] for row in terrain['patches']}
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
    from vectors import SCALES
    west,modern,east,north=[],[],[],[]
    for mode,points in decode(raw):
        if mode in (2,4):
            modern.append((mode,points))
            continue
        # Keep an entire lake, including all its islands, on one side.
        # No water ring in this edition crosses Greenwich.
        lo,hi=min(points)[0],max(points)[0]
        if lo<0<hi:raise ValueError('Choose a split outside this water body')
        if lo>=0:
            east.append((mode,points))
            continue
        # A latitude band with no shoreline avoids splitting any lake or hole.
        low,high=min(y for x,y in points),max(y for x,y in points)
        border=33*SCALES['water']
        if low<=border<=high:raise ValueError('Lake on the western water boundary')
        (north if low>border else west).append((mode,points))
    return encode(west),encode(modern),encode(east),encode(north)


def outline():
    """A coarse loading mask only. Depth queries wait for the actual coastline."""
    from vectors import decode, encode, SCALES
    name,parts=next((k,t) for k,t in jread(INDEX).items() if k.startswith('world-'))
    (_,raw),=assets({name:parts})
    # Keep the endpoints at the antimeridian, and only thin the interior of a run.
    step=SCALES['world']//3
    simplified=[]
    for tag,points in decode(raw):
        line=[points[0]]
        for x,y in points[1:-1]:
            a,b=line[-1]
            if abs(x-a)>=step or abs(y-b)>=step or abs(x)==180*SCALES['world']:
                line.append((x,y))
        if len(line)>=3:simplified.append((tag,line+[points[-1]]))
    return b64encode(encode(simplified)).decode()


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
    # A 1/200 degree index fits the existing 1/8 and 2/25 degree tiles.
    # The 1e-4 degree river bounds use their original units too.
    data['mesh']=index_columns(data['mesh'],(200,200,200,None,None,None,None))
    bounds=[[*map(int,k.split('_')),*box] for k,box in data['riverExtents'].items()]
    data['riverExtents']=index_columns(bounds,(1,1,1,10000,10000,10000,10000))


def reader_sections(data):
    """Front-load the searchable fields without adding a second catalogue."""
    groups = {
        'P': ('t', 'v', 'n', 'aliases', 'basis', 'group', 'seat', 'label', 'periodLabel', 'storySpelling', 'historic', 'period', 'referenceChapter'),
        'gazetteer': ('name', 'region', 'chapters', 'aliases', 'type', 'id', 'unlocated', 'encounters', 'prefer', 'legs', 'site', 'views', 'mapGuide'),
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
    names['syllables'] = rest.pop('syllables')
    for key in ('scenes', 'partFocus'):
        notes[key] = rest['reading'].pop(key)
    # Keep each repeated chapter's own heading, in reading order.
    names['parts'] = {k:[t for t,refs in pair] for k,pair in data['reading']['parts'].items()}
    return {key:payload(obj) for key,obj in [('lookups',names),('briefs',notes),('data',rest)]}


@contextmanager
def write_page(path, portable=False):
    # A reader can open the previous file while the next one is being built.
    # Close the complete page before swapping it in, including on Windows.
    # Create the file in the destination folder. A private temporary
    # directory can give the moved page owner-only permissions on Windows.
    staged=path.with_name('.'+path.name+'.'+uuid4().hex+'.tmp')
    stream=staged.open('x',encoding='utf-16-le' if portable else 'utf8',newline='\n')
    try:
        with stream:
            if portable:stream.write('\ufeff')
            yield stream
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def in_core(row):
    """Keep full detail in central Mexico. Retain every overview elsewhere."""
    x,y,span=row[:3]
    return span>1 or (x < -97 and x+span > -103 and y < 22 and y+span > 18)


def lite_keys(mesh,places):
    """Keep the Mexico insets and at least a regional surface at every stop."""
    grid={tuple(r[:3]):r[3] for r in mesh}
    keep={k for k in grid if in_core(k)}
    # Keep a mid-scale surface around the Pacific approaches and the
    # highland towns. The 109 m close-ups stay in the full map.
    # Include the 1-degree parent surface so the edge of a regional inset
    # blends into 869 m terrain instead of jumping straight to 2.17 km.
    keep.update((x,y,s) for x,y,s in grid if s==1 and -99<=x<-89 and 13<=y<18)
    keep.update((x,y,s) for x,y,s in grid if s==.5 and (
        -97<=x<-96 and 16<=y<17.5 or -96<=x<-92 and 15<=y<17.5 or
        -92<=x<-90 and 14<=y<16 or -90<=x<-89 and 14.5<=y<15.5))
    # At the author's river stops keep a 217 m neighbourhood plus its
    # one-degree parent. These are compressed assets, not extra live canvases.
    stops={262,872,873,263,896,248,264,244,243,219,385,874}
    for p in places:
        if p['index'] not in stops:
            continue
        u,v=p['co']
        for s,d in ((1,.55),(.5,.24)):
            for a in range(floor((u-d)/s),floor((u+d)/s)+1):
                for b in range(floor((v-d)/s),floor((v+d)/s)+1):
                    k=(a*s,b*s,s)
                    if k in grid:
                        keep.add(k)
    for place in places:
        u,v=place['co']
        def cell(s):
            return floor(u/s+1e-10)*s,floor(v/s+1e-10)*s,s
        # A few islands have only the global grid. At the Amazon mouth
        # the small DEM is the only surface. Keep the most economical
        # local layer and its neighbours so the edges can blend normally.
        if any(k in keep and k[2]/grid[k]<=2.5/128 for k in map(cell,(10,5,2.5,1.25))):
            continue
        for s in (1,.5,.25):
            x,y,_=cell(s)
            if (x,y,s) in grid:
                keep.update((i,j,s) for i in (x-s,x,x+s) for j in (y-s,y,y+s)
                            if (i,j,s) in grid)
                break
    return keep


def compact_relief(data):
    # Keep the source metadata and available resolution in sync.
    keep=lite_keys(data['mesh'],data['P'])
    pairs=[(r,m) for r,m in zip(data['mesh'],data['detail'],strict=True) if tuple(r[:3]) in keep]
    return {**data,'coreOnly':True,'mesh':[r for r,m in pairs],'detail':[m for r,m in pairs]}


def write_portable(path,header,encoded,tail,blocks,extras,order_keys):
    with write_page(path,portable=True) as stream:
        stream.write(header.replace('<meta charset="utf-8">','').replace(encoded,portable_tiles.encode(b64decode(encoded))))
        ordered=((k,blocks[k]) for k in order_keys)
        for pages in chunks(ordered,210000):
            stream.write(portable_tiles.group(pages))
        stream.write(portable_tiles.group(extras.items()))
        stream.write(tail)


def ming_index():
    """Keep the name list and regional anchors searchable before loading notes."""
    doc=jread(DATA/'ming.json')
    lines={}
    pins={}
    linked={}
    for k,r in doc['entries'].items():
        name,kind=r['name'],r['kind']
        aliases=[r.get('alias',''),r.get('now',''),r.get('early','') if r.get('early')!='尚未复置' else '']
        dates=' '.join(dict.fromkeys(era+year for era,year,*_ in r.get('events',[])))
        fields=[name,r['area'],r['unit'],kind,' '.join(a for a in aliases if a),r.get('year',''),dates]
        while not fields[-1]:fields.pop()
        lines[k]=fields
        if r.get('co'):
            pins[k]=[r['co'],r.get('early',''),int(bool(r.get('late')))]
        for key in (r.get('p'),r.get('term')):
            if key is not None:
                linked.setdefault(str(key),[]).append(k)
    # Parent names are locators, never a county seat inferred from its
    # prefecture. Share one anchor between co-located but distinct offices.
    anchor={}
    for k,r in doc['entries'].items():
        parent=r.get('parent')
        if parent:anchor[k]=parent
        elif not r.get('co') and 'p' in r:anchor[k]=r['p']
        if r.get('related') and 'p' in r and not r.get('co'):
            anchor[k]=-r['p']-1
    archive=b64decode(payload({'entries':doc['entries'],'sources':doc['sources']}))
    return {'books':doc['books'],'lines':lines,'pins':pins,'linked':linked,'anchor':anchor},archive


# A build without Node remains usable. The hosted release additionally
# shortens local identifiers and removes dead JS using a fixed compiler.
def compact_web(js):
    import os,subprocess
    binary=os.environ.get('ATLAS_ESBUILD')
    if not binary:
        path=ROOT/'tools/node_modules/esbuild/bin/esbuild'
        if os.name=='nt':
            path=ROOT/'tools/node_modules/@esbuild/win32-x64/esbuild.exe'
        if not path.is_file():
            print('Unminified local build. Install the pinned tools dependency for a release.')
            return js
        binary=str(path)
    version=subprocess.check_output([binary,'--version'],text=True).strip()
    if version!='0.25.12':raise ValueError('Expected esbuild 0.25.12, got '+version)
    body=subprocess.run([binary,'--charset=utf8','--minify','--legal-comments=inline','--target=es2020'],
                        input=js.encode(),stdout=subprocess.PIPE,check=True).stdout.decode()
    if '</script' in body.lower():raise ValueError('Invalid inline JavaScript')
    return body


def build():
    data=metadata()
    # Keep the exact fit of every itinerary even when only the stations
    # have arrived. World copies are chosen relative to the first vertex.
    for trip,route in zip(data['routes'],data['guides']['routes'],strict=True):
        line=[p for leg in route['path'] for p in leg]
        if not line:continue
        if 'transfer' in trip:
            # Mode changes refer to towns. Where a town is off the channel
            # split at its matching bank, never at a hard-coded vertex index.
            banks={tuple(p):q for q,p in route['access']}
            pins=[data['P'][i]['co'] for i in trip['transfer']]
            cuts=[line.index(banks.get(tuple(p),p)) for p in pins]
            if len(route['path'])!=1 or not 0<cuts[0]<cuts[1]<len(line)-1:
                raise ValueError('Review the return route transitions')
            route['cuts']=cuts
        start=line[0][0]
        def west(p):
            return p[0]+360*floor((start-p[0])/360+.5)
        route['extent']=[line[0],min(line,key=west),max(line,key=west),
                         min(line,key=lambda p:p[1]),max(line,key=lambda p:p[1])]
    pack_guides(data)
    tracks=b64decode(payload([r.pop('path') for r in data['guides']['routes']]))
    cities=b64decode(payload(data.pop('modern')))
    history=data.pop('history')
    data['historyIds']=list(history['cards'])
    data['ming'],ming_notes=ming_index()
    # Preserve river junctions even before opening the detailed tributaries.
    heads=data.pop('plateauHeads')
    data['plateauJunctions']=sorted({sum(d[::2])*1000000+sum(d[1::2]) for _,_,d in heads})
    headwaters=b64decode(payload(heads))
    archive=b64decode(payload(history))
    index=jread(INDEX)
    expected={name+'_'+k for name,k,*_ in records()}
    keys=[key for parts in index.values() for key,_ in parts]
    if set(keys)!=expected or len(keys)!=len(expected):raise ValueError('Repack the updated layers first')
    vendor=SRC/'vendor'
    js='/* Original atlas code only. Third-party material retains its own terms.\n'+text(ROOT/'LICENSE')+'\n*/\n'
    js+='/* '+text(ROOT/'licenses'/'UNICODE-LICENSE.txt')+'*/\n'
    js+='/* tiny-inflate 1.0.3\n'+text(vendor/'tiny-inflate.LICENSE')+'*/\n'
    js+='const atlasInflate=(()=>{\n'+text(vendor/'tiny-inflate.js').replace('module.exports = tinf_uncompress;','return tinf_uncompress;')+'\n})();\n'
    own='\n'.join(text(SRC/(name+'.js')) for name in ['core','portable','packs','mesh','depth','drainage','geo','labels','icons','credits','reader','names','history','ming','ui','measure','landmarks','territories','huanghuai','roads','chapters','author','share','projection','world','interaction'])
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
    js+=text(SRC/'ascii85.js')+'\n'
    notice,codec=js.split('const atlasInflate=',1)
    codec=notice+compact_web('const atlasInflate='+codec+text(SRC/'directory.js'))
    book=text(SRC/'local-book.js').strip()
    assert own.count('/*@local-book*/null')==1
    js+=own.replace('/*@local-book*/null',book)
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
        stops=[[r.get('stopNames',{}).get(str(n),data['P'][n]['t']),*e] for n,e in zip(r['pts'],r.pop('episodes'),strict=True)]
        journeys.append([r['title'],stops,r.get('turn')])
    cards='<script type="application/json" id="journeys">'+compact(journeys).replace('<','\\u003c')+'</script>'
    common=head+splash+'\n<template id="shell">'+text(SRC/'shell.html')+cards+'</template>\n'
    keys=address_keys(data)
    lite=compact_relief(data)
    keep={'mesh_'+'_'.join(f'{v:g}' for v in r[:3]) for r in lite['mesh']}
    pack_indexes(lite)
    pack_indexes(data)
    encoded=payload(data)
    compact_data=payload(lite)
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
    web_js=text(SRC/'pack-store.js')+'\n'+text(SRC/'ranges.js')+'\n'+text(SRC/'overview.js')+'\n'+own.replace('/*@site*/','').replace('/*@end*/','')
    web=ROOT/'index.html'
    offline=ROOT/'dist/aztec-immortal-map.html'
    offline.parent.mkdir(exist_ok=True)
    pocket=offline.with_name('aztec-immortal-map-lite.html')
    with write_page(web) as wp:
        remote={group:parts for group,parts in index.items() if parts[0][0] not in EMBED}
        blocks=dict(assets(index))
        blocks['water_0_0'],today,east,north=split_water(blocks['water_0_0'])
        extras={'water_1_0':today,'water_2_0':east,'water_3_0':north,'tracks_0_0':tracks,'cities_0_0':cities,'history_0_0':archive,'streams_0_0':headwaters,'ming_0_0':ming_notes}
        for key,block in extras.items():
            overlay='overlays/'+key.split('_')[0]+'-'+sha256(block).hexdigest()[:16]
            file=DATA/(overlay+'.bin')
            file.parent.mkdir(exist_ok=True)
            if not file.exists() or file.read_bytes()!=block:file.write_bytes(block)
            remote[overlay]=[(key,len(block))]
        for stem in jread(DATA/'world-overview.json'):
            sheet=(DATA/'overlays'/(stem+'.bin')).read_bytes()
            width=stem.split('-')[0].removeprefix('overview')
            if width not in ('1024','2048','2560') or stem!='overview'+width+'-'+sha256(sheet).hexdigest()[:16]:
                raise ValueError('Regenerate world sheets with tools/world_overview.py')
            remote['overlays/'+stem]=[('overview_'+width,len(sheet))]
        manifest=pack_manifest(remote,keys)
        # Stream the first chapter cards before the much larger base map.
        # The portable HTML and its no-script file preview stay unchanged.
        sections=reader_sections(data)
        # The early directory and final map use the same short text encoding.
        sections={k:travel_block(b64decode(v)) for k,v in sections.items()}
        total=sum(map(len,sections.values()))+len(manifest)+sum(1+(5*len(blocks[k])+3)//4 for k in EMBED)
        pos,r=next((i,r) for i,r in enumerate(data['routes']) if r.get('series')=='黑狼东征玛雅')
        entry=(text(SRC/'entry.html').replace('// @chapter-number',chapter_number)
               .replace('{{total}}',str(total)).replace('{{version}}',str(data['version']))
               .replace('{{counts}}',counts).replace('{{number}}',str(pos+1)))
        # Both portable files use the exact same retained blocks as the web map.
        # Start station search before downloading the name index and prose.
        entry=entry.replace('// @locations',text(SRC/'entry-places.js')).replace('// @name-keys',name_keys)
        entry=entry.replace('// @horse-scenes',horse_scenes)
        before,code=entry.split('<script>',1)
        code,after=code.split('</script>',1)
        entry=before+'<script>'+compact_web(code)+'</script>'+after
        prefix=common.split('<script type="application/x-atlas-deflate" id="data">',1)[0]
        # Compress the early itinerary without delaying the station picker.
        # The start panel restores the inert JSON also used for portable saves.
        trips=travel_block(b64decode(payload(journeys)))
        prefix=prefix.replace(cards,'<script type="application/x-atlas-deflate" id="journeys">'+trips+'</script>')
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
        # Bound the number of DOM nodes but keep each block independently addressable.
        # This ordering is stable across web regrouping.
        ordered=[n+'_'+k for n,k,*_ in sorted(records(),key=order)]
        write_portable(offline,common,encoded,local_tail,blocks,extras,ordered)
        small=common.replace(encoded,compact_data).replace('</title>',' · 轻量离线</title>')
        write_portable(pocket,small,compact_data,local_tail,blocks,extras,
                       (k for k in ordered if not k.startswith('mesh_') or k in keep))
        for name,key,*_ in sorted(records(),key=order):
            k=name+'_'+key
            b=blocks.pop(k)
            if k in EMBED:
                wp.write('<script type="text/x-map" id="'+k+'">'+travel_block(b)+'</script>\n')
            elif k in initial:
                stage=1 if k.startswith('ocean_') else 0
                batches[stage].append('<script type="application/x-atlas-first" id="first_'+k+'">'+travel_block(b)+'</script>\n')
        browser_code=compact_web('(()=>{\n"use strict";\n'+web_js+'\n})();')
        wp.write('<script id="logic">'+browser_code+'</script>\n')
        print('Viewer available after',wp.tell(),'HTML bytes')
        for batch in batches:
            wp.writelines(batch)
            wp.write('<script>document.dispatchEvent(new Event("atlas-tiles"))</script>\n')
        wp.write('</body></html>')
    print(counts,len(keys),'blocks')
    for p in (web,offline,pocket):print(p.name,p.stat().st_size,'bytes')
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
