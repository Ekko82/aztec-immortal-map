"""Check downstream continuity on the actual atlas grids, including zoom transitions."""
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build import INDEX, assets, jread
from vectors import decode

# The overview and detail layers have different quantization grids.
# Compare only points obtained on the same grid.
def overview(pt):
    return tuple(round(n / 5) for n in pt)


def reaches(segments, start, end):
    seen = set()
    todo = [start]
    while todo:
        point = todo.pop()
        if point == end:
            return True
        if point not in seen:
            seen.add(point)
            todo.extend(segments.get(point, ()))
    return False


def test():
    downstream = jread(ROOT / 'data/downstream.json')
    world = []
    detailed = []
    near = [(-93, 16, -90, 19), (126, 49, 141, 54)]
    keys = {'river_' + k for k,(a,b,c,d) in jread(ROOT / 'data/river-extents.json').items()
            if any(a <= e and c >= w and b <= n and d >= s for w,s,e,n in near)}
    keys.add('rworld_0_0')
    groups = {k:v for k,v in jread(INDEX).items() if any(n in keys for n,_ in v)}
    for key, raw in assets(groups):
        if key not in keys:
            continue
        coarse = key == 'rworld_0_0'
        level = 0 if coarse else int(key.rsplit('_',1)[1])
        for tag, pts in decode(raw):
            (world if coarse else detailed).append((max(tag % 100,level), pts))
    # These downstream overlays must follow actual detail vertices throughout.
    edges = {(a,b) for _,p in detailed for a,b in zip(p,p[1:])}
    for name in ('rio-usumacinta','amgun','bureya','selemdzha','zeya'):
        pts = list(map(tuple,downstream[name]['coords']))
        assert len(pts) == len(set(pts)), name
        assert all((a,b) in edges for a,b in zip(pts,pts[1:])), name
    assert downstream['selemdzha']['coords'][-1] == downstream['zeya']['coords'][0]
    mouth = tuple(downstream['rio-usumacinta']['coords'][-1])
    pedro = (-914262,177590)
    assert tuple(downstream['rio-san-pedro']['coords'][-1]) == pedro
    top = {'bureya':(1342829,516628), 'amgun':(1346468,511095), 'selemdzha':(1343075,527459)}
    levels = (3.84,4.83,4.84,5.97,5.98,6.83,6.84,7.83,7.84,8.83,8.84,10,13)
    for z in levels:
        coarse = z < 5.98
        grid = overview if coarse else tuple
        pieces = world if coarse else detailed
        paths = defaultdict(set)
        incoming = outgoing = 0
        for required, pts in pieces:
            if required > z + .16:
                continue
            paths[pts[0]].add(pts[-1])
            incoming += pts[-1] == grid(pedro)
            outgoing += pts[0] == grid(pedro)
        assert (incoming,outgoing) == (2,1), z
        assert reaches(paths,grid((-906579,166404)),grid(pedro)), z
        assert reaches(paths,grid(pedro),grid(mouth)), z
        if z >= 4.84:
            for name, head in top.items():
                end = tuple(downstream[name]['coords'][-1])
                assert reaches(paths,grid(head),grid(end)), (name,z)
                assert paths[grid(end)], (name,z,'missing receiving river')
    print('Five traces follow detailed segments. San Pedro confluence at',len(levels),
          'scales, Amur tributaries from zoom 4.84 through 13.')


if __name__ == '__main__':
    test()
