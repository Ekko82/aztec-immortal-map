"""Replace the three former Pánuco lake outlines using ESA WorldCover 2021 v200.

python tools/panuco_lakes.py ESA_WorldCover_10m_2021_v200_N21W099_Map.tif stage
python tools/panuco_lakes.py N21W099.npz stage      # optional fetch_cover.py subset

Inputs are read from the atlas packs and the native WorldCover class map.
Only the staging directory is written. All depth fields are shore-distance
illustrations with no measured depths or historical water-level inference.

© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.windows import Window
from scipy import ndimage as ndi
import shapely as sh
from shapely.affinity import scale
from shapely.geometry import Polygon, shape, Point
from shapely.geometry.polygon import orient

from build import DATA, MOBILE, assets, compact, jread
from lake_shapes import make_shape
from vectors import decode, encode, SCALES

# Existing water slots stay in place. Append holes and separate lagoons at
# the end so ring references elsewhere in the atlas remain valid.
# (label, basin id, old water record, seed, work window, erosion radius in cells)
LAKES = [
    ('普韦布洛维耶霍潟湖', 165, 483, (-97.88,22.14), (-97.947,22.064,-97.80,22.219), 6),
    ('奇拉潟湖', 166, 484, (-98.09,22.224), (-98.158,22.152,-98.013,22.27), 0),
    ('马兰湖湿地', 364, 1107, (-98.38342,22.11417), (-98.424,22.099,-98.318,22.1935), 0),
    ('托尔图加潟湖', 914, None, (-98.12992,22.3385), (-98.26,22.267,-98.05,22.48), 0),
    ('昌帕扬潟湖', 915, None, (-98.07879,22.40669), (-98.22,22.317,-97.90,22.535), 0),
    ('柴雷尔潟湖', 916, None, (-97.95874,22.26062), (-98.014,22.220,-97.873,22.325), 15),
    ('塔梅西河潟湖群', 917, None, (-98.014,22.329), (-98.061,22.295,-97.967,22.355), 0),
    ('塔梅西河潟湖群', 918, None, (-97.93125,22.31058), (-97.955,22.276,-97.898,22.338), 0),
]
SCALE=12000
TILE=(4800,17160,15120,25560)

def pixel(x,y):
    return round((x+99)*SCALE),round((24-y)*SCALE)

def cover(path):
    l,t,r,b=TILE
    if path.suffix=='.npz':
        with np.load(path) as f:
            assert tuple(f['origin'])==(l,t)
            values=f['classes']
            assert values.shape==(b-t,r-l)
            return values
    with rasterio.open(path) as f:
        assert f.crs.to_epsg()==4326 and f.shape==(36000,36000)
        assert np.allclose(tuple(f.transform)[:6],(1/SCALE,0,-99,0,-1/SCALE,24),rtol=0,atol=1e-10)
        return f.read(1,window=Window(l,t,r-l,b-t))

def connected(wet, point, radius):
    # Where a lagoon drains directly into the river network, require the
    # broad core to be connected, then grow back only over classified water.
    core=ndi.binary_erosion(wet,iterations=radius) if radius else wet
    groups,_=ndi.label(core)
    seed=groups[point]
    assert seed
    keep=groups==seed
    if radius:
        keep=ndi.binary_dilation(keep,iterations=radius*2,mask=wet)
    return keep,groups

def masks(values, spec):
    name,basin,slot,seed,bounds,radius=spec
    left,bottom=pixel(*bounds[:2])
    right,top=pixel(*bounds[2:])
    l,t,r,b=TILE
    assert l<=left<right<=r and t<=top<bottom<=b
    wet=values[top-t:bottom-t,left-l:right-l]==80
    x,y=pixel(*seed)
    main,groups=connected(wet,(y-top,x-left),radius)
    components=[main]
    # Seasonal Marland has no continuous lake-sized water body in this
    # observation. Keep the separated larger pools, never its dry basin.
    if slot==1107:
        counts=np.bincount(groups.ravel())
        for k in np.argsort(-counts):
            if k==0 or k==groups[y-top,x-left] or counts[k]<1250:continue
            components.append(groups==k)
    for keep in components:
        assert not keep[0].any() and not keep[-1].any()
        assert not keep[:,0].any() and not keep[:,-1].any()
        # Suppress speckle below 32 pixels (about a quarter hectare).
        holes=ndi.binary_fill_holes(keep)&~keep
        regions,_=ndi.label(holes)
        count=np.bincount(regions.ravel())
        clean=keep | (holes & (count[regions]<(8 if slot==1107 else 32)))
        yield left,top,keep,clean,wet

def waterpoly(left,top,mask):
    # Build full footprints on the integer grid to avoid diagonal bridges.
    geo=[shape(g)for g,v in shapes(mask.astype('uint8'),mask=mask,connectivity=4) if v==1]
    assert len(geo)==1
    p=geo[0]
    if not p.is_valid:
        p=p.buffer(0)
    assert p.is_valid and p.geom_type=='Polygon' and abs(p.area-mask.sum())<.5
    return sh.transform(p,lambda xy: (xy+[left,top])*[1/SCALE,-1/SCALE]+[-99,24])

def metric(p,latitude):
    phi=math.radians(latitude)
    return scale(p,111412.84*math.cos(phi)-93.5*math.cos(3*phi),
                 111132.92-559.82*math.cos(2*phi),origin=(0,0))

def reduce(p,tolerance):
    q=p.simplify(tolerance/SCALE,preserve_topology=True)
    q=sh.set_precision(q,1/SCALES['water'])
    assert q.is_valid and q.geom_type=='Polygon' and len(q.interiors)==len(p.interiors)
    return orient(q,sign=-1)

def rings(poly,mode):
    for ring in [poly.exterior,*poly.interiors]:
        a=np.rint(np.array(ring.coords)*SCALES['water']).astype(int).tolist()
        yield mode, [tuple(pt)for pt in a]

def load(name):
    subset={k:v for k,v in jread(DATA/'pack-index.json').items() if any(row[0]==name for row in v)}
    return next(b for key,b in assets(subset) if key==name)

def store(path, value):
    path.write_text(compact(value)+'\n', encoding='utf8',newline='\n')

def summarize_original(wc, record):
    coords=np.array(record[1])/SCALES['water']
    poly=Polygon(coords)
    w,s,e,n=poly.bounds
    a,b=pixel(w,n)
    c,d=pixel(e,s)
    xs=(np.arange(a,c)+.5)/SCALE-99
    ys=24-(np.arange(b,d)+.5)/SCALE
    inside=sh.contains_xy(poly,xs,ys[:,None])
    hits=wc[b-TILE[1]:d-TILE[1],a-TILE[0]:c-TILE[0]][inside]
    return dict(oldVertices=len(coords),oldKm2=round(metric(poly,poly.centroid.y).area/1e6,3),
                cover80Percent=round(float((hits==80).mean()*100),3),
                crop40Percent=round(float((hits==40).mean()*100),3))

def produce(tile,stage):
    wc=cover(tile)
    wdir,bdir=[stage/'data/mobile'/k for k in ('water','basin')]
    for folder in [wdir,bdir]:folder.mkdir(parents=True,exist_ok=True)
    source=list(decode(load('water_0_0')))
    basins={r[0]:r for r in jread(MOBILE/'basin/index.json')}
    # v1.3.3 was the source. The updated atlas can regenerate its own
    # replacements from the same official raster without duplicating them.
    # Keep any later appends at their original indices as well.
    updated=all(k in basins for k in range(914,919))
    if updated:
        assert len(source)>=2132
        assert [source[i][1][0] for i in (483,484,1107,1870,2131)]==[
            (-9788975,2220867),(-9808433,2225775),(-9837725,2211133),
            (-9794233,2218642),(-9793400,2228942)]
    else:
        assert len(source)==1870 and not set(basins).intersection(range(914,919))
        assert [source[i][1][0] for i in (483,484,1107)]==[
            (-9782500,2210215),(-9802752,2221931),(-9838219,2208912)]
    old=source[:1870]
    revised=old.copy()
    coast=[Polygon(np.array(p)/SCALES['coast'])for t,p in decode(load('coast_-100_20'))]
    land=next(g for g in coast if g.contains(Point(-98.183,22.05)))
    replaced={spec[2] for spec in LAKES if spec[2] is not None}
    bounds=sh.box(-98.46,22.06,-97.78,22.54)
    for i,(tag,p) in enumerate(old):
        if i not in replaced:
            assert not bounds.intersects(Polygon(np.array(p)/SCALES['water'])),i
    summary=[]
    drawn=[]
    for spec in LAKES:
        name,basin,slot,seed,window,radius=spec
        # Recent drought fragments of the Marland wetland are not a
        # reconstruction of earlier high-water shores. Show in modern mode.
        mode=2 if basin==364 else 0
        log=dict(name=name,basin=basin,slot=slot,seed=seed,mode=mode,parts=[])
        if slot is not None and not updated:
            log.update(summarize_original(wc,old[slot]))
        for j,(left,top,keep,clean,wet)in enumerate(masks(wc,spec)):
            p=waterpoly(left,top,clean)
            q=reduce(p,1.25 if slot==1107 else 1.7)
            assert land.contains(q) and all(q.disjoint(g)for g in drawn)
            assert all(q.disjoint(g)for g in coast if g is not land)
            assert j or q.contains(Point(seed))
            drawn.append(q)
            a,b=metric(p,q.centroid.y),metric(q,q.centroid.y)
            offset=sh.hausdorff_distance(a.boundary,b.boundary)
            assert offset<20 and abs(b.area/a.area-1)<.03
            values=list(rings(q,mode))
            if j==0 and slot is not None:
                revised[slot]=values[0]
                ids=[slot]
                rest=values[1:]
            else:
                ids=[]
                rest=values
            ids.extend(range(len(revised),len(revised)+len(rest)))
            revised.extend(rest)
            assert [revised[i] for i in ids]==values
            # Shape-only shading for the main connected water. The smaller
            # disconnected seasonal pools get no invented depth values.
            if j==0:
                descriptor=dict(name=name,modern=mode==2,basin=basin)
                n=64 if basin==364 else 128
                basins[basin]=make_shape(values,descriptor,bdir,n=n)
            log['parts'].append(dict(rings=ids,areaKm2=round(b.area/1e6,4),
                pixels80=int(keep.sum()),suppressedTinyHolesPx=int(clean.sum()-keep.sum()),
                boundaryMaxM=round(float(offset),2),vertices=sh.count_coordinates(q),
                bounds=[round(x,5)for x in q.bounds]))
        summary.append(log)
    assert all(a==b for k,(a,b) in enumerate(zip(old,revised)) if k not in replaced)
    if len(source)>2132:
        assert len(revised)==2132, 'Check later water references before changing ring count'
        revised.extend(source[2132:])
    payload=encode(revised)
    assert list(decode(payload))==revised
    (wdir/'0_0.bin').write_bytes(payload)
    store(wdir/'index.json',[[0,0,len(payload),sum(len(p)for t,p in revised)]])
    store(bdir/'index.json',list(basins.values()))
    store(stage/'panuco-check.json',dict(lakes=summary,originalRings=len(source),
          newRings=len(revised),bytes=len(payload)))
    print(len(drawn),'water areas',len(revised)-len(old),'extra rings',len(payload),'bytes')
    for entry in summary:
        print(entry['name'],entry['basin'],len(entry['parts']),
              round(sum(item['areaKm2']for item in entry['parts']),3),'square km')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tile',type=Path)
    parser.add_argument('stage',type=Path)
    args=parser.parse_args()
    produce(args.tile,args.stage)
