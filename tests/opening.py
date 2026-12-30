"""Verify the land-only ocean skip against the packed high-resolution coastline.

Run with shapely>=2. The displayed coast is allowed a three-sample margin.
"""
from pathlib import Path
import math
import sys
import shapely as sh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from vectors import decode, SCALES
from build import assets, jread, INDEX

def check():
    merc=lambda a:math.degrees(math.asinh(math.tan(math.radians(a))))
    scale=SCALES['coast']
    keys={'coast_'+str(x)+'_'+str(y) for x in (-105,-100) for y in (20,25)}
    groups={g:rows for g,rows in jread(INDEX).items() if any(k in keys for k,n in rows)}
    land=sh.Polygon()
    for name,body in assets(groups):
        if name not in keys:continue
        keys.remove(name)
        tile=sh.Polygon()
        for tag,r in decode(body):
            if tag:continue
            poly=sh.Polygon([(x/scale,merc(y/scale)) for x,y in r])
            tile=tile.symmetric_difference(poly if poly.is_valid else sh.make_valid(poly))
        land=land.union(tile)
    assert not keys and land.is_valid
    window=sh.box(-104,22.5,-97.96,25.5)
    assert land.covers(window.buffer(3*11.25/512,join_style='mitre'))
    print('Inland ocean skip verified. Nearest coast in projected degrees',round(window.distance(land.boundary),5))


if __name__=='__main__':check()
