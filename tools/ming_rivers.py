"""Rebuild selected East China river joins and outlets from the published inputs.

Run after tools/rivers.py and the split river packs, with numpy, shapely 2,
pyshp and requests. This only replaces named Natural Earth components.
python tools/ming_rivers.py fetch WORK
python tools/ming_rivers.py build WORK STAGE
Merge STAGE/data into data/, retiring only packs no longer in pack-index.json.
The measurements are a modern basemap reference, not reconstructed Ming channels.
"""
from hashlib import sha256
from pathlib import Path
from functools import lru_cache
from itertools import pairwise
import argparse,json,struct,zlib

import numpy as np
import shapefile
import shapely as sh
from shapely.ops import substring

from build import DATA,MOBILE,assets,jread,compact
from vectors import SCALES,decode,encode
from rivers_fetch import SWORD,NE

# Local ZIP headers in SWORD v17c. Each member has its own uncompressed CRC.
MEMBERS={'shp':(146742079,44150612,2193337561),
         'shx':(1456808,100915,909555407),
         'dbf':(1079207233,6989492,2419003055)}
PREFIX='as_sword_reaches_hb43_v17c.'


def fetch(work):
    import requests
    work.mkdir(exist_ok=True,parents=True)
    if not (work/NE).is_file():
        with requests.get('https://naturalearth.s3.amazonaws.com/10m_physical/'+NE,timeout=100) as r:
            r.raise_for_status()
            (work/NE).write_bytes(r.content)
    for ext,(offset,n,crc) in MEMBERS.items():
        path=work/(PREFIX+ext)
        if path.exists() and zlib.crc32(path.read_bytes())==crc:continue
        with requests.get(SWORD,headers={'Range':f'bytes={offset}-{offset+n+511}'},stream=True,timeout=150) as r:
            if r.status_code!=206:raise RuntimeError('Extract shp/'+path.name+' from '+SWORD)
            raw=r.content
        name=('shp/'+path.name).encode()
        assert raw[30:30+len(name)]==name
        start=30+sum(struct.unpack_from('<HH',raw,26))
        contents=zlib.decompress(raw[start:start+n],-15)
        assert zlib.crc32(contents)==crc
        path.write_bytes(contents)


def combine(*parts):
    points=list(parts[0].coords)
    for part in parts[1:]:
        assert sh.Point(part.coords[0]).distance(sh.Point(points[-1]))<1e-8
        points.extend(part.coords[1:])
    return sh.LineString(points)


def cross(a,b):
    """Use a real common point, retaining the prefix of a and suffix of b."""
    points=[p for p in sh.get_parts(a.intersection(b)) if p.geom_type=='Point' and not p.is_empty]
    if not points:raise ValueError(('No measured crossing',a.bounds,b.bounds))
    return min(points,key=lambda p:a.length-a.project(p)+b.project(p))


def splice(a,b):
    p=cross(a,b)
    return combine(substring(a,0,a.project(p)),substring(b,b.project(p),b.length))


def replace_head(p,xy):
    return sh.LineString([xy,*p.coords[1:]])


def ne_sources(work):
    rows={}
    with shapefile.Reader(str(work/NE),encodingErrors='replace') as src:
        for f in src.iterShapeRecords(bbox=(99.,20.,122.,41.)):
            for j,g in enumerate(sh.get_parts(sh.geometry.shape(f.shape.__geo_interface__))):
                rows[f.record.oid,j]=sh.LineString(np.rint(np.asarray(g.coords)*10000)/10000)
    return rows


def assemble(work,old):
    # Zero-based part numbers refer to the named, CRC-checked SWORD v17c
    # shapefile, not to the order of packets in the reader's map.
    for ext,(_,_,crc) in MEMBERS.items():
        if zlib.crc32((work/(PREFIX+ext)).read_bytes())!=crc:raise ValueError('Check the SWORD v17c source')
    changed={}
    mouths={}
    fixed=[]
    def put(key,item,sea=None,back=False):
        if item.length==0:raise ValueError(key)
        changed[key]=item.reverse() if back else item
        if sea:mouths[key]=(sea,back)
    def node(line):
        fixed.append(sh.Point(line.coords[-1]))
    def weld(a,b,limit):
        # Move just the existing endpoint in the same channel. No extension
        # or connector is generated here. Keep its mate when simplifying.
        p=sh.Point(a.coords[-1])
        q=b.interpolate(b.project(p))
        if p.distance(q)>limit:raise ValueError((p,q))
        fixed.append(q)
        return replace_head(a.reverse(),q.coords[0]).reverse()
    with shapefile.Reader(str(work/(PREFIX+'shp')),encodingErrors='replace') as src:
        @lru_cache(maxsize=None)
        def reach(i):
            part=src.shape(i)
            if len(part.parts)!=1:raise ValueError(i)
            return sh.LineString(part.points[::-1])
        def run(*seq):
            return combine(*(reach(i) for i in seq))

        # Wuhan: follow the Han and both arms of the Yangtze to a common
        # surveyed junction. The two former Yangtze tips overlapped in plan.
        put((552,1),splice(old[552,1],run(5151,5150)))
        put((745,1),splice(old[745,1].reverse(),run(5867,5866,5865,5864)),back=True)
        chang=splice(run(5103,5102,5101),old[745,2])
        # At Zhenjiang the 10m feature stops upstream of the mapped tidal
        # estuary. Keep the main channel past the Sanjiangying confluence.
        yang=run(3755,3754,3753,3765,2836,2833,2832,2831,2830,2829,2828)
        chang=splice(chang,yang)
        put((745,2),chang,'Chang Jiang')

        # Two joints further upriver and at the Poyang outlet. Keep the
        # confluence vertex in the Yangtze at both scales.
        west=splice(old[763,0],run(8288))
        east=splice(run(8287),old[763,1].reverse())
        put((763,0),west)
        put((763,1),east,back=True)
        gan=splice(old[557,0].reverse(),run(3980))
        meet=cross(run(3979),chang)
        to_gan=substring(run(3979),run(3979).project(meet),run(3979).length)
        fixed.append(meet)
        put((557,0),gan,back=True)
        put((745,0),to_gan)

        # The upper Huai is common to both dates. Only the reach below
        # Xuyi bends to the present outlet; tools/huanghuai.py isolates it.
        put((399,0),splice(old[399,0],run(3414)))
        put((399,1),splice(run(3413),old[399,1]))
        # The source doubles back across its previous two vertices here.
        last=old[366,0].coords[0]
        channel=old[365,0].reverse()
        assert channel.coords[2]==last
        channel=sh.LineString(channel.coords[2:])
        meet=cross(channel,run(2865))
        put((365,0),substring(channel,0,channel.project(meet)),back=True)
        part=run(2865,2864,2863,2862)
        put((366,1),substring(part,part.project(meet),part.length),back=True)
        put((365,1),splice(run(2861),old[365,1]))
        huai=splice(old[366,2],run(2937,2837))
        # SWORD links 2837 directly to 2836. Their independently sampled
        # endpoints differ by one 30 m water pixel at the same junction.
        assert src.record(2837).rid_dn_m==src.record(2836).reach_id
        join=reach(2836).coords[0]
        assert sh.Point(huai.coords[-1]).distance(sh.Point(join))<.00029
        huai=replace_head(huai.reverse(),join).reverse()
        node(huai)
        put((366,2),huai)

        # The 1495 and 1492 interpretations leave the original Yellow
        # River at an existing node. On the modern-only arm the same node
        # lies within 100 m of the axis of a 405 m wide measured channel.
        turn=old[720,1].coords[0]
        river=run(760,759)
        p=sh.Point(turn)
        axis=substring(river,river.project(p),river.length)
        assert p.distance(axis)<.00101
        put((720,0),splice(replace_head(axis,turn),old[720,0]),'Huang He')

        # Main Xi channel towards Modaomen and three already represented
        # distributaries. Keep the real branch vertices at each scale.
        west=splice(old[646,3],run(15479))
        xi=combine(west,run(15497,15496,15501,15500,15499,18212,18210))
        node(west)
        put((646,3),xi,'Xi Jiang')
        branch=splice(run(15393),old[646,0].reverse())
        put((646,0),branch,back=True)
        other=splice(old[646,2].reverse(),run(15456,15451,15400,15446,15445,15448))
        # Sixianjiao: the generalized endpoint is within 230 m of the Xi
        # centreline at a broad junction. Use surveyed Bei River geometry.
        other=weld(other.reverse(),xi,.0026).reverse()
        put((646,2),other,'Pearl South',True)
        bei=splice(old[467,0],run(15521))
        meet=cross(bei,other)
        put((467,0),substring(bei,0,bei.project(meet)))
        fixed.append(meet)
        north=splice(old[646,1].reverse(),run(15461,15463,15430))
        meet=cross(north.reverse(),other)
        north=substring(north,north.project(meet),north.length)
        fixed.append(meet)
        put((646,1),north,'Pearl North',True)
        # Junction of the Qian and Yu arms at Guiping.
        put((684,0),splice(old[684,0].reverse(),run(17195)),back=True)
        put((504,0),splice(old[504,0].reverse(),run(16581)),back=True)
        put((685,0),splice(run(16487),old[685,0]))

        # Other visible mainland outlets. Never continue a line down
        # an open tidal inlet or through its offshore islands.
        for key,name,back,seq in [
            ((406,0),'Min Jiang',False,(14232,14231,14230,14214,14213,14212)),
            ((338,1),'Qiantang',False,(13429,13428,13427)),
            ((273,0),'Ou Jiang',False,(13906,13905,13904)),
            ((71,0),'Jiulong',False,(14647,14780,14779)),
            ((510,0),'Hai He',True,(282,281,538)),
        ]:
            put(key,splice(old[key].reverse() if back else old[key],run(*seq)),name,back)
    return changed,mouths,fixed


def parts(index,keys):
    groups={k:v for k,v in index.items() if any(n in keys for n,size in v)}
    return {k:b for k,b in assets(groups) if k in keys}


def land(index):
    keys={'world_0_0'}|{f'coast_{x}_{y}' for x in (110,115,120) for y in (20,25,30,35)}
    rings=parts(index,keys)
    # Mainland coast polygons, assembled across tile boundaries before
    # intersecting a channel. Offshore islands cannot become new outlets.
    world=sh.Polygon(np.asarray(next(decode(rings.pop('world_0_0')))[1])/SCALES['world']).buffer(0)
    coast=sh.union_all([sh.Polygon(np.asarray(p)/SCALES['coast']).buffer(0)
                        for body in rings.values() for tag,p in decode(body)])
    return {'river':coast,'rworld':world}


def to_coast(line,shore,back):
    g=line.reverse() if back else line
    # The first land->water intersection on the surveyed route is the
    # end of the symbol. Do not collect any later island crossings.
    assert shore.contains(sh.Point(g.coords[0]))
    hits=sh.get_parts(g.intersection(shore.boundary))
    t=min(g.project(p) for p in hits if p.geom_type=='Point' and not p.is_empty)
    if g.length-t>.28:raise ValueError(('Unexpected inland clip',g.interpolate(t)))
    p=substring(g,0,t)
    return p.reverse() if back else p


def round_line(line,fixed,factor):
    # Keep every shared vertex, including confluences on a long trunk.
    anchors={0.,line.length}
    for p in fixed:
        if line.distance(p)<1e-8:anchors.add(line.project(p))
    tol=.00020 if factor==10000 else .0024
    out=[]
    for start,end in pairwise(sorted(anchors)):
        if end-start<1e-8:continue
        piece=substring(line,start,end).simplify(tol,preserve_topology=False)
        for x,y in piece.coords:
            q=(round(x*factor),round(y*factor))
            if not out or q!=out[-1]:out.append(q)
    if not sh.LineString(out).is_simple:raise ValueError(('Loop in edited reach',out[0],out[-1]))
    return out


def rebuild(index,work):
    old=ne_sources(work)
    changes,mouths,fixed=assemble(work,old)
    # Retain historic choices located on existing river vertices.
    fixed.extend([sh.Point(118.4678,33.023),sh.Point(117.1668,32.905)])
    shores=land(index)
    def tile(g):
        x,y=g.coords[0]
        return f'river_{int(x//5)*5}_{int(y//5)*5}_3'
    raw=parts(index,{'rworld_0_0'}|{tile(old[key]) for key in changes})
    blocks={k:list(decode(v)) for k,v in raw.items()}
    report={}
    for key,g in changes.items():
        tag=None
        for layer in ('river','rworld'):
            if tag and tag%100>5:continue
            block=tile(old[key]) if layer=='river' else 'rworld_0_0'
            rows=blocks[block]
            factor=SCALES[layer]
            trimmed=to_coast(g,shores[layer],mouths[key][1]) if key in mouths else g
            q=round_line(trimmed,fixed,factor)
            def matches(line):
                return all(abs(a/factor-b)<.000056+.501/factor for j in (0,-1)
                           for a,b in zip(line[j],old[key].coords[j]))
            candidates=[i for i,(t,line) in enumerate(rows) if (not tag or tag==t)
                        and (line==q or matches(line))]
            if len(candidates)!=1:raise ValueError((block,key,candidates))
            i=candidates[0]
            tag,original=rows[i]
            rows[i]=tag,q
            if key in mouths:
                name,back=mouths[key]
                report[name,layer]=[x/factor for x in q[0 if back else -1]]
    for key,p in sorted(report.items()):print(*key,*p)
    return blocks


def publish(stage,index,blocks):
    payload={k:encode(v) for k,v in blocks.items()}
    ext=jread(DATA/'river-extents.json')
    out=stage/'data'
    pack=out/'packs'
    pack.mkdir(parents=True,exist_ok=True)
    for layer in ('river','rworld'):
        annotations=jread(MOBILE/layer/'index.json')
        for row in annotations:
            key='_'.join(map(str,row[:-2]))
            name=layer+'_'+key
            if name not in payload:continue
            rows=blocks[name]
            row[-2:]=[len(payload[name]),sum(len(p) for t,p in rows)]
            if layer=='river':
                xy=np.concatenate([p for t,p in rows])
                ext[key]=(np.r_[xy.min(axis=0),xy.max(axis=0)]/SCALES[layer]).tolist()
        path=out/'mobile'/layer
        path.mkdir(parents=True,exist_ok=True)
        (path/'index.json').write_bytes(compact(annotations).encode())
    manifest={}
    for name,group in index.items():
        if not any(k in payload for k,n in group):
            manifest[name]=group
            continue
        edited=[(k,payload.get(k,b)) for k,b in assets({name:group})]
        body=b''.join(b for k,b in edited)
        new=name.split('-')[0]+'-'+sha256(body).hexdigest()[:16]
        (pack/(new+'.bin')).write_bytes(body)
        manifest[new]=[[k,len(v)] for k,v in edited]
        print(name,'->',new,'delta',len(body)-sum(size for k,size in group))
    for k,obj in [('pack-index',manifest),('river-extents',ext)]:
        (out/(k+'.json')).write_bytes((compact(obj)+'\n').encode())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('fetch').add_argument('work',type=Path)
    b=sub.add_parser('build')
    b.add_argument('work',type=Path)
    b.add_argument('stage',type=Path)
    args=p.parse_args()
    if args.action=='fetch':fetch(args.work)
    else:
        idx=jread(DATA/'pack-index.json')
        publish(args.stage,idx,rebuild(idx,args.work))
