"""Check the three editable route files with Python 3.10+.

    python tools/paths.py
    python tools/paths.py --na work/na --sword work/as_sword_reaches_hb42_v17c.shp

The second command also reconstructs the river sections. It uses the output
of na_extract.py, SWORD hb42 v17c and the same dependencies as na_extract.py.
See SOURCES.md for attribution. Pass --output work/regenerated to save copies.

Story order, overland trails, sea crossings and harbour approaches are edited
separately. Keep their shared endpoints when changing only the water routes.
These lines illustrate a story and do not assert historical navigability.
"""
import argparse
import json
from pathlib import Path
import sqlite3

DATA = Path(__file__).resolve().parents[1] / 'data'
FILES = ('story', 'navigation', 'guides')


def pin(points, i):
    return points[i].get('offshore', points[i]['co'])


def check(story, nav, guides):
    points, routes = story['P'], story['routes']
    if len(routes) != len(guides['routes']) or any(p['index'] != i for i, p in enumerate(points)):
        raise ValueError('Mismatched route or place IDs')
    controls = nav['sea'] | nav['roads']
    stops = vertices = 0
    for i, (r, g) in enumerate(zip(routes, guides['routes'])):
        parts = g['path']
        plan = controls.get(str(i), r['path'])
        if len(parts) != len(plan) or any(len(p) < 2 for p in parts):
            raise ValueError(f'Route {i}: inconsistent number of legs')
        if any(k not in r.get('dashed', ()) or not 0 <= k < len(parts) for k in r.get('readingLinks', ())):
            raise ValueError(f'Route {i}: reading links must refer to dashed legs')
        if 'episodes' in r:
            if len(r['pts']) != len(r['episodes']):
                raise ValueError(f'Route {i}: missing station information')
            for k, entry in zip(r['pts'], r['episodes']):
                if len(entry) < 2 or not entry[1] or (not entry[0] and k not in r.get('mapStops', ())):
                    raise ValueError(f'Route {i}: stop {k} needs a chapter or map source and a summary')
            # A shared endpoint counts only once. Keep later visits to the same place.
            ids = iter(k for j, leg in enumerate(plan) for k in (leg[1:] if j else leg) if isinstance(k, int))
            if any(a[-1] != b[0] for a, b in zip(plan, plan[1:])) or any(k not in ids for k in r['pts']):
                raise ValueError(f'Route {i}: check the order of visits')
        if any(a[-1] != b[0] for a, b in zip(parts, parts[1:])):
            raise ValueError(f'Route {i}: disconnected legs')
        line = [p for part in parts for p in part]
        if any(not (-180 <= x <= 180 and -85 < y < 85) for x, y in line):
            raise ValueError(f'Route {i}: invalid coordinates')
        for k, a, b in g['marine']:
            if not (0 <= k < len(parts) and 0 <= a < b <= len(parts[k])):
                raise ValueError(f'Route {i}: invalid marine section')
        # Show one arrow direction on a shared channel. The two legs must
        # match exactly before suppressing any duplicated drawing.
        for overlap in g.get('retraces', ()):
            first, back, turn = (overlap[key] for key in ('first', 'back', 'turn'))
            if not (0 <= first < back < len(parts) and 0 <= turn < len(r['pts'])):
                raise ValueError(f'Route {i}: invalid retrace')
            n = overlap.get('points', len(parts[first]))
            a, b = parts[first], parts[back]
            if 'stopover' in overlap and parts[overlap['stopover']] != a+b[1:]:
                raise ValueError(f'Route {i}: stopover geometry mismatch')
            if overlap.get('forward'):
                if a[:len(b)] != b:
                    raise ValueError(f'Route {i}: inconsistent forward replay')
                continue
            if not (2 <= n <= min(len(a), len(b))) or a[-n:] != b[:n][::-1] or (
                    'points' not in overlap and len(a) != len(b)):
                raise ValueError(f'Route {i}: diverging paths in retrace {first}/{back}')
        # A connector may link a riverbank or coastal approach to its place marker.
        access = {tuple(b): a for a, b in g['access']}
        track = iter(line)
        for j in r['pts']:
            p = pin(points, j)
            if access.get(tuple(p), p) not in track:
                raise ValueError(f'Route {i}: missing or out-of-order stop {j}')
        stops += len(r['pts'])
        vertices += len(line)
    print(f'{len(points)} places, {len(routes)} routes, {stops} stops, {vertices} track vertices')


def chain(start, end, read, *, join_sword=False):
    import numpy as np
    import shapely as sh
    pieces = []
    k = start
    seen = set()
    while k not in seen:
        seen.add(k)
        nxt, xy = read(k)
        if pieces and np.linalg.norm(pieces[-1][-1] - xy[0]) > .001:
            raise ValueError(f'Unexpected reach gap before {k}')
        # In SWORD v17c some adjacent Amur reaches share the next or
        # penultimate vertex. Stop at that exact sampled point to avoid
        # drawing a spurious out-and-back before simplification.
        if join_sword and pieces and not np.array_equal(pieces[-1][-1], xy[0]):
            if np.array_equal(pieces[-1][-1], xy[1]):
                xy = xy[1:]
            elif np.array_equal(pieces[-1][-2], xy[0]):
                pieces[-1] = pieces[-1][:-1]
            else:
                raise ValueError(f'No shared Amur node before {k}')
        pieces.append(xy)
        if k == end:
            return sh.remove_repeated_points(sh.LineString(np.vstack(pieces)))
        k = nxt
    raise ValueError(f'Downstream loop at {k}')


def rebuild(story, nav, guides, na, sword):
    import numpy as np
    import pyogrio
    import shapely as sh
    from shapely.ops import substring

    # HydroSHEDS v2 RIV 1 arcsecond, upstream to downstream.
    down = np.load(na/'na.npz')['down']
    db = sqlite3.connect((na/'na.sqlite').resolve().as_uri() + '?mode=ro', uri=True)

    def stream(k):
        wkb, = db.execute('SELECT wkb FROM streams WHERE id=?', (k,)).fetchone()
        return int(down[k-1]), sh.get_coordinates(sh.from_wkb(wkb)).round(7)

    try:
        lerma = chain(11063358, 10863767, stream)
        balsas = chain(11181812, 11168754, stream)
        columbia = chain(6078144, 6078144, stream)
        napa = chain(8155558, 8155558, stream)
        panuco = chain(10806272, 10811403, stream)
        upland = chain(10991631, 10993877, stream)
        tecolutla = chain(10991381, 10895113, stream)
        soto = chain(10678157, 10683744, stream)
    finally:
        db.close()

    # SWORD stores vertices in the opposite direction.
    meta, table = pyogrio.read_arrow(sword, columns=['reach_id', 'rid_dn_m'])
    records = {int(k): (n, wkb) for k, n, wkb in zip(*(table[key].to_pylist() for key in
               ('reach_id', 'rid_dn_m', meta['geometry_name'] or 'wkb_geometry')))}
    def reach(k):
        nxt, wkb = records[k]
        return nxt, sh.get_coordinates(sh.from_wkb(wkb))[::-1]
    amur = chain(42246300173, 42109000016, reach, join_sword=True)

    points = story['P']
    routes = guides['routes']
    def xy(p):
        return [round(float(p[0]), 5), round(float(p[1]), 5)]
    def at(g, i):
        return g.project(sh.Point(pin(points, i)))
    def section(g, a, b):
        coords = substring(g, a, b).simplify(.00033).coords
        line = []
        for p in map(xy, coords):
            if not line or line[-1] != p:
                line.append(p)
        return line

    seeds = [(-101.76, 20.29), (-100.47, 18.18), (-123.12, 46.12), (-122.31, 38.2), (-98.4, 22.02)]
    for i, (g, seed) in enumerate(zip([lerma, balsas, columbia, napa, panuco], seeds), 181):
        points[i]['co'] = xy(g.interpolate(g.project(sh.Point(seed))).coords[0])

    def splice(i, line):
        # Keep separately drawn walks and estuary approaches either side.
        track = routes[i]['path'][0]
        first = track.index(line[0])
        last = track.index(line[-1], first)
        track[first:last+1] = line
    # The estuary curve ends at the third simplified river vertex.
    splice(1, section(amur, amur.length, at(amur, 219))[2:])
    valley = section(lerma, at(lerma, 331), at(lerma, 66))
    splice(14, valley)
    # The campaign sails upriver over part of the same channel. The join
    # to the inland path is illustrative, not a documented landing place.
    turn = valley.index([-100.44042, 19.95431])
    splice(13, valley[turn:][::-1])
    splice(18, section(balsas, at(balsas, 12), at(balsas, 79)))
    expedition = routes[18]['path'][0]
    guides['aux'][0]['p'][2] = expedition[expedition.index(pin(points, 12)):][::-1]
    for i, g, ids in [(3, amur, story['routes'][3]['pts'][1:]), (25, balsas, story['routes'][25]['pts'])]:
        distances = [at(g, k) for k in ids]
        path, access = [], []
        for a, b in zip(distances, distances[1:]):
            part = section(g, a, b)
            path.extend(part[1:] if path else part)
        for k, m in zip(ids, distances):
            town = pin(points, k)
            bank = xy(g.interpolate(m).coords[0])
            if bank != town:
                access.append([bank, town])
        routes[i]['access'] = access
        splice(i, path)
    guides['roads'][-1] = routes[25]['path'][0]
    # At Tongjiang the old topology takes a narrow floodplain meander.
    # Follow the observed confluence carried by the corrected river pack.
    from tongjiang import amend_guide
    amend_guide(story, guides)

    # Approximate the portage from the upper river to the lake by about
    # 15 km straight-line distance. The two catchments have no water link.
    def offset(g, start, stop, site, radius):
        for m in np.arange(start, stop, .001 if start < stop else -.001):
            if (g.interpolate(m).distance(sh.Point(pin(points, site))) < radius) == (start > stop):
                return m
        raise ValueError(f'Check portage near {site}')
    p = nav['sea']['27']
    m = at(upland, 108)
    p[1] = [108] + section(upland, m, offset(upland, m, 0, 398, .139))
    dock = at(tecolutla, 44)
    p[3] = section(tecolutla, at(tecolutla, 398)+.012, dock)
    p[5] = section(tecolutla, dock, at(tecolutla, 399)) + [399]
    stop = offset(soto, at(soto, 136), soto.length, 136, .108)
    p[14] = [401] + section(soto, at(soto, 401), stop)
    # Route 28 approaches Tampico through the visible inlet, then follows
    # RIV upstream. These controls follow both banks of the map's coast
    # layer, not an assertion of a historic course or a shipping channel.
    tampico = [
        [-97.77800, 22.25500], [-97.77894, 22.25546], [-97.77964, 22.25642],
        [-97.78027, 22.25800], [-97.78085, 22.25932], [-97.78170, 22.26044],
        [-97.78274, 22.26098], [-97.78377, 22.26112], [-97.78520, 22.26114],
        [-97.78757, 22.26116], [-97.78835, 22.26083], [-97.78970, 22.26035],
        [-97.79150, 22.26012], [-97.79272, 22.25985], [-97.79395, 22.25956],
        [-97.79542, 22.25899], [-97.79680, 22.25852], [-97.79819, 22.25792],
        [-97.80014, 22.25708], [-97.80173, 22.25615], [-97.80258, 22.25598],
        [-97.80341, 22.25539], [-97.80432, 22.25526], [-97.80513, 22.25532],
        [-97.80554, 22.25518], [-97.80580, 22.25504], [-97.80590, 22.25498],
        [-97.80614, 22.25498], [-97.80630, 22.25490],
    ]
    channel = section(panuco, panuco.length, at(panuco, 133))
    p[19] = tampico + channel[channel.index([-97.81292, 22.25181]):] + [133]
    p[25] = p[5].copy()
    for a, b in [(17, 14), (20, 19), (22, 5)]:
        p[a] = p[b][::-1]
    route = routes[27]
    for i in (1, 3, 5, 22, 25):
        route['path'][i] = [pin(points, k) if isinstance(k, int) else k for k in p[i]]
    # Keep stop 401 in the itinerary. Its label lies on a spit, so the
    # two sea legs join the river at its first mapped network vertex.
    river = p[14][1:]
    route['path'][14], route['path'][17] = river, river[::-1]
    route['path'][13][-1] = route['path'][18][0] = river[0]
    # Keep Pánuco's inland town pin as the visit. Stop the river leg at
    # the nearest point on RIV and show the short approach separately.
    river19 = p[19][:-1]
    route['path'][19], route['path'][20] = river19, river19[::-1]
    for place, bank in ((401, river[0]), (133, river19[-1])):
        marker = pin(points, place)
        route['access'] = [link for link in route['access'] if link[1] != marker]
        route['access'].append([bank, marker])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--na', type=Path)
    parser.add_argument('--sword', type=Path)
    parser.add_argument('--output', type=Path, help='new directory for the regenerated files')
    args = parser.parse_args()
    docs = [json.loads((DATA / (key+'.json')).read_bytes()) for key in FILES]
    if args.na or args.sword or args.output:
        if not args.na or not args.sword:
            parser.error('Supply both --na and --sword for regeneration')
        rebuild(*docs, args.na, args.sword)
    check(*docs)
    if args.output:
        args.output.mkdir(parents=True, exist_ok=False)
        for key, doc in zip(FILES, docs):
            (args.output / (key+'.json')).write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    elif args.na:
        for key, doc in zip(FILES, docs):
            if doc != json.loads((DATA / (key+'.json')).read_bytes()):
                raise ValueError(f'Check regenerated geometry for {key}.json with --output')
        print('River geometry matches the published paths.')


if __name__ == '__main__':
    main()
