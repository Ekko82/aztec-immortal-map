"""Rebuild the five NOAA Great Lakes depth grids for the atlas.

    python tools/great_lakes.py work/great-lakes [--data work/output]

Requires numpy, shapely 2, rasterio, requests. Cache retains NOAA GeoTIFF
archives. Standard grids are elevations relative to local low water datum
(LWD), not the mean-sea-level elevations of the separate Grid Extract service.
The atlas water outlines exclude islands and overlapping lakes. Coverage
counts lake pixel centres for which the footprint has valid NOAA water data.
"""

import argparse
from base64 import b64encode, b64decode
import json
from math import ceil, pi
from pathlib import Path
import struct
import tarfile
import zlib

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import reproject, Resampling
import requests
import shapely as sh

from build import assets
from vectors import decode, SCALES
from shapely import affinity

DATA = Path(__file__).resolve().parents[1] / 'data'
NOAA = 'https://www.ncei.noaa.gov/products/great-lakes-bathymetry'
EPA = 'https://19january2021snapshot.epa.gov/greatlakes/physical-features-great-lakes_.html'
STEP = 800  # nominal metres at the centre latitude of each lake
NODATA = 65535
M_PER_DEG = 6378137 * pi / 180
# NOAA standard-grid folder, display name, basin indices, NOAA DOI suffix,
# EPA low-water maximum and mean depths (reference only, never rescale data).
LAKES = [
    ('superior', '苏必利尔湖', [193, 196, 197], None, 406, 147),
    ('michigan', '密歇根湖', [194], 'V5B85627', 282, 85),
    ('huron', '休伦湖', [195, 198, 199, 200], 'V5G15XS5', 229, 59),
    ('erie', '伊利湖', [42], 'V5KS6PHK', 64, 19),
    ('ontario', '安大略湖', [43], 'V56H4FBH', 244, 86),
]


def merc(lat):
    return np.rad2deg(np.arcsinh(np.tan(np.deg2rad(lat))))


def invmerc(y):
    return np.rad2deg(np.arctan(np.sinh(np.deg2rad(y))))


def masks(data):
    # Retain each survey lattice even where a more detailed shoreline now
    # cuts it. Adjacent lakes share a rendered outline rather than a false
    # internal bank. The old survey partitions are build inputs only.
    path = data / 'mobile/water/0_0.bin'
    if path.is_file():
        payload = path.read_bytes()
    else:
        index = json.loads((DATA / 'pack-index.json').read_bytes())
        blocks = {k:v for k,v in index.items() if k.startswith('water-')}
        payload = dict(assets(blocks))['water_0_0']
    def polys(blob):
        for tag,xy in decode(blob):
            yield tag, sh.Polygon(np.array(xy)/SCALES['water'])
    regions = [p for tag,p in polys(payload) if tag==0 and
               -93<p.exterior.coords[0][0]<-75 and 41<p.exterior.coords[0][1]<49.1]
    # The newly merged northern and southern surfaces, plus Lake Ontario.
    shells = [p for p in regions if p.area>2 and not p.exterior.is_ccw]
    assert len(shells)==3
    holes = [p for p in regions if p.exterior.is_ccw and
             any(q.contains(p.representative_point()) for q in shells)]
    actual = sh.union_all(shells).difference(sh.union_all(holes))
    # The two connecting rivers have sloping chart datums. NOAA assigns
    # station-specific LWD values, not the reference of the adjacent lake.
    # Exclude their mapped channels before sampling or counting lake cells.
    packet = json.loads((data/'great-lakes-channels.json').read_bytes())
    channels = [p for _,p in polys(b64decode(packet['grid']))]
    actual = actual.difference(sh.union_all(channels))
    sh.prepare(actual)
    partitions = [(tag,sh.Polygon(np.array(xy)/SCALES['water']))
                  for tag,xy in json.loads((data/'great-lakes-partitions.json').read_bytes())]
    return actual, partitions


def sample_mask(actual, partitions, lake_id, lon, lat):
    # Keep old survey ownership where the lake is still wet. For newly wet
    # centres use the nearest partition. St Clair and St Marys have separate
    # codes so their unsurveyed channels do not inherit a main-lake value.
    wet = sh.contains_xy(actual, lon, lat[:,None])
    own = sh.union_all([p for label,p in partitions if label==lake_id])
    sh.prepare(own)
    inside = wet & sh.contains_xy(own, lon, lat[:,None])
    i,j = np.nonzero(wet & ~inside)
    if i.size:
        scale = np.cos(np.deg2rad(lat.mean()))
        groups = [affinity.scale(p,scale,1,origin=(0,0)) for _,p in partitions]
        owner = sh.STRtree(groups).nearest(sh.points(lon[j]*scale,lat[i]))
        labels = np.array([k for k,_ in partitions])[owner]
        # The Mackinac division crosses one cell column of the adjoining
        # lattice. Use the same NOAA Michigan source on both sides here
        # instead of an empty sampling strip at the administrative seam.
        inside[i,j] = np.isin(labels,[194,195]) if lake_id in (194,195) else labels==lake_id
    return inside


def standard_grid(cache, key):
    filename = f'{key}_lld.geotiff.tar.gz'
    url = f'https://www.ngdc.noaa.gov/mgg/greatlakes/{key}/data/geotiff/{filename}'
    archive = cache / filename
    if not archive.exists():
        with requests.get(url, timeout=(30, 150)) as response:
            response.raise_for_status()
            archive.write_bytes(response.content)
    with tarfile.open(archive) as f:
        tif = f.extractfile(f'{key}_lld/{key}_lld.tif')
        with rasterio.open(tif) as src:
            if src.crs.to_epsg() != 4269 or not np.allclose(src.res, 3/3600):
                raise ValueError(f'Unexpected NOAA reference grid for {key}')
            elev = src.read(1)
            transform = src.transform
            # Only negative elevations on the NOAA LWD grids are bathymetry.
            elev[(elev == src.nodata) | (elev >= 0)] = np.nan
    return url, elev, transform


def sample(cache, actual, partitions, spec):
    key, name, ids, doi, ref_max, ref_mean = spec
    lake = max((p for code,p in partitions if code==ids[0]),key=lambda p:p.area)
    url, z, native = standard_grid(cache, key)
    r, c = np.unravel_index(np.nanargmin(z), z.shape)
    deepest = native * (c+.5, r+.5)
    if not actual.covers(sh.Point(deepest)):
        raise ValueError(f'Deepest NOAA cell outside {name}: {deepest}')

    w, lat_s, e, lat_n = lake.bounds
    s, n = merc(lat_s), merc(lat_n)
    step = STEP / (M_PER_DEG * np.cos(np.deg2rad(invmerc((s+n)/2))))
    cols, rows = ceil((e-w)/step), ceil((n-s)/step)
    # NAD83 and WGS84 are equivalent within one metre here (NOAA FAQ).
    # Average just the wet part of each footprint, leaving blanks as NaN.
    grid = np.empty((rows, cols), dtype='f4')
    reproject(z, grid, src_transform=native, src_crs='EPSG:4326',
              dst_transform=from_bounds(*(np.array([w, s, e, n])*M_PER_DEG), cols, rows),
              dst_crs='EPSG:3857', src_nodata=np.nan, dst_nodata=np.nan,
              resampling=Resampling.average)
    lon = w + (np.arange(cols)+.5)*(e-w)/cols
    lat = invmerc(n - (np.arange(rows)+.5)*(n-s)/rows)
    water = sample_mask(actual, partitions, ids[0], lon, lat)
    # The NOAA split between its Michigan and Huron files is at 84°30'W.
    # The atlas splits these lakes at the Straits of Mackinac farther west.
    # Both have LWD 176.0 m IGLD 1985 (https://tidesandcurrents.noaa.gov/gldatums.html).
    # Preserve every value from Huron. Fill blank, wet western cells only
    # where the Michigan 3-arcsecond standard grid has bathymetry.
    supplement = None
    if key == 'huron':
        extra_url, extra, transform = standard_grid(cache, 'michigan')
        shared = np.empty_like(grid)
        reproject(extra, shared, src_transform=transform, src_crs='EPSG:4326',
                  dst_transform=from_bounds(*(np.array([w, s, e, n])*M_PER_DEG), cols, rows),
                  dst_crs='EPSG:3857', src_nodata=np.nan, dst_nodata=np.nan,
                  resampling=Resampling.average)
        use = water & (lon < -84.5) & np.isnan(grid) & np.isfinite(shared)
        grid[use] = shared[use]
        supplement = dict(doi='10.7289/V5B85627', url=extra_url,
                          region='麦基诺海峡', added=int(use.sum()))
    wet = water & np.isfinite(grid)
    depth = np.full(grid.shape, NODATA, dtype='<u2')
    depth[wet] = np.rint(-grid[wet]).astype('<u2')
    i, j = np.unravel_index(np.nanargmin(np.where(wet, grid, np.nan)), grid.shape)
    weights = np.broadcast_to(np.cos(np.deg2rad(lat[:, None]))**2, grid.shape)
    mean = np.average(depth[wet], weights=weights[wet])
    raw = depth.tobytes()
    compressor = zlib.compressobj(level=9, wbits=-15)
    blob = struct.pack('<I', len(raw)) + compressor.compress(raw) + compressor.flush()
    info = dict(id=ids[0], basinIds=ids, name=name, source='NOAA NCEI', url=url,
                doi=('10.7289/'+doi) if doi else None, draft=key == 'superior',
                w=round(w, 8), s=round(s, 8), e=round(e, 8), n=round(n, 8),
                cols=cols, rows=rows, stepM=STEP, stepText=f'约 {STEP} 米',
                sourceMax=round(float(-z[r, c]), 2), sourceMaxPoint=np.round(deepest, 6).tolist(),
                max=int(depth[i, j]), maxPoint=[round(lon[j], 6), round(lat[i], 6)],
                mean=round(mean, 2), referenceMax=ref_max, referenceMean=ref_mean,
                valid=int(wet.sum()), cells=int(water.sum()), coverage=round(wet.sum()/water.sum(), 6))
    if supplement:
        info['supplement'] = supplement
    print(json.dumps(info, ensure_ascii=False), flush=True)
    return dict(**info, grid=b64encode(blob).decode('ascii'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache', type=Path)
    cli.add_argument('--data', type=Path, default=DATA)
    args = cli.parse_args()
    actual, partitions = masks(args.data)
    lakes = [sample(args.cache, actual, partitions, spec) for spec in LAKES]
    result = dict(unit='m', nodata=NODATA, datum='LWD', source=NOAA, sourceArcSec=3,
                  reference=EPA, lakes=lakes)
    (args.data / 'great-lakes.json').write_text(
        json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf8')


if __name__ == '__main__':
    main()
