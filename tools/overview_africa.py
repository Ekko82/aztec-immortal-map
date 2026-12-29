"""Correct small overview self-crossings from the detailed GSHHG shore.

Run after overview_coasts.py on a copy of the map data. Reads only the
current world and coast packs. Writes an independent world packet and
replacement manifests to the specified staging folder.
"""
from argparse import ArgumentParser
from pathlib import Path

import shapely as sh

from build import INDEX, assets, jread
from overview_coasts import source, splice, tiles
from overview_six import polygon, quantized, write_world
from vectors import decode, SCALES

# Each row holds a crop centre, two ties to the detailed coast, a
# simplification tolerance and the unsimplified arc length in degrees.
RADIUS = .36
ARCS = (
    (39.493009904, -8.936550152, 39.4864357442, -8.8234525215, 39.4930121966, -8.9371406358, 0.0025, 0.91464403),
    (40.497311716, -12.480858947, 40.5731472135, -12.39788599, 40.557252815, -12.6025072386, 0.0025, 1.168486538),
    (39.811273155, -16.443815821, 39.8021, -16.3873923077, 39.7485547992, -16.4504941649, 0.0025, 0.421408029),
    (18.030534343, -33.094969697, 17.9809289846, -33.0788368394, 18.0008911365, -33.002410658, 0.0025, 0.708085068),
    (13.007618302, -9.067422886, 12.9947306182, -9.0878017732, 13.1167507431, -8.9524418098, 0.0025, 0.824070356),
    (5.102039776, 5.790299254, 5.2926451852, 5.6190105679, 5.0618231228, 5.7670349163, 0.0025, 1.339022864),
    (-14.719360465, 10.713918605, -14.6998200162, 10.6314610999, -14.7640978774, 10.786129717, 0.0025, 0.784940908),
    (-15.234932886, 11.663422819, -15.1842644903, 11.6700380298, -15.2642010944, 11.7428905153, 0.0025, 0.895225712),
)
# The old triangle is a closed water hole. The detailed shore traces
# the actual channel in the mainland ring. Reuse the freed slot for
# the nearest missing island from the same tile, keeping other IDs stable.
HOLE = [(80937, -25022), (80869, -25110), (80962, -25093), (80937, -25022)]
ISLAND = (40.5554, -12.3971, 40.6321, -12.3246)


def island_ring(blobs):
    matches = []
    for name in tiles(ISLAND):
        for _, points in decode(blobs[name]):
            g = polygon(points, 'coast')
            if all(abs(a-b) < 1e-8 for a,b in zip(g.bounds, ISLAND)):
                matches.append(g)
    if len(matches) != 1:
        raise ValueError('Expected one matching island in the detailed coastline')
    g = matches[0]
    coords = quantized(g.exterior.coords, SCALES['world'])
    result = polygon(coords, 'world')
    if not g.is_valid or g.interiors or not result.is_valid or not .97 < result.area/g.area < 1.03:
        raise ValueError('Unexpected island geometry')
    return coords


def restore(blobs):
    rows = list(decode(blobs['world_0_0']))
    worlds = [polygon(points,'world') for _,points in rows]
    island = island_ring(blobs)
    if rows[67][1] not in (HOLE, island):
        raise ValueError('The former inlet no longer matches the expected ring')
    worlds[67] = polygon(island,'world')
    if any(g.intersects(worlds[67]) for i,g in enumerate(worlds) if i != 67):
        raise ValueError('The restored island is not separate from land')
    changed = rows[67][1] != island
    rows[67] = rows[67][0], island
    # Reuse only measured coastline between real intersections. Adjacent
    # continental vertices and other overview rings retain their coordinates.
    for n,(a,b,x,y,u,v,tolerance,length) in enumerate(ARCS):
        box = sh.box(a-RADIUS,b-RADIUS,a+RADIUS,b+RADIUS)
        middle = source(blobs,box,sh.Point(x,y),sh.Point(u,v),length).simplify(tolerance)
        tag,prior = rows[63]
        new = splice(f'coast-{n}',prior,worlds,63,middle)
        if new != prior:
            changed = True
            rows[63] = tag,new
            worlds[63] = polygon(new,'world')
    if not worlds[63].is_valid:
        raise ValueError('The mainland still has invalid edges')
    return rows, changed


def stage(dest):
    names = {'world_0_0', *tiles(ISLAND)}
    for a,b,*_ in ARCS:
        names.update(tiles((a-RADIUS,b-RADIUS,a+RADIUS,b+RADIUS)))
    index = jread(INDEX)
    groups = {f:rows for f,rows in index.items() if any(k in names for k,n in rows)}
    blobs = {k:b for k,b in assets(groups) if k in names}
    rows,changed = restore(blobs)
    if changed:
        write_world(dest,index,rows,len(blobs['world_0_0']))
    else:
        print('Overview already contains the measured coast arcs')


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('dest', type=Path)
    stage(p.parse_args().dest)
