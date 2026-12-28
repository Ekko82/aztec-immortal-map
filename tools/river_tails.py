"""Repair three NE line ends after river_mouths.py and all coast edits.

python tools/river_tails.py fetch WORK
python tools/river_tails.py build WORK STAGE
Merge STAGE/data and remove only the packs named under 'retire' in report.json.
Dependencies as seasonal_lakes.py. Share the same JRC occurrence window reader.
Natural Earth 1:10m (public domain), ESA WorldCover 2021 v200 (CC BY 4.0,
doi:10.5281/zenodo.7254221), EC JRC/Google GSW v1.5, 1984-2024 occurrence,
https://global-surface-water.appspot.com/download, doi:10.1038/nature20584.
These are modern reference lines. No historical channels are inferred.
"""
import argparse
from pathlib import Path
import json

import numpy as np
from scipy import ndimage as ndi
from skimage.graph import route_through_array
import shapely as sh
from shapely.ops import substring

from build import DATA, jread
from ming_rivers import parts, publish, to_coast
from river_mouths import cell, observed_tail
from vectors import decode, encode

GAP = (-13.687, 13.191, -13.536, 13.348)
WINDOWS = {'gap': GAP, 'ogoue': (8.846, -1.053, 9., -.876),
           'ogoue-e': (9., -1.053, 9.098, -.876)}
KEYS = ('river_-15_10_3', 'river_10_-5_3', 'river_-10_40_3')


def fetch(work):
    import coast_windows as cw
    from seasonal_lakes import fetch as occurrence
    cw.OUT, cw.TILES = work, [work]
    for key, box in WINDOWS.items():
        cw.window(key, box)
    occurrence(work, {'gambia': GAP}, (-20, 10), 'occurrence_20W_20N_v1_5_2024')


def mask(work, key):
    with np.load(work/(key+'.npz')) as f:
        return f['classes'], f['origin']


def fraction(line, grid, origin, factor=1):
    xy = sh.get_coordinates(sh.segmentize(line, .00001))
    rc = cell(xy, origin, factor)
    assert ((rc >= 0) & (rc < grid.shape)).all()
    return float(np.mean(grid[tuple(rc.T)]))


def gambia(a, b, work):
    # Join the downstream endpoint to the nearest genuine overlap upstream,
    # using only a single connected component of frequently wet pixels.
    freq, o = mask(work, 'gambia-jrc')
    cls, origin = mask(work, 'gap')
    assert np.allclose(origin, o)
    labels, _ = ndi.label((freq >= 25) & (freq <= 100), np.ones((3, 3), 'u1'))
    end = tuple(cell(b.coords[0], o, 3))
    assert labels[end]
    main = labels == labels[end]
    d = np.arange(0, .09, .00004)
    pts = sh.get_coordinates(sh.line_interpolate_point(a.reverse(), d))
    rc = cell(pts, o, 3)
    hits = np.flatnonzero(main[tuple(rc.T)])
    # Begin half a 0.00025° cell inside the overlap to avoid an edge snap.
    start = hits[0] + 3
    assert start in hits
    clear = ndi.distance_transform_edt(main, sampling=(1., .973))
    cost = np.where(main, 1+16/(clear+.25)+np.maximum(0., 50-freq.astype(float))/4, np.inf)
    cells, _ = route_through_array(cost, tuple(rc[start]), end,
                                    fully_connected=True, geometric=True)
    xy = o + (np.array(cells)[:, ::-1]+.5)*[1/4000, -1/4000]
    xy = ndi.gaussian_filter1d(xy, 1.3, axis=0, mode='nearest')
    xy[0], xy[-1] = pts[start], b.coords[0]
    tail = sh.LineString(np.round(sh.LineString(xy).simplify(.000085).coords, 4))
    prefix = substring(a, 0, a.length-d[start])
    line = sh.LineString([*prefix.coords[:-1], *tail.coords])
    wet = fraction(tail, (freq > 0) & (freq <= 100), o, 3)
    common = fraction(tail, main, o, 3)
    assert wet == 1 and common > .95 and line.coords[-1] == b.coords[0]
    assert sh.LineString([*line.coords, *b.coords[1:]]).is_simple
    return line, dict(start=tail.coords[0], end=tail.coords[-1],
                      old_end=a.coords[-1], wet=wet, frequent=common,
                      esa=fraction(tail, cls == 80, o))


def ogoue(line, land, work):
    # Use only the last NE segment interval at the delta. Extending the
    # search upstream would choose a different, much longer distributary.
    a, o = mask(work, 'ogoue')
    b, east = mask(work, 'ogoue-e')
    assert np.allclose(east, o+[a.shape[1]/12000, 0])
    wet = np.column_stack((a, b)) == 80
    last = substring(line, line.length-.05, line.length)
    channel = observed_tail(last, {'river': land}, wet, o)
    tail = sh.LineString(np.round(to_coast(channel, land, False).simplify(.0001).coords, 4))
    prefix = substring(line, 0, line.project(sh.Point(channel.coords[0])))
    result = sh.LineString([*prefix.coords[:-1], *tail.coords])
    assert fraction(tail, wet, o) == 1
    return result, dict(start=tail.coords[0], end=tail.coords[-1], esa=1.)


def build(work, stage):
    idx = jread(DATA/'pack-index.json')
    g, o, p = KEYS
    coasts = {o:'coast_5_-5', p:'coast_-10_40'}
    raw = parts(idx, set(KEYS) | set(coasts.values()))
    rows = {k:list(decode(raw[k])) for k in KEYS}
    report = {}
    def find(key, tag, first, last):
        i, = [i for i, (t, xy) in enumerate(rows[key])
              if t == tag and xy[0] == first and xy[-1] == last]
        return i, sh.LineString(np.asarray(rows[key][i][1])/10000)
    def save(key, i, geom):
        coords = [tuple(map(int, q)) for q in np.rint(np.asarray(geom.coords)*10000)]
        assert geom.is_simple and all(a != b for a, b in zip(coords, coords[1:]))
        rows[key][i] = rows[key][i][0], coords
    i, a = find(g, 806, (-123148,114330), (-136232,132491))
    _, b = find(g, 806, (-136232,132429), (-155746,135145))
    new, report['gambia'] = gambia(a, b, work)
    save(g, i, new)
    for k, c in coasts.items():
        land = sh.union_all([sh.Polygon(np.asarray(xy)/10000).buffer(0)
                             for _, xy in decode(raw[c])])
        if k == o:
            i, old = find(o, 806, (121554,-1248), (89287,-9596))
            new, info = ogoue(old, land, work)
            name, end = 'ogoue', -1
        else:
            i, old = find(p, 805, (-86479,411491), (-76512,411812))
            # Downstream is the first vertex. Shorten only the piece that
            # crosses the estuary and reappears on land beyond its north bank.
            new = sh.LineString(np.round(to_coast(old, land, True).coords, 4))
            name, end, info = 'porto', 0, {}
        terminal = sh.Point(new.coords[end])
        err = terminal.distance(land.boundary)
        # Only the outlet is in this coastal tile. The Ogooué starts east
        # of 10°E, in the neighbouring block.
        reach = new if k == p else substring(new, new.length-.05, new.length)
        assert err < .000071 and reach.difference(land).length < .0002
        save(k, i, new)
        report[name] = dict(info, old_end=old.coords[end], end=new.coords[end],
                            shore_error_m_upper=round(err*111320, 1))
    for key in KEYS:
        assert list(decode(encode(rows[key]))) == rows[key]
    publish(stage, idx, rows)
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
    args = cli.parse_args()
    if args.action == 'fetch':
        fetch(args.work)
    else:
        build(args.work, args.stage)
