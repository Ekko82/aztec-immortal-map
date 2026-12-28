"""Fit NE 1:10m #482.0 to the modern Wusong and lower Huangpu.

Run after the atlas shore, lake and river edits.
    python tools/wusong.py fetch WORK [--tai-dir LAKE_WORK] [--sword-dir MING_WORK]
    python tools/wusong.py build WORK STAGE [--tai-dir LAKE_WORK] [--sword-dir MING_WORK]
Merge STAGE/data, then retire any old packs in STAGE/report.json. A single
shared reference line, not a reconstruction of either Ming distributary.

Inputs: ESA WorldCover v200 (2021), class 80, CC BY 4.0, modified Sentinel
data, doi:10.5281/zenodo.7254221. SWORD v17c (HB43), CC BY 4.0,
doi:10.5281/zenodo.23870877. Cross-check with EC JRC/Google Global Surface
Water v1.5 (1984-2024 occurrence), doi:10.1038/nature20584.
Python 3.10+, NumPy, SciPy, scikit-image, Shapely 2, pyshp, rasterio,
tifffile and requests. Reuse locally cached tiles wherever available.
"""
import argparse
import json
from pathlib import Path
import zlib

import numpy as np
from scipy import ndimage as ndi
from skimage.graph import route_through_array
import shapefile
import shapely as sh
from shapely.ops import substring

from build import DATA, jread
from ming_rivers import parts, publish, combine, to_coast, MEMBERS, PREFIX
from river_mouths import cell
from vectors import decode, encode, SCALES

KEY = 'river_120_30_3'
COAST = 'coast_120_30'
WATER = 'water_0_0'
ESA = {
    'wusong': (120.665, 31.155, 121.575, 31.34),
    'wusong-mouth': (121.470, 31.34, 121.575, 31.395),
}
GSW = {'wusong': (120.56, 31.153, 121.575, 31.368)}

# Search centres, NOT vertices. Each selects a channel in the dense network
# from Taihu through Kunshan to Shanghai. At the 121 E fork, follow the
# northern meander indicated by NE and the wide water in WorldCover.
CENTRES = [
    (120.563,31.162), (120.629,31.189), (120.698,31.204), (120.758,31.243),
    (120.801,31.295), (120.846,31.286), (120.908,31.315), (120.957,31.326),
    (120.995,31.294), (121.015,31.292), (121.029,31.313), (121.065,31.272),
    (121.119,31.279), (121.194,31.263), (121.246,31.26), (121.30,31.233),
    (121.343,31.243), (121.391,31.221), (121.44,31.249)
]


def fetch(work, tai, sword):
    import coast_windows as cw
    from ming_lakes import WINDOWS
    from ming_rivers import fetch as fetch_sword
    from seasonal_lakes import fetch as occurrence
    for folder, windows in ((tai, {'tai_e': WINDOWS['tai_e']}), (work, ESA)):
        cw.OUT, cw.TILES = folder, [folder, work]
        for name, box in windows.items():
            cw.window(name, box)
    occurrence(work, GSW, (120,30), 'occurrence_120E_40N_v1_5_2024')
    if not (sword/(PREFIX+'shp')).exists():
        fetch_sword(sword)


def read_mask(folder, name):
    with np.load(folder/(name+'.npz')) as f:
        return f['classes'], f['origin']


def mosaic(work, tai):
    # Reuse the original East Taihu survey rather than downloading it twice.
    origin = np.array([120.548, 31.395])
    wet = np.zeros((3720, 12324), dtype=bool)
    for folder, key in ((tai,'tai_e'), (work,'wusong'), (work,'wusong-mouth')):
        classes, ref = read_mask(folder, key)
        if key == 'tai_e':
            y,x = cell((120.548,31.340), ref)
            r,c = cell((120.665,31.085), ref)
            classes = classes[y:r,x:c]
            ref = np.array([120.548,31.34])
        i,j = cell(ref+np.array([1e-8,-1e-8]), origin)
        assert min(i,j) >= 0
        wet[i:i+len(classes),j:j+classes.shape[1]] = classes == 80
    return wet, origin


def water_cell(pt, wet, origin):
    i,j = cell(pt, origin)
    r = 65
    roi = wet[i-r:i+r+1,j-r:j+r+1]
    clearance = ndi.distance_transform_edt(roi, sampling=(1,.855))
    y,x = np.indices(roi.shape, dtype=float)
    dist = np.hypot(y-r, (x-r)*.855)
    score = clearance-dist*.18
    score[(dist>52) | ~roi] = -np.inf
    assert np.isfinite(score.max())
    return np.array(np.unravel_index(score.argmax(),roi.shape))+[i-r,j-r]


def trace(a, b, wet):
    # Limit work to a short corridor. Prefer the centre of the observed water.
    # Short interruptions (including bridge shadows) are penalised and audited
    # independently below. There are no straight lines between search centres.
    start = np.maximum(np.minimum(a,b)-192, 0)
    stop = np.minimum(np.maximum(a,b)+192, wet.shape)
    mask = wet[start[0]:stop[0], start[1]:stop[1]]
    clear = ndi.distance_transform_edt(mask, sampling=(1.,.855))
    dry = ndi.distance_transform_edt(~mask, sampling=(1.,.855))
    cost = np.where(mask, 1+12/(.3+clear), 32.+dry**1.45)
    chain,_ = route_through_array(cost, tuple(a-start), tuple(b-start),
                                  fully_connected=True, geometric=True)
    return np.array(chain)+start


def upstream(wet, origin, end, lake):
    stops = [water_cell(pt,wet,origin) for pt in CENTRES]+[cell(end,origin)]
    segments = [trace(a,b,wet)[:-1] for a,b in zip(stops,stops[1:])]
    path = np.vstack([*segments, stops[-1]])
    xy = origin+(path[:,::-1]+.5)*[1/12000,-1/12000]
    xy[-1] = end
    # Remove grid-aligned kinks in open water and preserve small urban bends.
    radius = []
    for i in range(0,len(path),800):
        seg = path[i:i+800]
        lo = np.maximum(0,seg.min(axis=0)-100)
        hi = np.minimum(wet.shape,seg.max(axis=0)+100)
        edt = ndi.distance_transform_edt(wet[lo[0]:hi[0],lo[1]:hi[1]], sampling=(1.,.855))
        radius.extend(edt[tuple((seg-lo).T)])
    sigma = np.clip(ndi.gaussian_filter1d(np.array(radius),16,mode='nearest')*1.3,2.3,68.)
    levels = np.array([2.3,4.,8.,16.,32.,48.,68.])
    j = np.searchsorted(levels,sigma).clip(1,len(levels)-1)
    paths = np.array([ndi.gaussian_filter1d(xy,s,axis=0,mode='nearest') for s in levels])
    f = ((sigma-levels[j-1])/(levels[j]-levels[j-1]))[:,None]
    ix = np.arange(len(xy))
    smooth = paths[j-1,ix]*(1-f)+paths[j,ix]*f
    smooth[-1] = end
    line = sh.LineString(smooth)
    assert line.is_simple and lake.contains(sh.Point(line.coords[0]))
    cut = line.intersection(lake.boundary)
    assert cut.geom_type == 'Point'
    return substring(line,line.project(cut),line.length)


def downstream(sword, land):
    # Only the Huangpu below the Suzhou Creek confluence. Omit the part already
    # represented by the coastal polygon. SWORD stores these reaches in reverse.
    path = sword/(PREFIX+'shp')
    if zlib.crc32(path.read_bytes()) != MEMBERS['shp'][2]:
        raise ValueError('Expected SWORD v17c HB43')
    with shapefile.Reader(shp=str(path)) as src:
        channel = combine(*(sh.LineString(src.shape(i).points[::-1])
                            for i in (13316,13315,13419)))
    return to_coast(channel,land,False)


def check(line, wet, origin, jrc, ref):
    xy = sh.get_coordinates(sh.segmentize(line,.000025))
    def sample(grid, o, size):
        rc = cell(xy,o,size)
        assert ((rc>=0) & (rc<grid.shape)).all()
        return grid[tuple(rc.T)]
    esa = sample(wet,origin,1)
    freq = sample(jrc,ref,3)
    both = esa | ((freq>0) & (freq<=100))
    step = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0)*[95400,111120],axis=1))]
    def gap(ok):
        spans = np.flatnonzero(np.diff(np.r_[0,~ok,0])).reshape(-1,2)
        return max((step[min(j,len(ok)-1)]-step[i] for i,j in spans),default=0.)
    assert esa.mean()>.975 and both.mean()>.995 and gap(both)<65
    return dict(vertices=len(line.coords),samples=len(xy),
                esa=round(float(esa.mean()),5),esa_or_jrc=round(float(both.mean()),5),
                max_esa_gap_m=round(float(gap(esa)),1),
                max_combined_gap_m=round(float(gap(both)),1))


def build(work, stage, tai, sword):
    idx = jread(DATA/'pack-index.json')
    raw = parts(idx,{KEY,COAST,WATER})
    land = sh.union_all([sh.Polygon(np.asarray(q)/SCALES['coast']).buffer(0)
                         for _,q in decode(raw[COAST])])
    lake, = [g for t,q in decode(raw[WATER]) if t==0 and
             (g:=sh.Polygon(np.asarray(q)/SCALES['water'])).contains(sh.Point(120.128,31.228))]
    rows = list(decode(raw[KEY]))
    # NE 482.0 is a single detail-only row, stored from the estuary to Taihu.
    # Identify the original or the released replacement, so the packaged
    # project itself can be used to reproduce and check the waterline.
    endpoints = {((1215118,313881),(1205870,311280)),
                 ((1214994,313656),(1205795,311638))}
    i, = [n for n,(t,p) in enumerate(rows) if t==806 and (p[0],p[-1]) in endpoints]
    wet, origin = mosaic(work,tai)
    jrc, ref = read_mask(work,'wusong-jrc')
    huangpu = downstream(sword,land)
    creek = upstream(wet,origin,huangpu.coords[0],lake)
    def quantize(g, tol):
        return sh.LineString(np.round(g.simplify(tol).coords,4))
    a,b = quantize(creek,.00008),quantize(huangpu,.00010)
    line = combine(a,b)
    assert line.is_simple and line.intersection(lake).length<.0001
    assert line.difference(land).length<.0001
    assert sh.Point(line.coords[0]).distance(lake.boundary)<.000071
    assert sh.Point(line.coords[-1]).distance(land.boundary)<.000071
    pts = [tuple(map(int,p)) for p in np.rint(np.asarray(line.coords)[::-1]*10000)]
    rows[i] = 806, pts
    assert list(decode(encode(rows)))==rows
    report = dict(key=KEY, row=i, lake=line.coords[0], junction=b.coords[0], mouth=line.coords[-1],
                  creek=check(a,wet,origin,jrc,ref),lower_huangpu=check(b,wet,origin,jrc,ref))
    publish(stage,idx,{KEY:rows})
    new = jread(stage/'data/pack-index.json')
    report.update(retire=sorted(idx.keys()-new.keys()),add=sorted(new.keys()-idx.keys()))
    (stage/'report.json').write_text(json.dumps(report,indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='action', required=True)
    for name in ('fetch','build'):
        cmd = sub.add_parser(name)
        cmd.add_argument('work',type=Path)
        if name=='build':
            cmd.add_argument('stage',type=Path)
        cmd.add_argument('--tai-dir',type=Path)
        cmd.add_argument('--sword-dir',type=Path)
    opts = cli.parse_args()
    folders = opts.tai_dir or opts.work, opts.sword_dir or opts.work
    if opts.action=='fetch':
        fetch(opts.work,*folders)
    else:
        build(opts.work,opts.stage,*folders)
