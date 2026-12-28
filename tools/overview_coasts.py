"""Stage local corrections to the overview from the detailed GSHHG coast.

Use with data/overview-ties.json. Rows give a point ID for the crop centre,
world ring ID, radius, two shore intersections (lon, lat), simplification
tolerance and arc length in degrees to disambiguate the two possible paths.
This rebuilds the affected arcs without unioning or reprojecting continents.
"""
import argparse
import math
from pathlib import Path

import shapely as sh
from shapely.ops import substring

from build import DATA, INDEX, assets, jread
from overview_six import key, polygon, quantized, write_world
from vectors import decode, SCALES


def tiles(bounds):
    w, s, e, n = bounds
    for a in range(math.floor(w/5), math.floor(e/5)+1):
        for b in range(math.floor(s/5), math.floor(n/5)+1):
            yield key(5*a, 5*b)


def source(blobs, box, p, q, length):
    """Recover the real coast even where several tiles meet at an island."""
    parts = []
    for name in tiles(box.bounds):
        if name not in blobs:
            continue
        for _, c in decode(blobs[name]):
            g = polygon(c, 'coast')
            if g.intersects(box):
                parts.append((g if g.is_valid else sh.make_valid(g)).intersection(box))
    for area in sh.get_parts(sh.union_all(parts)):
        if area.geom_type != 'Polygon':
            continue
        for ring in [area.exterior, *area.interiors]:
            if max(ring.distance(p), ring.distance(q)) > 1e-7:
                continue
            path = sh.LineString(ring.coords)
            a, b = path.project(p), path.project(q)
            if abs(abs(a-b)-length) < 1e-6:
                arc = substring(path, a, b)
            elif abs(path.length-abs(a-b)-length) < 1e-6:
                end, start = (path.length, 0) if a > b else (0, path.length)
                arc = sh.LineString([*substring(path, a, end).coords,
                                     *list(substring(path, start, b).coords)[1:]])
            else:
                continue
            if arc.distance(box.boundary) > .00005:
                return arc
    raise ValueError(f'Detailed shore no longer matches endpoints {p} {q}')


def splice(i, old, worlds, j, centre):
    """Keep all vertices outside the ties, including shared junctions."""
    scale = SCALES['world']
    arc_grid = quantized(centre.coords, scale)
    if any(k == arc_grid[0] and old[pos:pos+len(arc_grid)] == arc_grid
           for pos, k in enumerate(old)):
        return old
    path = sh.LineString(worlds[j].exterior.coords)
    p, q = map(sh.Point, (centre.coords[0], centre.coords[-1]))
    a, b = path.project(p), path.project(q)
    if a >= b or max(p.distance(path), q.distance(path)) > .8/scale:
        raise ValueError(f'P{i} unexpected alignment with overview')
    left = list(substring(path, 0, a).coords)[:-1]
    right = list(substring(path, b, path.length).coords)[1:]
    # Adjacent splices may share an intersection already rounded on the grid.
    if left and sh.Point(left[-1]).distance(p) < .75/scale:
        left.pop()
    if right and sh.Point(right[0]).distance(q) < .75/scale:
        right.pop(0)
    middle = list(centre.coords)
    coords = quantized(left+middle+right, scale)
    piece = quantized(left[-1:]+middle+right[:1], scale)
    arc = sh.LineString([(x/scale, y/scale) for x, y in piece])
    if not arc.is_simple or coords[0] != coords[-1]:
        raise ValueError(f'P{i} crossed or open shore')
    for side in (left, right):
        if len(side) > 1:
            line = sh.LineString(side)
            hit = line.intersection(arc)
            if hit.geom_type != 'Point' or not hit.touches(arc) or not hit.touches(line):
                raise ValueError(f'P{i} coast crosses unmodified section')
    for other, g in enumerate(worlds):
        if other != j and g.intersects(arc):
            raise ValueError(f'P{i} intersects ring {other}')
    if worlds[j].is_valid and not polygon(coords, 'world').is_valid:
        raise ValueError(f'P{i} invalid result')
    return coords


def stage(dest):
    pins = jread(DATA/'story.json')['P']
    jobs = []
    names = {'world_0_0'}
    for i, j, r, x, y, u, v, tolerance, length in jread(DATA/'overview-ties.json'):
        lon, lat = pins[i]['co']
        box = sh.box(lon-r, lat-r, lon+r, lat+r)
        jobs.append((i, j, box, sh.Point(x, y), sh.Point(u, v), tolerance, length))
        names.update(tiles(box.bounds))
    index = jread(INDEX)
    blobs = {k: b for k, b in assets({f: rows for f, rows in index.items()
                                      if any(k in names for k, _ in rows)}) if k in names}
    rows = list(decode(blobs['world_0_0']))
    worlds = [polygon(c, 'world') for _, c in rows]
    count = 0
    for i, j, box, p, q, tolerance, length in jobs:
        centre = source(blobs, box, p, q, length).simplify(tolerance)
        tag, original = rows[j]
        coords = splice(i, original, worlds, j, centre)
        if coords == original:
            continue
        count += 1
        rows[j] = (tag, coords)
        worlds[j] = polygon(coords, 'world')
    print(len(jobs), 'verified arcs,', count, 'changes')
    if count:
        write_world(dest, index, rows, len(blobs['world_0_0']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    stage(parser.parse_args().stage)
