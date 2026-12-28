"""Reconnect selected Natural Earth river mouths to the atlas coast.

Place beside tools/ming_rivers.py. Dependencies: numpy, scipy, scikit-image,
pyshp, Shapely 2, requests and tifffile. Reuses the split release packs.
python tools/river_mouths.py fetch WORK
python tools/river_mouths.py build WORK STAGE [--ne /path/to/NE.zip]
The result in STAGE/data replaces only affected packs and metadata. Retire
the obsolete pack names in STAGE/report.json when merging. The channel lines
locate present-day rivers, not their historical banks or navigation channels.

Natural Earth 1:10m rivers (public domain). ESA WorldCover 2021 v200,
CC BY 4.0, https://doi.org/10.5281/zenodo.7254221 . Derived from class 80.
SWORD v17c, CC BY 4.0, https://doi.org/10.5281/zenodo.23870877 .
"""
from collections import Counter
from pathlib import Path
import io
import struct
import zlib
import argparse
import json
import math

import numpy as np
from scipy import ndimage as ndi
import shapefile
import shapely as sh
from shapely.ops import substring
from skimage.graph import route_through_array

from build import DATA, jread
from ming_rivers import parts, publish, to_coast, combine, cross
from rivers_fetch import NE, SWORD
from vectors import SCALES, decode, encode

# Names, zero-based NE shape/part, existing atlas coast block, packed river tag.
CASES = {
    'orinoco': (708, 0, 'coast_-65_5', 1003),
    'tagus': (966, 0, 'coast_-10_35', 805),
    'congo': (740, 0, 'coast_10_-10', 1003),
    'gambia': (379, 1, 'coast_-20_10', 806),
    'guadalquivir': (846, 0, 'coast_-10_35', 607),
}
# ZIP offset, compressed prefix length including local header, number of
# complete .shp bytes required and their CRC32. Never download the full ZIP.
MEMBERS = {
    'eu23': (1103643564, 1000000, 920948, 2243025070),
    'sa61': (567316654, 5730000, 7481652, 2430117882),
}
# Each extraction must lie within one WorldCover 3-degree source image.
WINDOWS = {
    'orinoco': (-61.265, 8.455, -60.72, 8.824),
    'tagus-n': (-9., 39., -8.706, 39.158),
    'tagus-s': (-9., 38.920, -8.706, 39.),
    'tagus-sw': (-9.047, 38.920, -9., 39.),
    'tagus-up': (-8.734, 39.141, -8.502, 39.331),
    'tagus-ne': (-8.55, 39.32, -8.30, 39.504),
    'congo-n': (12.635, -6., 13.260, -5.795),
    'congo-s': (12.635, -6.044, 13.260, -6.),
    'gambia': (-15.628, 13.382, -15.26, 13.586),
    'guadalquivir': (-6.38, 36.823, -6.142, 36.998),
    'guadalquivir-up': (-6.201, 36.997, -6.035, 37.158),
}


def fetch(work):
    import coast_windows as cw
    import requests
    work.mkdir(parents=True, exist_ok=True)
    if not (work / NE).is_file():
        with requests.get('https://naturalearth.s3.amazonaws.com/10m_physical/' + NE, timeout=120) as r:
            r.raise_for_status()
            (work / NE).write_bytes(r.content)
    cw.OUT, cw.TILES = work, [work]
    for key, box in WINDOWS.items():
        cw.window(key, box)
    for region, (off, size, length, crc) in MEMBERS.items():
        base = work / f'{region[:2]}_sword_reaches_hb{region[2:]}_v17c'
        if any(base.with_suffix(ext).is_file() for ext in ('.shp', '.prefix')):
            with read_sword(work, region):
                continue
        headers = {'Range': f'bytes={off}-{off+size-1}', 'Accept-Encoding': 'identity'}
        with requests.get(SWORD, headers=headers, stream=True, timeout=160) as r:
            if r.status_code != 206:
                raise RuntimeError('Extract shp/'+base.name+'.shp from '+SWORD)
            raw = r.content
        name = ('shp/'+base.name+'.shp').encode()
        assert raw[30:30+len(name)] == name
        start = 30 + sum(struct.unpack_from('<HH', raw, 26))
        body = zlib.decompressobj(-15).decompress(raw[start:], length)
        assert len(body) == length and zlib.crc32(body) == crc
        base.with_suffix('.prefix').write_bytes(body)


def mosaic(work, name):
    pieces = []
    for key in WINDOWS:
        if key.split('-')[0] == name:
            with np.load(work / (key + '.npz')) as f:
                pieces.append((f['classes'] == 80, f['origin']))
    origin = np.array([min(p[0] for a, p in pieces), max(p[1] for a, p in pieces)])
    windows = [(a, *np.rint((p-origin)*[12000, -12000]).astype(int)) for a, p in pieces]
    wet = np.zeros((max(y+a.shape[0] for a, x, y in windows),
                    max(x+a.shape[1] for a, x, y in windows)), bool)
    for a, x, y in windows:
        wet[y:y+a.shape[0], x:x+a.shape[1]] |= a
    return wet, origin


def cell(lonlat, origin, size=1):
    return np.floor((lonlat-origin)*[12000/size, -12000/size]).astype(int)[..., ::-1]


def observed_tail(old, shores, wet, origin):
    # Search only the largest connected, consistently wet component. Every
    # traversed 3x3 cell must contain nine original water pixels.
    h, w = wet.shape
    small = wet[:h//3*3, :w//3*3].reshape(h//3, 3, w//3, 3).all(axis=(1, 3))
    lab, _ = ndi.label(small, np.ones((3, 3), 'u1'))
    main = lab == np.bincount(lab.ravel())[1:].argmax()+1
    clear = ndi.distance_transform_edt(main, sampling=(1, math.cos(math.radians(origin[1]-h/24000))))
    # Find a real overlap with the old reach, never an overland connector.
    d = np.arange(0., min(.5, old.length), .00004)
    samples = sh.get_coordinates(sh.line_interpolate_point(old.reverse(), d))
    rc = cell(samples, origin, 3)
    inside = np.all((rc >= 0) & (rc < main.shape), axis=1)
    scores = np.zeros_like(d)
    scores[inside] = clear[tuple(rc[inside].T)]
    assert scores.max() > 0, 'no measured common point'
    j = scores.argmax()
    # The target must already be part of an open estuary in both atlas views.
    lon = origin[0] + (np.arange(main.shape[1])+.5)/4000
    lat = origin[1] - (np.arange(main.shape[0])+.5)/4000
    goal = main.copy()
    for land in shores.values():
        goal &= ~sh.contains_xy(land, lon, lat[:, None])
    assert goal.any(), 'no estuary'
    end = np.unravel_index((goal*clear).argmax(), main.shape)
    cost = np.where(main, 1+16/(clear+.25), np.inf)
    cells, _ = route_through_array(cost, tuple(rc[j]), end, fully_connected=True, geometric=True)
    path = origin + (np.asarray(cells)[:, ::-1]+.5)*[1/4000, -1/4000]
    path[0] = samples[j]
    smooth = ndi.gaussian_filter1d(path, 6, axis=0, mode='nearest')
    smooth[[0, -1]] = path[[0, -1]]
    return sh.LineString(smooth)


def read_sword(work, region):
    # A complete regional .shp or its verified prefix is sufficient. The
    # original file declares its full length, so adjust only the byte count
    # in memory for pyshp. The last retained record is complete.
    _, _, length, crc = MEMBERS[region]
    base = work / f'{region[:2]}_sword_reaches_hb{region[2:]}_v17c'
    path = base.with_suffix('.shp')
    if not path.exists():
        path = base.with_suffix('.prefix')
    with path.open('rb') as f:
        data = bytearray(f.read(length))
    if len(data) != length or zlib.crc32(data) != crc:
        raise ValueError('Incorrect SWORD v17c prefix')
    struct.pack_into('>I', data, 24, length//2)
    return shapefile.Reader(shp=io.BytesIO(data))


def orinoco(work, original):
    # The North America exclusion rectangle dropped the entire NE feature.
    # Retain the NE upper trunk to its true crossing with SWORD. At two
    # forks a downstream endpoint lies on the preceding reach's interior.
    ids = [1463, 1511, 1510, 1509, 1508, 1507, 1506, 1503, 1251, 1250, 1249, 1248, 1247]
    with read_sword(work, 'sa61') as src:
        channel = original
        for i in ids:
            g = sh.LineString(src.shape(i).points).reverse()
            if channel.coords[-1] != g.coords[0]:
                p = cross(channel, g)
                channel = substring(channel, 0, channel.project(p))
                g = substring(g, g.project(p), g.length)
            channel = combine(channel, g)
    assert channel.is_simple
    return channel


def orinoco_prefix(old, start, layer, blocks):
    f = SCALES[layer]
    # Existing NE tributary ends are within 16 m of the unquantised trunk
    # (38 m on the overview). Preserve their integer atlas coordinates.
    if layer == 'river':
        ends = [(blocks['river_-75_0_3'], (-67.7323, 4.0865)),
                (blocks['river_-75_0_3'], (-67.4507, 6.1981)),
                (blocks['river_-70_0_3'], (-65.8381, 3.1505)),
                (blocks['river_-65_0_3'], (-67.0593, 3.9584))]
    else:
        ends = [(blocks['rworld_0_0'], (-67.4505, 6.1980))]
    marks = {0.: None, old.project(sh.Point(start)): None}
    for records, xy in ends:
        q = tuple(round(x*f) for x in xy)
        assert any(q in (pts[0], pts[-1]) for _, pts in records)
        assert sh.Point(xy).distance(old) < 2/f
        marks[old.project(sh.Point(xy))] = q
    # Simplify between fixed tributaries with the same scale-dependent
    # tolerances as the downstream reach.
    points = []
    hits = sorted(marks)
    for a, b in zip(hits, hits[1:]):
        piece = substring(old, a, b).simplify(.00015 if layer == 'river' else .0011)
        coords = [(round(x*f), round(y*f)) for x, y in piece.coords]
        if marks[a]:
            coords[0] = marks[a]
        for p in coords[:-1]:
            if not points or points[-1] != p:
                points.append(p)
    return points


def tagus_tail(work, old, shores, wet, origin):
    # At Lisbon the original NE reach runs well outside the channel. Use
    # continuous SWORD reaches upstream to their actual intersection with NE.
    with read_sword(work, 'eu23') as src:
        reaches = [sh.LineString(src.shape(i).points).reverse() for i in range(331, 324, -1)]
    channel = combine(*reaches)
    begin = channel.project(cross(old, channel))
    tail = substring(channel, begin, channel.length)
    # Two long open-water runs permit a closer fit than the multi-year
    # reach geometry. Short interruptions in the mask retain SWORD itself.
    survey = to_coast(tail, shores['river'], False)
    samples = sh.get_coordinates(sh.segmentize(survey, .00004))
    steps = np.r_[0., np.cumsum(np.linalg.norm(np.diff(samples, axis=0), axis=1))]
    h, w = wet.shape
    small = wet[:h//2*2, :w//2*2].reshape(h//2, 2, w//2, 2).all(axis=(1, 3))
    lab, _ = ndi.label(small, np.ones((3, 3), 'u1'))
    rc = cell(samples, origin, 2)
    hits = lab[tuple(rc.T)]
    labels = [j for j, n in Counter(hits).items() if j and n > 4000]
    assert len(labels) == 2
    prev = 0.
    lines = []
    boxes = ndi.find_objects(lab)
    for label in labels:
        where = np.flatnonzero(hits == label)
        row, col = boxes[label-1]
        ref = np.array([row.start, col.start])
        main = lab[row, col] == label
        clear = ndi.distance_transform_edt(main, sampling=(1, .77))
        score = clear[tuple((rc[where]-ref).T)]
        i = where[score[:84].argmax()]
        j = where[-84+score[-84:].argmax()]
        assert prev < steps[i] < steps[j]
        cost = np.where(main, 1+16/(clear+.25), np.inf)
        path, _ = route_through_array(cost, tuple(rc[i]-ref), tuple(rc[j]-ref),
                                      fully_connected=True, geometric=True)
        xy = origin + ((np.asarray(path)+ref)[:, ::-1]+.5)*[1/6000, -1/6000]
        xy[[0, -1]] = samples[[i, j]]
        smooth = ndi.gaussian_filter1d(xy, 4, axis=0, mode='nearest')
        smooth[[0, -1]] = xy[[0, -1]]
        lines.extend([substring(tail, prev, steps[i]), sh.LineString(smooth)])
        prev = steps[j]
    lines.append(substring(tail, prev, tail.length))
    return combine(*lines)


def distance_km(point, bank):
    x, y = sh.shortest_line(point, bank).coords[-1]
    return round(math.hypot((point.x-x)*math.cos(math.radians((point.y+y)/2)), point.y-y)*111.195, 2)

def river_block(old):
    x, y = old.coords[0]
    return f'river_{int(x//5)*5}_{int(y//5)*5}_3'


def shores_for(raw, block, p):
    # The world coast stores entire continents as rings. Use the upstream
    # point to identify the correct mainland regardless of record order.
    det = [sh.Polygon(np.asarray(q)/SCALES['coast']).buffer(0) for _, q in decode(raw[block])]
    world = (sh.Polygon(np.asarray(q)/SCALES['world']).buffer(0)
             for _, q in decode(raw['world_0_0']))
    return {'river': sh.union_all(det), 'rworld': next(g for g in world if g.contains(p))}


def update(name, rows, old, tag, layer, land, tail, wet, origin, blocks):
    f = SCALES[layer]
    tol = .00015 if layer == 'river' else (.0006 if name == 'tagus' else .00110)
    cut = to_coast(tail, land, False).simplify(tol)
    q = [tuple(map(int, pair)) for pair in np.rint(np.asarray(cut.coords)*f)]
    line = sh.LineString(np.asarray(q)/f)
    samples = sh.get_coordinates(sh.segmentize(line, .000035))
    rc = cell(samples, origin)
    assert np.all((rc >= 0) & (rc < wet.shape))
    wet_count = int(wet[tuple(rc.T)].sum())
    # The measured Tagus lines may cross tiny gaps in the water mask.
    assert wet_count >= len(samples) * (.99 if name == 'tagus' else 1.)
    end = sh.Point(line.coords[-1])
    assert end.distance(land.boundary) <= .71/f and line.difference(land).length < 2/f
    # Preserve upstream coordinates exactly, including cartographic simplification.
    def close(a, b):
        return max(abs(x/f-y) for x, y in zip(a, b)) < .000056+.501/f
    matches = [i for i, (t, pts) in enumerate(rows)
               if t == tag and close(pts[0], old.coords[0])
               and (close(pts[-1], old.coords[-1]) or pts[-len(q):] == q)]
    if name == 'orinoco':
        prefix = orinoco_prefix(old, tail.coords[0], layer, blocks)
        if not matches:
            assert not any(close(pts[0], old.coords[0]) for _, pts in rows)
            matches = [len(rows)]
            rows.append((tag, prefix+q))
        assert rows[matches[0]] == (tag, prefix+q)
    assert len(matches) == 1, (layer, tag, matches)
    i = matches[0]
    pts = rows[i][1]
    if pts[-len(q):] != q:
        start = old.project(sh.Point(tail.coords[0]))
        count = len(pts)
        while count and old.project(sh.Point(np.array(pts[count-1])/f)) >= start:
            count -= 1
        assert count > 0 and pts[count-1] != q[0]
        pts = pts[:count] + q
        rows[i] = tag, pts
    assert sh.LineString(pts).is_simple
    delta = np.diff(np.asarray(line.coords), axis=0)
    delta[:, 0] *= np.cos(np.radians(np.asarray(line.coords)[1:, 1]))
    gap = None if name == 'orinoco' else distance_km(sh.Point(old.coords[-1]), land.boundary)
    return dict(row=i, tag=tag, old_gap_km=gap,
                join=list(line.coords[0]), mouth=list(end.coords[0]), tail_vertices=len(q),
                tail_km=round(np.linalg.norm(delta, axis=1).sum()*111.2, 2), samples=len(samples), wet=wet_count,
                mouth_error_m=round(end.distance(land.boundary)*111200, 1))


def build(work, stage, ne, coast_dir):
    idx = jread(DATA/'pack-index.json')
    with shapefile.Reader(str(ne), encodingErrors='replace') as reader:
        originals = {k: sh.get_parts(sh.geometry.shape(reader.shape(i).__geo_interface__))[j]
                     for k, (i, j, block, tag) in CASES.items()}
    keys = {river_block(g) for g in originals.values()} | {'rworld_0_0'}
    extra = {'river_-75_0_3', 'river_-70_0_3'}
    raw = parts(idx, keys | extra | {'world_0_0'} | {c for i, j, c, t in CASES.values()})
    if coast_dir:
        for key in raw:
            if key.startswith('coast_') and (path := coast_dir / (key[6:]+'.bin')).is_file():
                raw[key] = path.read_bytes()
    blocks = {key: list(decode(raw[key])) for key in keys}
    blocks.update({key: list(decode(raw[key])) for key in extra})
    report = {}
    for name, old in originals.items():
        _, _, coast, tag = CASES[name]
        shores = shores_for(raw, coast, sh.Point(old.coords[-1]))
        if name == 'orinoco':
            old = orinoco(work, old)
        wet, origin = mosaic(work, name)
        tail = (tagus_tail(work, old, shores, wet, origin) if name == 'tagus'
                else observed_tail(old, shores, wet, origin))
        for layer, land in shores.items():
            if layer == 'rworld' and tag % 100 > 5:
                continue
            key = river_block(old) if layer == 'river' else 'rworld_0_0'
            row = update(name, blocks[key], old, tag, layer, land, tail, wet, origin, blocks)
            report[name+'-'+layer] = dict(key=key, **row)
    for key in extra:
        del blocks[key]
    for key, rows in blocks.items():
        assert list(decode(encode(rows))) == rows
    publish(stage, idx, blocks)
    changed = jread(stage/'data/pack-index.json')
    report['retire'] = sorted(idx.keys() - changed.keys())
    report['add'] = sorted(changed.keys() - idx.keys())
    (stage/'report.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cmd = cli.add_subparsers(dest='action', required=True)
    cmd.add_parser('fetch').add_argument('work', type=Path)
    make = cmd.add_parser('build')
    make.add_argument('work', type=Path)
    make.add_argument('stage', type=Path)
    make.add_argument('--ne', type=Path)
    make.add_argument('--coast-dir', type=Path, help='Optional unpacked replacement coast blocks')
    a = cli.parse_args()
    if a.action == 'fetch':
        fetch(a.work)
    else:
        build(a.work, a.stage, a.ne or a.work/NE, a.coast_dir)
