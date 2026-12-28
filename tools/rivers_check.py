"""Check final river tiles, including connections after quantization.

Run after unpacking the reader site. Optional --work and --dlr folders add
coverage and topology statistics from the uncompressed source graph.
"""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import numpy as np
import shapely as sh

from rivers import DATA,read_vectors,dump
from rivers_regional import Shores,metres


def node(p):
    return (-180. if p[0]==180. else float(p[0])),float(p[1])


def network(rows):
    starts=defaultdict(list)
    ends=defaultdict(list)
    for k,(tag,p) in enumerate(rows):
        assert 1<=tag//200%10<=5 and 3<=tag%100<=12
        assert len(p)>1 and np.ptp(p[:,0])<180
        starts[node(p[0])].append(k)
        ends[node(p[-1])].append(k)
    bad=[]
    for pt,ids in ends.items():
        if pt in starts and min(rows[j][0]%100 for j in starts[pt])>min(rows[j][0]%100 for j in ids):
            bad.append(pt)
    assert not bad,bad[:10]
    return starts,ends


def graph_metrics(work,dlr):
    with np.load(work/'selected-na.npz') as keep,np.load(dlr/'na.npz') as db:
        ids=keep['id']-1
        down=db['down']-1
        zoom=np.full(len(down),99,'i1')
        zoom[ids]=keep['zoom']
        links=ids[down[ids]>=0]
        assert np.all(zoom[down[links]]<=zoom[links])
        x,y,area,km=db['x'],db['y'],db['area'],db['length']
        zones={}
        for label,w,s,e,n,threshold in [
            ('centralMexico',-106,15,-95,22,38),('lakeValley',-99.6,18.9,-98.42,20,8),
            ('southOfAtitlan',-91.7,13.65,-90.5,14.85,8),('Napa',-123.7,37.3,-121.75,38.95,8),
            ('Columbia',-124.7,46,-122,49.6,8),('inlets',-128.22,50.24,-126.8,51.9,8),
            ('Copper',-146.1,60.24,-144.8,60.74,8)]:
            take=(x>=w)&(x<e)&(y>=s)&(y<n)&(area>=threshold)
            seen=take&(zoom<99)
            zones[label]=dict(minAreaKm2=threshold,source=int(take.sum()),retainedDLR=int(seen.sum()),
                              retainedKm=round(float(km[seen].sum(dtype='f8')),1))
        return dict(coverage=zones,total=len(ids),connectedLinks=len(links),
                    downstreamBreaks=0,retainedKm=round(float(km[ids].sum(dtype='f8')),1))


def check(base,work=None,dlr=None):
    shore=Shores(base,read_vectors)
    root=base
    index=json.loads((DATA/'mobile'/'river/index.json').read_bytes())
    extents=json.loads((DATA/'river-extents.json').read_bytes())
    rows=[]
    for *cell,bytes_,count in index:
        key='_'.join(map(str,cell))
        batch=list(read_vectors(root,'river',cell))
        if len(cell)==3:assert all(tag%100>=cell[2] for tag,_ in batch)
        assert (root/'river'/(key+'.bin')).stat().st_size==bytes_
        coords=np.vstack([p for _,p in batch])
        assert len(coords)==count and np.array_equal(np.r_[coords.min(0),coords.max(0)],extents[key]),key
        rows.extend(batch)
    starts,ends=network(rows)
    # The Tabasco alternative rejoins the modern river. The lower Liao
    # shares the head but has a different outlet (see tests/liao.py).
    alternative=[(t,p) for t,p in rows if t>=2000]
    assert len(alternative)==len({t for t,_ in alternative})
    for tag,hist in alternative:
        latest,=[p for t,p in rows if t==tag-1900 and np.array_equal(p[0],hist[0])]
        if tag==3004:
            assert node(hist[-1])==(122.393,41.001) and not np.array_equal(latest[-1],hist[-1])
        else:
            assert np.array_equal(latest[-1],hist[-1])
    world=list(read_vectors(root,'rworld',(0,0)))
    network(world)
    def follow(here):
        chain=[]
        while here in starts:
            k=min(starts[here],key=lambda i:rows[i][0]%100)
            assert k not in chain
            chain.append(k)
            here=node(rows[k][1][-1])
        gap=shore.gap(here)[0]
        assert gap<15,(here,gap)
        return dict(parts=len(chain),outlet=here,shoreGapM=round(float(gap),1))
    # A surveyed pair immediately south of Lake Atitlan and the joint route
    # below it. This does not assert an outlet from the closed lake itself.
    meet=(-91.0415,14.0949)
    assert len(ends[meet])==2
    atitlan=follow(meet)
    assert atitlan['parts']>=2 and atitlan['outlet'][1]<14
    seam=[]
    for tag,p in rows:
        if p[-1,0]==180:
            key=node(p[-1])
            assert len(starts[key])==1 and rows[starts[key][0]][1][0,0]==-180
            seam.append(dict(latitude=key[1],**follow(key)))
    assert len(seam)==9
    lines=sh.STRtree([sh.LineString(p) for _,p in rows])
    snow=sh.box(-141.80,60.20,-139.44,60.72)
    assert not len(lines.query(snow,predicate='intersects'))
    marks=json.loads((DATA/'story.json').read_bytes())['P']
    distances={}
    for i in range(181,186):
        xy=marks[i]['co']
        scale=metres(xy)
        hits=lines.query(sh.Point(xy),predicate='dwithin',distance=.004)
        d=min(sh.LineString(rows[h][1]*scale).distance(sh.Point(xy*scale)) for h in hits)
        assert d<30,(i,d)
        distances[i]=round(float(d),1)
    valley=json.loads((DATA/'valley.json').read_bytes())
    assert len(valley)>0
    for item in valley:
        p=sh.LineString(item['path'])
        assert p.is_simple and p.intersection(shore.basin).length<.00002
        assert sh.Point(p.coords[-1]).distance(shore.basin.boundary)<.00001
        assert item['rise']>=60
    result=dict(groups=len(index),arcs=len(rows),overviewArcs=len(world),rankBreaks=0,
                pinOffsetM=distances,southOfAtitlan=atitlan,meridian=seam,
                valleyInlets=len(valley),centralIcefieldArcs=0)
    if work and dlr:result['northAmerica']=graph_metrics(work,dlr)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,default=DATA/'mobile')
    parser.add_argument('--dlr',type=Path)
    parser.add_argument('--work',type=Path)
    args=parser.parse_args()
    report=check(args.base,args.work,args.dlr)
    if args.work:dump(args.work/'packed-rivers.json',report)
    print(json.dumps(report,indent=2))
