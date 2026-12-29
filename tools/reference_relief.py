"""Rebuild ETOPO overviews of Minxian and Norfolk and six groups of reference terrain.
With --dem, include the close-up COP-DEM layers using terrain_detail.py.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

from amur_relief import overview, vegetation
from terrain_detail import encode
from terrain_transition import setup, tilekey
from world_relief import elevation, read_cover


def areas():
    yield 100, 30, 5
    yield 100, 35, 5
    yield 0, 50, 5
    for x in (101.25, 102.5, 103.75):
        for y in (32.5, 33.75, 35):
            yield x, y, 1.25
    yield 101.25, 31.25, 1.25
    yield 0, 53.75, 1.25
    for x in (1.25, 2.5):
        for y in (51.25, 52.5, 53.75):
            yield x, y, 1.25


class Cover:
    """A Greenwich-spanning GLCNMO window needs both northern quadrants."""
    def __init__(self, west, east):
        self.west, self.east = west, east

    def read(self, band, window):
        rows, (left, right) = window
        if left >= 0:
            return self.east.read(band, window=window)
        a = self.west.read(band, window=(rows, (self.west.width+left, self.west.width)))
        b = self.east.read(band, window=(rows, (0, right)))
        return np.hstack((a, b))


def blocks(root, dem, west, east):
    data, loc = setup(root)
    cells = list(areas())
    border = {}

    def shared(x, y, span, trees, classes, old=False):
        n = len(trees)-1
        for j in range(n+1):
            for i in (range(n+1) if j in (0, n) else (0, n)):
                at = (span, x+span*i/n, y+span*(n-j)/n)
                values = (trees[j,i], 0 if classes is None else classes[j,i])
                keep = border.setdefault(at, values)
                if not old:
                    trees[j,i], classes[j,i] = keep

    # Only border vegetation comes from the old TINs. All elevations
    # are independently measured using the same ETOPO sampling methods.
    nearby = {(x+i*s, y+j*s, s) for x,y,s in cells
              for i in (-1,0,1) for j in (-1,0,1)} - set(cells)
    for x,y,s in sorted(nearby):
        k = tilekey(x,y,s)
        if k in loc:
            name, offset, length = loc[k]
            with (root/'data/packs'/(name+'.bin')).open('rb') as f:
                f.seek(offset)
                trees, classes = read_cover(f.read(length), data[k][6])
            shared(x, y, s, trees, classes, True)
    with rasterio.open(dem) as source, rasterio.open(west) as w, rasterio.open(east) as e:
        assert source.shape == (10800,21600) and np.allclose(source.bounds, (-180,-90,180,90))
        assert w.shape == e.shape == (21600,43200)
        cover = Cover(w, e)
        for x,y,s in cells:
            n, unit, tolerance = (128,12,42) if s == 5 else (64,10,30)
            z = overview(source,x,y) if s == 5 else elevation(source,x,y)
            f, g = vegetation(cover,x,y,s,n)
            shared(x, y, s, f, g)
            payload, count = encode(z, f, g, unit, tolerance)
            yield [x,y,s,n,unit,tolerance,count,len(payload)], payload


# Two registered half-degree neighbours of the new Minxian sheet need
# the same east-west halo when the added DEM is available.
REPLACEMENTS = {(103.5, 34, .5), (103.5, 34.5, .5)}
LABELS = {'岷州卫及洮河谷地', '合川钓鱼城及嘉陵江谷地', '诺福克郡与诺里奇',
          '怀庆府与太行山南麓', '彰德府至大名府'}


class Inputs:
    def __init__(self, folders):
        self.folders = folders

    def __truediv__(self, name):
        for folder in self.folders:
            path = folder/name
            if path.is_file():
                return path
        raise FileNotFoundError(name)


def closeups(args):
    import terrain_detail as td
    spec = json.loads((args.root/'data/terrain-detail.json').read_bytes())
    rows = {tuple(r[:3]): r for r in spec['patches']}
    if args.registration:
        addition = json.loads(args.registration.read_bytes())
        for k in ('inputs', 'legacyRims'):
            for name, value in addition[k].items():
                if spec.setdefault(k, {}).setdefault(name, value) != value:
                    raise ValueError(f'Conflicting {k} registration: {name}')
        for r in addition['patches']:
            if rows.setdefault(tuple(r[:3]), r) != r:
                raise ValueError(f'Conflicting surface: {r[:3]}')
    selected = [r for k,r in rows.items() if r[-1] in LABELS or k in REPLACEMENTS]
    if len(selected) != 96:
        raise ValueError('Expected 96 registered surfaces for these six locations')
    td.SPEC = spec
    inputs = argparse.Namespace(dem=Inputs(args.dem), extra=None, west=args.west,
                                east=args.east, cache=None, cover=None)
    src = td.Sources(inputs)
    for x,y,s,res,label in selected:
        if res != 90:
            raise ValueError(f'Unexpected product at {x},{y}')
        alt, forest, classes = src.patch(x, y, s)
        blob, row = td.surface(alt, forest, classes, x, y, s)
        yield row, blob


def generate(args):
    from itertools import chain
    if args.compact:
        from repack_surfaces import pack
        from mesh_stream import unpack
    args.output.mkdir(parents=True, exist_ok=True)
    records = []
    stream = blocks(args.root, args.etopo, args.west, args.east)
    if args.dem:
        stream = chain(stream, closeups(args))
    for row, body in stream:
        if args.compact:
            compact = pack(body, row[6])
            if unpack(compact) != unpack(body):
                raise ValueError(f'Changed surface at {row[:3]}')
            body = compact
            row[-1] = len(body)
        (args.output/(tilekey(*row)[5:]+'.bin')).write_bytes(body)
        records.append(row)
    (args.output/'index.json').write_bytes((json.dumps(records, separators=(',',':'))+'\n').encode())
    print(len(records), 'tiles,', sum(r[6] for r in records), 'vertices,', sum(r[-1] for r in records), 'bytes')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    cli.add_argument('--dem', type=Path, nargs='+', help='Include close-ups from these GLO-90 folders')
    cli.add_argument('--compact', action='store_true', help='Use the current lossless surface codec')
    cli.add_argument('--registration', type=Path, help='Optional registration delta for earlier maps')
    for arg in ('etopo','west','east','output'):
        cli.add_argument('--'+arg, type=Path, required=True)
    generate(cli.parse_args())
