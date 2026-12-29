"""Rebuild the ETOPO 2022 middle scale around atlas sites without local relief.

Run python tools/world_relief.py /path/to/etopo60.tif /path/to/output
using the NOAA ice-surface 60 arc-second GeoTIFF and the published atlas.
Needs NumPy, Rasterio and SciPy. No network or modification of source packs.
The output patch.json contains only new mesh rows and pack-index entries.
Add --rivers to rebuild the separate set around river and island references.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from mesh_stream import unpack

import numpy as np
import rasterio
from scipy.ndimage import distance_transform_edt, map_coordinates

sys.dont_write_bytecode = True

S, N, DZ, TOL = 1.25, 64, 10, 30
# Frozen from the 667-point map *before* these blocks or concurrent close-ups:
# 111195 * min(tile degrees / subdivisions) > 3000 metres at the site.
# Re-evaluating the condition on the finished atlas would select no sites.
SITES = (
    418,489,491,492,493,495,498,499,500,504,508,514,515,519,521,523,525,526,
    527,530,531,532,533,534,537,539,541,542,545,548,554,555,556,559,562,563,
    565,568,569,571,574,575,577,582,583,585,587,588,589,592,594,596,600,601,
    603,604,608,609,610,611,613,614,615,616,617,618,619,620,621,622,623,624,
    625,626,627,628,629,630,631,632,633,634,635,636,637,638,639,640,641,642,
    643,644,645,646,647,648,650,652,
)


def footprint(places):
    # lightMesh fades an outer strip of 0.995 tile. Keep the complete
    # eight-neighbour ring even for a tiny island next to open water.
    cells = set()
    for pin in SITES:
        x, y = places[pin]['co']
        i, j = math.floor(x / S), math.floor(y / S)
        cells.update((((i + a)*S + 180) % 360 - 180, (j + b)*S)
                     for a in (-1, 0, 1) for b in (-1, 0, 1))
    return cells


def river_regions():
    # A continuous lower-resolution transition outside the Yangtze close-ups.
    # Include the headlands that frame the additional coastal reference cards.
    cells = {(i*S, j*S) for i in range(84,99) for j in range(17,28)}
    for x, y in ((-74.35,-45.48), (-15.5,13.5), (-43,71.42), (-61,72.1),
                 (-168.8,68), (-164.2,65.3), (-170.4,63.5), (130.1,49),
                 (105.69232,18.67337), (-5.56938,5.08226)):
        i, j = math.floor(x/S), math.floor(y/S)
        cells.update(((i+a)*S,(j+b)*S) for a in (-1,0,1) for b in (-1,0,1))
    return cells


def elevation(src, x, y):
    # At 60 pixels/degree each tile spans exactly 75 pixels, centre registered.
    # Read a one-pixel ring for bilinear interpolation at all four boundaries.
    top, left = round((90 - y - S)*60), round((x + 180)*60)
    rows = (top-1, top+76)
    a = src.read(1, window=(rows, (max(0, left-1), min(src.width, left+76))))
    if left == 0:
        a = np.hstack((src.read(1, window=(rows, (src.width-1, src.width))), a))
    if left+75 == src.width:
        a = np.hstack((a, src.read(1, window=(rows, (0, 1)))))
    if a.shape != (77, 77) or not (a.min() > -12000 and a.max() < 9000):
        raise ValueError(f'Invalid ETOPO window at {x}, {y}')
    u = .5 + np.arange(N+1)*75/N
    z = map_coordinates(a.astype('f'), np.meshgrid(u, u, indexing='ij'), order=1)
    # The atlas clips relief at the sea plane; bathymetry has a separate layer.
    return z.clip(min=0)


def read_cover(chunk, count):
    """Read existing TIN canopy and land classes, including tiles without either."""
    raw = unpack(chunk)
    level, _, flags = raw[:3]
    n = 1 << level
    side = n+1
    end = side*side-1
    f = np.zeros(end+1, 'f')
    g = np.full(end+1, -1, 'i2')
    done = bytearray(end+1)
    pos, kind = 3, len(raw)-count if flags & 2 else len(raw)

    def take(i):
        nonlocal pos, kind
        value, shift = 0, 0
        while True:
            v = raw[pos]
            pos += 1
            value |= (v & 127) << shift
            if v < 128:
                break
            shift += 7
        done[i] = 2 if value else 1
        if value and flags & 1:
            f[i] = ((value-1) & 3)/3
        if value and flags & 2:
            g[i] = raw[kind]
            kind += 1

    def walk(i, j, tip, depth):
        if depth:
            mid = (i+j)//2
            if not done[mid]:
                take(mid)
            if done[mid] == 2:
                walk(tip, i, mid, depth-1)
                walk(j, tip, mid, depth-1)

    for i in (0, n, end, end-n):
        take(i)
    walk(0, end, n, level*2)
    walk(end, 0, end-n, level*2)
    assert pos == len(raw)-(count if flags & 2 else 0) and kind == len(raw)
    if flags & 1:
        # The same midpoint interpolation as unpackMesh. Canopy is continuous.
        def mix(i, delta):
            if done[i] != 2:
                f[i] = (f[i-delta]+f[i+delta])*.5
        h = n//2
        while h:
            step = 2*h
            for a in range(h, n, step):
                for b in range(h, n, step):
                    mix(a*side+b, (side-1 if (a ^ b) & step else side+1)*h)
            for a in range(0, n+1, step):
                for b in range(h, n, step):
                    mix(a*side+b, h)
                    mix(b*side+a, side*h)
            h //= 2
    if flags & 2:
        # Keep categorical values (including ice) rather than averaging codes.
        g = g.reshape(side, side)
        at = distance_transform_edt(g < 0, return_distances=False, return_indices=True)
        return f.reshape(side, side), g[tuple(at)].astype('u1')
    return f.reshape(side, side), None


def cover_reader(root, data, loc, tilekey):
    @lru_cache(24)
    def source(key):
        pack, offset, size = loc[key]
        with (root/'data/packs'/(pack+'.bin')).open('rb') as stream:
            stream.seek(offset)
            return read_cover(stream.read(size), data[key][6])

    def read(x, y):
        # Restrict parents to the original overview grids. Finer inserts, and
        # these very 1.25-degree sheets on a re-run, cannot influence the result.
        keys = [tilekey(math.floor(x/s)*s, math.floor(y/s)*s, s) for s in (5, 2.5, 10)]
        key = max((k for k in keys if k in data), key=lambda k: data[k][3]/data[k][2],
                  default=None)
        if key is None:
            return np.zeros((N+1, N+1), 'f'), None
        xx, yy, s, n = data[key][:4]
        forest, ground = source(key)
        u = np.arange(N+1)*S/N
        ij = np.meshgrid((yy+s-y-S+u)*n/s, (x-xx+u)*n/s, indexing='ij')
        return (map_coordinates(forest, ij, order=1),
                None if ground is None else map_coordinates(ground, ij, order=0))

    return read


def region(x, y):
    # Group neighbouring sites for on-demand loading.
    if x < -135 or x >= 155:
        return 'bering' if y > 0 else 'pacific'
    if x < -30:
        return 'north-america' if y >= 0 else 'andes'
    if x < 45:
        if y < 35:
            return 'africa'
        if x < 2.5 and y < 43.75:
            return 'iberia'
        return 'east-europe' if x >= 20 else 'europe'
    if x < 95:
        return 'south-asia'
    if y < 15:
        return 'southeast-asia'
    return 'south-china' if y < 35 else 'northeast'


def generate(root, dem, output, rivers=False):
    sys.path.insert(0, str(root/'tools'))
    from terrain_transition import setup, tilekey
    from terrain_detail import encode
    data, loc = setup(root)
    cover = cover_reader(root, data, loc, tilekey)
    sites = json.loads((root/'data/story.json').read_bytes())['P']
    cells = footprint(sites)
    if rivers:cells = river_regions() - cells
    folder = output/'data/packs'
    folder.mkdir(exist_ok=True, parents=True)
    patch = {'mesh': [], 'packs': {}}
    groups = defaultdict(list)
    # Resolve ambiguous older cover on a parent boundary only once. Heights
    # always come directly from ETOPO and must independently agree there.
    edges = {}
    rim = [(j, i) for j in range(N+1) for i in range(N+1) if j in (0,N) or i in (0,N)]
    with rasterio.open(dem) as src:
        if (src.shape != (10800, 21600) or tuple(src.bounds) != (-180, -90, 180, 90)
                or src.transform.a <= 0 or src.transform.e >= 0):
            raise ValueError('Expected the global NOAA ETOPO 2022 60 arc-second grid')
        if rivers:
            # Follow previously published neighbouring vegetation, including
            # the boundary of the Arctic biome channel. Elevations still come
            # directly from the same georeferenced ETOPO cells.
            nearby = {(x+dx*S, y+dy*S) for x,y in cells
                      for dx in (-1,0,1) for dy in (-1,0,1)} - cells
            for x, y in sorted(nearby):
                key = tilekey(x, y, S)
                if key not in loc:
                    continue
                pack, offset, size = loc[key]
                with (root/'data/packs'/(pack+'.bin')).open('rb') as stream:
                    stream.seek(offset)
                    f, g = read_cover(stream.read(size), data[key][6])
                z = elevation(src, x, y)
                for j, i in rim:
                    p = ((round((x+180)*N/S)+i) % round(360*N/S), round(y*N/S)+N-j)
                    edges[p] = z[j,i], f[j,i], 0 if g is None else g[j,i]
        for x, y in sorted(cells):
            z = elevation(src, x, y)
            f, g = cover(x, y)
            if rivers and g is None:
                g = np.zeros((N+1, N+1), 'u1')
            for j, i in rim:
                p = ((round((x+180)*N/S)+i) % round(360*N/S), round(y*N/S)+N-j)
                code = None if g is None else g[j,i]
                other = edges.setdefault(p, (z[j,i], f[j,i], code))
                assert z[j,i] == other[0]
                f[j,i] = other[1]
                if code is not None and other[2] is not None:
                    g[j,i] = other[2]
                elif code != other[2]:
                    # No ground tint at latitudes <= 42 except for ice.
                    assert p[1]*S/N <= 42 and 5 not in (code, other[2])
            if rivers and not g.any():
                g = None
            payload, count = encode(z, f, g, DZ, TOL)
            groups[region(x,y)].append((x,y,payload,count))
    for area, entries in sorted(groups.items()):
        body = bytearray()
        items = []
        for x, y, payload, count in entries:
            items.append([tilekey(x,y,S), len(payload)])
            patch['mesh'].append([x,y,S,N,DZ,TOL,count,len(payload)])
            body.extend(payload)
        key = 'mesh-'+sha256(body).hexdigest()[:16]
        patch['packs'][key] = items
        (folder/(key+'.bin')).write_bytes(body)
        print(area, len(items), len(body), key)
    (output/'patch.json').write_text(json.dumps(patch, separators=(',',':'))+'\n',encoding='utf8')
    print(len(cells), 'sheets,', sum(t[-1] for t in patch['mesh']), 'bytes')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rivers', action='store_true')
    p.add_argument('dem', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = p.parse_args()
    generate(args.root.resolve(), args.dem, args.output, args.rivers)
