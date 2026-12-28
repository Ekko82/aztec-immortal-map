"""Stage the bay of Banes without replacing adjacent Cuban shores.

Requires the same dependencies as coast_windows.py and shore_patch.py.
For the source window use --fetch or pass --tiles with an existing
ESA WorldCover 2021 v200 N18W078 tile. CC BY 4.0, doi:10.5281/zenodo.7254221.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import math
import numpy as np
import shapely as sh

from build import INDEX, MOBILE, assets, compact, jread
from vectors import SCALES, decode, encode
from shore_patch import land, polygons, patch, quantize
import coast_windows

TILE = 'coast_-80_20'
BOX = (-75.875, 20.623, -75.546, 21.000)
BAY = (-75.71152, 20.89526)
SOUTH = (-75.73272, 20.86872)
NIPE = (-75.676, 20.827)
OUTER = (-75.56, 20.95)


def update(folder, raw):
    scale = SCALES['coast']
    def polygon(i):
        return sh.Polygon(np.asarray(raw[i][1])/scale)
    old = polygon(0)
    if not old.contains(sh.Point(BAY)):
        raise ValueError('Banes already opens into the sea')
    # Only the mouth is changed in the old coastal walk. Follow the full
    # surveyed bay in between these two shared shoreline intersections.
    log = patch(folder, raw, 'cuba', 0, SOUTH,
                (-75.667155, 20.882445), (-75.665360, 20.879860))
    new = polygon(0)
    if not new.is_valid or not new.contains(sh.Point(SOUTH)):
        raise ValueError('Broken Cuban coast')
    area = sh.box(-75.761, 20.850, -75.659, 20.929)
    changed = old.symmetric_difference(new)
    if not area.contains(changed):
        raise ValueError('Edited coast outside Banes')
    # Recover the island inside the newly exposed bay. The ordinary coast
    # patch only adds islets between the two longitude limits of the mouth.
    box, mask, km = land(folder, 'cuba')
    for p in polygons(mask):
        if not changed.contains(p) or p.area*km < .004:
            continue
        ring = quantize(p.exterior.coords)
        islet = sh.Polygon(np.asarray(ring)/scale)
        if not islet.is_valid or not islet.disjoint(new):
            raise ValueError('Invalid islet')
        raw.append((0, ring[::-1] if islet.exterior.is_ccw else ring))
        log['islets_km2'].append(round(islet.area*km, 4))
    rings = [polygon(i) for i in range(len(raw)) if polygon(i).intersects(box)]
    # An inland hole here would look like an open bay at some zooms.
    # Require both bay centres and the open sea to be in one water body.
    water = box.difference(sh.union_all(rings))
    shared = [g for g in polygons(water) if all(g.contains(sh.Point(x)) for x in (BAY, NIPE, OUTER))]
    if len(shared) != 1 or len(log['islets_km2']) != 1:
        raise ValueError('Banes or Nipe is disconnected')
    log['water_gain_km2'] = round((old.area-new.area)*km-sum(log['islets_km2']), 2)
    return log


def stage(folder, dest):
    index = jread(INDEX)
    old = next(n for n, rows in index.items() if any(k == TILE for k, _ in rows))
    blocks = dict(assets({old:index[old]}))
    initial = list(decode(blocks[TILE]))
    raw = initial.copy()
    info = update(folder, raw)
    if raw[1:len(initial)] != initial[1:]:
        raise ValueError('Neighboring island geometry changed')
    blocks[TILE] = encode(raw)
    body = b''.join(blocks.values())
    new = 'coast-'+sha256(body).hexdigest()[:16]
    rows = [[k, len(b)] for k, b in blocks.items()]
    manifest = {new if n == old else n: rows if n == old else v for n, v in index.items()}
    meta = jread(MOBILE/'coast'/'index.json')
    for row in meta:
        if row[:2] == [-80, 20]:
            row[-2:] = [len(blocks[TILE]), sum(len(c) for _, c in raw)]
    out = dest/'data'
    (out/'packs').mkdir(parents=True, exist_ok=True)
    (out/'mobile'/'coast').mkdir(parents=True, exist_ok=True)
    (out/'packs'/(new+'.bin')).write_bytes(body)
    (out/'mobile'/'coast'/'index.json').write_bytes(compact(meta).encode())
    (out/'pack-index.json').write_bytes((compact(manifest)+'\n').encode())
    info.update(old=old, new=new, delta=len(body)-sum(n for _, n in index[old]))
    (dest/'banes.json').write_bytes((compact(info)+'\n').encode())
    print(info)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('windows', type=Path)
    parser.add_argument('stage', type=Path)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--tiles', type=Path, nargs='*', default=[])
    args = parser.parse_args()
    if args.fetch or args.tiles:
        coast_windows.OUT = args.windows
        coast_windows.TILES = args.tiles
        coast_windows.window('cuba', BOX)
    stage(args.windows, args.stage)
