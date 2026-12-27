"""Build an independent south-polar land mask from Natural Earth 10m land.

Usage: python tools/antarctica.py ne_10m_land.zip antarctica.bin
Needs pyshp, Shapely 2, NumPy and pyproj. Excludes floating ice shelves.
"""
from argparse import ArgumentParser
from pathlib import Path
from math import ceil

import numpy as np
from pyproj import Geod
import shapefile
import shapely as sh

from vectors import decode, encode, SCALES

SCALE = SCALES['world']
SOUTH = -85.05112878
FLOOR = round(SOUTH * SCALE)
TOLERANCE = .025  # Mercator degrees; about 0.57 CSS pixel at zoom 5
SMALL_ISLAND = 80  # square kilometres. Keep source outlines at this scale.


def project(xy):
    xy[:, 1] = np.degrees(np.arcsinh(np.tan(np.radians(xy[:, 1]))))
    return xy


def geographic(xy):
    xy[:, 1] = np.degrees(np.arctan(np.sinh(np.radians(xy[:, 1]))))
    return xy


def coast(archive):
    clip = sh.box(-180, SOUTH, 180, -60)
    earth = Geod(ellps='WGS84')
    keep = []
    # The Antarctic pieces of ne_10m_land 5.1.1 are exterior land rings.
    with shapefile.Reader(str(archive)) as reader:
        for feature in reader.iterShapes():
            if feature.bbox[1] >= -60:
                continue
            starts = list(feature.parts) + [len(feature.points)]
            for j, k in zip(starts, starts[1:]):
                pts = feature.points[j:k]
                if min(p[1] for p in pts) >= -60:
                    continue
                polygon = sh.Polygon(pts)
                if not polygon.is_valid:
                    polygon = sh.make_valid(polygon)
                for p in sh.get_parts(polygon.intersection(clip)):
                    if p.geom_type != 'Polygon' or p.is_empty:
                        continue
                    keep.append(p)
    # Simplify all islands and the continent together to preserve channels.
    mask = sh.transform(sh.MultiPolygon(keep), project)
    simple = mask.simplify(TOLERANCE, preserve_topology=True)
    # Use the original few vertices of small islands. Omitting the islands
    # leaves holes in the shelves, and simplifying them can move a cove
    # past the island's interior reference point.
    outlines = sh.transform(simple, geographic)
    coastlines = [p if abs(earth.geometry_area_perimeter(p)[0]) < SMALL_ISLAND * 1e6 else q
                  for p, q in zip(keep, outlines.geoms)]
    result = sh.set_precision(sh.MultiPolygon(coastlines), 1 / SCALE)
    assert result.is_valid and len(result.geoms) == len(keep)
    return result


def ring(coords):
    out = []
    for x, y in coords:
        point = round(x * SCALE), round(y * SCALE)
        if out and point[1] == out[-1][1] == FLOOR:
            # Split the long, artificial southern closure, never the coast.
            start = out[-1][0]
            n = ceil(abs(point[0] - start) / (90 * SCALE))
            out.extend((round(start + (point[0] - start) * i / n), FLOOR)
                       for i in range(1, n))
        if not out or out[-1] != point:
            out.append(point)
    return out


def verify(blob):
    lines = list(decode(blob))
    raw = []
    seams = {-1: [], 1: []}
    for tag, pts in lines:
        assert tag == 0 and len(pts) >= 4 and pts[0] == pts[-1]
        raw.append(sh.Polygon(pts))
        for (x, y), (u, v) in zip(pts, pts[1:]):
            assert abs(x) <= 180 * SCALE and FLOOR <= y <= -60 * SCALE
            assert abs(x - u) <= 90 * SCALE
            if x == u and abs(x) == 180 * SCALE:
                seams[1 if x > 0 else -1].append(tuple(sorted([y, v])))
    assert seams[1] and sorted(seams[1]) == sorted(seams[-1]), seams
    assert min(y for y, _ in seams[1]) == FLOOR
    land = sh.MultiPolygon(raw)
    assert land.is_valid
    # East Antarctica, Antarctic Peninsula, Alexander, Ross and King George islands.
    # Check both sides of 180 degrees, plus known outer waters and shelf cavities.
    inside = [(70, -78), (-64, -66), (-69.806, -70.726), (167.828, -77.51),
              (-58.632, -62.077), (179.96, -84.7), (-179.96, -84.7)]
    outside = [(0, -62), (179.96, -80), (-179.96, -80), (-58, -78)]
    for x, y in inside + outside:
        assert land.contains(sh.Point(x * SCALE, y * SCALE)) == ((x, y) in inside), (x, y)
    print('Rings', len(lines), 'vertices', sum(len(pts) for _, pts in lines),
          'bytes', len(blob), 'bounds', tuple(y / SCALE for y in land.bounds),
          'date line', seams[1])


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('land', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    mask = coast(args.land)
    assert not any(p.interiors for p in mask.geoms)
    blob = encode([(0, ring(p.exterior.coords)) for p in mask.geoms])
    verify(blob)
    args.output.write_bytes(blob)


if __name__ == '__main__':
    main()
