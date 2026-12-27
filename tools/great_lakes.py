"""Rebuild the five NOAA Great Lakes depth grids for the atlas.

    python tools/great_lakes.py work/great-lakes

Requires numpy, shapely 2, rasterio, requests. Cache retains NOAA GeoTIFF
archives. Standard grids are elevations relative to local low water datum
(LWD), not the mean-sea-level elevations of the separate Grid Extract service.
The atlas water outlines exclude islands and overlapping lakes. Coverage
counts lake pixel centres for which the footprint has valid NOAA water data.
"""

import argparse
from base64 import b64encode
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
from rivers import read_vectors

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


def rings(cache):
    # Read the public packed lake layer without unpacking other atlas assets.
    index = json.loads((DATA / 'pack-index.json').read_bytes())
    blocks = {k: v for k, v in index.items() if k.startswith('water-')}
    folder = cache / 'water'
    folder.mkdir(parents=True, exist_ok=True)
    payload = dict(assets(blocks))['water_0_0']
    (folder / '0_0.bin').write_bytes(payload)
    return [sh.Polygon(p) for tag, p in read_vectors(cache, 'water', (0, 0))
            if tag == 0 and -94 < p[0, 0] < -74 and 40 < p[0, 1] < 51]


def lake_mask(polys, basin):
    # The basin metadata pads each outer ring symmetrically in Mercator.
    # The main outlines already include the separately labelled bays.
    w, s, e, n = basin[3:7]
    def matches(p):
        x, y, X, Y = p.bounds
        return abs(x+X-w-e) < .001 and abs(merc(y)+merc(Y)-s-n) < .001
    lake, = (p for p in polys if matches(p))
    holes = [p for p in polys if p.exterior.is_ccw and lake.contains(p.representative_point())]
    return lake.difference(sh.union_all(holes))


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


def sample(cache, lake, spec):
    key, name, ids, doi, ref_max, ref_mean = spec
    url, z, native = standard_grid(cache, key)
    r, c = np.unravel_index(np.nanargmin(z), z.shape)
    deepest = native * (c+.5, r+.5)
    if not lake.covers(sh.Point(deepest)):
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
    sh.prepare(lake)
    water = sh.contains_xy(lake, lon, lat[:, None])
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
    print(json.dumps(info, ensure_ascii=False), flush=True)
    return dict(**info, grid=b64encode(blob).decode('ascii'))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache', type=Path)
    args = cli.parse_args()
    polys = rings(args.cache)
    basins = {row[0]: row for row in json.loads((DATA / 'mobile/basin/index.json').read_bytes())}
    lakes = [sample(args.cache, lake_mask(polys, basins[spec[2][0]]), spec) for spec in LAKES]
    result = dict(unit='m', nodata=NODATA, datum='LWD', source=NOAA, sourceArcSec=3,
                  reference=EPA, lakes=lakes)
    (DATA / 'great-lakes.json').write_text(
        json.dumps(result, ensure_ascii=False, separators=(',', ':')), encoding='utf8')


if __name__ == '__main__':
    main()
