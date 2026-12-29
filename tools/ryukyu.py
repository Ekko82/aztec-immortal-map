"""Stage the Ryukyu cell from full-resolution GSHHG 2.3.6 level-1 islands.
Pass the basemap data hires 2.0 wheel and a staging folder. No network is used.
"""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import shapely as sh

from build import DATA, MOBILE, INDEX, assets, compact, jread
from far_shores import S, parts, quantized, vertex_count
from vectors import decode, encode

KEY = 'coast_125_25'


def islands(wheel):
    prefix = 'mpl_toolkits/basemap_data/gshhs'
    with ZipFile(wheel) as archive:
        meta = archive.read(prefix + 'meta_f.dat').splitlines()
        buf = archive.read(prefix + '_f.dat')
    for row in meta:
        level, area, count, south, north, offset, _, _ = row.split()
        if level != b'1' or float(north) < 25 or float(south) > 30:
            continue
        coords = np.frombuffer(buf, '<f4', 2*int(count), int(offset)).reshape(-1, 2)
        if len(coords) < 4 or coords[:,0].max() < 125 or coords[:,0].min() > 130:
            continue
        if sh.LineString(coords).intersects(sh.box(125,25,130,30)):
            yield float(area), sh.Polygon(coords.astype(float)*S)


def cells(rings):
    shore = []
    for area, island in rings:
        x,y = np.array(island.centroid.coords[0])/S
        near = 126.6 < x < 128.5 and 26 < y < 27.2
        if area < (.025 if near else .1):
            continue
        shore.extend(quantized(island.simplify(2 if near else 8)))
    shape = sh.union_all(shore, grid_size=1)
    assert shape.is_valid
    # Kikai and Kuchinoshima cross a sheet edge. Derive both halves
    # from one snapped ring instead of retaining dissimilar endpoints.
    return {(a,b): records_for(shore_part)
            for a,b in [(125,25),(130,25),(125,30)]
            if not (shore_part := shape.intersection(
                sh.box(a*S,b*S,(a+5)*S,(b+5)*S), grid_size=1)).is_empty}


def records_for(shape):
    records = []
    for land in sorted(parts(shape), key=lambda p: -p.area):
        land = sh.orient_polygons(land, exterior_cw=True)
        for ring in [land.exterior, *land.interiors]:
            records.append((0, [(int(a),int(b)) for a,b in ring.coords]))
    return records

def stage(wheel, dest):
    entries = jread(INDEX)
    sheets = jread(MOBILE/'coast/index.json')
    outlines = cells(islands(wheel))
    assert set(outlines) == {(125,25), (130,25), (125,30)}
    # The atlas does not stroke a clipping edge. Opposite cuts must
    # still meet at the very same quantized coordinates.
    def seam(cell, axis, value):
        return {p for _, c in outlines[cell] for p in c if p[axis] == value*S}
    for cell, axis, value in [((125,30),1,30), ((130,25),0,130)]:
        cut = seam(cell, axis, value)
        assert cut and cut == seam((125,25), axis, value)
    # Only replace the existing tips on the two neighbouring sheets.
    windows = {(130,25): (130,28.26,130.05,28.39), (125,30): (129.88,30,129.97,30.02)}
    output = dest/'data'
    (output/'packs').mkdir(parents=True, exist_ok=True)
    (output/'mobile/coast').mkdir(parents=True, exist_ok=True)
    rows = {f'coast_{r[0]}_{r[1]}': r for r in sheets if tuple(r[:2]) in outlines}
    manifest = {}
    for old, group in entries.items():
        if not any(key in rows for key, _ in group):
            manifest[old] = group
            continue
        packet = []
        for key, body in assets({old: group}):
            if key in rows:
                row = rows[key]
                xy = tuple(row[:2])
                new = outlines[xy]
                first = list(decode(body))
                if key != KEY:
                    win = sh.box(*(v*S for v in windows[xy]))
                    keep = [(tag,c) for tag,c in first if not win.covers(sh.Polygon(c))]
                    assert len(first)-len(keep) == 1
                    assert all(win.covers(sh.Polygon(c)) for _,c in new)
                    new = keep+new
                else:
                    land = sh.union_all([sh.Polygon(c) for _,c in new])
                    assert all(land.intersects(sh.Polygon(c)) for _,c in first)
                    for i in (695,732):
                        p = jread(DATA/'story.json')['P'][i]
                        assert land.contains(sh.Point(np.array(p['co'])*S))
                body = encode(new)
                row[2:] = [len(body), vertex_count(new)]
                print(key, 'rings', len(first), len(new), 'vertices', vertex_count(first), row[3])
            packet.append((key, body))
        data = b''.join(b for k,b in packet)
        name = 'coast-'+sha256(data).hexdigest()[:16]
        print(old, name)
        (output/'packs'/(name+'.bin')).write_bytes(data)
        manifest[name] = [[key, len(body)] for key,body in packet]
    (output/'mobile/coast/index.json').write_bytes(compact(sheets).encode())
    (output/'pack-index.json').write_bytes((compact(manifest)+'\n').encode())


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('wheel', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    stage(args.wheel, args.dest)
