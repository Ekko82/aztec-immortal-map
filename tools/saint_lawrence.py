"""Refine the modern-reference St Lawrence centreline around Lake St Lawrence.

This is a modern NHDPlus HR artificial path through the river waterbody.
It is not a navigation route or a reconstruction of the pre-1958 shores.
USGS National Map: https://www.usgs.gov/national-hydrography/nhdplus-high-resolution
Map services and data available from U.S. Geological Survey, National Geospatial Program.

Run AFTER great_lakes_channels.py, into the same output directory:
    python tools/saint_lawrence.py work/v11-tiles work/channels work/lawrence-plus.json.gz

The two selected intersections in each layer are existing points of contact
between networks on the same river. No straight links or extrapolation.
"""
import argparse
import gzip
import json
from pathlib import Path

import numpy as np
import requests
import shapely as sh
from shapely.ops import substring

from vectors import SCALES, decode, encode

SERVICE = 'https://hydro.nationalmap.gov/arcgis/rest/services/NHDPlus_HR/MapServer/3/query'
PARAMS = dict(f='json', geometry='-75.35,44.80,-74.80,45.05', geometryType='esriGeometryEnvelope',
              inSR=4326, outSR=4326, where="totdasqkm > 10000 OR gnis_name='Saint Lawrence River' OR gnis_name='St. Lawrence River'",
              outFields='OBJECTID,gnis_name,ftype,flowdir,mainpath,nhdplusid,streamorde,fromnode,tonode,hydroseq,levelpathi,dnhydroseq,totdasqkm,lengthkm',
              orderByFields='OBJECTID', geometryPrecision=6, maxAllowableOffset=.00007,
              returnGeometry='true', spatialRel='esriSpatialRelIntersects')


def mainpath(cache):
    if not cache.exists():
        with requests.get(SERVICE,params=PARAMS,timeout=90) as r:
            r.raise_for_status()
            data = r.json()
        assert 'features' in data and not data.get('exceededTransferLimit')
        cache.parent.mkdir(parents=True, exist_ok=True)
        record = dict(service=SERVICE,params=PARAMS,body=data)
        cache.write_bytes(gzip.compress(json.dumps(record).encode(),mtime=0))
    source = json.loads(gzip.decompress(cache.read_bytes()))
    assert source['service'] == SERVICE and source['params'] == PARAMS
    rows = sorted((v for v in source['body']['features']
                   if v['attributes']['levelpathi']==60000300000058),
                  key=lambda v:-v['attributes']['hydroseq'])
    assert all(v['attributes']['gnis_name']=='Saint Lawrence River' and
               v['attributes']['flowdir']==1 and len(v['geometry']['paths'])==1 for v in rows)
    for u,v in zip(rows,rows[1:]):
        assert u['attributes']['tonode']==v['attributes']['fromnode']
        assert u['geometry']['paths'][0][-1]==v['geometry']['paths'][0][0]
    line = sh.LineString([pt for i,r in enumerate(rows)
                          for pt in r['geometry']['paths'][0][int(i>0):]])
    assert line.is_simple
    return line


def replace(points, source, layer):
    scale = SCALES[layer]
    line = sh.LineString(np.array(points)/scale)
    intersections = list(sh.get_parts(line.intersection(source)))
    assert all(isinstance(pt,sh.Point) for pt in intersections)
    # Coordinate windows only select observed intersections, not new vertices.
    x1,x2 = (-75.280786,-74.803915) if layer=='river' else (-75.292426,-74.814155)
    a, = (pt for pt in intersections if abs(pt.x-x1)<.0001)
    b, = (pt for pt in intersections if abs(pt.x-x2)<.0001)
    assert line.project(a)<line.project(b) and source.project(a)<source.project(b)
    prefix = substring(line,0,line.project(a))
    replacement = substring(source,source.project(a),source.project(b))
    suffix = substring(line,line.project(b),line.length)
    if layer=='rworld':
        replacement = replacement.simplify(.0006,preserve_topology=False)
    full = np.vstack([np.array(prefix.coords)[:-1],np.array(replacement.coords),np.array(suffix.coords)[1:]])
    rounded = np.rint(full*scale).astype(int)
    rounded = rounded[np.r_[True,np.any(np.diff(rounded,axis=0),axis=1)]]
    new = [tuple(pt) for pt in rounded.tolist()]
    assert (new[0],new[-1]) == (points[0],points[-1]) and sh.LineString(new).is_simple
    return new


def write(layer, key, index, rows, source, root):
    t, old = rows[index]
    assert t == 1003
    rows[index] = t, replace(old,source,layer)
    body = encode(rows)
    assert list(decode(body)) == rows
    folder = root/'mobile'/layer
    folder.mkdir(exist_ok=True,parents=True)
    (folder/(key+'.bin')).write_bytes(body)
    target = folder/'index.json'
    if layer=='river':
        original = target if target.exists() else Path(__file__).resolve().parents[1]/'data/mobile/river/index.json'
        manifest = json.loads(original.read_bytes())
        row, = (r for r in manifest if r[:3]==[-80,40,3])
        # The changed part is interior to this block, so extents are unchanged.
        def bounds(points):
            xy = np.asarray(points)
            return np.r_[xy.min(0),xy.max(0)]
        assert np.array_equal(bounds(old),bounds(rows[index][1]))
    else:
        row = [0,0,0,0]
        manifest = [row]
    row[-2:] = [len(body),sum(len(x) for _,x in rows)]
    target.write_text(json.dumps(manifest,separators=(',',':'))+'\n',encoding='utf8',newline='\n')
    print(layer, len(old), '->', len(rows[index][1]), 'points; index',row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ('tiles','output','cache'):
        parser.add_argument(k,type=Path)
    args = parser.parse_args()
    shared = mainpath(args.cache)
    for layer,key,index in [('river','-80_40_3',7),('rworld','0_0',1018)]:
        f = args.tiles/layer/(key+'.bin')
        if layer=='rworld':
            restored = args.output/'mobile/rworld/0_0.bin'
            if restored.exists():
                f = restored
        write(layer,key,index,list(decode(f.read_bytes())),shared,args.output)


if __name__=='__main__':
    main()
