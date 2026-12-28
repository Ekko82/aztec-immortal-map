"""Volcanic lakes in NE Asia: extract open water from ESA WorldCover v200.

  python tools/volcanic_lakes.py fetch work/cover
  python tools/volcanic_lakes.py build work/cover stage
The fetch step also supports --tiles <local folders> for local 3° GeoTIFFs.
Uses NumPy, Shapely 2, Rasterio, SciPy, tifffile, requests.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
import argparse
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import shape
from shapely.geometry.polygon import orient
from rasterio.features import shapes
from rasterio.warp import transform_geom
from scipy.ndimage import label
from build import DATA, MOBILE, assets, jread, compact
from lake_shapes import make_shape
from vectors import SCALES, decode, encode

WINDOWS = {
    'changbai_n':(128.005,42.000,128.100,42.050),
    'changbai_s':(128.005,41.965,128.100,42.000),
    'fuji':(138.550,35.425,138.810,35.555),
    'yamanaka':(138.810,35.385,138.935,35.455),
    'toya':(140.740,42.540,140.980,42.690),
    'shikotsu':(141.220,42.690,141.500,42.860),
}

# ID, display name, window, interior sample/label (not a surveyed centre), grid.
LAKES = [
    (919,'长白山天池','changbai',128.053,42.005,128),
    (920,'本栖湖','fuji',138.587,35.464,128),
    (921,'精进湖','fuji',138.6085,35.491,64),
    (922,'富士西湖','fuji',138.684,35.498,64),
    (923,'河口湖','fuji',138.761,35.516,128),
    (924,'山中湖','yamanaka',138.871,35.417,128),
    (925,'洞爷湖','toya',140.893,42.601,128),
    (926,'支笏湖','shikotsu',141.344,42.769,128),
]
RES = 12000
SCALE = SCALES['water']


def fetch(work, folders):
    import coast_windows as cw
    cw.OUT,cw.TILES = work,folders
    for name, bounds in WINDOWS.items():
        cw.window(name,bounds)


def classes(work, name):
    def read(key):
        w,s,e,n=WINDOWS[key]
        with np.load(work/(key+'.npz')) as f:
            assert np.allclose(f['origin'],(w,n),rtol=0,atol=1e-8)
            a=f['classes']
            assert a.shape==(round((n-s)*RES),round((e-w)*RES))
        return (w,n),a
    if name=='changbai':
        origin,top=read('changbai_n')
        (left,north),bottom=read('changbai_s')
        assert left==origin[0] and abs(origin[1]-len(top)/RES-north)<1e-8
        # Join the two GeoTIFF windows before connected-component labelling.
        return origin,np.vstack((top,bottom))
    return read(name)


def outline(work, window, lon, lat):
    (w,n),a=classes(work,window)
    ids,_=label(a==80)
    seed=ids[int((n-lat)*RES),int((lon-w)*RES)]
    assert seed,window
    mask=ids==seed
    assert not (mask[[0,-1]].any() or mask[:,[0,-1]].any()),window
    raw,=[shape(g) for g,v in shapes(mask.astype('uint8'),mask=mask,connectivity=4) if v==1]
    assert raw.is_valid and raw.area==mask.sum()
    original=sh.transform(raw,lambda xy:xy*[1/RES,-1/RES]+[w,n])
    # Keep every enclosed non-water ring, including small classification gaps.
    # Use a finer tolerance for tiny Shoji. Do not expand to match a gazetteer.
    tolerance=.55 if raw.area<10000 else 1.15
    bank=original.simplify(tolerance/RES,preserve_topology=True).exterior
    poly=sh.Polygon(bank,original.interiors)
    assert poly.is_valid
    poly=orient(sh.set_precision(poly,1/SCALE),sign=-1)
    assert poly.is_valid and len(poly.interiors)==len(original.interiors)
    assert poly.contains(sh.Point(lon,lat)) and abs(poly.area/original.area-1)<.005
    return poly,int(raw.area)


def rings(poly):
    return [(0,list(map(tuple,np.rint(np.asarray(r.coords)*SCALE).astype(int).tolist())))
            for r in [poly.exterior,*poly.interiors]]


def build(work,stage):
    current=jread(MOBILE/'basin/index.json')
    basins={r[0]:r for r in current}
    groups={k:v for k,v in jread(DATA/'pack-index.json').items() if any(name=='water_0_0' for name,_ in v)}
    before=next(b for key,b in assets(groups) if key=='water_0_0')
    rows=list(decode(before))
    existing=[sh.Polygon(np.asarray(p)/SCALE) for t,p in rows]
    wdir,bdir=[stage/'data/mobile'/k for k in ('water','basin')]
    for folder in (wdir,bdir):folder.mkdir(exist_ok=True,parents=True)
    checks=[]
    for number,name,window,lon,lat,n in LAKES:
        poly,cells=outline(work,window,lon,lat)
        parts=rings(poly)
        hits=[j for j,p in enumerate(existing) if p.intersects(poly)]
        if number in basins:
            # A current installation must rebuild in place without duplicates.
            assert basins[number][1:3]==[name,0] and hits,name
            first=hits[0]
            assert rows[first:first+len(parts)]==parts and len(hits)==len(parts),name
        else:
            assert not hits,(name,hits)
            first=len(rows)
            rows.extend(parts)
            existing.extend(sh.Polygon(np.asarray(p)/SCALE) for t,p in parts)
        feature={'name':name,'basin':number,'modern':False}
        basins[number]=make_shape(parts,feature,bdir,n=n)
        area=shape(transform_geom('EPSG:4326','EPSG:6933',poly)).area/1e6
        checks.append(dict(name=name,basin=number,lon=lon,lat=lat,mode=0,cells=cells,
            km2=round(area,4),firstRing=first,holes=len(parts)-1,
            bounds=[round(x,5) for x in poly.bounds],points=sum(len(p) for t,p in parts)))
    body=encode(rows)
    assert list(decode(body))==rows
    (wdir/'0_0.bin').write_bytes(body)
    for folder,value in [(wdir,[[0,0,len(body),sum(len(p)for _,p in rows)]]),(bdir,list(basins.values()))]:
        (folder/'index.json').write_bytes((compact(value)+'\n').encode())
    (stage/'volcanic-check.json').write_bytes((compact(checks)+'\n').encode())
    print('Water bytes:',len(before),'->',len(body),'shore-distance bytes:',sum(basins[c['basin']][-1] for c in checks))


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


if __name__=='__main__':
    main()
