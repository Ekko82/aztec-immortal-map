"""Supplement the Cordova area with eight verified lake surfaces.

Run after the Great Lakes updates. Inputs may be the atlas packs or
unpacked tiles. Output goes to a separate staging directory.
Map services and data available from U.S. Geological Survey, National
Geospatial Program. National Hydrography Dataset and GNIS, public domain.
© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data
(2021) processed by ESA WorldCover consortium. CC BY 4.0, v200.

Dependencies: numpy, scipy, shapely >=2.1, requests, tifffile.
"""
import argparse
import gzip
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import requests
import shapely as sh
import tifffile
from scipy import ndimage
from shapely.affinity import scale
from shapely.geometry.polygon import orient


NHD = 'https://hydro.nationalmap.gov/arcgis/rest/services/nhd/MapServer/12/query'
GNIS = 'https://carto.nationalmap.gov/arcgis/rest/services/geonames/MapServer/7/query'
MARTIN = 18673223
SHERIDAN = 7240662
# tag 0 = geographic reference in both modes, 2 = modern only.
# No lake here has a reconstructed 15th-century shoreline.
LAKES = {
    5667593: ('Eyak Lake', '埃亚克湖', 0, 8.0, '伊亚克湖',
              'https://www.fs.usda.gov/emc/nepa/revisions/includes/docs/infrastructure/recsitestrails/eyak-ea.pdf#page=11',
              '科尔多瓦东侧的天然浅湖，由冰川融水沉积物堵水形成。1964 年地震后出口修了控水堰。图示现代岸线。'),
    MARTIN: ('Martin Lake', '马丁湖', 0, 8.3, '',
             'https://www.adfg.alaska.gov/fedaidpdfs/fds05-62.pdf#page=10',
             '铜河三角洲东侧的清水湖。湖水流入清马丁河。图示 2021 年常年水面，湖边湿地随水位变化。'),
    5790086: ('Little Martin Lake', '小马丁湖', 0, 9.5, '',
              'https://www.adfg.alaska.gov/fedaidpdfs/fds05-62.pdf#page=10',
              '马丁湖东北侧的另一座天然湖，两湖的出水在下游汇合。图示现代岸线。'),
    1451163: ('McKinley Lake', '麦金利湖', 0, 9.0, '',
              'https://dggs.alaska.gov/webpubs/usgs/b/text/b0542.pdf#page=80',
              '铜河三角洲西侧的天然湖，1900 年已有考察记录。图示现代湖岸，早期轮廓未详。'),
    6754063: ('Silver Lake', '银湖', 0, 8.6, '阿拉斯加银湖',
              'https://www.adfg.alaska.gov/fedaidpdfs/RIR.2A.2000.23.pdf#page=78',
              '威廉王子湾一带的山湖，阿拉斯加州渔猎部门湖泊图集记载湖面海拔约 107 米。图示现代湖岸。'),
    3861118: ('Lake Tokun', '托昆湖', 2, 9.5, '',
              'https://dggs.alaska.gov/webpubs/usgs/b/text/b0335.pdf#page=61',
              '马丁河冰川过去的冰缘地带形成的湖泊，冰碛物阻水。古代范围未详，仅在现代对照中显示。'),
    1572163: ('Lake Elsner', '埃尔斯纳湖', 2, 10.3, '',
              'https://www.adfg.alaska.gov/FedAidPDFs/SP13-08.pdf#page=34',
              '科尔多瓦以东的小湖，列入阿拉斯加州洄游鱼类水域名录。早期范围未详，仅示现代岸线。'),
    SHERIDAN: ('Sheridan Glacier foreland lake', '谢里登冰川前湖', 2, 8.8, '谢里登冰川',
               'https://pubs.usgs.gov/pp/p1386k/pdf/06_1386K_chugach.pdf#page=51',
               '谢里登冰川后退形成的冰前湖。此处按冰川位置描述，图示 2021 年水面，冰缘与浮冰仍在变化。'),
}


def records(cache, name, url, where, bounds, fields, order):
    dest = cache / (name + '.geojson.gz')
    if not dest.exists():
        params = dict(f='geojson', where=where, outFields=fields,
                      returnGeometry='true', geometry=bounds,
                      geometryType='esriGeometryEnvelope', spatialRel='esriSpatialRelIntersects',
                      inSR=4326, outSR=4326, geometryPrecision=6, orderByFields=order)
        with requests.get(url, params=params, timeout=75) as response:
            response.raise_for_status()
            coll = response.json()
            if not coll.get('features') or coll.get('exceededTransferLimit'):
                raise ValueError('Incomplete USGS query: ' + name)
            dest.write_bytes(gzip.compress(response.content, mtime=0))
    return json.loads(gzip.decompress(dest.read_bytes()))['features']


def shoreline(cache):
    feat = records(cache, 'nhd', NHD, 'FTYPE=390 AND (AREASQKM>0.25 OR GNIS_NAME IS NOT NULL)',
                   '-146.50,60.24,-144.30,61.00', 'OBJECTID,GNIS_ID,GNIS_NAME,AREASQKM,FTYPE,FCODE,FDATE',
                   'OBJECTID ASC')
    return {f['properties']['OBJECTID']:f for f in feat}


def positions(cache):
    feat = records(cache, 'gnis', GNIS, "gaz_featureclass='Lake'",
                   '-146.58,60.24,-144.235,61.0', 'gaz_id,gaz_name,gaz_featureclass', 'gaz_id ASC')
    return {int(f['properties']['gaz_id']):f for f in feat}


class Cover:
    """Read only the ESA WorldCover v200 tiles needed for the local masks."""
    def __init__(self, src):
        self.src = src
        self.page = src.pages[0]
        p = self.page
        assert p.shape == (36000, 36000) and p.tilewidth == p.tilelength == 1024
        assert p.tags['ModelTiepointTag'].value[3:5] == (-147., 63.)
        assert abs(p.tags['ModelPixelScaleTag'].value[0] * 12000 - 1) < 1.e-8

    @lru_cache(maxsize=10)
    def tile(self, index):
        p, f = self.page, self.src.filehandle
        f.seek(p.dataoffsets[index])
        return p.decode(f.read(p.databytecounts[index]), index)[0][0,:,:,0]

    def sample(self, poly, extra):
        w,s,e,n = poly.bounds
        x0,y0 = int((w+147-extra)*12000),int((63-n-extra)*12000)
        x1,y1 = int((e+147+extra)*12000),int((63-s+extra)*12000)
        assert 0 <= x0 < x1 <= 36000 and 0 <= y0 < y1 <= 36000
        wet = np.zeros((y1-y0,x1-x0),dtype=bool)
        for j in range(y0//1024,(y1-1)//1024+1):
            for i in range(x0//1024,(x1-1)//1024+1):
                x,y = i*1024,j*1024
                a,b,c,d = max(x,x0),max(y,y0),min(x+1024,x1),min(y+1024,y1)
                wet[b-y0:d-y0,a-x0:c-x0] = self.tile(j*36+i)[b-y:d-y,a-x:c-x] == 80
        lon = (np.arange(x0,x1)+0.5)/12000-147
        lat = 63-(np.arange(y0,y1)+0.5)/12000
        return wet,lon,lat


def classified(oid, wet, lon, lat, seed):
    # On Martin the NHD includes broad marshes. At Sheridan the 2019
    # polygon misses newly exposed water. Use the water component that
    # overlaps the lake, never all blue pixels in the bounding rectangle.
    # Only at Sheridan, remove the narrow outlet before labeling, then
    # restore its banks up to two pixels within the original water mask.
    opened = ndimage.binary_opening(wet, iterations=2) if oid==SHERIDAN else wet
    labels, _ = ndimage.label(opened)
    hit = labels[seed & opened]
    assert hit.size
    connected = labels == np.bincount(hit).argmax()
    if oid==SHERIDAN:
        connected = ndimage.binary_dilation(connected, iterations=2, mask=wet)
    assert not (connected[[0,-1],:].any() or connected[:,[0,-1]].any())
    # Remove speckle smaller than 16 classified pixels (~680 m²).
    # Keep larger land or ice gaps. This does not alter NHD island rings.
    holes = ndimage.binary_fill_holes(connected) & ~connected
    groups,_ = ndimage.label(holes)
    connected |= holes & (np.bincount(groups.ravel())[groups] < 16)
    # Horizontal runs become whole pixel footprints, with no diagonal
    # interpolation. Assemble and union on the original integer grid.
    rows, edges = np.nonzero(np.diff(np.pad(connected, ((0,0),(1,1))), axis=1))
    spans = sh.box(edges[::2], rows[::2], edges[1::2], rows[::2]+1)
    area = sh.union_all(spans, grid_size=1)
    assert area.geom_type == 'Polygon'
    origin = [lon[0]-0.5/12000, lat[0]+0.5/12000]
    return sh.transform(area, lambda xy: xy * [1/12000,-1/12000] + origin)


def units(poly):
    phi = math.radians(poly.centroid.y)
    return 111412.84*math.cos(phi)-93.5*math.cos(3*phi),111132.92-559.82*math.cos(2*phi)


def reduce_ring(poly, factor, tolerance):
    # Use metres locally so that longitude and latitude have equal cost.
    # The pixel-derived margins have more tight corners and narrow gaps.
    x,y = units(poly)
    original = scale(poly,x,y,origin=(0,0))
    small = original.simplify(tolerance, preserve_topology=True)
    quantized = sh.set_precision(scale(small,1/x,1/y,origin=(0,0)),1/factor)
    assert quantized.geom_type=='Polygon' and quantized.is_valid
    assert len(quantized.interiors)==len(poly.interiors)
    result = scale(quantized,x,y,origin=(0,0))
    offset = sh.hausdorff_distance(original.boundary,result.boundary)
    assert offset < 9, offset
    return orient(quantized,sign=-1),float(offset)


def rings(q, tag, factor):
    for ring in [q.exterior,*q.interiors]:
        xy = np.rint(np.asarray(ring.coords)*factor).astype(int).tolist()
        yield tag,[tuple(pt) for pt in xy]


def tiles(atlas, unpacked):
    keys = ['water_0_0','coast_-150_60','coast_-145_60']
    if unpacked:
        return {k:(unpacked/k.split('_',1)[0]/(k.split('_',1)[1]+'.bin')).read_bytes() for k in keys}
    from build import assets
    index = json.loads((atlas/'data/pack-index.json').read_bytes())
    groups = {k:v for k,v in index.items() if any(row[0] in keys for row in v)}
    return {k:v for k,v in assets(groups) if k in keys}


def check_land(blocks, lakes):
    # Check odd/even land only in the intended lake footprints. Miles
    # and Scott already belong to coast, so they are not added here.
    for g in lakes:
        used = sh.Polygon()
        for poly in blocks:
            if poly.intersects(g):
                used = used.symmetric_difference(poly.intersection(g))
        if not used.equals(g) and g.difference(used).area > 1.e-11:
            raise ValueError('Lake overlaps existing marine/coast water')


def save(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n', encoding='utf8', newline='\n')


def process(oid, f, gazetteer, cover, factor):
    en,name,tag,level,aliases,source,note = LAKES[oid]
    attrs = f['properties']
    assert attrs['FTYPE']==390 and attrs['FCODE']==39004
    original = sh.from_geojson(json.dumps(f['geometry']))
    assert original.is_valid and original.geom_type == 'Polygon'
    wet,lon,lat = cover.sample(original, .019 if oid in (MARTIN, SHERIDAN) else .002)
    seed = sh.contains_xy(original,lon[None,:],lat[:,None])
    if oid in (MARTIN, SHERIDAN):
        shore = classified(oid,wet,lon,lat,seed)
    else:
        shore = original
    q,offset = reduce_ring(shore,factor,6 if oid in (MARTIN,SHERIDAN) else 8)
    mask = sh.contains_xy(q,lon[None,:],lat[:,None])
    if oid == SHERIDAN:
        assert attrs['GNIS_NAME'] is None
        # A descriptive label in the broad ice-free eastern reach.
        gnis = None
        a,b = -145.289335,60.529174
    else:
        gnis = int(attrs['GNIS_ID'])
        row = gazetteer[gnis]
        assert row['properties']['gaz_name']==en==attrs['GNIS_NAME']
        a,b = row['geometry']['coordinates']
    assert q.contains(sh.Point(a,b))
    assert wet[abs(lat-b).argmin(),abs(lon-a).argmin()]
    x,y = units(q)
    clearance = scale(q.boundary,x,y,origin=(a,b)).distance(sh.Point(a,b))
    assert not any(q.covers(sh.Polygon(h).representative_point()) for h in original.interiors)
    names = dict(name=name,en=en,lon=a,lat=b,type='water',min=level,max=14.0,
                 source=source,note=note,aliases=aliases,group='铜河与阿拉斯加湾',modern=tag==2)
    qa = dict(name=en,tag=tag,nhd=oid,gnis=gnis,anchor=[a,b],clearanceM=round(clearance),
              nhdKm2=round(attrs['AREASQKM'],4),renderedKm2=round(q.area*x*y*1e-6,4),
              editedWithWorldCover=oid in (MARTIN,SHERIDAN),
              nhdWetPct=round(float(wet[seed].mean()*100),2),
              renderedWetPct=round(float(wet[mask].mean()*100),2),
              originalIslands=len(original.interiors),renderedHoles=len(q.interiors),
              maxSimplificationM=round(offset,2))
    return q,names,qa


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('worldcover',type=Path,help='ESA WorldCover 2021 v200 N60W147 Map.tif')
    cli.add_argument('output',type=Path,help='Separate staging directory')
    cli.add_argument('cache',type=Path,help='USGS GeoJSON cache')
    cli.add_argument('--atlas',type=Path,default=Path(__file__).resolve().parents[1])
    cli.add_argument('--tiles',type=Path,help='Optional unpacked mobile tiles with Great Lakes applied')
    args = cli.parse_args()
    sys.path.insert(0,str(args.atlas/'tools'))
    import vectors

    blocks = tiles(args.atlas,args.tiles)
    factor = vectors.SCALES['water']
    args.cache.mkdir(parents=True,exist_ok=True)
    nhd,gnis = shoreline(args.cache),positions(args.cache)
    geoms,annotations,report,addition = [],[],[],[]
    with tifffile.TiffFile(args.worldcover) as f:
        cover = Cover(f)
        for oid,info in LAKES.items():
            g,item,qa = process(oid,nhd[oid],gnis,cover,factor)
            assert all(g.disjoint(prior) for prior in geoms)
            geoms.append(g)
            annotations.append(item)
            qa['appendedRing'] = len(addition)
            report.append(qa)
            addition.extend(rings(g,info[2],factor))

    source = list(vectors.decode(blocks['water_0_0']))
    # Allow rechecking the already published suffix. Do not add a second
    # copy of a ring (even-odd fill would erase the intended water).
    if source[-len(addition):] == addition:
        source = source[:-len(addition)]
    for _,xy in source:
        bounds = sh.box(*sh.Polygon(np.asarray(xy)/factor).bounds)
        if any(bounds.intersects(g) for g in geoms):
            raise ValueError('An older local water polygon needs review')
    coast = []
    for key,b in blocks.items():
        if key.startswith('coast_'):
            for t,pts in vectors.decode(b):
                p = sh.Polygon(np.asarray(pts)/vectors.SCALES['coast'])
                if not p.is_valid:
                    p = sh.make_valid(p,method='structure',keep_collapsed=False)
                coast.append(p)
    check_land(coast, geoms)
    for r in report:
        r['firstRing'] = len(source) + r.pop('appendedRing')

    updated = source + addition
    body = vectors.encode(updated)
    assert list(vectors.decode(body))==updated
    index = [[0,0,len(body),sum(len(p) for _,p in updated)]]
    dest = args.output/'data/mobile/water'
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'0_0.bin').write_bytes(body)
    (dest/'index.json').write_text(json.dumps(index,separators=(',',':')),encoding='utf8')
    save(args.output/'terrain-names.json', annotations)
    save(args.output/'alaska-lakes-check.json',
         dict(sourceRings=len(source),newRings=len(addition),outputIndex=index,
              sourceVertices=sum(len(p) for _,p in source),
              sourceBytes=len(vectors.encode(source)),lakes=report))
    print('water',index,'lakes',len(report),'added rings',len(addition))


if __name__=='__main__':
    main()
