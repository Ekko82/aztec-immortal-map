"""Rebuild Northeast Asia overview layers from real elevations and land cover.

Run alongside terrain_detail.py and world_relief.py with the published map.
The command writes only a separate mesh patch. Inputs are the ETOPO 2022
60 arc-second surface and GLCNMO 2013 northeast tile. No network required.
"""
from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import json
import math

import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter, map_coordinates

from build import chunks
from terrain_detail import encode
from terrain_transition import setup, tilekey
from world_relief import elevation, read_cover


def layout():
    yield (130, 50, 5)
    # Fixed extents leave the existing lower Amur, Songhua and Tumen in place.
    areas = [(126.25, 48.75, 128.75, 55), (128.75, 51.25, 132.5, 55),
             (132.5, 48.75, 136.25, 55), (136.25, 50, 140, 55),
             (138.75, 48.75, 140, 50), (130, 42.5, 136.25, 47.5),
             (132.5, 47.5, 136.25, 48.75)]
    for west, south, east, north in areas:
        for y in np.arange(south, north, 1.25):
            for x in np.arange(west, east, 1.25):
                yield (float(x), float(y), 1.25)


def regional_layout():
    # Fill gaps between existing sheets. Fixed ranges also reproduce the
    # same members when this script is run against the completed index.
    for y, xs in ((30, (105,110,115,140)), (35, (105,110,130)),
                  (40, (105,110)), (55, (125,130,135,140))):
        for x in xs:
            yield x,y,5
    areas = [(105,35,108.75,37.5), (112.5,35,120,37.5),
             (105,37.5,115,38.75), (118.75,37.5,120,41.25),
             (105,38.75,111.25,42.5), (117.5,41.25,120,42.5),
             (105,42.5,120,43.75), (135,33.75,142.5,37.5),
             (132.5,37.5,142.5,41.25), (140,48.75,142.5,55),
             (126.25,55,142.5,56.25)]
    for west,south,east,north in areas:
        for y in np.arange(south,north,1.25):
            for x in np.arange(west,east,1.25):
                yield float(x),float(y),1.25



def fuyu_layout():
    # Connect the Liao and Songhua basins to the existing overview
    # without overwriting the earlier Changbai or Qiqihar sheets.
    for west,south,east,north in ((120,40,127.5,45), (126.25,45,130,47.5),
                                  (126.25,47.5,128.75,48.75)):
        for y in np.arange(south,north,1.25):
            for x in np.arange(west,east,1.25):
                yield float(x),float(y),1.25


def overview(t, x, y):
    # Match the low-pass filter of the adjacent 5-degree ETOPO meshes.
    d = 300 / 128
    pad = math.ceil(4 * .51 * d) + 1
    top, left = round((90-y-5)*60), round((x+180)*60)
    a = t.read(1, window=((top-pad, top+300+pad), (left-pad, left+300+pad)))
    assert a.shape == (300+2*pad, 300+2*pad)
    z = gaussian_filter(a.astype('f').clip(min=0), d*.51)
    u = np.arange(129)*d + pad - .5
    return map_coordinates(z, np.meshgrid(u, u, indexing='ij'), order=1)


def vegetation(src, x, y, span, n):
    # Smooth canopy cover. Vote on observed land classes only.
    width = int(span*240)
    step = width/n
    pad = math.ceil(3*step)+1
    top, left = round((90-y-span)*240), round(x*240)
    a = src.read(1, window=((top-pad, top+width+pad), (left-pad, left+width+pad)))
    f = gaussian_filter(np.isin(a, [1,2,3,4,5,6,14]).astype('f')*.82, step*.65)
    u = np.arange(n+1)*step + pad
    forest = map_coordinates(f, np.meshgrid(u-.5, u-.5, indexing='ij'), order=1)
    codes = np.zeros(256, dtype='u1')
    codes[1:7] = 1
    codes[7:11] = [2,3,2,8]
    codes[14:20] = [1,6,4,4,0,5]
    v = np.floor(u).astype(int)
    j, i = np.indices((n+1, n+1))
    votes = np.zeros((9, n+1, n+1), 'u1')
    r = round(step/3)
    for dy in (-r, 0, r):
        for dx in (-r, 0, r):
            values = codes[a[np.ix_(v+dy, v+dx)]]
            votes[values, j, i] += 1
    votes[0] = 0
    return forest, votes.argmax(axis=0).astype('u1')


def blocks(root, dem, east, regional=False, fuyu=False):
    data, loc = setup(root)
    cells = list(fuyu_layout() if fuyu else regional_layout() if regional else layout())
    assert len(set(cells)) == len(cells)
    # Keep old vegetation along existing borders. No old height is used.
    nearby = {(x+a*s, y+b*s, s) for x, y, s in cells
              for a in (-1,0,1) for b in (-1,0,1)} - set(cells)
    rim = {}
    def border(x, y, s, f, g, old=False):
        n = len(f)-1
        a, b = round(x*n/s), round(y*n/s)
        for j in range(n+1):
            for i in (range(n+1) if j in (0, n) else (0, n)):
                pair = f[j,i], 0 if g is None else g[j,i]
                other = rim.setdefault((s, a+i, b+n-j), pair)
                if not old:
                    f[j,i], g[j,i] = other
    for x, y, s in sorted(nearby):
        k = tilekey(x,y,s)
        if k in loc:
            pack, off, size = loc[k]
            with (root/'data/packs'/(pack+'.bin')).open('rb') as f:
                f.seek(off)
                trees, ground = read_cover(f.read(size), data[k][6])
            border(x, y, s, trees, ground, True)
    with rasterio.open(dem) as t, rasterio.open(east) as cover:
        assert t.shape == (10800,21600) and np.allclose(t.bounds, (-180,-90,180,90))
        assert cover.shape == (21600,43200) and np.allclose(cover.bounds, (0,0,180,90))
        for x,y,s in cells:
            n, unit, tol = (128,12,42) if s == 5 else (64,10,30)
            assert n/s <= 60
            z = overview(t,x,y) if s == 5 else elevation(t, x, y)
            f, g = vegetation(cover, x, y, s, n)
            border(x, y, s, f, g)
            payload, count = encode(z, f, g, unit, tol)
            yield [x,y,s,n,unit,tol,count,len(payload)], payload


def generate(root, dem, east, output, regional=False, fuyu=False):
    folder = output/'data/packs'
    folder.mkdir(parents=True, exist_ok=True)
    patch = {'mesh': [], 'packs': {}}
    sheets = list(blocks(root, dem, east, regional, fuyu))
    entries = []
    for row, packet in sorted(sheets, key=lambda entry: entry[0][:2]):
        patch['mesh'].append(row)
        entries.append((tilekey(*row),packet))
    for group in chunks(entries,203000 if regional else 2**31):
        body = b''.join(packet for _,packet in group)
        key = 'mesh-'+sha256(body).hexdigest()[:16]
        patch['packs'][key] = [[k,len(packet)] for k,packet in group]
        (folder/(key+'.bin')).write_bytes(body)
    (output/'patch.json').write_text(json.dumps(patch)+'\n',encoding='utf8')
    print(len(entries), 'sheets,', sum(len(b) for _,b in entries), 'bytes')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('dem', type=Path)
    parser.add_argument('east', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--regional', action='store_true', help='Taihang, Honshu and lower Amur surroundings')
    parser.add_argument('--fuyu', action='store_true', help='Liao and Songhua basins')
    a = parser.parse_args()
    generate(a.root, a.dem, a.east, a.output, a.regional, a.fuyu)
