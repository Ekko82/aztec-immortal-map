"""Modern seasonal-water reference, not reconstructed 15th-century banks.

Source: EC JRC/Google, GSW 1.5 (1984–2024 occurrence). Pekel et al. (2016)
doi:10.1038/nature20584. The input is the 1/4000 degree native grid.
Run python tools/plateau.py WORK --fetch --output data/plateau.json
See docs/drainage.md for basin descriptions, limits and source references.
"""
from pathlib import Path
import argparse

import numpy as np
from scipy import ndimage as ndi
from skimage.measure import find_contours
import shapely as sh

from build import compact
from river_visibility import SINKS

# Outside the main window, La Mancha has no confidently mapped wet extent.
BOX = (-103.36,22.38,-101.14,24.2)
STEM = 'occurrence_110W_30N_v1_5_2024'
# Centre locations pick whole observed components. Never clip their outlines
# to rectangular windows and never bridge them to river ends by straight lines.
# 16: El Agrito. 17: La Camisa. 18: La Zacatecana (modern only).
SITES = {k:(x/1e4,y/1e4) for k,(x,y,_) in SINKS.items() if k!=8}
SITES.update({16:(-102.27487,23.18132),17:(-102.3296,24.0776),18:(-102.46345,22.73611)})


def footprint(a,o,lon,lat,level):
    # Pick the connected patch nearest the reference within 800 m.
    # Keep rare water separate from the more frequently flooded core.
    px = (lon-o[0])*4000
    py = (o[1]-lat)*4000
    u,v = int(px)-190,int(py)-190
    field = a[v:v+380,u:u+380]
    assert field.shape==(380,380)
    wet = (field>=level)&(field<=100)
    # One native pixel for cloud and shoreline speckle.
    wet = ndi.binary_closing(wet,iterations=1)
    labels,_ = ndi.label(wet,np.ones((3,3)))
    size = np.bincount(labels.ravel())
    keep = wet & (size[labels]>=75)
    r,c = np.where(keep)
    if not len(r):
        return []
    d = ((c+u+.5-px)*25.6)**2+((r+v+.5-py)*27.8)**2
    best = np.argmin(d)
    if d[best] > 800**2:
        return []
    blob = labels==labels[r[best],c[best]]
    if blob[1].any() or blob[-2].any() or blob[:,1].any() or blob[:,-2].any():
        raise ValueError('Expand the source window')
    smoothed = ndi.gaussian_filter(blob.astype('f'),.85)
    out = []
    for ring in find_contours(smoothed,.5):
        if len(ring)<12:
            continue
        shape = sh.Polygon(ring)
        if shape.area<15:
            continue
        outline = shape.simplify(.71,preserve_topology=True)
        rows,cols = np.asarray(outline.exterior.coords).T
        p = np.column_stack((o[0]+(u+cols+.5)/4000,o[1]-(v+rows+.5)/4000))
        pts = np.rint(p*1e5).astype(int)
        out.append(np.diff(pts,axis=0,prepend=[[0,0]]).flatten().tolist())
    return out


def build(work):
    data = np.load(work/'salinas-jrc.npz')
    assert data['source'].item().endswith(STEM+'.tif')
    a,o = data['classes'],data['origin']
    result = {}
    for code,(x,y) in sorted(SITES.items()):
        # The INEGI wetland inventory identifies El Agrito and El Tule even
        # though clear open water is rare. A stricter cutoff erases them.
        threshold = 3 if code in (16,7) else 5
        outer,core = (footprint(a,o,x,y,t) for t in [threshold,25])
        if outer:
            result[code] = [threshold,outer,core]
        print(code,threshold,len(outer),sum(len(t)//2 for t in outer),len(core))
    return result


if __name__=='__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('work',type=Path)
    cli.add_argument('--fetch',action='store_true')
    cli.add_argument('--output',type=Path,required=True)
    args = cli.parse_args()
    if args.fetch:
        from seasonal_lakes import fetch
        fetch(args.work,{'salinas':BOX},(-110,20),STEM)
    args.output.write_text(compact(build(args.work))+'\n',encoding='utf8',newline='\n')
