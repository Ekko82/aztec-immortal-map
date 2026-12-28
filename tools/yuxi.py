"""Recover the displayed Chao Lake–Yangtze connection from ESA open water.

Run in the atlas root after applying the Chao Lake mask.
  python tools/yuxi.py fetch work/cover
  python tools/yuxi.py build work/cover stage
Read-only inputs. Needs NumPy, SciPy, Shapely 2, scikit-image, and (fetch
only) requests + tifffile. The historical layer uses a present-day locator,
not a surveyed 15th-century bed. See the atlas note on the Yuxi River.

© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium, CC BY 4.0, doi:10.5281/zenodo.7254221.
Branch cross-check: SWORD v17c, doi:10.5281/zenodo.23870877, CC BY 4.0.
"""
import argparse
from pathlib import Path
import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree
from skimage.graph import route_through_array
from shapely.geometry import Point,LineString,Polygon
from shapely.ops import substring
from build import INDEX,assets,jread,compact
from vectors import SCALES,decode,encode

ORIGIN=np.array([117.81,31.63])
GRID=np.array([12000,-12000])
PIXEL_M=np.array([7.92,9.24])
TILE='river_115_30_3'
TRUNK='river_110_30_3'
WINDOWS={'yuxi_upper':(117.81,31.375,117.9,31.630),'yuxi':(117.9,31.33,118.35,31.585)}
# Interior search windows, NOT line vertices. Follow the south branch
# past Huangluo and Yuncao, not the northerly Niutun floodway.
HINTS=[(117.835,31.5953),(117.875,31.565),(117.899,31.548),
       (117.929,31.529),(117.950,31.520),(117.955,31.489),(117.965,31.461),
       (117.985,31.441),(118.06,31.424),(118.143,31.405),(118.207,31.391),
       (118.265,31.377),(118.287,31.392),(118.296,31.417),(118.308,31.426)]

def fetch(work,folders):
    import coast_windows as cw
    cw.OUT,cw.TILES=work,folders
    for key,bounds in WINDOWS.items():
        if key=='yuxi_upper' and (work/'chao.npz').exists():continue
        cw.window(key,bounds)

def water(work):
    grid=np.zeros((3600,6480),dtype=bool)
    for key,(w,s,e,n) in WINDOWS.items():
        # Reuse the east edge of the larger lake window where available.
        if key=='yuxi_upper' and (work/'chao.npz').exists():key='chao'
        with np.load(work/(key+'.npz')) as f:
            assert str(f['tile'])=='N30E117'
            i,j=np.rint(([w,n]-f['origin'])*GRID).astype(int)
            x,y=np.rint(([w,n]-ORIGIN)*GRID).astype(int)
            width,height=np.rint((np.array([e,s])-[w,n])*GRID).astype(int)
            assert min(i,j,x,y)>=0
            grid[y:y+height,x:x+width]=f['classes'][j:j+height,i:i+width]==80
    return grid

def trace(wet):
    path=[]
    for x,y in np.rint((HINTS-ORIGIN)*GRID-.5).astype(int):
        # Refine the local guide to a broad open-water pixel near it.
        u,v=x-25,y-25
        d=distance_transform_edt(wet[v:y+26,u:x+26],sampling=PIXEL_M[::-1])
        row,col=np.ogrid[-25:26,-25:26]
        score=np.minimum(d,115)-1.15*np.hypot(row,col)
        j,i=np.unravel_index(np.argmax(score),score.shape)
        q=[int(u+i),int(v+j)]
        assert wet[q[1],q[0]]
        if not path:path.append(q);continue
        p=path[-1]
        x0,y0=np.maximum(np.minimum(p,q)-105,0)
        x1,y1=np.minimum(np.maximum(p,q)+106,wet.shape[::-1])
        sub=wet[y0:y1,x0:x1]
        shore=distance_transform_edt(sub,sampling=PIXEL_M[::-1])
        dry=distance_transform_edt(~sub,sampling=PIXEL_M[::-1])
        # Prefer the middle of a real channel. Narrow interruptions in the
        # class-80 mask (e.g. crossings) cost more than flowing through water.
        cost=.22+65/(shore+2)+.32*dry
        cost[dry>23]=np.inf
        cells,_=route_through_array(cost,(p[1]-y0,p[0]-x0),(q[1]-y0,q[0]-x0))
        path.extend([[int(x+x0),int(y+y0)]for y,x in cells[1:]])
    return LineString((np.array(path)+.5)/GRID+ORIGIN)

def geometry(records,wet):
    def find(layer,test):
        scale=SCALES[layer.split('_')[0]]
        line,=[p for t,p in records[layer] if test(t,p)]
        return np.array(line)/scale
    lake=Polygon(find('water_0_0',lambda t,p:t==0 and Polygon(p).contains(Point(11755000,3157300))))
    trunk=LineString(find(TRUNK,lambda t,p:t==1003 and p[0]==(1142916,305648) and p[-1]==(1200555,319603)))
    # A small overlap is hidden by the lake fill. The other end meets the
    # displayed Yangtze, not the far edge of the modern channel.
    line=LineString(np.round(trace(wet).simplify(.00012).coords,4))
    out=line.intersection(lake.exterior)
    into=line.intersection(trunk)
    assert out.geom_type==into.geom_type=='Point' and not (out.is_empty or into.is_empty)
    part=substring(line,line.project(out)-.00024,line.project(into))
    river=LineString(np.round(part.coords,4))
    assert river.is_simple and lake.contains(Point(river.coords[0]))
    turns=np.diff(np.asarray(river.coords),axis=0)*PIXEL_M
    assert np.all((turns[1:]*turns[:-1]).sum(axis=1)>0),'Check for a turn into a side channel'
    assert river.intersects(trunk) and trunk.distance(Point(river.coords[-1]))<.00007
    return river,lake,trunk

def build(work,stage):
    keys={TILE,TRUNK,'water_0_0'}
    groups={k:v for k,v in jread(INDEX).items() if any(n in keys for n,s in v)}
    records={k:list(decode(b))for k,b in assets(groups)if k in keys}
    wet=water(work)
    river,lake,trunk=geometry(records,wet)
    # 4–5 m regular checks; report pixel-centre distances, not positional
    # accuracy of the imagery or a reconstruction of the historical river.
    xy=np.column_stack(np.nonzero(wet))[:,::-1]
    tree=cKDTree(xy*PIXEL_M)
    def distances(g):
        pts=np.asarray(g.segmentize(.00004).coords)
        pixels=np.rint((pts-ORIGIN)*GRID-.5).astype(int)
        dist=tree.query(pixels*PIXEL_M)[0]
        return dict(samples=len(pts),waterFraction=round(float(np.mean(dist==0)),5),
                    p50_m=round(float(np.median(dist)),2),max_m=round(float(dist.max()),2))
    stats=distances(river)
    assert stats['waterFraction']>.99 and stats['max_m']<24,stats
    rows=records[TILE]
    points=list(map(tuple,np.rint(np.asarray(river.coords[::-1])*SCALES['river']).astype(int).tolist()))
    i,=[j for j,(t,p)in enumerate(rows)if t==607 and
        ((p[0],p[-1])==((1182986,314291),(1179555,314980)) or p==points)]
    old=LineString(np.asarray(rows[i][1])/SCALES['river'])
    rows[i]=(607,points)
    body=encode(rows)
    assert list(decode(body))==rows
    x,y=zip(*(q for _,p in rows for q in p))
    ext=[v/SCALES['river']for v in (min(x),min(y),max(x),max(y))]
    dest=stage/'data/mobile/river'
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'115_30_3.bin').write_bytes(body)
    result=dict(key=TILE,row=i,index=[115,30,3,len(body),len(x)],extent=ext,vertices=len(points),
                start=river.coords[0],end=river.coords[-1],previous=distances(old),candidate=stats)
    (stage/'yuxi-check.json').write_bytes((compact(result)+'\n').encode())
    print(result)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest='action',required=True)
    p=cmd.add_parser('fetch')
    p.add_argument('work',type=Path)
    p.add_argument('--tiles',nargs='*',type=Path,default=[])
    p=cmd.add_parser('build')
    p.add_argument('work',type=Path)
    p.add_argument('stage',type=Path)
    args=parser.parse_args()
    if args.action=='fetch':fetch(args.work,args.tiles)
    else:build(args.work,args.stage)
