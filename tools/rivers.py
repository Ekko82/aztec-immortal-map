"""Build the atlas river layers solely from the open sources in SOURCES.md.

    python tools/na_extract.py path/to/north-america_RIV_1s_v2r0.gdb work/dlr
    python tools/rivers_fetch.py work/hydro
    python tools/rivers.py work/dlr work/hydro

Inputs also include the atlas's packed coast and lake rings. Use the unpacked
data/mobile directory for --base. Python dependencies are numpy 2, shapely 2,
pyshp, rasterio and scipy. All geographic coordinates are longitude, latitude.
"""
from collections import defaultdict
from contextlib import closing
from pathlib import Path
import argparse
import json
import math
import sqlite3
import zlib

import numpy as np
import shapely as sh

DATA=Path(__file__).resolve().parents[1]/'data'
SCALE={'river':10000,'rworld':2000,'coast':10000,'water':100000}


def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf8')


def read_vectors(base,kind,cell):
    path=base/kind/('_'.join(map(str,cell))+'.bin')
    if not path.is_file():return
    src=iter(zlib.decompress(path.read_bytes()[4:],-15))
    def number():
        x=s=0
        while True:
            c=next(src)
            x|=(c&127)<<s
            if c<128:return x
            s+=7
    while True:
        try:tag=number()
        except StopIteration:return
        a=np.array([number() for _ in range(2*number())],'i4').reshape(-1,2)
        yield tag,np.cumsum((a>>1)^-(a&1),axis=0)/SCALE[kind]


def pack(rows,scale):
    buf=bytearray()
    def number(v):
        while v>127:
            buf.append(128|(v&127))
            v>>=7
        buf.append(v)
    count=0
    lo=np.array([180.,90.]);hi=-lo
    for tag,p in rows:
        xy=np.rint(p*scale).astype('i4')
        xy=xy[np.r_[True,(xy[1:]!=xy[:-1]).any(axis=1)]]
        if len(xy)<2:continue
        count+=len(xy)
        lo=np.minimum(lo,xy.min(0)/scale)
        hi=np.maximum(hi,xy.max(0)/scale)
        number(int(tag));number(len(xy))
        xy[1:]=np.diff(xy,axis=0)
        for n in ((xy<<1)^(xy>>31)).ravel().tolist():number(n)
    comp=zlib.compressobj(9,zlib.DEFLATED,-15)
    return len(buf).to_bytes(4,'little')+comp.compress(buf)+comp.flush(),count,[*lo,*hi]


def tile(p):
    return int(p[0]//5)*5,int(p[1]//5)*5


def join_levels(lines,scale):
    """Preserve the display level at a junction after coordinate quantisation.

    A named river may consist of several source features with different
    min_zoom attributes, or of multiple arms meeting at one delta node.
    """
    def node(p):
        x,y=map(int,np.rint(p*scale))
        return (-x if x==180*scale else x,y)
    rows=list(lines)
    heads=defaultdict(list)
    for i,(_,p) in enumerate(rows):heads[node(p[0])].append(i)
    queue=list(range(len(rows)))
    for i in queue:
        tag,p=rows[i]
        z=tag%100
        successors=heads.get(node(p[-1]))
        if not successors:continue
        j=min(successors,key=lambda k:rows[k][0]%100)
        old,q=rows[j]
        if old%100<=z:continue
        rows[j]=grade(z)*200+old%200-old%100+z,q
        queue.append(j)
    return rows


def output(folder,lines):
    groups=defaultdict(list)
    overview=[]
    for tag,p in join_levels(lines,SCALE['river']):
        assert len(p)>1 and np.max(np.abs(np.diff(p[:,0])))<180
        groups[tile(p[0])].append((tag,p))
        if tag%100<=5:
            overview.append((tag,np.asarray(sh.LineString(p).simplify(.012,preserve_topology=False).coords)))
    overview=join_levels(overview,SCALE['rworld'])
    bounds={}
    for kind,blocks in [('river',groups),('rworld',{(0,0):overview})]:
        path=folder/'mobile'/kind
        path.mkdir(parents=True,exist_ok=True)
        index=[]
        for cell,items in sorted(blocks.items()):
            body,count,box=pack(items,SCALE[kind])
            if not count:continue
            key='_'.join(map(str,cell))
            (path/(key+'.bin')).write_bytes(body)
            index.append([*cell,len(body),count])
            if kind=='river':bounds[key]=box
        dump(path/'index.json',index)
        print(kind,len(index),'tiles',sum(r[2] for r in index),'bytes',sum(r[3] for r in index),'vertices',flush=True)
    dump(folder/'river-extents.json',bounds)


def grade(z):
    # Cartographic prominence. No discharge, depth or hydraulic class is encoded.
    return 5 if z<=4 else 4 if z<=6 else 3 if z<=8 else 2 if z<=10 else 1


def select_na(a):
    x=a['x'];y=a['y'];area=a['area']
    down=a['down']-1
    assert np.array_equal(a['id'],np.arange(1,len(down)+1,dtype='i4'))
    def region(w,s,e,n):return (x>=w)&(x<e)&(y>=s)&(y<n)
    # The lower threshold is applied only to the initial selection. A path
    # leaving the detailed map is followed to its terminus at the same zoom.
    limit=np.full(len(x),18000,'f')
    def select(zone,minimum):limit[zone]=minimum
    select(region(-168,7,-56,69),7500)
    select(region(-152,12,-116,63)|region(-112,9,-66,28),650)
    select(region(-130,30,-118,53)|region(-108,12,-85,24)|region(-85,15,-65,25),115)
    select(region(-106,15,-95,22)|region(-125,36,-121,50)|region(-131,48,-126,53)
           |region(-150,58,-143,62)|region(-100,21,-97,24),38)
    select(region(-99.6,18.9,-98.42,20.0)|region(-91.7,13.65,-90.5,14.85)
           |region(-123.7,37.3,-121.75,38.95)|region(-128.22,50.24,-126.8,51.9)
           |region(-146.1,60.24,-144.8,60.74)|region(-124.7,46.0,-122.0,49.6)
           |region(-98.4,18.2,-96.5,20.35),8)
    seed=np.flatnonzero(area>=limit)
    zoom=np.full(len(x),99,'i1')
    zoom[seed]=12-np.searchsorted([12,40,140,500,1600,5000,15000,50000,180000],area[seed])
    for i in seed[np.argsort(zoom[seed])]:
        j=down[i]
        while j>=0 and zoom[j]>zoom[i]:
            zoom[j]=zoom[i]
            j=down[j]
    return down,zoom


def read_na(dlr,idx):
    # SQLite primary keys are 1-based STRM_ID. Keep the complete surveyed
    # shape until the map display tolerance is known.
    result={}
    with closing(sqlite3.connect((dlr/'na.sqlite').as_uri()+'?mode=ro',uri=True)) as con:
        for k in range(0,len(idx),800):
            batch=idx[k:k+800]+1
            query='SELECT id,wkb FROM streams WHERE id IN ('+','.join('?'*len(batch))+')'
            keys,wkb=zip(*con.execute(query,batch.tolist()))
            geo=sh.from_wkb(wkb)
            assert np.all(sh.get_num_geometries(geo)==1)
            xy=sh.get_coordinates(geo)
            starts=np.r_[0,np.cumsum(sh.get_num_coordinates(geo))]
            for j,i in enumerate(keys):result[i-1]=xy[starts[j]:starts[j+1]]
    assert len(result)==len(idx)
    return result


def topology(down,zoom):
    children=np.flatnonzero((zoom<99)&(down>=0))
    assert np.all(zoom[down[children]]<=zoom[children])
    parents=defaultdict(list)
    for i,j in zip(children.tolist(),down[children].tolist()):parents[j].append(i)
    return parents


def compact_na(paths,down,zoom,modern,parents):
    # Eliminate degree-two nodes only. Never simplify across a junction.
    anchors=np.array([r['co'] for r in json.loads((DATA/'story.json').read_bytes())['P'][181:186]])
    def same(i,j):
        return zoom[i]==zoom[j] and (i in modern)==(j in modern)
    for i in sorted(paths):
        if zoom[i]>=99:continue
        up=parents.get(i,[])
        if len(up)==1 and same(up[0],i):continue
        chain=[paths[i]]
        j=i
        while down[j]>=0:
            k=int(down[j])
            if len(parents[k])!=1 or not same(j,k):break
            chain.append(paths[k][1:])
            j=k
        xy=chain[0] if len(chain)==1 else np.vstack(chain)
        z=int(zoom[i])
        w,s=xy[0]
        focus=(-130<w<-94 and 13<s<53 or -95<w<-64 and 12<s<25 or -151<w<-125 and 48<s<63)
        tol=.00018 if focus else .0011
        if -100<w<-96 and 18<s<23 or -92<w<-90 and 13<s<15 or -129<w<-126 and 50<s<52:
            tol=.00014
        if np.any(np.all((anchors>=xy.min(0)-.0003)&(anchors<=xy.max(0)+.0003),axis=1)):
            tol=.000045
        line=sh.LineString(xy).simplify(tol,preserve_topology=False)
        yield z+200*grade(z)+(100 if i in modern else 0),np.asarray(line.coords)


def america(dlr,work,base,shore,aux,folder):
    from rivers_regional import measured,snow,historic_inlets
    with np.load(dlr/'na.npz') as a:
        down,zoom=select_na(a)
        idx=np.flatnonzero(zoom<99)
        print('Reading',len(idx),'North American reaches',flush=True)
        paths=read_na(dlr,idx)
        parents=topology(down,zoom)
        report=dict(initial=len(paths))
        report['ice']=snow(aux,paths,down,zoom,parents,a)
        parents=topology(down,zoom)
        survey,report['surveys']=measured(work,shore,paths,down,zoom,parents)
        parents=topology(down,zoom)
        modern,basin=historic_inlets(aux,shore.basin,paths,parents,a)
        dump(folder/'valley.json',basin)
        report['historicalInflows']=len(basin)
        report['modernOnly']=len(modern)
        kept=np.flatnonzero(zoom<99)
        next_ids=down[kept]
        for i,j in zip(kept.tolist(),next_ids.tolist()):
            if j>=0:
                assert np.allclose(paths[i][-1],paths[j][0],rtol=0,atol=1e-7),(i+1,j+1)
        # Ensure the projected river used for each published waterborne
        # itinerary survived the zoom and ice masks.
        for start,end in [(10991631,10992593),(10991381,10895113),(10678157,10683744),
                          (10806272,10811403),(8155558,8155558)]:
            i=start-1
            while True:
                assert i>=0 and zoom[i]<99
                if i==end-1:break
                i=down[i]
        coast=kept[next_ids<0]
        extensions=[]
        for i in sorted(coast.tolist(),key=lambda k:tile(paths[k][-1])):
            end=shore.coast(paths[i])
            if len(end)>len(paths[i]):extensions.append([i+1,*end[-1].tolist()])
            paths[i]=end
        report.update(outlets=len(coast),selected=len(kept),shorelineExtensions=len(extensions),
                      coastChecks=dict(shore.stats),downstreamBreaks=0)
        np.savez(work/'selected-na.npz',id=kept+1,zoom=zoom[kept],
                 class_id=np.asarray([grade(z) for z in zoom[kept]],dtype='i1'))
        dump(work/'shore-extensions.json',extensions)
        dump(work/'na-report.json',report)
        print('Selected',len(kept),'connected reaches,',len(basin),'historical inflows,',
              len(extensions),'coast adjustments',flush=True)
        result=list(compact_na(paths,down,zoom,modern,parents))
        for tag,xy in survey:
            line=sh.LineString(xy).simplify(.00011,preserve_topology=False)
            result.append((tag,np.asarray(line.coords)))
    return result


def build():
    from rivers_regional import Shores
    from rivers_asia import sword,world
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dlr',type=Path,help='work directory from na_extract.py')
    ap.add_argument('work',type=Path,help='work directory from rivers_fetch.py')
    ap.add_argument('--base',type=Path,default=DATA/'mobile',help='directory containing water/ and coast/')
    ap.add_argument('--rasters',type=Path,help='optional alternate directory for WorldCover and DEM tiles')
    args=ap.parse_args()
    assert (args.base/'water/0_0.bin').is_file() and (args.base/'coast/-130_50.bin').is_file()
    shore=Shores(args.base,read_vectors)
    rivers=america(args.dlr.resolve(),args.work,args.base,shore,args.rasters or args.work,DATA)
    asia=sword(args.work,shore,grade)
    rivers.extend(asia)
    rivers.extend(world(args.work,asia,grade))
    output(DATA,shore.shield_islands(rivers))


if __name__=='__main__':build()
