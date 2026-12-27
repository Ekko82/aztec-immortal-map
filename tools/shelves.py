"""Natural Earth 1:10m Antarctic Ice Shelves Polys 4.1.0 (public domain).

https://naturalearth.s3.amazonaws.com/10m_physical/ne_10m_antarctic_ice_shelves_polys.zip
The upstream notes describe a 2003–2004 satellite mosaic with later edits.
These are mapped modern shelves, not sea ice or a reconstruction of the past.

Usage: python tools/shelves.py ne_10m_antarctic_ice_shelves_polys.zip antarctica.bin shelves.bin
Uses the same dependencies, grid and Mercator projection as antarctica.py.
"""
from argparse import ArgumentParser
from pathlib import Path

import numpy as np
import shapefile
import shapely as sh
from shapely.geometry import shape

from antarctica import SOUTH, FLOOR, TOLERANCE, project, geographic, ring
from vectors import SCALES, decode, encode

SCALE = SCALES['world']


def polygons(g):
    return [p for p in sh.get_parts(g) if p.geom_type == 'Polygon' and not p.is_empty]


def grid(g):
    return sh.set_precision(g, 1 / SCALE)


def source(archive):
    bounds = sh.box(-180, SOUTH, 180, -60)
    faces = []
    with shapefile.Reader(str(archive)) as reader:
        for feature in reader.iterShapes():
            g = shape(feature.__geo_interface__)
            if not g.is_valid:
                g = sh.make_valid(g)
            faces.extend(polygons(g.intersection(bounds)))
    return sh.union_all(faces)


def align(shelves, land):
    projected = sh.transform(shelves, project)
    simple = projected.simplify(TOLERANCE, preserve_topology=True)
    ice = grid(sh.transform(simple, geographic))
    # The coastline and shelf editions have almost coincident grounding lines.
    # Close the fine enclosed slivers, keeping the existing land boundary.
    # Also protect every island hole missed by the land layer's area filter.
    islets = [sh.Polygon(h) for p in polygons(ice) for h in p.interiors]
    dry = grid(sh.union_all([grid(land)] + [
        p for p in islets if not land.contains(p.representative_point())
    ]))
    outer = grid(sh.union_all([sh.Polygon(p.exterior) for p in polygons(dry.union(ice))]))
    return sh.MultiPolygon([
        p for p in polygons(outer.difference(dry)) if p.intersects(shelves)
    ])


def verify(blob, land, original):
    lines = list(decode(blob))
    shapes = []
    seam = {-1: [], 1: []}
    for tag, pts in lines:
        assert tag == 0 and len(pts) >= 4 and pts[0] == pts[-1]
        for (x, y), (a, b) in zip(pts, pts[1:]):
            assert abs(x) <= 180 * SCALE and FLOOR <= y <= -60 * SCALE
            assert abs(x-a) < 180 * SCALE
            if x == a and abs(x) == 180 * SCALE:
                seam[1 if x > 0 else -1].append(tuple(sorted([y, b])))
        shapes.append(sh.Polygon(np.asarray(pts) / SCALE))
    assert seam[1] and sorted(seam[1]) == sorted(seam[-1])
    # Symmetric difference implements the same even-odd fill as the reader.
    ice = sh.Polygon()
    for face in shapes:
        ice = ice.symmetric_difference(face)
    assert ice.is_valid
    holes = [sh.Polygon(h) for p in polygons(original) for h in p.interiors]
    assert all(not ice.contains(p.representative_point()) for p in holes)
    # Ross (both sides), Ronne, Filchner and the south clipping line.
    for pt in [(179.96, -80), (-179.96, -80), (-58, -78), (-43, -81), (-157, -85.048)]:
        assert ice.contains(sh.Point(pt)) and not land.contains(sh.Point(pt)), pt
    for pt in [(70, -78), (-64, -66), (167.828, -77.51), (-162.224, -79.277)]:
        assert land.contains(sh.Point(pt)) and not ice.contains(sh.Point(pt)), pt
    for pt in [(0, -62), (-179.96, -75), (179.96, -75)]:
        assert not ice.contains(sh.Point(pt)) and not land.contains(sh.Point(pt)), pt
    # Tiny residual overlaps may occur solely at integer-grid intersections.
    # Prioritise the land mask during hit-testing and paint land over shelves.
    assert not ice.intersects(land.buffer(-1 / SCALE, quad_segs=1))
    print('Rings', len(lines), 'vertices', sum(len(pts) for _, pts in lines),
          'bytes', len(blob), 'holes checked', len(holes), 'date line', seam[1],
          'bounds', ice.bounds)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('shelves', type=Path)
    cli.add_argument('land', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    land = sh.MultiPolygon([
        sh.Polygon(np.asarray(pts) / SCALE) for tag, pts in decode(args.land.read_bytes())
    ])
    original = source(args.shelves)
    ice = align(original, land)
    assert ice.is_valid
    blob = encode([(0, ring(r.coords)) for p in polygons(ice)
                   for r in (p.exterior, *p.interiors)])
    verify(blob, land, original)
    args.output.write_bytes(blob)


if __name__ == '__main__':
    main()
