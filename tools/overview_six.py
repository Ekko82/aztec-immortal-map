"""Stage six isolated overview islands from the existing GSHHG coast blocks.

Run after high-resolution shoreline updates. Requires Shapely 2.
Only world_0_0 and its metadata change. Keep the same upstream terms
as the existing coast geometry. No point markers are displaced.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import math
import shapely as sh
from shapely.ops import substring

from build import DATA, INDEX, MOBILE, assets, compact, jread
from vectors import SCALES, decode, encode

ISLANDS = (270, 410, 525, 632, 198, 290)


def key(x, y):
    return f'coast_{5*math.floor(x/5)}_{5*math.floor(y/5)}'


def polygon(coords, name):
    return sh.Polygon([(x/SCALES[name], y/SCALES[name]) for x, y in coords])


# These islands overlap the coarse continental outline. Retain only a
# real segment of the detailed mainland shore between two intersections.
CHANNELS = {
    198: (2, (-130.29751, 54.24530), (-130.27743, 54.34062)),
    290: (0, (-16.35880, 20.42271), (-16.46290, 20.64607)),
}


def quantized(line, scale):
    points = []
    for x, y in line:
        pt = (round(x*scale), round(y*scale))
        if not points or pt != points[-1]:
            points.append(pt)
    return points


def channel(i, original, detailed, island):
    # Neither union nor an artificial water buffer gives a real channel.
    # Reuse all unrelated continental vertices without a global repair.
    scale = SCALES['world']
    j, start, end = CHANNELS[i]
    coast = polygon(list(decode(detailed))[j][1], 'coast')
    old = sh.LineString(original.exterior.coords)
    coast_line = sh.LineString(coast.exterior.coords)

    def tie(coord):
        p = sh.Point(coord)
        box = p.buffer(.0001)
        both = old.intersection(box).intersection(coast_line)
        candidates = [v for v in sh.get_parts(both) if v.geom_type == 'Point']
        q = min(candidates, key=p.distance)
        if p.distance(q) > .00002:
            raise ValueError(f'P{i}: no local tie point')
        return old.project(q), coast_line.project(q)

    a, b = tie(start)
    c, d = tie(end)
    if not (a < c < a+1 and b < d < b+1):
        raise ValueError(f'P{i}: unexpected orientation')
    left = list(substring(old, 0, a).coords)[:-1]
    right = list(substring(old, c, old.length).coords)[1:]
    centre = list(substring(coast_line, b, d).simplify(.001).coords)
    coords = quantized(left+centre+right, scale)
    mainland = polygon(coords, 'world')
    reach = sh.LineString([(x/scale, y/scale) for x, y in
                          quantized(left[-1:]+centre+right[:1], scale)])
    if not reach.is_simple or island.distance(mainland) <= 1/scale:
        raise ValueError(f'P{i}: island channel closed')
    # Check the new arc against both unmodified sides. The two retained
    # junction vertices are the only allowed contacts.
    for side in (left, right):
        cross = reach.intersection(sh.LineString(side))
        if cross.geom_type != 'Point' or not cross.touches(reach):
            raise ValueError(f'P{i}: mainland splice crosses itself')
    return coords, mainland, reach


def stage(dest):
    pins = jread(DATA/'story.json')['P']
    index = jread(INDEX)
    files = {'world_0_0'} | {key(*pins[i]['co']) for i in ISLANDS}
    blobs = dict(assets({f: rows for f, rows in index.items() if any(k in files for k, _ in rows)}))
    rows = list(decode(blobs['world_0_0']))
    worlds = [polygon(c, 'world') for _, c in rows]
    scale = SCALES['world']
    changed = False
    for i in ISLANDS:
        co = pins[i]['co']
        point = sh.Point(co)
        if any(g.intersects(point) for g in worlds):
            print(i, 'already present')
            continue
        src = key(*co)
        matches = [g for _, c in decode(blobs[src]) if (g := polygon(c, 'coast')).contains(point)]
        if len(matches) != 1:
            raise ValueError(f'P{i}: expected one independent coast island')
        g = matches[0]
        w, s, e, n = g.bounds
        if not (g.is_valid and e-w < .35 and n-s < .25 and key(w, s) == src == key(e, n)):
            raise ValueError(f'P{i}: invalid, oversized or clipped source ring')
        # Keep the rock and Annobón as surveyed. Long Cay has a much
        # denser coast than required by the overview.
        outline = g.simplify(.001) if len(g.exterior.coords) > 50 else g
        island = sh.set_precision(outline, 1/scale)
        # The old Tongatapu polygon is an isolated eleven-vertex version
        # of the same island. Replace this ring, retaining its position.
        overlap = [j for j, v in enumerate(worlds) if island.intersects(v)]
        if i == 632:
            if len(overlap) != 1 or island.intersection(worlds[overlap[0]]).area < .8*island.area:
                raise ValueError('Unexpected Tongatapu outline')
        elif i in CHANNELS:
            if len(overlap) != 1:
                raise ValueError(f'P{i}: unexpected island overlap')
            j = overlap[0]
            changed_coords, mainland, arc = channel(i, worlds[j], blobs[src], island)
            if any(v.intersects(arc) for k, v in enumerate(worlds) if k != j):
                raise ValueError(f'P{i}: splice reaches another island')
            rows[j] = (0, changed_coords)
            worlds[j] = mainland
            overlap = []
        elif overlap:
            raise ValueError(f'P{i}: island intersects existing mainland or island')
        if not (island.geom_type == 'Polygon' and island.contains(point) and
                .95 < island.area/g.area < 1.05):
            raise ValueError(f'P{i}: overview overlaps another island or loses the marker')
        coords = [(round(x*scale), round(y*scale)) for x, y in island.exterior.coords]
        if overlap:
            rows[overlap[0]] = (0, coords)
            worlds[overlap[0]] = island
        else:
            rows.append((0, coords))
            worlds.append(island)
        changed = True
        print(i, len(coords), 'vertices', round(island.area/g.area, 4), 'area ratio')
    if not changed:
        return
    write_world(dest, index, rows, len(blobs['world_0_0']))


def write_world(dest, index, rows, original_bytes):
    block = encode(rows)
    old = next(k for k, v in index.items() if v == [['world_0_0', original_bytes]])
    new = 'world-'+sha256(block).hexdigest()[:16]
    updated = {new if k == old else k: [['world_0_0', len(block)]] if k == old else v
               for k, v in index.items()}
    meta = jread(MOBILE/'world'/'index.json')
    meta[0][-2:] = [len(block), sum(len(c) for _, c in rows)]
    out = dest/'data'
    (out/'packs').mkdir(parents=True, exist_ok=True)
    (out/'mobile'/'world').mkdir(parents=True, exist_ok=True)
    (out/'packs'/(new+'.bin')).write_bytes(block)
    (out/'mobile'/'world'/'index.json').write_bytes(compact(meta).encode())
    (out/'pack-index.json').write_bytes((compact(updated)+'\n').encode())
    print(old, '->', new, 'delta', len(block)-original_bytes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', type=Path)
    stage(parser.parse_args().stage)
