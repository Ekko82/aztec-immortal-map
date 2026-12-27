"""Remove duplicate water rings from the v1.0.0 water layer.

Run on a copy made with build.py --unpack-to work/tiles. The input from
release 1.0 must have its original ring sequence. Do not remove all nested
polygons: reversed rings are islands. The reader uses even-odd fill for
both rendering and hit testing.
"""
import json
from pathlib import Path
import argparse

import shapely as sh

from rivers import pack, read_vectors, SCALE

DATA = Path(__file__).resolve().parents[1] / 'data'
# v1.0 vector row numbers. Each pair is (redundant shape, retained shape).
# Main outlines include Whitefish Bay, Saginaw Bay, North Channel and
# Georgian Bay. The modern Solís reservoir also has a newer, denser outline.
BAYS = [(492, 451), (494, 476), (495, 476), (498, 476)]
ISLANDS = [(493, 464), (496, 488), (497, 489), (499, 477), (500, 481)]
SOLIS = [(407, 1271)]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('tiles', type=Path)
    base = cli.parse_args().tiles
    path = base / 'water' / '0_0.bin'
    rows = list(read_vectors(base, 'water', (0, 0)))
    if len(rows) != 1459 or sum(len(x) for _, x in rows) != 99877:
        cli.error('Use the unpacked water layer from v1.0.0 only')
    remove = set()
    for pairs, kind, island, coverage in [(BAYS, 0, False, .998), (ISLANDS, 0, True, .96),
                                          (SOLIS, 2, False, .83)]:
        for i, j in pairs:
            a, b = (sh.Polygon(rows[n][1]) for n in (i, j))
            if (rows[i][0] != kind or rows[j][0] != kind or
                    a.exterior.is_ccw != island or b.exterior.is_ccw != island or
                    a.intersection(b).area / a.area < coverage):
                raise ValueError(f'Check source ring {i}, reference {j}')
            remove.add(i)
    keep = [r for i, r in enumerate(rows) if i not in remove]
    data, count, _ = pack(keep, SCALE['water'])
    path.write_bytes(data)
    index = DATA / 'mobile/water/index.json'
    index.write_text(json.dumps([[0, 0, len(data), count]], separators=(',', ':')), encoding='utf8')
    print(f'{len(remove)} redundant rings removed, {len(keep)} rings and {count} vertices kept')


if __name__ == '__main__':
    main()
