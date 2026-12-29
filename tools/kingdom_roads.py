"""Generate inferred road corridors with the atlas's own relief and water masks.

From the repository root:
    python tools/kingdom_roads.py data/kingdom-paths.json
Dependencies: Python 3.10+, numpy, scipy, scikit-image and shapely>=2.
No external downloads. Work from the editable story and county road controls
plus the packed terrain and lake layers. Terminal controls in unlocated
areas indicate directions only; they are not precise historical sites.
"""
import argparse
from functools import lru_cache
import json
import math
from pathlib import Path
import sys
from mesh_stream import unpack

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d, map_coordinates
from skimage.graph import route_through_array
import shapely as sh


class Atlas:
    def __init__(self, root):
        self.data = root / 'data'
        self.points = self.read('story')['P']
        self.county = self.read('county-roads')
        self.packs = {}
        for name, entries in self.read('pack-index').items():
            off = 0
            for key, size in entries:
                self.packs[key] = (name, off, size)
                off += size
        self.tiles = {tuple(row[:3]): row for row in self.read('mobile/mesh/index')}
        sys.path.insert(0, str(root / 'tools'))
        from vectors import decode, SCALES
        # Use even-odd fill within each mode, then block the union of both periods.
        water = {}
        for tag, coords in decode(self.packet('water_0_0')):
            xy = np.asarray(coords) / SCALES['water']
            if (xy[:, 0].max() < -104 or xy[:, 0].min() > -100.5 or
                    xy[:, 1].max() < 18.45 or xy[:, 1].min() > 20.5):
                continue
            ring = sh.Polygon(xy)
            if not ring.is_valid:
                ring = sh.make_valid(ring)
            water[tag] = water.get(tag, sh.Polygon()).symmetric_difference(ring)
        self.historical = sh.union_all([water[t] for t in (0, 1, 3) if t in water])
        self.modern = sh.union_all([water[t] for t in (0, 2, 4) if t in water])
        self.lakes = self.historical.union(self.modern)
        self.no_go = self.lakes.buffer(.0028)
        sh.prepare(self.no_go)

    def read(self, key):
        return json.loads((self.data / (key + '.json')).read_bytes())

    def packet(self, key):
        name, off, size = self.packs[key]
        with (self.data / 'packs' / (name + '.bin')).open('rb') as file:
            file.seek(off)
            return file.read(size)

    def xy(self, k):
        return self.points[k]['co']

    @lru_cache(maxsize=64)
    def heights(self, x, y, span):
        # Same midpoint predictor and missing-node interpolation as src/mesh.js.
        payload = self.packet(f'mesh_{x:g}_{y:g}_{span:g}')
        raw = unpack(payload)
        rank, dz, flags = raw[:3]
        stride = (1 << rank) + 1
        last = stride**2 - 1
        z = [0.] * (last+1)
        state = bytearray(last+1)
        pos = 3

        def mark(i, base=0):
            nonlocal pos
            b = raw[pos]
            pos += 1
            val, shift = b & 127, 7
            while b & 128:
                b = raw[pos]
                pos += 1
                val |= (b & 127) << shift
                shift += 7
            if val == 0:
                state[i] = 1
                return
            val -= 1
            if flags & 1:
                val >>= 2
            z[i] = base + ((val >> 1) ^ -(val & 1))
            state[i] = 2

        def visit(a, b, c, depth):
            if depth:
                m = (a+b)//2
                if not state[m]:
                    mark(m, (z[a]+z[b])//2)
                if state[m] == 2:
                    visit(c, a, m, depth-1)
                    visit(b, c, m, depth-1)

        n = stride-1
        for i in (0, n, last, last-n):
            mark(i)
        visit(0, last, n, 2*rank)
        visit(last, 0, last-n, 2*rank)
        assert pos + (self.tiles[x, y, span][6] if flags & 2 else 0) == len(raw)

        def mix(i, d):
            if state[i] != 2:
                z[i] = .5 * (z[i-d]+z[i+d])

        h = n//2
        while h:
            step = h*2
            for j in range(h, n, step):
                for i in range(h, n, step):
                    mix(j*stride+i, (n if (i ^ j) & step else n+2)*h)
            for j in range(0, n+1, step):
                for i in range(h, n, step):
                    mix(j*stride+i, h)
            for j in range(h, n, step):
                for i in range(0, n+1, step):
                    mix(j*stride+i, h*stride)
            h //= 2
        return np.array(z, dtype=np.float32).reshape(stride, stride)*dz

    def topo(self, lon, lat):
        X, Y = np.broadcast_arrays(lon, lat)
        z = np.full(X.shape, -999., dtype=np.float32)
        for span in (10, 5, 2.5, 1, .5, .25, .125):
            for x in np.arange(math.floor(X.min()/span)*span, X.max()+1e-7, span):
                for y in np.arange(math.floor(Y.min()/span)*span, Y.max()+1e-7, span):
                    if (x, y, span) not in self.tiles:
                        continue
                    mask = (x <= X) & (X < x+span) & (y <= Y) & (Y < y+span)
                    if not mask.any():
                        continue
                    grid = self.heights(x, y, span)
                    f = (grid.shape[0]-1)/span
                    z[mask] = map_coordinates(grid, [(y+span-Y[mask])*f, (X[mask]-x)*f],
                                              order=1, mode='nearest')
        assert z.min() > -999.
        return z

    def solve(self, controls, corridor=.05, step=.0015, pad=.085, historical=False,
              gradient=1.05, smoothness=2.8, bias=0., steep=0.):
        # Only the first and last controls are stops. The remainder describe
        # broad valleys or passes, not surveyed waypoints.
        guide = sh.LineString(controls)
        left, bottom, right, top = guide.bounds
        xx = np.arange(left-pad, right+pad, step)
        yy = np.arange(bottom-pad, top+pad, step)
        X, Y = np.meshgrid(xx, yy)
        z = self.topo(X, Y)
        smooth = gaussian_filter(z, gradient)
        slope = np.hypot(*np.gradient(smooth, step*111195, step*105000))
        # Prefer gentle ground while letting the route depart from the guide.
        sample = np.asarray(sh.segmentize(guide, step*.6).coords)
        def ix(pts):
            return np.rint((np.asarray(pts)-[xx[0], yy[0]])/step).astype(int)[:, ::-1]
        marks = np.ones(z.shape, bool)
        marks[tuple(ix(sample).T)] = False
        d = distance_transform_edt(marks)*step
        cost = 1 + np.minimum(12., 13*slope + 65*slope**2) + .7*(d/corridor)**2 + bias*z/1000
        if steep:
            cost += steep*np.maximum(0., slope-.12)**2
        blocked = self.historical if historical else self.no_go
        cost[sh.contains_xy(blocked, X, Y)] = np.inf
        a, b = controls[0], controls[-1]
        start, end = ix([a, b])
        track, _ = route_through_array(cost, start, end, fully_connected=True)
        y, x = np.asarray(track).T
        pts = np.column_stack((xx[x], yy[y]))
        pts = gaussian_filter1d(pts, smoothness, axis=0, mode='nearest')
        pts[0], pts[-1] = a, b
        line = sh.LineString(pts).simplify(.36*step)
        out = np.round(line.coords, 5).tolist()
        out[0], out[-1] = a, b
        return out


def join(*pieces):
    out = list(pieces[0])
    for path in pieces[1:]:
        assert path[0] == out[-1]
        out.extend(path[1:])
    return out


def generate(atlas):
    p, solve = atlas.xy, atlas.solve
    county = atlas.county
    # Retain the existing northern road, the market-to-mine alignment and
    # the southbound approach to the highlands. Split shared lines only once.
    western = county[1]['path']
    fork = western.index([-101.60207, 19.52307])
    roads = {}
    roads['apa-east'] = solve([p(38), [-102.251,19.051], [-102.157,18.999],
                               [-102.068,18.935], [-102.044,18.84376]], .038)
    roads['apa-northeast'] = solve([p(38), [-102.238,19.142], [-102.090,19.231],
                                    [-101.985,19.335], [-101.923,19.430], p(74)], .059,
                                    .00128, gradient=.8, smoothness=2.25, bias=.5, steep=220)
    roads['apa-west'] = solve([p(38), [-102.501,19.116], [-102.727,19.158], p(80)])
    guides = atlas.read('guides')
    coalcoman = guides['roads'][3]
    # Join the existing expedition road just before Taixtán so it is not
    # crossed a few hundred metres before the two routes meet in town.
    expedition = guides['routes'][18]['path'][0]
    town = expedition.index(p(84))
    approach = expedition[town-2:town+1]
    roads['colima'] = join(
        solve([p(80), [-102.86,19.135], [-102.894,19.076], approach[0]], .028,
              .0014, .1, gradient=.8, smoothness=2.2, bias=.75),
        approach,
        coalcoman,
        solve([p(86), [-103.23,18.805], [-103.332,18.889], [-103.455,18.974],
               [-103.603,19.106], p(50)], .055, .00128, gradient=.8, smoothness=2.25,
              bias=.5, steep=220))
    roads['chapala'] = solve([p(80), [-102.847,19.43], [-102.857,19.655],
                              [-102.907,19.84], [-102.964,19.965], [-103.00101,20.16750]],
                              .09, .00128, .1, gradient=.8, smoothness=2.25,
                              bias=.5, steep=220)
    roads['capital'] = join(
        solve([p(35), [-101.582,19.605], [-101.597,19.592], [-101.617,19.586],
               [-101.6225,19.581], p(73)], .0015, .00044, .025),
        western[:fork+1],
        solve([western[fork], [-101.604,19.522], [-101.607,19.518], p(39)],
              .001, .00032, .009))
    roads['mine'] = western[fork:western.index(p(74))+1][::-1]
    roads['post'] = join(county[3]['path'],
        solve([p(78), [-101.725,19.055], [-101.74,18.978], [-101.777,18.858],
               [-101.814,18.773], [-101.83409,18.73294]],
              .023, .00135, .1, gradient=.8, smoothness=2.5, bias=.8, steep=680))
    # P13 is a pre-impoundment location now under the modern reservoir.
    roads['port'] = solve([p(79), p(13)], .008, .0005, .012, historical=True)
    roads['north'] = county[0]['path']
    return roads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--project', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    atlas = Atlas(args.project)
    roads = generate(atlas)
    for key, pts in roads.items():
        line = sh.LineString(pts)
        assert line.is_simple, key
        assert not line.intersects(atlas.historical if key=='port' else atlas.lakes), key
    # Accept shared nodes, including the fork south of the lake, but not
    # coincident linework or unexpected crossings between these roads.
    from itertools import combinations
    for a, b in combinations(roads.values(), 2):
        common = set(map(tuple, a)) & set(map(tuple, b))
        assert sh.LineString(a).intersection(sh.LineString(b)).equals(sh.MultiPoint(list(common)))
    args.output.write_text(json.dumps(roads,separators=(',', ':'))+'\n', encoding='utf8', newline='\n')


if __name__=='__main__':
    main()
