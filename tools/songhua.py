"""Extract the modern Songhua Lake shoreline from ESA WorldCover 2021 v200.

Run from the atlas root. Read-only input, separate staging folder.
  python tools/songhua.py fetch work/N42E126.npz
  python tools/songhua.py build work/N42E126.npz stage
The build also accepts a local ESA_WorldCover_10m_2021_v200_N42E126_Map.tif.
Input may be the old single-ring Songhua Hu in v1.4.2 or the published
modern-only lake. The reservoir is always emitted as modern-only.
Python 3.10+, NumPy, Shapely 2, SciPy, rasterio. The optional fetch uses
requests and tifffile and reads only the relevant compressed COG tile rows.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
from pathlib import Path
import argparse
import numpy as np

WEST, NORTH, SCALE = 126, 45, 12000
WINDOW = 7200, 12960, 20400, 23400  # 126.60..127.70 E and 43.05..43.92 N
URL = ('https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/'
       'ESA_WorldCover_10m_2021_v200_N42E126_Map.tif')


def fetch(output):
    from concurrent.futures import ThreadPoolExecutor
    import io
    import tifffile
    import requests
    def read(span):
        a,b=span
        with requests.get(URL,headers={'Range':f'bytes={a}-{b}','Accept-Encoding':'identity'},
                          timeout=60,stream=True) as result:
            result.raise_for_status()
            if result.status_code!=206 or not result.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):
                raise ValueError('Expected a COG range, not a full tile')
            return result.content
    l,t,r,b=WINDOW
    classes=np.empty((b-t,r-l),np.uint8)
    with tifffile.TiffFile(io.BytesIO(read((0,65535)))) as f:
        p=f.pages[0]
        assert p.shape==(36000,36000) and p.tilewidth==p.tilelength==1024
        assert p.tags['ModelTiepointTag'].value[3:5]==(WEST,NORTH)
        assert abs(p.tags['ModelPixelScaleTag'].value[0]*SCALE-1)<1e-8
        spans=[]
        for j in range(t//1024,(b-1)//1024+1):
            first=j*36+l//1024
            last=j*36+(r-1)//1024
            spans.append((p.dataoffsets[first],p.dataoffsets[last]+p.databytecounts[last]-1,first,last))
        print('Compressed bytes in',len(spans),'COG ranges:',sum(v-u+1 for u,v,_,_ in spans),flush=True)
        with ThreadPoolExecutor(max_workers=4)as pool:
            for (start,_,first,last),chunk in zip(spans,pool.map(read,[s[:2]for s in spans])):
                for i in range(first,last+1):
                    offset=p.dataoffsets[i]-start
                    pix=p.decode(chunk[offset:offset+p.databytecounts[i]],i)[0][0,:,:,0]
                    x,y=i%36*1024,i//36*1024
                    left,top,right,bottom=max(x,l),max(y,t),min(x+1024,r),min(y+1024,b)
                    classes[top-t:bottom-t,left-l:right-l]=pix[top-y:bottom-y,left-x:right-x]
    output.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(output,classes=classes,origin=[l,t])
    print('Saved',output,classes.shape,np.count_nonzero(classes==80),'permanent water pixels')


def cover(tile):
    l,t,r,b=WINDOW
    if tile.suffix.lower()=='.npz':
        with np.load(tile)as f:
            assert tuple(f['origin'])==(l,t)
            classes=f['classes']
            assert classes.shape==(b-t,r-l)
            return classes==80
    import rasterio
    from rasterio.windows import Window
    with rasterio.open(tile)as f:
        assert f.crs.to_epsg()==4326 and f.shape==(36000,36000)
        assert np.allclose(tuple(f.transform)[:6],(1/SCALE,0,WEST,0,-1/SCALE,NORTH),rtol=0,atol=1e-10)
        return f.read(1,window=Window(l,t,r-l,b-t))==80


def pixel(x,y):
    return round((x-WEST)*SCALE)-WINDOW[0],round((NORTH-y)*SCALE)-WINDOW[1]


def connected(wet):
    """Only the open water connected to the centre, without bridging any land."""
    from scipy.ndimage import label
    west,north=pixel(126.66,43.81)
    east,south=pixel(127.30,43.12)
    work=wet[north:south,west:east].copy()
    # Classification alone cannot distinguish an inlet from the reservoir.
    # Stop at narrow sections just lakeward of the Huifa confluence, on
    # the northeast arm and on a southern tributary. Past these gates
    # narrow channels are already shown by the unchanged river network.
    for w,e,lat in [(126.95,126.972,43.1285),(127.236,127.256,43.614),
                    (127.023,127.035,43.1465)]:
        x,y=pixel(w,lat)
        u,_=pixel(e,lat)
        work[y-north,x-west:u-west]=False
    x,y=pixel(126.794,43.628)
    labels,_=label(work)
    seed=labels[y-north,x-west]
    assert seed
    mask=labels==seed
    assert not any(map(np.any,(mask[0],mask[-1],mask[:,0],mask[:,-1])))
    return mask,west+WINDOW[0],north+WINDOW[1]


def shoreline(mask,left,top):
    import shapely as sh
    from shapely.geometry import shape,Polygon
    from shapely.geometry.polygon import orient
    from rasterio.features import shapes
    from vectors import SCALES
    parts=[shape(g)for g,value in shapes(mask.astype('uint8'),mask=mask,connectivity=4)if value==1]
    assert len(parts)==1 and parts[0].is_valid and parts[0].area==mask.sum()
    original=sh.transform(parts[0],lambda p:(p+[left,top])*[1/SCALE,-1/SCALE]+[WEST,NORTH])
    # Simplify the outer shore only. Even single non-water cells enclosed
    # by water stay unpainted; such cells are not a count of named islands.
    exterior=original.simplify(1.32/SCALE,preserve_topology=True).exterior
    simplified=Polygon(exterior,original.interiors)
    assert simplified.is_valid
    poly=orient(sh.set_precision(simplified,1/SCALES['water']),sign=-1)
    assert poly.is_valid and poly.geom_type=='Polygon' and len(poly.interiors)==len(original.interiors)
    assert abs(poly.area/original.area-1)<.001
    return original,poly


def rings(poly):
    from vectors import SCALES
    result=[]
    for ring in [poly.exterior,*poly.interiors]:
        xy=np.rint(np.asarray(ring.coords)*SCALES['water']).astype(int).tolist()
        result.append((2,list(map(tuple,xy))))
    return result


def replace_lake(rows,basins,updated):
    import shapely as sh
    from vectors import SCALES
    pos=next(i for i,row in enumerate(basins)if row[0]==231)
    basin=basins[pos]
    assert basin[1] in ('Songhua Hu','松花湖') and basin[2] in (0,2) and basin[9]=='shape'
    anchor=sh.Point(126.794,43.628)
    slot=None
    previous=[]
    zone=sh.box(126.65,43.11,127.31,43.82)
    for i,(mode,xy)in enumerate(rows):
        coords=np.asarray(xy)/SCALES['water']
        ring=sh.Polygon(coords)
        if not zone.intersects(ring):continue
        assert mode==basin[2] and zone.contains(ring),i
        if ring.contains(anchor):
            assert slot is None
            slot=i
            outer=ring
        else:
            # Allow this same release to be rebuilt after publication.
            assert slot is not None and mode==2 and outer.contains(ring) and sh.is_ccw(ring.exterior),i
            previous.append(i)
    assert slot is not None
    rows[slot]=updated[0]
    if previous:
        assert len(previous)==len(updated)-1
        for i,r in zip(previous,updated[1:]):rows[i]=r
    else:rows.extend(updated[1:])
    return pos


def produce(tile,stage):
    import shapely as sh
    from build import assets,jread,compact,DATA,MOBILE
    from vectors import decode,encode
    from lake_shapes import make_shape
    mask,l,t=connected(cover(tile))
    _,poly=shoreline(mask,l,t)
    assert poly.contains(sh.Point(126.794,43.628))
    updated=rings(poly)
    index=jread(DATA/'pack-index.json')
    packs={k:v for k,v in index.items()if any(name=='water_0_0'for name,n in v)}
    before=next(b for key,b in assets(packs)if key=='water_0_0')
    rows=list(decode(before))
    basins=jread(MOBILE/'basin/index.json')
    pos=replace_lake(rows,basins,updated)
    body=encode(rows)
    assert list(decode(body))==rows
    descriptor={'name':'松花湖','modern':True,'basin':231}
    wdir,bdir=[stage/'data/mobile'/k for k in ('water','basin')]
    for folder in (wdir,bdir):folder.mkdir(exist_ok=True,parents=True)
    basins[pos]=make_shape(updated,descriptor,bdir,n=512)
    (wdir/'0_0.bin').write_bytes(body)
    for folder,value in [(wdir,[[0,0,len(body),sum(len(p)for _,p in rows)]]),(bdir,basins)]:
        (folder/'index.json').write_text(compact(value)+'\n',encoding='utf8',newline='\n')
    print('Permanent water cells:',int(mask.sum()),'inner rings:',len(poly.interiors),
          'water bytes:',len(body),'relative shore-distance bytes:',basins[pos][-1])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest='action',required=True)
    cmd.add_parser('fetch').add_argument('output',type=Path)
    p=cmd.add_parser('build')
    p.add_argument('tile',type=Path)
    p.add_argument('stage',type=Path)
    args=parser.parse_args()
    if args.action=='fetch':fetch(args.output)
    else:produce(args.tile,args.stage)
