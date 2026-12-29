"""Restore the Río Usumacinta trunk at the canyon upstream of Tenosique.

Run on split packs after river_levels.py and the base edits. Reads only
local files during build. Does not use fixed positions in the world pack.
    python tools/usumacinta.py fetch WORK
    python tools/usumacinta.py build WORK STAGE --amur
The joint build starts at v1.5.1 so that both regions share one overview.
Merge changed indexes and packs described by STAGE/report.json. Rebuild
downstream.json against unpacked updated data using tools/downstream.py.

Dependencies: NumPy, SciPy, scikit-image, Shapely 2, requests, tifffile.
Uses HydroSHEDS v2 RIV geometries in the atlas under CC BY 4.0.
ESA WorldCover v200 and v100, modified Copernicus Sentinel data (2021,
2020), CC BY 4.0, doi:10.5281/zenodo.7254221 and 10.5281/zenodo.5571936.
These are modern drainage references, not historical banks or soundings.
"""
from pathlib import Path
from itertools import pairwise
import argparse
import json

import numpy as np
from scipy import ndimage as ndi
from skimage.graph import route_through_array
import shapely as sh

from build import DATA, jread
from ming_rivers import parts, publish
from river_mouths import cell
from vectors import decode, encode

MAIN = 'river_-95_15_3'
FINE = 'river_-92_16_8'
WORLD = 'rworld_0_0'
A, B = (-914357,172368), (-913835,173165)
SAN_PEDRO = (-914262,177590)
SOUTH = (-906579,166404)


def fetch(work):
    import coast_windows as cw
    cw.OUT, cw.TILES = work, []
    cw.window('canyon', (-91.492,17.18,-91.324,17.36))
    old = cw.URL
    try:
        cw.URL = old.replace('v200','v100').replace('2021','2020')
        cw.window('canyon2020', (-91.443,17.264,-91.418,17.28))
    finally:
        cw.URL = old


def canyon(work):
    def water(name):
        with np.load(work/(name+'.npz')) as f:
            return f['classes']==80, f['origin']
    wet,o = water('canyon')
    small,ref = water('canyon2020')
    y,x = np.rint((ref-o)*[12000,-12000]).astype(int)[::-1]
    wet[y:y+len(small),x:x+small.shape[1]] |= small
    # Choose a centreline only within surveyed water pixels. The small 2020
    # window independently resolves two short interruptions in the 2021 mask.
    ends = np.array([A,B])/10000
    a,b = cell(ends,o)
    lo = np.minimum(a,b)-165
    hi = np.maximum(a,b)+165
    m = wet[lo[0]:hi[0],lo[1]:hi[1]]
    width = ndi.distance_transform_edt(m, sampling=(1.,.955))
    cost = np.where(m,1+12/(width+.4),np.inf)
    ids,_ = route_through_array(cost,tuple(a-lo),tuple(b-lo),
                                fully_connected=True,geometric=True)
    assert m[tuple(np.asarray(ids).T)].all()
    xy = o+(np.asarray(ids)[:,::-1]+lo[::-1]+.5)*[1/12000,-1/12000]
    xy = ndi.gaussian_filter1d(xy,2.,axis=0,mode='nearest')
    xy[[0,-1]] = ends
    line = sh.LineString(np.round(sh.LineString(xy).simplify(.000075).coords,4))
    pts = sh.get_coordinates(sh.segmentize(line,.000005))
    assert line.is_simple and wet[tuple(cell(pts,o).T)].all()
    return [tuple(map(int,p)) for p in np.rint(np.asarray(line.coords)*10000)]


def join(parts):
    out = []
    for p in parts:
        if out:
            assert out[-1]==p[0]
            out.extend(p[1:])
        else:
            out.extend(p)
    return out


def match(rows, tag, a, b):
    ids = [i for i,(t,p) in enumerate(rows) if t==tag and p[0]==a and p[-1]==b]
    if len(ids)!=1:
        raise ValueError(('Expected one unpatched segment',tag,a,b,ids))
    return ids[0]


def overview(paths):
    # Simplify each arm separately so every joining node remains available.
    def reduce(p):
        xy = np.asarray(sh.LineString(p).simplify(12.).coords)
        out = []
        for q in np.rint(xy/5):
            r = tuple(map(int,q))
            if not out or r!=out[-1]:
                out.append(r)
        return out
    return join([reduce(p) for p in paths])


def update(blocks, work):
    main, fine, world = (blocks[key] for key in (MAIN,FINE,WORLD))
    # Identify the old east-going connection, including its divide, by
    # endpoints. Preserve the side drainages at tributary scale. Only the
    # portion crossing the ridge (RIV 11246399) is dropped. The split is
    # rounded to the nearest vertices in the previously simplified geometry.
    nodes = [SOUTH,(-905660,166726),(-906693,167910),(-904712,171746)]
    old = [match(main,805,a,b) for a,b in pairwise(nodes)]
    side1,side2,side3 = (main[i][1] for i in old)
    s = side3.index((-905107,169224))
    t = side3.index((-905196,169463))
    assert 0<s<t<len(side3)-1
    # Preserve the other old row numbers, including those used by the
    # existing San Pedro and Candelaria traces.
    spine = [SOUTH,(-909113,168215),(-909332,168501),(-910618,169007),
             (-912101,170529),(-913432,171585)]
    order = [match(main,607,b,a) for a,b in pairwise(spine)]
    for i in order:
        main[i] = 1004, main[i][1][::-1]
    left = match(fine,608,(-915938,173001),spine[-1])
    right = match(fine,409,(-913693,173074),(-913893,173243))
    u,v = fine[left][1],fine[right][1]
    ai,bi = u.index(A),v.index(B)
    fine[left] = fine[left][0],u[:ai+1]
    fine[right] = fine[right][0],v[:bi+1]
    added = canyon(work)
    for i,p in zip(old,(u[ai:][::-1],added,v[bi:])):
        main[i] = 1004,p
    order.extend(old)
    north = [v[-1],(-914954,173937),(-914882,174451),(-913585,175868)]
    for (a,b),p in zip(pairwise(north),(side1[::-1],side2[::-1],side3[:s+1][::-1])):
        j = match(fine,608,a,b)
        order.append(len(main))
        main.append((1004,fine[j][1]))
        fine[j] = 409,p
    fine.append((409,side3[t:]))
    end = match(main,607,north[-1],SAN_PEDRO)
    main[end] = 1004,main[end][1]
    order.append(end)
    reaches = [main[i][1] for i in order]
    river = join(reaches)
    assert sh.LineString(river).is_simple
    # The two overview junctions must meet the pre-existing southern arm
    # and the San Pedro confluence on the 1:2000 integer grid.
    def coarse(p):
        return tuple(round(x/5) for x in p)
    legacy = [match(world,805,coarse(a),coarse(b)) for a,b in pairwise(nodes)]
    chunks = [overview(reaches[:5]),overview(reaches[5:8]),overview(reaches[8:])]
    for i,p in zip(legacy,chunks):
        world[i] = 1004,p
    trunk = join(chunks)
    assert sh.LineString(trunk).is_simple
    assert trunk[0]==coarse(SOUTH) and trunk[-1]==coarse(SAN_PEDRO)
    for end in (trunk[0],trunk[-1]):
        assert any(end in (q[0],q[-1]) for i,(_,q) in enumerate(world) if i not in legacy)
    return dict(detail_order=order,overview_rows=legacy,canyon_points=len(added),
                detail_points=len(river),overview_points=len(trunk),
                divide_exclusion=[side3[s],side3[t]])


def build(work,stage,amur=False):
    idx = jread(DATA/'pack-index.json')
    # The northern edit and the canyon edit both change rworld_0_0.
    # Apply them to the same in-memory records before recompressing.
    src = parts(idx,{MAIN,FINE} if amur else {MAIN,FINE,WORLD})
    blocks = {k:list(decode(b)) for k,b in src.items()}
    if amur:
        from amur_tributaries import rebuild
        blocks.update(rebuild(idx))
    report = update(blocks,work)
    for k,rows in blocks.items():
        assert list(decode(encode(rows)))==rows
    publish(stage,idx,blocks)
    changed = jread(stage/'data/pack-index.json')
    report['retire'] = sorted(idx.keys()-changed.keys())
    report['add'] = sorted(changed.keys()-idx.keys())
    (stage/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    actions = p.add_subparsers(dest='action',required=True)
    actions.add_parser('fetch').add_argument('work',type=Path)
    b = actions.add_parser('build')
    b.add_argument('work',type=Path)
    b.add_argument('stage',type=Path)
    b.add_argument('--amur',action='store_true',help='also promote the three Amur tributaries on the v1.5.1 base')
    args = p.parse_args()
    if args.action=='fetch':
        fetch(args.work)
    else:
        build(args.work,args.stage,args.amur)
