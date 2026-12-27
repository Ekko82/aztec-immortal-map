"""Prepare overview banks, river lines and lake seam indices.

Reproduce the v1.2 Great Lakes edits from an unpacked v1.1 map. Use separate
input/output directories. Run from the atlas root after unpacking v1.1 tiles:

    python tools/great_lakes_channels.py work/v11-tiles work/channels

Requires numpy and shapely 2. Only world and rworld are re-encoded. The
existing 1:100000-degree water rings remain untouched at this stage. The
printed pairs locate artificial boundaries for checking the shore merge.
"""
from pathlib import Path
import argparse
import json
from math import radians, cos

import numpy as np
import shapely as sh
from shapely import affinity as af

from vectors import decode, encode, SCALES


def load(base, layer, key='0_0'):
    return list(decode((base/layer/(key+'.bin')).read_bytes()))


def write(root, layer, rows):
    folder = root/'mobile'/layer
    folder.mkdir(parents=True, exist_ok=True)
    b = encode(rows)
    assert list(decode(b)) == rows
    (folder/'0_0.bin').write_bytes(b)
    index = [[0, 0, len(b), sum(len(x) for _,x in rows)]]
    (folder/'index.json').write_text(json.dumps(index, separators=(',',':')), encoding='utf8')


def metres(g):
    if g.is_empty:
        return 0.
    return af.scale(g, 111320*cos(radians(g.centroid.y)), 111132, origin=(0, 0)).length


def water_cuts(water):
    # Shared edges in v1.1. Two vertices at the lower St Marys outlet
    # differ by 3.1 and 1.1 m between opposite sides. Keep both integer
    # representations in the stroke filter. Never select an island ring.
    scale = SCALES['water']
    edges = []
    for i in (450, 467, 475, 275, 263, 267, 490, 720):
        tag, xy = water[i]
        assert tag == 0 and xy[0] == xy[-1] and not sh.LinearRing(xy).is_ccw
        for a,b in zip(xy, xy[1:]):
            line = sh.LineString(np.asarray([a,b])/scale)
            if metres(line) > 500:
                edges.append((i, a, b, line))
    tree = sh.STRtree([row[-1] for row in edges])
    result = []
    matches = 0
    for n,(i,a,b,line) in enumerate(edges):
        for j in tree.query(line, predicate='dwithin', distance=.00006):
            q,c,d,_ = edges[j]
            if j <= n or q == i:
                continue
            unit = np.array([111320*cos(radians(line.centroid.y)),111132])/scale
            if np.max(np.linalg.norm((np.array([a,b])-[d,c])*unit, axis=1)) > 4:
                continue
            matches += 1
            for edge in ([*a,*b],[*d,*c]):
                if edge not in result:
                    result.append(edge)
    assert matches == 6 and len(result) == 7
    return result


def restore_rivers(base, water):
    # The overview simplification cut across Drummond and Grand islands.
    # Reuse the detailed stream at the same two endpoints and a smaller
    # tolerance. Never reconnect the pieces already clipped at the islands.
    records = load(base,'rworld')
    for i, tile, source_row, island in [
        (821, '-85_45_3', 10, 485),
        (822, '-85_45_3', 11, 485),
        (1107, '-85_40_3', 11, 264),
    ]:
        tag, old = records[i]
        t, raw = load(base, 'river', tile)[source_row]
        assert t == tag == 1003
        land = sh.Polygon(np.asarray(water[island][1])/SCALES['water'])
        assert land.exterior.is_ccw
        scale = SCALES['rworld']
        src = sh.LineString(np.asarray(raw)/SCALES['river'])
        projected = np.asarray(src.simplify(.002, preserve_topology=False).coords)
        new = [tuple(p) for p in np.rint(projected*scale).astype(int).tolist()]
        assert (new[0], new[-1]) == (old[0],old[-1])
        before = sh.LineString(np.array(old)/scale)
        after = sh.LineString(np.array(new)/scale)
        assert after.disjoint(land)
        print(f'rworld {i}, {metres(before.intersection(land)):.1f} m inside the island -> 0 m')
        records[i] = tag, new
    return records


def restore_estuary(base, world_rivers):
    # Reinsert the four omitted vertices from the detailed GSHHG coast at
    # Québec. Both layers use the same estuary. Do not extend the river.
    rows = load(base, 'world')
    t, coarse = rows[79]
    tag, detail = load(base,'coast','-75_45')[0]
    assert t == tag == 0
    out = SCALES['world']
    fine = SCALES['coast']
    a = detail.index((-712087,468226))
    b = detail.index((-709905,468341), a)
    assert b == a+5
    segment = [tuple(p) for p in np.rint(np.array(detail[a:b+1])*out/fine).astype(int).tolist()]
    start = coarse.index(segment[0])
    if coarse[start:start+len(segment)] != segment:
        assert coarse[start+1] == segment[-1]
    else:
        return rows
    improved = coarse[:start]+segment+coarse[start+2:]
    terminal = sh.Point(np.array(world_rivers[933][1][-1])/SCALES['rworld'])
    def coast_gap(points):
        # Limit geometry checks to the local bank. The global outline wraps
        # the date line and has independent simplification elsewhere.
        shape = sh.Polygon(np.array(points)/out)
        return shape.contains(terminal), metres(sh.shortest_line(terminal, shape.boundary))
    before, after = coast_gap(coarse), coast_gap(improved)
    assert before[0] and not after[0]
    print(f'St Lawrence mouth: {before[1]:.1f} m inland -> {after[1]:.1f} m in estuary')
    rows[79] = t, improved
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tiles', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    water = load(args.tiles, 'water')
    print(json.dumps(water_cuts(water), separators=(',',':')))
    rivers = restore_rivers(args.tiles, water)
    world = restore_estuary(args.tiles, rivers)
    write(args.output, 'rworld', rivers)
    write(args.output, 'world', world)


if __name__ == '__main__':
    main()
