"""Close Chongming's overview shoreline with its other measured coast.

Requires Shapely 2 and the existing atlas packets. The detailed coast and
river layers remain unchanged. GSHHG attribution and license: SOURCES.md.
"""
import argparse
from pathlib import Path

import shapely as sh
from shapely.ops import substring

from build import DATA, INDEX, assets, jread
from overview_coasts import polygon, quantized, source, splice
from overview_six import key, write_world
from vectors import SCALES, decode, encode

PIN = 529


def island(blobs):
    lon, lat = jread(DATA/'story.json')['P'][PIN]['co']
    pin = sh.Point(lon, lat)
    _, j, radius, x, y, u, v, tol, length = next(
        row for row in jread(DATA/'overview-ties.json') if row[0] == PIN)
    frame = sh.box(lon-radius, lat-radius, lon+radius, lat+radius)
    p, q = sh.Point(x, y), sh.Point(u, v)
    coast = blobs[key(lon, lat)]
    detail, = [g for _, ring in decode(coast)
               if (g := polygon(ring, 'coast')).contains(pin)]
    assert detail.is_valid and frame.contains(detail)
    edge = sh.LineString(detail.exterior.coords)
    a, b = edge.project(p), edge.project(q)
    # The retained southern arc crosses the start of the detailed ring.
    # The rest of that ring runs once from b back to a, by way of the east.
    assert a < b and abs(edge.length - (b-a) - length) < 1e-6
    south = source(blobs, frame, p, q, length).simplify(tol)
    rest = substring(edge, b, a).simplify(tol)
    scale = SCALES['world']
    existing = quantized(south.coords, scale)
    returning = quantized(rest.coords, scale)
    assert returning[0] == existing[-1] and returning[-1] == existing[0]
    ring = existing + returning[1:]
    result = polygon(ring, 'world')
    assert result.is_valid and result.contains(pin)
    assert result.intersection(detail).area > .98*detail.area
    return j, detail, existing, ring, south


def stage(dest):
    index = jread(INDEX)
    wanted = {'world_0_0', key(*jread(DATA/'story.json')['P'][PIN]['co'])}
    groups = {f: rows for f, rows in index.items() if any(k in wanted for k, _ in rows)}
    blobs = {k: b for k, b in assets(groups) if k in wanted}
    j, _, existing, ring, south = island(blobs)
    rows = list(decode(blobs['world_0_0']))
    tag, before = rows[j]
    if before == ring:
        print('Chongming already complete')
        return
    if before != existing + existing[:1]:
        raise ValueError('Review the existing island before replacing its closing segment')
    rows[j] = (tag, ring)
    worlds = [polygon(c, 'world') for _, c in rows]
    assert all(worlds[j].disjoint(g) for i, g in enumerate(worlds) if i != j)
    assert splice(PIN, ring, worlds, j, south) == ring
    write_world(dest, index, rows, len(blobs['world_0_0']))
    tile = dest/'tiles/world/0_0.bin'
    tile.parent.mkdir(parents=True, exist_ok=True)
    tile.write_bytes(encode(rows))


if __name__ == '__main__':
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('dest', type=Path)
    stage(arg.parse_args().dest)
