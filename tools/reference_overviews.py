"""Build two ETOPO scales for the additional geographic reference points.

Use the atlas checkout with the new story.json and the pre-update mesh
registry. After installing a patch, pass the pre-update mesh/index.json
via --previous to reconstruct exactly the same footprint. Besides the
normal atlas tools this requires NumPy, SciPy, Rasterio and Numba.
Writes a stand-alone patch.json and only its content-addressed packets.
"""
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter, map_coordinates

N = 64
LAYERS = {1.25: (10, 30), 2.5: (15, 58)}
RIM = [(j, i) for j in range(N+1) for i in (range(N+1) if j in (0, N) else (0, N))]


def footprint(points):
    # A centre tile needs all eight neighbours, including diagonals on
    # the seaward side. lightMesh feathers the outer 0.995 of a 1.25°
    # tile and 0.29 of a 2.5° tile. Use floor also south and west of zero.
    cells = set()
    for lon, lat in points:
        if not (-180 <= lon <= 180 and -90 < lat < 90):
            raise ValueError('Invalid reference coordinate')
        for s in LAYERS:
            x, y = math.floor(lon/s), math.floor(lat/s)
            cells.update((((x+i)*s+180) % 360-180, (y+j)*s, s)
                         for i in (-1, 0, 1) for j in (-1, 0, 1))
    return cells


class NorthernCover:
    """GLCNMO 2013 NW and NE use opposite origins. Join windows at 0°."""
    def __init__(self, west, east):
        for src, lon in ((west, -180), (east, 0)):
            if (src.shape != (21600, 43200) or
                    not np.allclose(src.bounds, (lon, 0, lon+180, 90)) or
                    src.transform.e >= 0 or src.transform.a <= 0):
                raise ValueError('Expected northern GLCNMO 2013 quadrants')
        self.halves = (east, west)

    def read(self, band, window):
        rows, (left, right) = window
        if rows[0] < 0 or rows[1] > 21600:
            raise ValueError('This footprint needs more than the northern quadrants')
        parts = []
        while left < right:
            half, start = divmod(left, 43200)
            size = min(right-left, 43200-start)
            src = self.halves[half % 2]
            parts.append(src.read(band, window=(rows, (start, start+size))))
            left += size
        return np.hstack(parts) if len(parts) > 1 else parts[0]


def overview(src, x, y):
    # Same 150/64 sampling and low-pass kernel as the existing polar
    # 2.5° overviews and the 300/128 regional ETOPO layer.
    step = 150/N
    pad = math.ceil(4*.51*step)+1
    top, left = round((90-y-2.5)*60), round((180+x)*60)
    rows = top-pad, top+150+pad
    lo, hi = left-pad, left+150+pad
    a = src.read(1, window=(rows, (max(0, lo), min(src.width, hi))))
    if lo < 0:
        a = np.hstack((src.read(1, window=(rows, (src.width+lo, src.width))), a))
    if hi > src.width:
        a = np.hstack((a, src.read(1, window=(rows, (0, hi-src.width)))))
    if a.shape != (150+2*pad,)*2 or not (a.min() > -12000 and a.max() < 9000):
        raise ValueError(f'Invalid ETOPO window at {x}, {y}')
    z = gaussian_filter(a.astype('f').clip(min=0), step*.51)
    u = np.arange(N+1)*step+pad-.5
    return map_coordinates(z, np.meshgrid(u, u, indexing='ij'), order=1)


def rim_key(x, y, s, j, i):
    return (s, (x+s*i/N+180) % 360-180, y+s*(N-j)/N)


def prior_edges(root, cells, data, loc, layers=LAYERS):
    from terrain_transition import tilekey
    from world_relief import read_cover
    edges = {}
    adjacent = {((x+i*s+180) % 360-180, y+j*s, s) for x, y, s in cells
                for i in (-1, 0, 1) for j in (-1, 0, 1)} - cells
    for x, y, s in sorted(adjacent):
        key = tilekey(x, y, s)
        if key not in data:
            continue
        if data[key][3] != N or data[key][4] != layers[s][0]:
            raise ValueError(f'Different legacy grid at {key}')
        name, offset, size = loc[key]
        with (root/'data/packs'/(name+'.bin')).open('rb') as f:
            f.seek(offset)
            canopy, classes = read_cover(f.read(size), data[key][6])
        for j, i in RIM:
            at = rim_key(x, y, s, j, i)
            old = (canopy[j,i], 0 if classes is None else classes[j,i])
            if edges.setdefault(at, old) != old:
                raise ValueError(f'Conflicting existing cover at {at}')
    return edges


def blocks(args):
    from amur_relief import vegetation
    from mesh_stream import unpack
    from repack_surfaces import pack
    from terrain_detail import encode
    from terrain_transition import setup
    from world_relief import elevation

    data, loc = setup(args.root)
    baseline = data.values() if not args.previous else json.loads(args.previous.read_bytes())
    story = json.loads((args.root/'data/story.json').read_bytes())
    points = [p['co'] for p in story['P'][args.first:args.stop]] + args.extra
    cells = footprint(points) - {tuple(row[:3]) for row in baseline}
    print(f'{len(points)} references, {len(cells)} new tiles', flush=True)
    # The contiguous US sheets use a different low-pass filter and height
    # step from the polar and world overview. Match both at the extension.
    layers = LAYERS | {2.5: (10, 26)} if args.continental else LAYERS
    edges = prior_edges(args.root, cells, data, loc, layers)
    with rasterio.open(args.etopo) as dem, rasterio.open(args.west) as w, rasterio.open(args.east) as e:
        if (dem.shape != (10800, 21600) or tuple(dem.bounds) != (-180, -90, 180, 90)
                or dem.transform.a <= 0 or dem.transform.e >= 0):
            raise ValueError('Expected global ETOPO 2022 60 arc-second elevation')
        cover = NorthernCover(w, e)
        for x, y, s in sorted(cells, key=lambda cell: (cell[2], cell[1], cell[0])):
            unit, tolerance = layers[s]
            continental = args.continental and s == 2.5
            if continental:
                from continental_relief import read_grid
                z = read_grid(dem, x, y, 60)
                forest = read_grid(w, x, y, 240, True)
                land = np.zeros_like(z, dtype='u1')
            else:
                z = elevation(dem, x, y) if s == 1.25 else overview(dem, x, y)
            if y < 0:
                # The local GLCNMO sources end at the equator. Keep the
                # existing southern overview's untinted land surface.
                forest, land = np.zeros_like(z), np.zeros_like(z, dtype='u1')
            elif not continental:
                forest, land = vegetation(cover, x, y, s, N)
                # The reader gives ground colour zero weight at and below
                # 42° N, except for ice. Retain canopy at all latitudes.
                lat = y+s*(1-np.arange(N+1)[:,None]/N)
                land[(lat <= 42) & (land != 5)] = 0
            for j, i in RIM:
                # Only cover is inherited. Every height, including every
                # perimeter knot, is sampled independently from ETOPO.
                prior = edges.get(rim_key(x, y, s, j, i))
                if prior is not None:
                    forest[j,i], land[j,i] = prior
            blob, count = encode(z, forest, land if land.any() else None, unit, tolerance)
            packet = pack(blob, count)
            if packet != blob and unpack(blob) != unpack(packet):
                raise ValueError(f'TIN repacking mismatch at {x}, {y}, {s}')
            yield [x, y, s, N, unit, tolerance, count, len(packet)], packet


def generate(args):
    from terrain_transition import tilekey
    groups = defaultdict(list)
    patch = {'mesh': [], 'packs': {}}
    for row, body in blocks(args):
        x, y, s = row[:3]
        # Group neighbours of one zoom level. Avoid loading an entire
        # continent's middle scale when a single coast is in view.
        groups[s, (x+10)//20, (y+10)//20].append((row, body))
    folder = args.output/'data/packs'
    folder.mkdir(exist_ok=True, parents=True)
    for _, entries in sorted(groups.items()):
        payload = b''.join(body for row, body in entries)
        key = 'mesh-'+sha256(payload).hexdigest()[:16]
        patch['packs'][key] = [[tilekey(*row), len(body)] for row, body in entries]
        patch['mesh'].extend(row for row, body in entries)
        (folder/(key+'.bin')).write_bytes(payload)
    (args.output/'patch.json').write_bytes((json.dumps(patch, separators=(',',':'))+'\n').encode())
    for span in LAYERS:
        sizes = [r[-1] for r in patch['mesh'] if r[2] == span]
        print(span, len(sizes), 'tiles,', sum(sizes), 'bytes')
    print(len(patch['packs']), 'packets')


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument('--previous', type=Path, help='pre-update mesh/index.json for a rebuild')
    ap.add_argument('--continental', action='store_true',
                    help='Use the existing continental USA recipe for 2.5 degree tiles')
    ap.add_argument('--first', type=int, default=680)
    ap.add_argument('--stop', type=int, help='exclusive story.P index')
    ap.add_argument('--extra', nargs=2, action='append', type=float, default=[], metavar=('LON','LAT'))
    for name in ('etopo','west','east','output'):
        ap.add_argument('--'+name, type=Path, required=True)
    args = ap.parse_args()
    if args.output.resolve() == args.root.resolve():
        ap.error('Use a separate staging directory')
    sys.path.insert(0, str(args.root/'tools'))
    sys.dont_write_bytecode = True
    with rasterio.Env(GDAL_PAM_ENABLED='NO'):
        generate(args)


if __name__ == '__main__':
    main()
