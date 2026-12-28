"""Validate a far_shores.py staging directory against the source release.

Specify --before if the source data directory is different from the current
one. With --wheel the report includes distances to the unabridged GSHHG
vertices as a check of simplification, not of survey accuracy.
"""
from hashlib import sha256
from pathlib import Path
import argparse
import math
import numpy as np
import shapely as sh

from build import DATA, INDEX, assets, compact, jread
from vectors import decode
from far_shores import ESA, S, STEP, SURVEYS, TIES, read_source
from overview_coasts import polygon, source, splice, tiles


def unpack(directory, groups):
    values = {}
    for name, entries in groups.items():
        b = (directory/'packs'/(name+'.bin')).read_bytes()
        assert name.split('-')[1] == sha256(b).hexdigest()[:16]
        pos = 0
        for key, size in entries:
            assert key not in values
            values[key] = b[pos:pos+size]
            pos += size
        assert pos == len(b)
    return values


def frame(rings):
    edges = []
    for _, ring in rings:
        for a, b in zip(ring, ring[1:]):
            if a != b and any(a[i] == b[i] and a[i] % STEP == 0 for i in range(2)):
                edges.append(sh.LineString([a, b]))
    return sh.union_all(edges)


def segments(rings):
    pieces = []
    for _, ring in rings:
        v = np.asarray(ring)
        edge = np.any((np.diff(v, axis=0) == 0) & (v[:-1] % STEP == 0), axis=1)
        pieces.append(np.stack((v[:-1], v[1:]), axis=1)[~edge])
    return np.concatenate(pieces) / S


def land(polys, coords):
    result = np.zeros(len(coords), dtype=bool)
    for g in polys:
        result ^= sh.intersects_xy(g, coords[:, 0], coords[:, 1])
    return result


def crossing(line, polys):
    result = sh.GeometryCollection()
    for g in polys:
        if g.intersects(line):
            result = result.symmetric_difference(line.intersection(g if g.is_valid else sh.make_valid(g)))
    return result


def verify_world(after, rows, pins):
    # Exercise the same source, rounding and splice as overview_coasts.stage.
    world = [polygon(c, 'world') for _, c in rows]
    required = set()
    tests = []
    for i, j, r, x, y, u, v, tol, length in jread(after/'overview-ties.json'):
        a, b = pins[i]
        box = sh.box(a-r, b-r, a+r, b+r)
        required.update(tiles(box.bounds))
        tests.append((i, j, box, sh.Point(x, y), sh.Point(u, v), tol, length))
    entries = jread(after/'pack-index.json')
    names = {f: g for f, g in entries.items() if (after/'packs'/(f+'.bin')).exists()
             and any(k in required for k, _ in g)}
    blobs = unpack(after, names)
    needed = required - blobs.keys()
    current = {f: g for f, g in jread(INDEX).items() if any(k in needed for k, _ in g)}
    blobs.update({k: b for k, b in assets(current) if k in needed})
    for i, j, box, p, q, tol, length in tests:
        centre = source(blobs, box, p, q, length).simplify(tol)
        assert splice(i, rows[j][1], world, j, centre) == rows[j][1], i
    return len(tests)


def compare(wheel, pins, shore, output):
    raw, _, _ = read_source(wheel)
    raw /= S
    subjects = [521, 495, 515, 565, 525, 274, 531, 562, 613, 616, 620, 643, 645, 568, 634, 647]
    for i in subjects:
        q = pins[i]
        scale = np.array([math.cos(math.radians(q[1])), 1]) * 111.195
        # Approximate local tangent plane. Window extends 0.52 degrees
        # north/south and the equivalent distance east/west, about 58 km.
        extent = .52*111.195
        window = extent/scale
        mask = (np.abs(raw[:, 0]-q[0]) <= window[0]) & (np.abs(raw[:, 1]-q[1]) <= window[1])
        v = sh.points((raw[mask]-q)*scale)
        result = []
        local = [z for (x, y), z in shore.items()
                 if np.all(np.abs(q - [x+2.5, y+2.5]) <= 2.5+window+.25)]
        for source_edges in zip(*local):
            edges = (np.concatenate(source_edges)-q) * scale
            centres = edges.mean(axis=1)
            focus = np.max(np.abs(centres), axis=1) <= extent
            lengths = np.linalg.norm(np.diff(edges[focus], axis=1), axis=-1)
            tree = sh.STRtree(sh.linestrings(edges))
            _, dist = tree.query_nearest(v, return_distance=True, all_matches=False)
            result.append(dict(segments=len(lengths),
                               p95_km=round(float(np.percentile(lengths, 95)), 3),
                               max_km=round(float(lengths.max()), 3),
                               gshhg_vertex_p95_m=round(float(np.percentile(dist, 95))*1000)))
        output[str(i)] = dict(samples=len(v), old=result[0], new=result[1])


def check(before, stage, wheel):
    after = stage/'data'
    replacement = jread(stage/'replacements.json')
    keys = replacement['tiles']
    old_index = jread(before/'pack-index.json')
    new_index = jread(after/'pack-index.json')
    old = unpack(before, {k: g for k, g in old_index.items()
                          if k in replacement['packs'] or k.startswith('world-')})
    writes = {k for group in replacement['packs'].values() for k in group}
    new = unpack(after, {k: g for k, g in new_index.items() if k in writes or k.startswith('world-')})
    assert old.keys() == new.keys()
    assert {k for k in old if old[k] != new[k]} == set(keys) | {'world_0_0'}
    assert not set(keys).intersection(jread(DATA/'initial-keys.json'))
    assert 'coast_10_-10' not in keys
    pins = np.array([p['co'] for p in jread(DATA/'story.json')['P']])
    paths = {}
    for i, route in enumerate(jread(DATA/'guides.json')['routes']):
        for j, leg in enumerate(route['path']):
            # A date-line crossing cannot pass through this longitude range.
            lines = [[a, b] for a, b in zip(leg, leg[1:]) if abs(a[0]-b[0]) < 180]
            if lines:
                paths[i, j] = sh.MultiLineString(lines)
    metadata = {(x, y): [b, n] for x, y, b, n in jread(after/'mobile/coast/index.json')}
    touched, invalid, kept, shore, tracks = set(), 0, {}, {}, []
    kept_islands = {}
    for k in keys:
        x, y = map(int, k.split('_')[1:])
        a, b = list(decode(old[k])), list(decode(new[k]))
        assert metadata[x, y] == [len(new[k]), sum(len(c) for _, c in b)]
        assert (stage/'tiles/coast'/(k[6:]+'.bin')).read_bytes() == new[k]
        assert all(t == 0 and len(c) >= 4 and c[0] == c[-1] for t, c in b)
        assert frame(a).equals(frame(b)), k
        if (x, y) in ESA:
            u, v = ESA[x, y]
            p = a[0][1]
            retained = p[p.index(u):p.index(v)+1]
            assert any(u in q and (q+q[1:])[q.index(u):q.index(u)+len(retained)] == retained for _, q in b)
            kept[k] = len(retained)
        shore[x, y] = segments(a), segments(b)
        pre = [polygon(c, 'coast') for _, c in a]
        post = [polygon(c, 'coast') for _, c in b]
        box = sh.box(x, y, x+5, y+5)
        invalid += sum(not g.is_valid for g in pre)
        assert all(g.is_valid and box.covers(g) for g in post), k
        if (x, y) in SURVEYS:
            window = sh.box(*SURVEYS[x, y])
            originals = [g for g in pre if window.contains(g)]
            final = [g for g in post if window.contains(g)]
            assert len(originals) == len(final)
            assert all(any(a.equals(b) for b in final) for a in originals)
            kept_islands[k] = len(final)
        ids = np.flatnonzero(sh.intersects_xy(box, pins[:, 0], pins[:, 1]))
        touched.update(map(int, ids))
        assert np.array_equal(land(pre, pins[ids]), land(post, pins[ids])), k
        for (i, j), line in paths.items():
            if not box.intersects(line):
                continue
            tracks.append([i, j, k])
            near = box.intersection(line)
            left, right = crossing(near, pre), crossing(near, post)
            # One grid unit, about eleven metres at the equator.
            assert left.symmetric_difference(right).length < 1/S, (i, j, k)
    world = 'world_0_0'
    a, b = list(decode(old[world])), list(decode(new[world]))
    assert len(a) == len(b)
    assert (stage/'tiles/world/0_0.bin').read_bytes() == new[world]
    assert jread(after/'mobile/world/index.json')[0][-2:] == [len(new[world]), sum(len(c) for _, c in b)]
    changed = [i for i, code in enumerate(a) if code != b[i]]
    assert set(changed) == {r[1] for r in TIES.values()}
    def world_mask(records):
        return land([polygon(records[i][1], 'world') for i in changed], pins)
    assert np.array_equal(world_mask(a), world_mask(b))
    arcs = verify_world(after, b, pins)
    result = dict(cells=len(keys), pins=len(pins), in_cells=sorted(touched), kept_esa=kept,
                  kept_esa_islands=kept_islands, invalid_old=invalid, invalid_new=0, altered_frames=0, changed_pin_sides=0,
                  crossings=tracks, verified_overview_arcs=arcs,
                  bytes_coast=sum(v[1]-v[0] for v in keys.values()),
                  bytes_world=len(new[world])-len(old[world]), islands=sum(v[4] for v in keys.values()))
    if wheel:
        result['spacing'] = {}
        compare(wheel, pins, shore, result['spacing'])
    print(compact(result))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage', type=Path)
    p.add_argument('--before', type=Path, default=DATA)
    p.add_argument('--wheel', type=Path)
    args = p.parse_args()
    check(args.before, args.stage, args.wheel)
