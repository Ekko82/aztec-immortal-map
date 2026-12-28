"""Make dimensionless shore-distance shading for the Cordova polygons.

Usage: python tools/lake_shapes.py work/alaska
Run after alaska_lakes.py. Uses Shapely 2, NumPy, SciPy and Rasterio.
Output stays in the supplied staging directory. No measured depths implied.
"""
from pathlib import Path
import sys

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter
import shapely as sh

from build import DATA, MOBILE, compact, jread
from terrain_detail import encode
from vectors import SCALES, decode


def make_shape(rings, region, dest, n=128):
    coordinates=[]
    for tag,xy in rings:
        a=np.array(xy)/SCALES['water']
        a[:,1]=np.degrees(np.arcsinh(np.tan(np.radians(a[:,1]))))
        coordinates.append(a)
    poly=sh.Polygon(coordinates[0],coordinates[1:])
    assert poly.is_valid and tag==(2 if region['modern'] else 0)
    left,bottom,right,top=poly.bounds
    dx,dy=(right-left)/(n-2),(top-bottom)/(n-2)
    bounds=[round(v,8) for v in (left-dx,bottom-dy,right+dx,top+dy)]
    x=np.linspace(bounds[0],bounds[2],n+1)
    y=np.linspace(bounds[3],bounds[1],n+1)
    wet=sh.contains_xy(poly,x[None,:],y[:,None])
    distance=distance_transform_edt(wet,sampling=(dy,dx))
    field=gaussian_filter(distance**.62,.8)*wet
    amplitude=wet+199*field/field.max()
    packet,count=encode(amplitude,np.zeros_like(field),None,1,2.65)
    index=region['basin']
    (dest/f'{index}.bin').write_bytes(packet)
    return [index,region['name'],tag,*bounds,n,count,'shape',[],len(packet)]


def main(staging):
    lakes=jread(staging/'alaska-lakes-check.json')['lakes']
    names={f['en']:f for f in jread(DATA/'landmarks.json') if f.get('basin')}
    assert {item['name'] for item in lakes} <= set(names)
    rings=list(decode((staging/'data/mobile/water/0_0.bin').read_bytes()))
    dest=staging/'data/mobile/basin'
    dest.mkdir(exist_ok=True,parents=True)
    current={row[0]:row for row in jread(MOBILE/'basin/index.json')}
    for lake in lakes:
        feature=names[lake['name']]
        pos=lake['firstRing']
        row=make_shape(rings[pos:pos+1+lake['renderedHoles']],feature,dest)
        if row[0] in current:
            assert current[row[0]][1]==feature['name']
        current[row[0]]=row
    (dest/'index.json').write_text(compact(list(current.values()))+'\n',encoding='utf8',newline='\n')
    print(len(lakes),'shape-only basins,',sum(r[-1] for r in current.values() if r[0]>=906),'bytes')


if __name__=='__main__':
    main(Path(sys.argv[1]))
