"""Lower Yangtze lake references from ESA WorldCover 2021 v200 class 80.
  python tools/ming_lakes.py fetch work/cover
  python tools/ming_lakes.py build work/cover stage
Python 3.10+, Shapely 2, SciPy, NumPy, Rasterio, tifffile and requests.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
import argparse
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import shape,Polygon,Point
from shapely.geometry.polygon import orient
from rasterio.features import shapes
from rasterio.warp import transform_geom
from scipy.ndimage import label
from build import DATA,MOBILE,assets,jread,compact
from lake_shapes import make_shape
from vectors import decode,encode,SCALES
SCALE=SCALES['water']
LAKES=[
    (218,'太湖','tai',120.128,31.228,0,256),
    (927,'巢湖','chao',117.550,31.573,0,256),
    (928,'杭州西湖','west',120.146,30.246,2,128),
    (929,'杭州西湖（外湖示意）','west',120.146,30.246,1,128),
    (930,'东钱湖','dongqian',121.654,29.753,0,128),
]
WINDOWS={
    'chao':(117.185,31.375,117.900,31.805),
    'west':(120.080,30.185,120.199,30.295),
    'dongqian':(121.585,29.675,121.799,29.859),
    'tai_w':(119.815,30.875,120.000,31.600),
    'tai_e':(120.000,30.875,120.665,31.600),
}
def fetch(work,folders):
    import coast_windows as cw
    cw.OUT,cw.TILES=work,folders
    for name,bounds in WINDOWS.items():cw.window(name,bounds)

def classes(work,name):
    def read(key):
        w,s,e,n=WINDOWS[key]
        with np.load(work/(key+'.npz')) as f:
            assert np.allclose(f['origin'],(w,n),rtol=0,atol=1e-8)
            a=f['classes']
            assert a.shape==(round((n-s)*12000),round((e-w)*12000))
        return (w,n),a
    if name=='tai':
        origin,west=read('tai_w')
        (left,north),east=read('tai_e')
        assert north==origin[1] and abs(origin[0]+west.shape[1]/12000-left)<1e-8
        return origin,np.hstack((west,east))
    return read(name)

def component(mask,w,n,x,y,step=1):
    a,_=label(mask)
    i=a[int((n-y)*12000/step),int((x-w)*12000/step)]
    assert i,(x,y)
    connected=a==i
    assert not (connected[[0,-1]].any() or connected[:,[0,-1]].any())
    raw,=[shape(g) for g,v in shapes(connected.astype('uint8'),mask=connected,connectivity=4)if v==1]
    assert raw.is_valid and raw.area==int(connected.sum())
    return sh.transform(raw,lambda p:p*[step/12000,-step/12000]+[w,n])

def west_lake_mask(a,w,n):
    # At Su Causeway, most of the western basin had become fields before
    # the 1508 dredging. Gate only the narrow crossings in the 2021 mask.
    # Use the eastern main basin as a locator, not a full 1495 reconstruction.
    guide=[(30.231,120.1376),(30.235,120.1372),(30.237,120.1363),
           (30.239,120.1355),(30.241,120.1350),(30.244,120.1341),
           (30.247,120.1332),(30.250,120.1320),(30.253,120.1314),(30.255,120.1314)]
    y=np.arange(len(a))
    lat=n-(y+.5)/12000
    x=((np.interp(lat,*zip(*guide))-w)*12000).astype(int)
    sel=(lat>guide[0][0])&(lat<guide[-1][0])
    a[y[sel],x[sel]]=False

def lake(work,window,x,y,mode):
    (w,n),a=classes(work,window)
    wet=a==80
    if mode==1:west_lake_mask(wet,w,n)
    g=component(wet,w,n,x,y)
    holes=list(g.interiors)
    if mode==1:
        # Keep Gushan. The three landscaped islets took shape later.
        holes=[r for r in holes if Polygon(r).contains(Point(120.138,30.254))]
        assert len(holes)==1
        g=Polygon(g.exterior,holes)
    outer=g.simplify((1.65 if window=='chao'else .95)/12000,preserve_topology=True).exterior
    poly=Polygon(outer,holes)
    assert poly.is_valid
    result=orient(sh.set_precision(poly,1/SCALE),sign=-1)
    assert result.is_valid and len(result.interiors)==len(holes)
    assert result.contains(Point(x,y)) and abs(result.area/g.area-1)<.002
    return result

def tai_islands(work,outer):
    # Preserve the atlas shoreline and its river contact. Majority blocks
    # separate the modern narrow road bridge from the Xishan land mass.
    # Only use named and independently identifiable islands in the lake.
    (w,n),a=classes(work,'tai')
    land=(a!=80).reshape(a.shape[0]//3,3,a.shape[1]//3,3).sum(axis=(1,3))>=5
    holes=[]
    for x,y in [(120.26,31.124),(120.29083,31.02813),(120.28179,31.24754)]:
        raw=component(land,w,n,x,y,3)
        isle=sh.set_precision(Polygon(raw.exterior).simplify(3.4/12000),1/SCALE)
        assert isle.contains(Point(x,y)) and outer.contains(isle)
        holes.append(isle.exterior)
    poly=orient(Polygon(outer.exterior,holes),sign=-1)
    assert poly.is_valid
    return poly

def rings(poly,mode):
    return [(mode,list(map(tuple,np.rint(np.asarray(r.coords)*SCALE).astype(int).tolist())))
            for r in [poly.exterior,*poly.interiors]]

def build(work,stage):
    groups={k:v for k,v in jread(DATA/'pack-index.json').items() if any(n=='water_0_0'for n,s in v)}
    before=next(b for k,b in assets(groups)if k=='water_0_0')
    rows=list(decode(before))
    basins={r[0]:r for r in jread(MOBILE/'basin/index.json')}
    wdir,bdir=[stage/'data/mobile'/k for k in ('water','basin')]
    for folder in (wdir,bdir):folder.mkdir(parents=True,exist_ok=True)
    previous=[Polygon(np.asarray(p)/SCALE)for t,p in rows]
    old=basins[218][1]=='Tai Hu'
    assert old or basins[218][1]=='太湖'
    checks=[]
    for i,name,key,x,y,mode,n in LAKES:
        if key=='tai':
            first,=[j for j,g in enumerate(previous)if g.contains(Point(x,y))]
            poly=tai_islands(work,previous[first])
            parts=rings(poly,mode)
            assert Polygon(parts[0][1]).equals(Polygon(rows[first][1]))
            additions=parts[1:]
        else:
            poly=lake(work,key,x,y,mode)
            parts=rings(poly,mode)
            additions=parts
            assert (i not in basins) if old else basins[i][1:3]==[name,mode]
        if old:
            if key!='tai':assert not any(poly.intersects(r)for r in previous),name
            pos=len(rows)
            rows.extend(additions)
        else:
            pos=rows.index(additions[0])
            assert rows[pos:pos+len(additions)]==additions
        if key!='tai':first=pos
        # make_shape uses two states. Mode 1 shares the common format but
        # is visible only on the historical map, independently of Mexico.
        feature={'name':name,'modern':mode==2,'basin':i}
        entry=make_shape([(2 if mode==2 else 0,p)for t,p in parts],feature,bdir,n=n)
        entry[2]=mode
        basins[i]=entry
        km2=shape(transform_geom('EPSG:4326','EPSG:6933',poly)).area/1e6
        checks.append(dict(basin=i,name=name,mode=mode,lon=x,lat=y,km2=round(km2,4),
                           first=first,addition=pos,count=len(additions),holes=len(poly.interiors),
                           bounds=[round(v,5)for v in poly.bounds]))
    body=encode(rows)
    assert list(decode(body))==rows
    (wdir/'0_0.bin').write_bytes(body)
    for folder,value in ((wdir,[[0,0,len(body),sum(len(p) for t,p in rows)]]),(bdir,list(basins.values()))):
        (folder/'index.json').write_bytes((compact(value)+'\n').encode())
    (stage/'ming-lake-check.json').write_bytes((compact(checks)+'\n').encode())
    print('Water bytes',len(before),'->',len(body),'shore-distance bytes',sum(basins[r['basin']][-1]for r in checks))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest='action',required=True)
    p=cmd.add_parser('fetch')
    p.add_argument('work',type=Path)
    p.add_argument('--tiles',type=Path,nargs='*',default=[])
    p=cmd.add_parser('build')
    p.add_argument('work',type=Path)
    p.add_argument('stage',type=Path)
    args=parser.parse_args()
    if args.action=='fetch':fetch(args.work,args.tiles)
    else:build(args.work,args.stage)

if __name__=='__main__':main()
