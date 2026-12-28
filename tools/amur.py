"""Restore measured Amur through-reaches only for the rivers-only display.

Run after the split river packs and tools/ming_rivers.py, using the existing
as_sword_reaches_hb42_v17c source from tools/rivers_fetch.py. The land ring,
water layer and earlier river records are untouched. Merge STAGE/data as for
tools/ming_rivers.py. src/geo.js recognizes the exact surveyed start nodes.
"""
from pathlib import Path
import argparse
import numpy as np
import shapefile
import shapely as sh

from build import DATA,jread
from vectors import decode,SCALES
from ming_rivers import parts,publish

# SWORD v17c, downstream order. Branches join separate vertices of
# the main path. Never infer a shortcut across the generalized island.
CHAINS = [
    (1003,[42215300051,42215300131,42215300121,42215300111,42215300101,42215300081,42215300071]),
    (1004,[42215300041,42215300021]),
    (608,[42215300091])
]


def inside(work,water):
    masks=[sh.Polygon(np.asarray(p)/SCALES['water']) for t,p in decode(water)
           if t==0 and 136.90<min(x for x,y in p)/SCALES['water']<136.91]
    island,=[g for g in masks if g.contains(sh.Point(137.,50.2)) and g.exterior.is_ccw]
    # Match rivers.py -> rivers_regional.shield_islands exactly.
    mask=island.buffer(.00017)
    ids={i for tag,seq in CHAINS for i in seq}
    reaches={}
    with shapefile.Reader(str(work/'as_sword_reaches_hb42_v17c.shp'),encodingErrors='replace') as src:
        for f in src.iterShapeRecords(bbox=island.bounds):
            i=f.record.reach_id
            if i not in ids:continue
            assert len(f.shape.parts)==1
            g=sh.LineString(f.shape.points[::-1]).simplify(.00016)
            part=g.intersection(mask)
            assert part.geom_type=='LineString' and not part.is_empty
            reaches[i]=part
    assert set(reaches)==ids
    for tag,seq in CHAINS:
        p=[]
        for i in seq:
            q=list(reaches[i].coords)
            if p:assert p[-1]==q[0]
            p.extend(q[1:] if p else q)
        assert sh.LineString(p).is_simple
        yield tag,p


def rebuild(index,work):
    raw=parts(index,{'water_0_0','river_135_50_3','river_136_50_8','rworld_0_0'})
    water=raw.pop('water_0_0')
    blocks={k:list(decode(b)) for k,b in raw.items()}
    reaches=list(inside(work,water))
    for overview in (False,True):
        key='rworld_0_0' if overview else 'river_135_50_3'
        scale=SCALES['rworld' if overview else 'river']
        anchors={p[i] for k,rows in blocks.items()if k==key or not overview and k=='river_136_50_8'
                 for t,p in rows for i in (0,-1)}
        for tag,q in reaches:
            if overview and tag%100>5:continue
            p=[(int(x),int(y)) for x,y in np.rint(np.asarray(q)*scale)]
            assert p[0] in anchors and p[-1] in anchors,(tag,p[0],p[-1])
            anchors.update(p)
            rows=blocks['river_136_50_8' if tag==608 else key]
            row=(tag,p)
            assert not any(path[0]==p[0] and path!=p for _,path in rows)
            if row not in rows:rows.append(row)
    return blocks


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('stage',type=Path)
    args=p.parse_args()
    idx=jread(DATA/'pack-index.json')
    publish(args.stage,idx,rebuild(idx,args.work))
