"""Stage finer arcs of GSHHG 2.3.6 in the atlas coast layer.
Pass basemap_data_hires-2.0.0-py3-none-any.whl and an empty staging folder.
Uses the full-resolution GSHHS level 1 shoreline, not lake or river layers.
Requires NumPy, SciPy and Shapely 2.1+. See SOURCES.md for data licensing.
"""
import argparse
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile

import numpy as np
from scipy.spatial import cKDTree
import shapely as sh

from build import DATA, INDEX, MOBILE, assets, chunks, compact, jread
from vectors import SCALES, decode, encode
from overview_coasts import polygon, source as overview_source, splice, tiles as tile_keys
from overview_six import write_world

S = SCALES['coast']
STEP = 5 * S
# West, south, east, north. Only the more coarsely simplified tiles within
# these ranges need replacing. The Congo estuary has its own detailed layer.
REGIONS = [(-25, 30, 40, 55), (-25, 0, 10, 30), (5, -5, 15, 0),
           (10, -35, 35, -10), (35, -30, 55, 15), (70, 5, 85, 20),
           (95, -10, 115, 15), (115, 5, 125, 20)]
# End vertices of existing ESA WorldCover corrections (shore_patch.py).
# Keep the measured shoreline between each pair intact.
ESA = {(15, -35): ((184608, -343103), (183941, -342860)),
       (-5, 5): ((-12412, 51030), (-13848, 50742)),
       (100, 0): ((1023917, 21341), (1021719, 22207))}

# Existing WorldCover windows (coast_windows.BOXES). Do not insert parallel
# outlines from a different survey, even for islands disjoint after a shift.
SURVEYS = {(15, -35): (18.315, -34.42, 18.57, -34.235),
           (-5, 5): (-1.455, 5.021, -1.112, 5.189),
           (100, 0): (102.012, 2.036, 102.566, 2.395)}


def selected(x, y):
    return any(w <= x < e and s <= y < n for w, s, e, n in REGIONS)


def read_source(wheel):
    prefix = 'mpl_toolkits/basemap_data/gshhs'
    with ZipFile(wheel) as archive:
        meta = archive.read(prefix+'meta_f.dat').splitlines()
        buf = archive.read(prefix+'_f.dat')
    rings, areas = [], []
    for row in meta:
        level, area, count, south, north, off, _, _ = row.split()
        if level != b'1' or float(area) < .025 or float(south) > 55 or float(north) < -35:
            continue
        xy = np.frombuffer(buf, '<f4', 2*int(count), int(off)).reshape(-1, 2)
        if len(xy) < 4 or xy[:, 0].min() > 125 or xy[:, 0].max() < -25:
            continue
        rings.append(xy)
        areas.append(float(area))
    points = np.concatenate(rings).astype(float) * S
    offsets = np.cumsum([0] + [len(r) for r in rings])
    return points, offsets, np.array(areas)


def parts(g):
    if g.geom_type == 'Polygon':
        if not g.is_empty:
            yield g
    elif hasattr(g, 'geoms'):
        for h in g.geoms:
            yield from parts(h)


def quantized(poly):
    if not poly.is_valid:
        poly = sh.make_valid(poly)
    return list(parts(sh.set_precision(poly, 1)))


def vertex_count(records):
    return sum(len(p) for _, p in records)


def refine(old, xy, source, nearby, bounds, tie):
    # Both datasets descend from the same shoreline. Match existing vertices
    # to their unabridged ring before expanding any arc. The historic and
    # current exports can differ by one quantization step on either axis.
    raw, starts, tree = source
    dist, idx = tree.query(xy)
    matched = dist <= 1.45
    ids = starts.searchsorted(idx, side='right') - 1
    if np.array_equal(bounds[0], [-10*S, 35*S]):
        # Keep the previously surveyed estuary used by the Seville voyage.
        matched[np.linalg.norm(xy/S - [-6.36763, 36.78933], axis=1) < .2] = False
    if tie:
        a, b = [old.index(c) for c in tie]
        assert a < b
        matched[a+1:b] = False
        # The two surveys can have distinct nearest vertices at the tie.
        # The ESA coordinates themselves remain fixed.
        for i in (a, b):
            matched[i] = dist[i] <= .005*S
    lo, hi = bounds
    loc, _ = nearby.query(xy/S)
    steps = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    change = np.flatnonzero(matched[1:] & matched[:-1] & (ids[:-1] == ids[1:])
                            & (steps > 40))
    out = []
    cursor = 0
    for i in change:
        j, k = idx[i], idx[i+1]
        if k == j or k == j+1 or np.any((xy[i] == xy[i+1]) & (xy[i] % STEP == 0)):
            continue
        s, t = starts[ids[i]:ids[i]+2]
        if k < j:
            if t-j+k-s > 4000 or not np.array_equal(raw[s], raw[t-1]):
                continue
            arc = np.concatenate([raw[j:t], raw[s+1:k+1]])
        elif k-j < 4000:
            arc = raw[j:k+1]
        else:
            continue
        # Do not change the coordinates or topology at the tile frame.
        if len(arc) < 3 or (arc[1:-1] <= lo+.5).any() or (arc[1:-1] >= hi-.5).any():
            continue
        # At the outlet of the ESA window, do not double back over the
        # last measured edge, e.g. on the west side of Elmina.
        if tie and i == b:
            while len(arc) > 2 and np.dot(arc[1]-xy[b], xy[b]-xy[b-1]) <= 0:
                arc = arc[1:]
        arc = arc.copy()
        arc[0], arc[-1] = xy[i:i+2]
        # Use a finer simplification near the ports. Never interpolate detail.
        distance = min(loc[i], loc[i+1])
        tolerance = 3 if distance < .85 else 8 if distance < 2 else 20
        v = sh.LineString(arc).simplify(tolerance, preserve_topology=False)
        if len(v.coords) <= 2:
            continue
        out.extend(old[cursor:i+1])
        out.extend(map(tuple, np.rint(sh.get_coordinates(v)[1:-1]).astype(int).tolist()))
        cursor = i+1
    out.extend(old[cursor:])
    return out


def improve(cell, records, source, nearby, islands):
    lo = np.array(cell) * S
    hi = lo + STEP
    bounds = (lo, hi)
    land = []
    for r, (tag, old) in enumerate(records):
        assert tag == 0 and old[0] == old[-1]
        xy = np.array(old)
        tie = ESA.get(cell) if r == 0 else None
        line = refine(old, xy, source, nearby, bounds, tie)
        land.extend(quantized(sh.Polygon(line)))
    # Level-1 rings describe separate land masses. Merge touching pieces
    # after quantization, preserving interior rings for the even-odd fill.
    base = sh.union_all(land, grid_size=1)
    sh.prepare(base)
    extra = []
    for p in islands:
        if p.disjoint(base):
            extra.append(p)
    merged = sh.union_all([base, *extra], grid_size=1) if extra else base
    output = []
    for poly in sorted(parts(merged), key=lambda p: -p.area):
        poly = sh.orient_polygons(poly, exterior_cw=True)
        for ring in [poly.exterior, *poly.interiors]:
            output.append((0, [(int(a), int(b)) for a, b in ring.coords]))
    return output, len(extra)


def coast(wheel, rows, index):
    pins = [x['co'] for x in jread(DATA/'story.json')['P']]
    nearby = cKDTree(pins)
    raw, starts, areas = read_source(wheel)
    source = raw, starts, cKDTree(raw)
    chosen = {f'coast_{x}_{y}': (x, y) for x, y, size, n in rows
              if selected(x, y) and size > 70}
    # Missing small offshore islands may be added only if the entire source
    # ring lies within the same cell, near a story site and clear of old land.
    islands = {}
    for i in np.flatnonzero((areas >= .1) & (areas < 200)):
        xy = raw[starts[i]:starts[i+1]]
        if nearby.query(xy[0]/S)[0] > 1.25:
            continue
        cell = tuple((np.floor(xy.min(0)/STEP)*5).astype(int))
        lo = np.array(cell)*S
        if (xy <= lo+.5).any() or (xy >= lo+STEP-.5).any():
            continue
        if cell in SURVEYS and sh.box(*SURVEYS[cell]).intersects(sh.Polygon(xy/S)):
            continue
        poly = sh.Polygon(xy).simplify(3)
        islands.setdefault(cell, []).extend(quantized(poly))
    groups = {k: g for k, g in index.items() if any(key in chosen for key, _ in g)}
    revised, details = {}, {}
    for key, b in assets(groups):
        if key not in chosen:
            continue
        cell = chosen[key]
        before = list(decode(b))
        after, added = improve(cell, before, source, nearby, islands.get(cell, ()))
        blob = encode(after)
        if blob == b:
            continue
        revised[key] = blob
        details[key] = [len(b), len(blob), vertex_count(before), vertex_count(after), added]
    return revised, details


# Intersections of the revised coast with the retained world arcs.
# The finer Cape Lopez tolerance keeps the cape on the landward side.
TIES = {
    565: [565, 63, .7, 8.8548305987, -.9452450111, 8.7796, -.6817304054, .0025, .91024497],
    643: [643, 0, .36, 10.3381249001, 43.4790254328, 10.3214962217, 43.5780253329, .005, .15264013],
}


def overview(dest, index, manifest, changes):
    ties = [TIES.get(row[0], row) for row in jread(DATA/'overview-ties.json')]
    pins = jread(DATA/'story.json')['P']
    names = {'world_0_0'}
    jobs = []
    for i, j, r, x, y, u, v, tol, length in TIES.values():
        a, b = pins[i]['co']
        box = sh.box(a-r, b-r, a+r, b+r)
        names.update(tile_keys(box.bounds))
        jobs.append((i, j, box, sh.Point(x, y), sh.Point(u, v), tol, length))
    groups = {k: g for k, g in index.items() if any(key in names for key, _ in g)}
    blobs = {k: changes.get(k, b) for k, b in assets(groups) if k in names}
    rows = list(decode(blobs['world_0_0']))
    worlds = [polygon(c, 'world') for _, c in rows]
    for i, j, box, p, q, tol, length in jobs:
        arc = overview_source(blobs, box, p, q, length).simplify(tol)
        t, coords = rows[j]
        out = splice(i, coords, worlds, j, arc)
        rows[j] = (t, out)
        worlds[j] = polygon(out, 'world')
        assert worlds[j].intersects(sh.Point(pins[i]['co']))
    old_bytes = len(blobs['world_0_0'])
    block = encode(rows)
    (dest/'tiles/world').mkdir(parents=True, exist_ok=True)
    (dest/'tiles/world/0_0.bin').write_bytes(block)
    (dest/'data/overview-ties.json').write_bytes(
        ('[\n' + ',\n'.join(map(compact, ties)) + '\n]\n').encode())
    write_world(dest, manifest, rows, old_bytes)
    return [old_bytes, len(block)]


def stage(wheel, dest):
    index = jread(INDEX)
    rows = jread(MOBILE/'coast/index.json')
    changes, details = coast(wheel, rows, index)
    folder = dest/'data'
    pack = folder/'packs'
    meta = folder/'mobile/coast'
    tiles = dest/'tiles/coast'
    for p in [pack, meta, tiles]:
        p.mkdir(parents=True, exist_ok=True)
    for row in rows:
        key = 'coast_' + '_'.join(map(str, row[:2]))
        if key in changes:
            row[-2:] = [len(changes[key]), details[key][3]]
            (tiles/(key[6:]+'.bin')).write_bytes(changes[key])
    (meta/'index.json').write_bytes(compact(rows).encode())
    manifest, replaced = {}, {}
    for old, entries in index.items():
        if not any(k in changes for k, n in entries):
            manifest[old] = entries
            continue
        changed = [(k, changes.get(k, b)) for k, b in assets({old: entries})]
        replaced[old] = []
        for batch in chunks(changed, 115000):
            body = b''.join(b for k, b in batch)
            name = 'coast-' + sha256(body).hexdigest()[:16]
            (pack/(name+'.bin')).write_bytes(body)
            replaced[old].append(name)
            manifest[name] = [[k, len(b)] for k, b in batch]
    world = overview(dest, index, manifest, changes)
    report = dict(packs=replaced, tiles=details, world=world)
    (dest/'replacements.json').write_bytes((compact(report)+'\n').encode())
    print('Cells changed:', len(changes), 'pack delta (bytes):',
          sum(v[1]-v[0] for v in details.values()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('wheel', type=Path)
    p.add_argument('dest', type=Path)
    args = p.parse_args()
    stage(args.wheel, args.dest)
