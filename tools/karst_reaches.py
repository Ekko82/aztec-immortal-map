"""Rebuild the reviewed Yucatán drainage overlay from the distributed river packets.

Run python tools/karst_reaches.py > work.json, or use --check data/karst-runoff.json.
The table contains terminal coordinates in 1e-4 degrees and the expected count
of directed paths in each whole component. All ordinals are zero-based within
their river block. Reordering packs or rows does not change component identity.
No surface-water absence is inferred elsewhere from a terminal alone.
"""
from collections import defaultdict
import argparse
import json
from pathlib import Path
from build import DATA, INDEX, assets, jread
from vectors import decode, SCALES

# Reviewed DLR HydroSHEDS v2 RIV interior termini. Keep coastal outlets,
# unverified continuations and entire networks touching observed water.
TERMINALS = [
    (-900512, 199696, 1), (-900124, 195351, 6), (-899990, 195963, 2),
    (-899787, 199760, 1), (-899771, 200921, 1), (-899196, 202774, 1),
    (-899096, 201229, 1), (-899024, 196682, 1), (-898546, 195332, 1),
    (-898226, 202021, 3), (-897185, 200826, 1), (-896996, 204146, 2),
    (-896543, 194404, 2), (-896510, 201726, 3), (-895949, 201207, 1),
    (-895254, 196382, 3), (-895249, 197546, 6), (-895226, 198074, 1),
    (-895168, 201910, 4), (-895004, 202507, 1), (-893899, 196357, 2),
    (-893401, 196740, 2), (-893076, 197988, 2), (-892893, 201726, 3),
    (-892265, 204496, 5), (-891485, 201104, 2), (-891299, 204924, 2),
    (-891082, 203757, 3), (-891074, 197432, 4), (-890910, 195649, 3),
    (-889379, 194596, 3), (-889243, 202257, 2), (-888935, 195238, 1),
    (-888890, 203365, 3), (-888690, 194499, 1), (-888335, 201304, 4),
    (-887951, 198174, 4), (-886540, 202599, 2), (-886049, 201482, 1),
    (-885879, 195982, 5), (-885626, 203018, 2), (-884563, 199657, 3),
]
BOUNDS = (-903000, 191000, -884000, 205400)


def rebuild():
    scale = SCALES['river']
    assert scale == 10000
    west, south, east, north = BOUNDS
    keys = {'river_' + name for name, (w, s, e, n) in jread(DATA/'river-extents.json').items()
            if e*scale >= west and w*scale <= east and n*scale >= south and s*scale <= north}
    groups = {group: parts for group, parts in jread(INDEX).items()
              if any(k in keys for k, _ in parts)}
    reaches = {}
    incident = defaultdict(set)
    outflow = set()
    for name, block in assets(groups):
        if name not in keys:
            continue
        for row, (tag, line) in enumerate(decode(block)):
            ref = name, row
            reaches[ref] = tag, line
            incident[line[0]].add(ref)
            incident[line[-1]].add(ref)
            outflow.add(line[0])

    marked = defaultdict(list)
    seen = set()
    for x, y, count in TERMINALS:
        sink = x, y
        todo = list(incident[sink])
        component = set()
        while todo:
            ref = todo.pop()
            if ref in component:
                continue
            tag, line = reaches[ref]
            if tag not in (409, 410, 608) or any(
                not (west < a < east and south < b < north) for a, b in line
            ):
                raise ValueError(f'Unreviewed reach near {sink}: {ref}')
            component.add(ref)
            for node in line[0], line[-1]:
                todo.extend(incident[node] - component)
        ends = {reaches[ref][1][-1] for ref in component} - outflow
        if ends != {sink} or len(component) != count or component & seen:
            raise ValueError(f'Changed drainage component at {sink}. Review source and imagery.')
        seen.update(component)
        for name, row in component:
            marked[name].append(row)
    return {k: sorted(marked[k]) for k in sorted(marked)}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', type=Path)
    args = cli.parse_args()
    result = rebuild()
    if args.check:
        if jread(args.check) != result:
            raise SystemExit('The recorded river ordinals do not match the reviewed components')
        print(len(TERMINALS), 'components,', sum(map(len, result.values())), 'reaches,', len(result), 'blocks')
    else:
        print(json.dumps(result, separators=(',', ':')))
