"""Make the North American regional overview between coast and interior.

Inputs: ETOPO 2022 ice-surface, 60 arc seconds, and NW GLCNMO 2013.
Write a separate patch so a trial never changes the active map. Each grid
uses the same geographic samples on the edge and a halo of original pixels.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json

import numpy as np
import rasterio
from scipy.ndimage import map_coordinates, gaussian_filter

from terrain_detail import encode

SPAN, N = 2.5, 64
# West / south / east / north. Group by region for on-demand loading.
REGIONS = {
    'intermountain': [(-120, 35, -110, 50)],
    'rockies': [(-110, 35, -100, 50)],
    'foothills': [(-100, 35, -90, 50)],
    'north': [(-120, 50, -102.5, 55)],
    'plains': [(-105, 30, -90, 35)],
    'lower-mississippi': [(-95, 27.5, -87.5, 30), (-90, 30, -80, 35)],
    'great-lakes': [(-90, 35, -80, 50)],
    'eastern-lakes': [(-80, 40, -72.5, 50)],
    # Overlap the detailed Pacific and Mexican meshes across their fade bands.
    'southwest': [(-120, 30, -105, 35), (-125, 32.5, -120, 52.5)],
    'texas': [(-105, 27.5, -95, 30)],
}


def read_grid(src, lon, lat, scale, forest=False):
    left, top = round((lon+180)*scale), round((90-lat-SPAN)*scale)
    width = round(SPAN*scale)
    pad = 16 if forest else 5
    a = src.read(1, window=((top-pad, top+width+pad), (left-pad, left+width+pad)))
    assert a.shape==(width+2*pad,)*2
    if forest:
        a = np.isin(a,[1,2,3,4,5,6,14]).astype('f')*.82
    else:
        a = a.astype('f').clip(min=0)
    # Low-pass before decimation. GLCNMO is used only for canopy fractions.
    a = gaussian_filter(a, sigma=width/N*.37, truncate=3)
    u = np.arange(N+1)*(width/N)+pad-.5
    return map_coordinates(a,np.meshgrid(u,u,indexing='ij'),order=1)


def generate(dem,cover,output):
    directory=output/'data/packs'
    directory.mkdir(parents=True,exist_ok=True)
    patch={'mesh':[],'packs':{}}
    edges={}
    with rasterio.open(dem) as terrain,rasterio.open(cover) as vegetation:
        assert terrain.shape==(10800,21600) and np.allclose(terrain.bounds,(-180,-90,180,90))
        assert vegetation.shape==(21600,43200) and np.allclose(vegetation.bounds,(-180,0,0,90))
        for name,regions in REGIONS.items():
            index,body=[],bytearray()
            for w,s,e,n in regions:
                for y in np.arange(s,n,SPAN):
                    for x in np.arange(w,e,SPAN):
                        z=read_grid(terrain,x,y,60)
                        trees=read_grid(vegetation,x,y,240,True)
                        for a in (z,trees):
                            assert np.isfinite(a).all()
                        part,count=encode(z,trees,None,10,26)
                        index.append([f'mesh_{x:g}_{y:g}_{SPAN:g}',len(part)])
                        patch['mesh'].append([x,y,SPAN,N,10,26,count,len(part)])
                        body.extend(part)
                        edges[x,y]=(np.rint(z/10),np.rint(trees*3))
            key='mesh-'+sha256(body).hexdigest()[:16]
            patch['packs'][key]=index
            (directory/(key+'.bin')).write_bytes(body)
            print(name,len(index),len(body))
    checked=0
    for (x,y),fields in edges.items():
        for dx,dy in [(SPAN,0),(0,SPAN)]:
            if (x+dx,y+dy) not in edges:continue
            for a,b in zip(fields,edges[x+dx,y+dy]):
                assert np.array_equal(a[:,-1],b[:,0]) if dx else np.array_equal(a[0],b[-1])
            checked+=1
    (output/'patch.json').write_text(json.dumps(patch,separators=(',',':'))+'\n',encoding='utf8')
    print('Tiles',len(patch['mesh']),'matched borders',checked,'bytes',sum(t[-1] for t in patch['mesh']))


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    for arg in ('dem','cover','output'):p.add_argument(arg,type=Path)
    opt=p.parse_args()
    generate(opt.dem,opt.cover,opt.output)
