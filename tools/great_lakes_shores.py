"""Local Great Lakes shores and islands from USGS National Hydrography Dataset.

    python tools/great_lakes_shores.py work/v11-tiles work/output work/nhd

Use the same work/output as great_lakes_channels.py. If using the lower
St Lawrence overlay run that step first. No other layers are modified.
Requires numpy, requests and shapely 2.1+. The three windows use modern
water outlines as geographic context, not reconstructed historical shores.
Map services and data available from U.S. Geological Survey, National Geospatial Program.
https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer
"""
from pathlib import Path
from base64 import b64encode
import argparse
import gzip
import json

import numpy as np
import requests
import shapely as sh
from shapely.ops import clip_by_rect
from shapely.geometry.polygon import orient

from vectors import decode, encode, SCALES

BASE = 'https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer'
BODIES = {'michigan':8439286, 'huron':7951918, 'superior':2651373,
          'erie':3012931, 'saintclair':480199}
CHANNELS = {'marys':1488827, 'detroit':9047331}
# Extraction bounds are wider than the target reaches to allow natural
# intersections with the old banks. Never use the box edge as a new bank.
LIMITS = {'mackinac':(-85.69,45.40,-84.01,46.35),
          'marys':(-84.91,45.82,-83.48,46.75),
          'detroit':(-83.55,41.80,-82.26,42.84)}
WINDOW = {'mackinac':(-84.95,45.735,-84.546,45.95),
          'marys':(-84.62,46.15,-83.95,46.594),
          'detroit':(-83.235,42.05,-82.90,42.382)}
PARTS = {'mackinac':['michigan','huron'], 'marys':['superior','marys','huron'],
         'detroit':['saintclair','detroit','erie']}
BOUNDS = {'michigan':LIMITS['mackinac'], 'huron':(-85.69,45.40,-83.48,46.75),
          'superior':LIMITS['marys'], 'marys':LIMITS['marys'],
          'saintclair':LIMITS['detroit'], 'erie':LIMITS['detroit'], 'detroit':LIMITS['detroit']}
SCALE = SCALES['water']
# v1.1 surface ring IDs, indexed by location in water_0_0. The old partitions
# are kept as build inputs to distinguish adjoining bathymetric surveys.
NORTH = [450,467,475,490,720]
SOUTH = [263,275]
SURVEY = {450:193,467:194,475:195,263:42,267:43,275:44,490:193,720:350}


def polygons(g):
    if g.geom_type=='Polygon' and not g.is_empty:
        yield g
    elif g.geom_type in ('MultiPolygon','GeometryCollection'):
        for part in g.geoms:
            yield from polygons(part)


def repair(g):
    if not g.is_valid:
        g = sh.make_valid(g, method='structure', keep_collapsed=False)
    if g.geom_type=='GeometryCollection':
        g = sh.union_all(list(polygons(g)))
    return g


def fetch(cache, name):
    lake = name in BODIES
    layer, oid = (12, BODIES[name]) if lake else (9, CHANNELS[name])
    path = cache/(name+('-body.geojson.gz' if lake else '-polys.geojson.gz'))
    if not path.exists():
        params = dict(f='geojson', objectIds=oid, outSR=4326, geometryPrecision=6,
                      maxAllowableOffset=.00017 if lake else .00012,
                      outFields='OBJECTID,GNIS_NAME,AREASQKM,FTYPE' if lake else 'OBJECTID,GNIS_NAME,AREASQKM',
                      returnGeometry='true')
        with requests.get(f'{BASE}/{layer}/query', params=params, timeout=90) as response:
            response.raise_for_status()
            features = response.json()['features']
            assert any(f['properties']['OBJECTID']==oid for f in features)
            path.write_bytes(gzip.compress(response.content,mtime=0))
    data = json.loads(gzip.decompress(path.read_bytes()))
    row, = (f for f in data['features'] if f['properties']['OBJECTID']==oid)
    g = sh.from_geojson(json.dumps(row['geometry']))
    assert g.geom_type in ('Polygon','MultiPolygon')
    return g


def local_surface(original, bounds):
    # The ArcGIS GeoJSON export sometimes groups distant holes under the
    # wrong shell. Interpret each local ring by even-odd parity, preserving
    # the islands. Balance the overlay operations for large lake shores.
    window = sh.box(*bounds)
    pieces = []
    for poly in polygons(original):
        for ring in [poly.exterior, *poly.interiors]:
            if not window.intersects(sh.box(*ring.bounds)):
                continue
            g = sh.Polygon(ring)
            if g.area <= 1.e-11:
                continue
            cut = repair(clip_by_rect(g,*bounds))
            if cut.area>0:
                pieces.append(cut)
    while len(pieces)>1:
        pairs = [a.symmetric_difference(b) for a,b in zip(pieces[::2],pieces[1::2])]
        pieces = pairs + pieces[-1:]*(len(pieces)%2)
    return pieces[0]


def channel_surface(name, bodies):
    window = sh.box(*LIMITS[name])
    layers = [bodies[key].intersection(window) for key in PARTS[name]]
    result = layers[0]
    for part in layers[1:]:
        # The two sides of nominally common cuts in a generalised service
        # can differ by up to two source tolerances (0.00012–0.00017 deg).
        # Snap adjacent survey features to their own vertices, never to the
        # lower-resolution atlas outline or an inferred line.
        result = repair(sh.snap(result,part,.00032)).union(part)
    return result


def refine(original, regions, bodies):
    changes = []
    for name in regions:
        limit, target = sh.box(*LIMITS[name]), sh.box(*WINDOW[name])
        delta = original.intersection(limit).symmetric_difference(channel_surface(name,bodies))
        changes.extend(g for g in polygons(delta) if g.intersects(target) and
                       not g.intersects(limit.boundary))
    changed = original.symmetric_difference(sh.union_all(changes))
    precise = sh.set_precision(changed,1/SCALE)
    # Retain the main connected system, omitting detached side slivers;
    # islands smaller than ~500 m² are below the shoreline generalisation.
    parts = sorted(polygons(precise),key=lambda p:-p.area)
    if len(parts)>1 and parts[1].area>.000004:
        raise ValueError('Inspect disconnected water before publishing')
    main = parts[0]
    keep = [ring for ring in main.interiors if sh.Polygon(ring).area>=.000000057]
    result = orient(sh.Polygon(main.exterior,keep),sign=-1)
    assert result.is_valid
    return result


def ring_rows(poly):
    for ring in [poly.exterior,*poly.interiors]:
        xy = np.rint(np.asarray(ring.coords)*SCALE).astype(int).tolist()
        yield 0,[tuple(pt) for pt in xy]


def write(data, layer, rows):
    dest = data/'mobile'/layer
    dest.mkdir(parents=True,exist_ok=True)
    packet = encode(rows)
    assert list(decode(packet))==rows
    (dest/'0_0.bin').write_bytes(packet)
    index = [[0,0,len(packet),sum(len(xy) for _,xy in rows)]]
    (dest/'index.json').write_text(json.dumps(index,separators=(',',':')),encoding='utf8')
    print(layer, index)


def write_channels(data, bodies):
    # Keep the river and lake LWD references separate. These NHD outlines
    # are only classifiers within the actual water path, whose existing
    # islands and shoreline always take precedence in both render and hit
    # testing. No duplicate island contours are needed in this small packet.
    records, areas = [], []
    for code, key, label in [(1,'marys','圣玛丽斯河'),(2,'detroit','底特律河')]:
        parts = list(polygons(sh.set_precision(bodies[key],1/SCALE)))
        shells = sh.union_all([sh.Polygon(g.exterior) for g in parts])
        for g in polygons(shells):
            records.extend((code,xy) for _,xy in ring_rows(orient(g,sign=-1)))
        areas.append(dict(id=code,name=label,sourceId=CHANNELS[key],
                          bounds=np.round(shells.bounds,5).tolist()))
    encoded = encode(records)
    assert list(decode(encoded))==records
    output = dict(source='USGS NHD',url=BASE+'/9',areas=areas,
                  grid=b64encode(encoded).decode('ascii'))
    path = data/'great-lakes-channels.json'
    path.write_text(json.dumps(output,separators=(',',':'),ensure_ascii=False)+'\n',
                    encoding='utf8',newline='\n')
    print('Great Lakes channels:',len(encoded),'bytes')


def adjust_water(tiles, data, cache):
    bodies = {name:local_surface(fetch(cache,name),bounds) for name,bounds in BOUNDS.items()}
    rows = list(decode((tiles/'water/0_0.bin').read_bytes()))
    if len(rows)!=1449:
        raise ValueError('Input must be the v1.1 water layer')
    outer = {i:sh.Polygon(np.asarray(rows[i][1])/SCALE) for i in SURVEY}
    assert all(rows[i][0]==0 and not poly.exterior.is_ccw for i,poly in outer.items())
    islands = {}
    for i,(tag,points) in enumerate(rows):
        x,y = points[0]
        if tag!=0 or not (-93*SCALE<x<-75*SCALE and 41*SCALE<y<49.1*SCALE):
            continue
        g = sh.Polygon(np.array(points)/SCALE)
        if g.exterior.is_ccw and any(outer[j].covers(g.representative_point()) for j in NORTH+SOUTH):
            islands[i]=g
    assert len(islands)==40
    dry = sh.union_all(list(islands.values()))
    replacements = {}
    for group, zones in [(NORTH,['mackinac','marys']), (SOUTH,['detroit'])]:
        original = sh.union_all([outer[i] for i in group]).difference(dry)
        new = refine(original,zones,bodies)
        assert not any(new.contains(g.representative_point()) for g in islands.values())
        replacements[group[0]] = new
    assert replacements[450].disjoint(replacements[263])
    updated = []
    skip = set(NORTH+SOUTH) | islands.keys()
    for i,row in enumerate(rows):
        if i in replacements:
            updated.extend(ring_rows(replacements[i]))
        elif i not in skip:
            updated.append(row)
    write(data,'water',updated)
    write_channels(data,bodies)
    # Only the old survey partitions, never the redundant rendered seams.
    geometry = [(label,rows[i][1]) for i,label in SURVEY.items()]
    (data/'great-lakes-partitions.json').write_text(json.dumps(geometry,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    return replacements


def adjust_overview(tiles, data, lakes):
    target = data/'mobile/rworld/0_0.bin'
    if not target.is_file():
        raise ValueError('Run great_lakes_channels.py first')
    overview = list(decode(target.read_bytes()))
    for idx, cell, feature, water in [(819,'-90_45_3',15,lakes[450]),(1042,'-85_40_3',5,lakes[263])]:
        tag, orig = overview[idx]
        detail = list(decode((tiles/'river'/(cell+'.bin')).read_bytes()))
        t, points = detail[feature]
        assert t==tag==1003
        xy = np.array(points)/SCALES['river']
        rounded = np.rint(xy*SCALES['rworld']).astype(int)
        new = [tuple(pt) for pt in rounded.tolist()]
        assert (orig[0],orig[-1]) == (new[0],new[-1])
        exterior = sh.Polygon(water.exterior)
        assert exterior.covers(sh.LineString(xy))
        assert exterior.covers(sh.LineString(rounded/SCALES['rworld']))
        overview[idx] = t,new
    write(data,'rworld',overview)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('tiles','output','cache'):
        cli.add_argument(key,type=Path)
    args=cli.parse_args()
    args.cache.mkdir(parents=True,exist_ok=True)
    lakes=adjust_water(args.tiles,args.output,args.cache)
    adjust_overview(args.tiles,args.output,lakes)


if __name__=='__main__':
    main()
