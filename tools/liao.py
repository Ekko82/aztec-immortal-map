"""Generalized historical Liao, modern estuary cutoffs and Dong River junctions.

Run after ming_rivers, amur and tongjiang using the same WORK directory.
python tools/liao.py fetch WORK
python tools/liao.py build WORK STAGE
Merge STAGE/data as for tools/ming_rivers.py.

Sources: SWORD v17c (published reaches and hb43), Natural Earth 1:10m
rivers and lake centerlines, ESA WorldCover 2021 v200. The NE Liao line
depicts the old route to the Daliao. Use only a dashed, approximate direction,
not a dated river survey. See https://www.panshan.gov.cn/2022_04/06_15/content-371887.html
For Xiaoling bridge see https://yyj.moa.gov.cn/ycyj_yz/201904/t20190429_6284004.htm
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
from pathlib import Path
import argparse
import numpy as np
import shapefile
import shapely as sh
from shapely.ops import substring
from build import DATA,jread
from ming_rivers import parts,publish,ne_sources,combine,splice,round_line,NE,PREFIX,land
from vectors import decode,SCALES

WORLD='rworld_0_0'
NORTH='river_120_40_3'
BAY='river_120_35_3'
SMALL='river_120_40_8'
EAST='river_115_25_3'
SOUTH='river_110_20_3'
COVER='N39E120-liao.npz'


def fetch(work):
    import songhua
    songhua.WEST,songhua.NORTH,songhua.WINDOW=120,42,(14208,12000,22272,14336)
    songhua.URL=songhua.URL.replace('N42E126','N39E120')
    songhua.fetch(work/COVER)


def first(line,shore):
    assert shore.contains(sh.Point(line.coords[0]))
    hits=sh.get_parts(line.intersection(shore.boundary))
    dist=min(line.project(p) for p in hits if p.geom_type=='Point' and not p.is_empty)
    return substring(line,0,dist)


def locate(rows,xy,scale=10000,tag=None):
    point=tuple(round(x*scale)for x in xy)
    matches=[i for i,(t,q)in enumerate(rows)if q[0]==point and (tag is None or t==tag)]
    if len(matches)!=1:raise ValueError((xy,matches))
    return matches[0]


def trace(rows,xy,end,tag,scale):
    tail=tuple(round(x*scale)for x in end)
    i=locate(rows,xy,scale,tag)
    found=[]
    while True:
        if i in found:raise ValueError('Unexpected cycle')
        found.append(i)
        pt=rows[i][1][-1]
        if pt==tail:return found
        i,=[j for j,(t,p)in enumerate(rows)if t==tag and p[0]==pt]


def line(rows,ids,scale=10000):
    return combine(*(sh.LineString(np.array(rows[i][1])/scale)for i in ids))


def xy(g,scale=10000):
    assert g.is_simple
    out=[]
    for x,y in g.coords:
        p=round(x*scale),round(y*scale)
        if not out or p!=out[-1]:out.append(p)
    assert len(out)>=2 and sh.LineString(out).is_simple
    return out


def north_shore(index):
    coast=parts(index,{'coast_120_40','coast_120_35','world_0_0'})
    world=next(decode(coast.pop('world_0_0')))[1]
    return {WORLD:sh.Polygon(np.array(world)/SCALES['world']).buffer(0),
            NORTH:sh.union_all([sh.Polygon(np.array(p)/SCALES['coast']).buffer(0)
                                for b in coast.values()for t,p in decode(b)])}


def lower_liao(blocks,coast,work):
    # From north to south. Retain all observed reaches outside the split.
    rows=blocks[NORTH]
    upper=locate(rows,(122.6472,41.3474))
    a=line(rows,[upper])
    eastern=trace(rows,(122.4316,41.0117),(122.1381,40.6759),806,10000)
    b=line(rows,[eastern[0]])
    with shapefile.Reader(str(work/NE),encodingErrors='replace')as src:
        assert src.record(538).name=='Liao'
        old=sh.LineString(src.shape(538).points)
    start,=[p for p in sh.get_parts(a.intersection(old))if not p.is_empty]
    finish=min(sh.get_parts(b.intersection(old)),key=old.project)
    assert 122.63<start.x<122.65 and 122.38<finish.x<122.40
    carry=substring(old,old.project(start),old.project(finish))
    head=substring(a,0,a.project(start))
    tail=substring(a,a.project(start),a.length)
    lower=substring(b,b.project(finish),b.length)
    shared=combine(lower,line(rows,eastern[1:]))
    # SWORD continues inside an estuary already drawn as open water.
    # Stop at the first bank. Do not draw through estuarine islands.
    mouth=first(line(rows,eastern[1:]),coast[NORTH])
    east_fine=combine(lower,mouth)
    east_world=first(shared,coast[WORLD])
    print('NE 538 contacts',start,finish,'east',east_fine.coords[-1],east_world.coords[-1])
    for k in (NORTH,WORLD):
        stream=blocks[k]
        scale=SCALES[k.split('_')[0]]
        overview=k==WORLD
        old_start=(122.647,41.3475) if overview else (122.6472,41.3474)
        old_sea=(121.769,40.8705) if overview else (121.7692,40.8704)
        raoyang=(121.8485,41.0845)if overview else (121.8484,41.0844)
        tidal=(121.86,41.0055)if overview else (121.8599,41.0056)
        ids=trace(stream,old_start,old_sea,1004,scale)
        stop=ids.index(locate(stream,raoyang,scale))
        last=ids.index(locate(stream,tidal,scale))
        ch=xy(head,scale)
        ch[0]=stream[ids[0]][1][0]
        current=xy(tail,scale)
        current[-1]=stream[ids[0]][1][-1]
        assert ch[-1]==current[0]
        clear=set(ids[last+1:])
        stream[ids[0]]=1004,ch
        stream.append((1104,current))
        for n in range(1,last):
            # In the earlier view the Raoyang still drains toward the tidal
            # inlet but does not receive a second Liao trunk from the east.
            stream[ids[n]]=(1104 if overview or n<stop else 806,stream[ids[n]][1])
        g=line(stream,[ids[last]],scale)
        if overview:
            # The generalized mainland ring pinches and opens again here.
            # Use the final open-sea contact before the island-free outflow.
            cut=max(g.project(p)for p in sh.get_parts(g.intersection(coast[k].boundary)))
            trunk=substring(g,0,cut)
            historical=combine(carry,east_world.simplify(.001))
        else:
            trunk=first(g,coast[k])
            historical=carry
            # Keep the actual Daliao, Hun and Taizi connection in both eras.
            # Split its symbol at the observed intersection with NE 538.
            stream[eastern[0]]=806,xy(substring(b,0,b.project(finish)))
            # Preserve the original downstream reach divisions up to the
            # surveyed entrance to the estuary.
            for j,n in enumerate(eastern[1:],1):
                part=line(stream,[n])
                if part.intersects(coast[k].boundary):
                    stream[n]=806,xy(first(part,coast[k]))
                    clear.update(eastern[j+1:])
                    break
            stream.append((806,xy(lower)))
        stream[ids[last]]=(1104 if overview else 806,xy(trunk,scale))
        stream.append((3004,xy(historical,scale)))
        print(k,'modern west',trunk.coords[-1])
        blocks[k]=[row for i,row in enumerate(stream)if i not in clear]


def match_lower_levels(rows):
    """Carry the lower Liao's level through both tidal exits.

    Keep the narrower stroke of the reaches shared with the Daliao
    and Raoyang without dropping their display priority below the trunk.
    """
    for start,end in (((122.393,41.001),(122.0953,40.7912)),
                      ((121.8484,41.0844),(121.8487,40.9846))):
        for i in trace(rows,start,end,806,10000):
            rows[i]=804,rows[i][1]


def yalu(blocks,coast):
    # Avoid the small island sliver after reaching the already mapped inlet.
    for key in (NORTH,WORLD):
        n=key==NORTH
        rows=blocks[key]
        scale=10000 if n else 2000
        i=locate(rows,(124.365,40.0002 if n else 40.),scale,805)
        g=first(line(rows,[i],scale),coast[key])
        rows[i]=805,xy(g,scale)
        target=BAY if n else key
        r=blocks[target]
        ids=trace(r,(124.3001,39.9218)if n else(124.30,39.922),
                    (124.2733,39.8348)if n else (124.2735,39.835),805,scale)
        blocks[target]=[row for j,row in enumerate(r)if j not in ids]


def xiaoling(blocks,shore,work):
    from scipy.ndimage import distance_transform_edt,gaussian_filter1d
    from skimage.graph import MCP_Geometric
    with np.load(work/COVER)as src:
        assert tuple(src['origin'])==(14208,12000)
        mask=src['classes'][288:912,576:1220]
    wet=mask==80
    x0=120+(14208+576+.5)/12000
    y0=42-(12000+288+.5)/12000
    def cell(x,y):
        return round((y0-y)*12000),round((x-x0)*12000)
    # The bridge deck is class 50 across the whole channel. Restrict
    # passage to the two measured deck rows between the wet banks.
    water=wet.copy()
    assert (mask[153:155,415:421]==50).all()
    water[153:155,415:421]=True
    c=np.cos(np.radians(40.95))
    room=distance_transform_edt(water,sampling=[1.,c])
    cost=np.where(water,1+15/(room+1),np.inf)
    solver=MCP_Geometric(cost,sampling=[1.,c])
    start=(121.2629,40.9706)
    a,b=cell(*start),cell(121.2512,40.945)
    assert wet[a] and wet[b]
    solver.find_costs([a],[b])
    rr,cc=np.array(solver.traceback(b)).T
    p=np.c_[x0+cc/12000,y0-rr/12000]
    p=gaussian_filter1d(p,1.6,axis=0,mode='nearest')
    p[0]=start
    g=first(sh.LineString(p).simplify(.00007),shore)
    route=xy(g)
    pts=sh.get_coordinates(sh.segmentize(sh.LineString(np.array(route)/10000),.000035))
    r,c=np.array([cell(*q)for q in pts]).T
    assert all(water[i-1:i+2,j-1:j+2].any()for i,j in zip(r,c))
    print('Xiaoling',g.coords[-1],len(pts),'probes',int((mask[r,c]==50).sum()),'deck samples')
    rows=blocks[SMALL]
    rows[locate(rows,start)]=608,route


def dong(blocks,work,index):
    # Use measured reach junctions for the Xinfeng and Dong and for
    # the false fork between NE components at Shilong.
    g=ne_sources(work)
    with shapefile.Reader(str(work/(PREFIX+'shp')),encodingErrors='replace')as src:
        def run(*ids):
            return combine(*(sh.LineString(src.shape(i).points[::-1]) for i in ids))
        top=splice(g[454,0],run(15318))
        middle=splice(run(15268,15267,15266),g[454,0])
        arm=splice(run(15277).reverse(),g[454,1])
        trunk=splice(combine(top,middle),run(15194,15193,15192))
        north=run(15191,15215)
        lower=run(15216,15157,15025)
        assert north.coords[0]==trunk.coords[-1]
        # Same junction, one sampling cell apart in the source, width >200 m.
        assert src.record(15215).rid_dn_m==src.record(15216).reach_id
        assert sh.Point(north.coords[-1]).distance(sh.Point(lower.coords[0]))<.00034
        out=first(sh.LineString([*north.coords,*list(lower.coords)[1:]]),land(index)['river'])
    for key,i,path in [(EAST,0,trunk),(SOUTH,1,arm),(SOUTH,2,out.reverse())]:
        rows=blocks[key]
        seq=xy(g[454,i])
        k,=[j for j,(t,p)in enumerate(rows)if t==806 and p[0]==seq[0] and p[-1]==seq[-1]]
        rows[k]=806,round_line(path,[sh.Point(top.coords[-1])],10000)
    print('Dong',top.coords[-1],trunk.coords[-1],out.coords[-1])


def build(work,stage):
    index=jread(DATA/'pack-index.json')
    blocks={k:list(decode(v))for k,v in parts(index,{NORTH,WORLD,BAY,SMALL,EAST,SOUTH}).items()}
    if any(t==3004 for t,p in blocks[NORTH]):
        raise ValueError('Already processed. Start with the pre-Liao packs.')
    shore=north_shore(index)
    lower_liao(blocks,shore,work)
    match_lower_levels(blocks[NORTH])
    yalu(blocks,shore)
    xiaoling(blocks,shore[NORTH],work)
    dong(blocks,work,index)
    publish(stage,index,blocks)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    sub.add_parser('fetch').add_argument('work',type=Path)
    cmd=sub.add_parser('build')
    cmd.add_argument('work',type=Path)
    cmd.add_argument('stage',type=Path)
    args=p.parse_args()
    if args.action=='fetch':fetch(args.work)
    else:build(args.work,args.stage)
