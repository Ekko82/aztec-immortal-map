"""Check that the atlas overview island leaves both Yangtze channels open.

With no argument test installed data. Pass the output of chongming.py
to test staged geometry before installing it. Requires Shapely 2.
"""
from hashlib import sha256
from pathlib import Path
import argparse

import shapely as sh

from build import DATA, INDEX, assets, compact, jread
from chongming import PIN, island
from huanghuai import river_variants
from overview_coasts import polygon, source, splice, tiles
from vectors import SCALES, decode

WINDOW = sh.box(120.02, 31.14, 122.26, 32.40)
# Cross sections in open water, not asserted navigational depths or tracks.
SPLIT = 121.436
SOUTH = sh.Point(SPLIT, 31.501)
NORTH = sh.Point(SPLIT, 31.810)
EAST = sh.Point(122.20, 31.55)


def water_check(rings, island_poly, end, scale):
    water = WINDOW
    for g in rings:
        if g.intersects(WINDOW):
            valid = g if g.is_valid else sh.make_valid(g)
            water = water.symmetric_difference(valid.intersection(WINDOW))
    assert not water.intersects(sh.Point(jread(DATA/'story.json')['P'][PIN]['co']))
    assert water.contains(NORTH) and water.contains(SOUTH)
    assert sh.LineString([SOUTH, NORTH]).intersects(island_poly)
    # Both branches must connect the river on the west to the sea on the
    # east. A single merged passage elsewhere would not satisfy this test.
    for anchor, half in [
        (end, sh.box(120, 31, SPLIT, 33)),
        (EAST, sh.box(SPLIT, 31, 123, 33)),
    ]:
        components = sh.get_parts(water.intersection(half))
        connected = min(components, key=anchor.distance)
        assert connected.distance(anchor) < 1/scale
        assert connected.covers(NORTH) and connected.covers(SOUTH)
    return round(water.distance(end), 7)


def check(stage=None):
    pins = jread(DATA/'story.json')['P']
    ties = jread(DATA/'overview-ties.json')
    names = {'world_0_0', 'coast_120_30', 'rworld_0_0', 'water_0_0'}
    for i, j, r, *_ in ties:
        x, y = pins[i]['co']
        names.update(tiles((x-r, y-r, x+r, y+r)))
    river_keys = {'river_'+k for k, bounds in jread(DATA/'river-extents.json').items()
                  if sh.box(*bounds).intersects(WINDOW)}
    names.update(river_keys)
    index = jread(INDEX)
    blocks = {f: rows for f, rows in index.items() if any(k in names for k, _ in rows)}
    blobs = {k: v for k, v in assets(blocks) if k in names}
    installed = list(decode(blobs['world_0_0']))
    if stage:
        staged = jread(stage/'data/pack-index.json')
        pack, = [p for p, group in staged.items() if any(k == 'world_0_0' for k, _ in group)]
        content = (stage/'data/packs'/(pack+'.bin')).read_bytes()
        assert pack == 'world-'+sha256(content).hexdigest()[:16]
        assert staged[pack] == [['world_0_0', len(content)]]
        assert (stage/'tiles/world/0_0.bin').read_bytes() == content
        blobs['world_0_0'] = content
    rows = list(decode(blobs['world_0_0']))
    metadata = jread((stage/'data' if stage else DATA)/'mobile/world/index.json')
    assert metadata == [[0, 0, len(blobs['world_0_0']), sum(len(c) for _, c in rows)]]
    j, detail, saved, new, south = island(blobs)
    assert len(rows) == len(installed)
    assert rows[j][1] == new and rows[j][0] == installed[j][0]
    assert all(a == b for k, (a, b) in enumerate(zip(installed, rows)) if k != j)
    worlds = [polygon(c, 'world') for _, c in rows]
    local = [polygon(c, 'coast') for _, c in decode(blobs['coast_120_30'])]
    changed = worlds[j]
    assert all(changed.disjoint(g) for k, g in enumerate(worlds) if k != j)
    assert not any(g.intersects(detail) for g in local if not g.equals(detail))
    # Replay every stored overview tie. Chongming's southern shore remains
    # exactly as before, so the earlier repair cannot collapse the island.
    for i, row, r, x, y, u, v, tol, length in ties:
        lon, lat = pins[i]['co']
        box = sh.box(lon-r, lat-r, lon+r, lat+r)
        edge = source(blobs, box, sh.Point(x, y), sh.Point(u, v), length).simplify(tol)
        assert splice(i, rows[row][1], worlds, row, edge) == rows[row][1]
    assert changed.disjoint(SOUTH) and detail.disjoint(SOUTH)
    assert any(t['id'] == 'yangtze-mouth' and sh.Point(t['lon'], t['lat']).equals(SOUTH)
               for t in jread(DATA/'landmarks.json'))

    # Check all available resolution bands and the union of historical and
    # modern channels. A channel common to both must also stay off the island.
    basin = jread(DATA/'huanghuai.json')
    variants = river_variants(index, assets, basin)
    minimum = float('inf')
    lines = 0
    tips = {}
    for key in sorted(river_keys | {'rworld_0_0'}):
        layer = key.split('_')[0]
        scale = SCALES[layer]
        for record, (tag, coords) in enumerate(decode(blobs[key])):
            xy = [(a/scale, b/scale) for a, b in coords]
            path = sh.LineString(xy)
            if not path.intersects(WINDOW):
                continue
            gap = min(path.distance(g) for g in (detail, changed))
            assert gap > .002, (key, record)
            minimum = min(minimum, gap)
            lines += 1
            if tag == 1003 and 120.02 < xy[-1][0] < 120.15 and 31.9 < xy[-1][1] < 32:
                assert record not in variants.get(key, [])
                tips[layer] = sh.Point(xy[-1])
    assert tips.keys() == {'rworld', 'river'}
    for _, _, _, points in basin['lines']:
        line = sh.LineString([basin['junctions'][p] if isinstance(p, str) else p for p in points])
        assert all(line.distance(g) > .01 for g in (detail, changed))
    for key in ['upper', 'turn', 'today']:
        assert sh.LineString(basin[key]).distance(changed) > .01
    for _, ring in decode(blobs['water_0_0']):
        if len(ring) < 4:
            continue
        wet = polygon(ring, 'water')
        if wet.intersects(WINDOW):
            assert wet.disjoint(changed) and wet.disjoint(detail)
    # Each natural scale and the transitional view (coast at 5.27, rivers
    # at 5.98). River tips are compared at their own grid precision.
    gaps = {}
    for name, mask, outline, river in [('world', worlds, changed, 'rworld'),
                                       ('transition', local, detail, 'rworld'),
                                       ('detail', local, detail, 'river')]:
        gaps[name] = water_check(mask, outline, tips[river], SCALES[river])
    old = polygon(saved + saved[:1], 'world')
    return dict(places=len(pins), ring=j, vertices=[len(saved)+1, len(new)],
                old_cover=round(old.intersection(detail).area/detail.area, 5),
                new_cover=round(changed.intersection(detail).area/detail.area, 5),
                area_ratio=round(changed.area/detail.area, 5),
                island_to_mainland_degrees=[round(changed.distance(worlds[0]), 6),
                                             round(detail.distance(local[0]), 6)],
                minimum_river_gap_degrees=round(minimum, 6), channels=lines,
                shared_yangtze_tips={k: list(p.coords[0]) for k, p in tips.items()},
                mouth_gap_degrees=gaps, branches_connected=True, ties_unchanged=len(ties))


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('stage', type=Path, nargs='?')
    print(compact(check(args.parse_args().stage)))
