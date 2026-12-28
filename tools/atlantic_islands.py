"""Regenerate the central Azores, New Providence and Barbados shoreline windows.

Use ESA WorldCover 2021 v200 when classifying modern coastlines. The
nearby mainland and the rest of each tile must retain their old rings.
Source CC BY 4.0, https://doi.org/10.5281/zenodo.7254221.
"""
from pathlib import Path
import argparse
import numpy as np
import shapely as sh

import coast_windows
from build import INDEX, assets, jread
from vectors import decode, encode, SCALES
from shore_patch import land, polygons

BOXES = {
    'faial-pico': (-28.895, 38.33, -28.015, 38.685),
    'sao-jorge': (-28.395, 38.48, -27.665, 38.805),
    'terceira': (-27.443, 38.588, -27.004, 38.869),
    'graciosa': (-28.136, 39.001, -27.901, 39.124),
    'providence': (-77.620, 24.932, -77.049, 25.166),
    'barbados': (-59.727, 13.003, -59.351, 13.397),
}


def fetch(folder, tiles):
    coast_windows.OUT, coast_windows.TILES = folder, tiles
    for name, box in BOXES.items():
        coast_windows.window(name, box)

# Per-window lower bounds on area guard against a partial tile or an
# accidental replacement of a different island with a similar spelling.
MAIN = {'faial-pico': [441, 171], 'sao-jorge': [241], 'terceira': [398],
        'graciosa': [60], 'providence': [210, 3.2, 2.1], 'barbados': [433]}
# Only isolated rings in these rectangular windows will be replaced.
AREAS = [(-28.98, 38.31, -27.001, 39.16),
         (-77.61, 24.94, -77.055, 25.16),
         (-59.71, 13.01, -59.37, 13.37)]
TILES = {'coast_-30_35', 'coast_-60_10', 'coast_-80_20', 'coast_-80_25', 'world_0_0'}


def rings(windows):
    islands = []
    for name in BOXES:
        extent, mask, scale = land(windows, name)
        # Pico and São Jorge each appear, partially cut off, in the
        # other's window. Retain only complete, wholly enclosed islands.
        pieces = sorted((p for p in polygons(mask) if not p.intersects(extent.boundary)),
                        key=lambda p: -p.area)
        for i, reference in enumerate(MAIN[name]):
            assert abs(pieces[i].area*scale/reference - 1) < .08, (name, reference)
        print(name, [round(p.area*scale, 3) for p in pieces if p.area*scale > .18])
        for p in pieces:
            # A small islet sometimes occurs in both of the Azores windows.
            if p.area*scale < .012 or any(q.intersects(p) for q in islands):
                continue
            islands.append(p)
    return islands


def simple(p, scale, tol):
    for factor in (1, .5, 1.5, 2):
        coords = list(p.simplify(tol*factor).exterior.coords)
        pts = [(round(x*scale), round(y*scale)) for x, y in coords]
        if len(set(pts)) < 3:
            continue
        g = sh.Polygon(np.asarray(pts)/scale)
        if g.is_valid and abs(g.area/p.area-1) < .14:
            return g
    if p.area > .000020:
        raise ValueError(f'Unstable quantization {p.bounds} at {scale}')


def replace(name, old, islands):
    group, a, b = name.split('_')
    world = group == 'world'
    x, y = int(a), int(b)
    scale = SCALES[group]
    clip = sh.box(x, y, x+5, y+5)
    zones = [sh.box(*bounds) for bounds in AREAS]
    result = []
    removed = 0
    for tag, pts in old:
        p = sh.Polygon(np.asarray(pts)/scale)
        if any(box.contains(p) for box in zones):
            removed += 1
        else:
            result.append((tag, pts))
    # Quantize before clipping. Both halves therefore get the very same
    # intersection coordinates on the 25th parallel through New Providence.
    sizes = []
    additions = []
    for original in islands:
        if world and original.area < .0005:
            continue
        if not world and not original.intersects(clip):
            continue
        p = simple(original, scale, .004 if world else .00024)
        if p is None:
            continue
        for part in polygons(p if world else p.intersection(clip)):
            if part.area < 1e-7:
                continue
            c = [(round(lon*scale), round(lat*scale)) for lon, lat in part.exterior.coords]
            g = sh.Polygon(c)
            assert g.is_valid and g.area > 0
            assert not any(h.intersects(g) for h in additions)
            additions.append(g)
            result.append((0, c[::-1] if g.exterior.is_ccw else c))
            sizes.append(len(c))
    if not sizes or not removed:
        raise ValueError(f'{name}: no replacement')
    print(name, removed, 'to', len(sizes), 'rings, vertices', sum(sizes))
    return result


def stage(windows, dest):
    items = rings(windows)
    index = jread(INDEX)
    parts = {a: v for a, v in index.items() if any(k in TILES for k, _ in v)}
    blocks = {n: list(decode(body)) for n, body in assets(parts) if n in TILES}
    new = {n: replace(n, group, items) for n, group in blocks.items()}
    assert set(blocks) == TILES
    edges = []
    for tile in ('coast_-80_20', 'coast_-80_25'):
        edges.append(sorted(set(x for _, pts in new[tile] for x,y in pts
                                if -776000 < x < -770600 and y == 250000)))
    assert edges[0] == edges[1] and len(edges[0]) >= 2, edges
    print('shared crossings on 25 N', len(edges[0]))
    for name in ('coast', 'world'):
        area = SCALES[name]
        for lon, lat in [(-28.6999, 38.5774), (-77.34306, 25.05823), (-59.55165, 13.16453)]:
            assert any(sh.Polygon(np.asarray(c)/area).contains(sh.Point(lon,lat))
                       for n, shapes in new.items() if n.startswith(name) for _,c in shapes)
    dest.mkdir(parents=True, exist_ok=True)
    for n, group in new.items():
        (dest/(n+'.bin')).write_bytes(encode(group))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('windows', type=Path)
    cli.add_argument('dest', type=Path)
    cli.add_argument('--fetch', action='store_true')
    cli.add_argument('--tiles', type=Path, nargs='*', default=[])
    args = cli.parse_args()
    if args.fetch or args.tiles:
        fetch(args.windows, args.tiles)
    stage(args.windows, args.dest)
