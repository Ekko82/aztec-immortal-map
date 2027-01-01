"""Rebuild selected American surfaces from the registered terrain-detail inputs.

Run in the project root. Only the selected TINs are written. No downloads,
existing binary packs, story data, or private preparation files are needed.
"""
import argparse
import json
from math import floor
from pathlib import Path
import sys


AREAS = {
    'valley': '墨西哥谷地北湖至特奥蒂瓦坎',
    'patz': '帕茨夸罗湖南岸及锡拉温湖',
    'river': '河口县北岸至尤里里亚',
    'otopan': '奥托潘山城及其南面通道',
    'fort': '锡塔夸罗山堡群和东山口',
    'toluca': '勒曼河源头及希洛特佩克山路',
    'volcano': '烟峰神山及北麓',
    'purple': '紫草城至南方造船司及阿托亚克湖',
    'iron': '黑岩山铁矿和鳟鱼镇',
    'olive': '橄榄村和两湖间谷地',
    'cuba': '古巴东部马亚里及科巴矿区',
    'central': '古巴中部山地与海岸',
    'maya': '玛雅潘、乌斯马尔及邻近丘陵',
    'highland': '基切高地及玉米城周边',
    'copan': '科潘谷地及山脊',
    'gateway': '五山城及羽蛇古城西侧山路',
    'coast': '图图特佩克城及海岸山坡',
    'soconusco': '索克海岸及南部山口',
    'tehuantepec': '地峡山口与索克海岸',
    'motagua': '玉石大河与玛雅诸邦',
    'maya-slopes': '高地玛雅西南坡与大石前城',
}


ROUTE_AREAS = {
    '刀路城与高山城',
    '塔尔萨斯军镇与山间粮道',
    '峡金城至刺梨城及北征山路',
    '水獭城、海滨十城与东海出航地',
    '米斯特克山口至瓦哈卡南征沿线',
    '红狐谷地及吉奥瓦营寨',
    '西南远征与草林镇沿海',
}


REFERENCE_AREAS = {
    '基里瓜遗址一带', '托尼那遗址一带', '兰比蒂耶科遗址一带', '穆伊斯卡制盐区一带',
    '佛罗里达南部湿地一带', '格兰德河新墨西哥段一带', '南部高平原一带', '哥伦比亚湖一带',
    '莫罗湾泻湖一带', '切纳河一带', '巴拿马地峡中段一带', '奇穆王都昌昌一带',
    '巴拉那河中游一带', '潘帕斯低地草原一带', '智利北部梅希约内斯海岸一带',
}


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    path.write_bytes((json.dumps(obj, ensure_ascii=False, separators=(',', ':'))+'\n').encode())


def sheet(x, y):
    return f'{"S" if y<0 else "N"}{abs(y):02d}W{-x:03d}'


def select(spec, labels, selection=None, routes=False, references=False):
    entries = {tuple(p[:3]): p for p in spec['patches']}
    if selection:
        # Optional registration delta for pre-upgrade checkouts.
        more = read(selection)
        for section in ('inputs', 'legacyRims'):
            for k, v in more[section].items():
                if spec.setdefault(section, {}).setdefault(k, v) != v:
                    raise ValueError(f'Conflicting {section} entry for {k}')
        for p in more['patches']:
            if entries.setdefault(tuple(p[:3]), p) != p:
                raise ValueError(f'Conflicting surface for {p[:3]}')
    regions = REFERENCE_AREAS if references else ROUTE_AREAS if routes else {AREAS[k] for k in labels}
    result = [p for p in entries.values() if p[4] in regions]
    missing = regions.difference(p[4] for p in result)
    if missing:
        raise ValueError('Missing registrations: '+', '.join(sorted(missing)))
    if routes:
        # The new coastal DSM also supplies one existing forest corner.
        result.append(entries[-103, 19, .25])
    return result


def inputs(spec, entries):
    dem, cover = set(), set()
    for x, y, s, res, region in entries:
        if spec['inputs'][sheet(floor(x),floor(y))] != res or s == .125 and res != 30:
            raise ValueError(f'Inconsistent elevation input at {x},{y} in {region}')
        # Include only registered neighbours touched by the half-sample halo.
        margin = s / 512
        for a in {floor(x-margin), floor(x+s+margin)}:
            for b in {floor(y-margin), floor(y+s+margin)}:
                key = sheet(a, b)
                if key not in spec['inputs']:
                    continue
                dem.add(f"{key}-{spec['inputs'][key]}.tif")
                if (-105 <= a < -96 and 18 <= b < 21) or (-93 <= a < -90 and 12 <= b < 15):
                    cover.add(sheet(a//3*3, b//3*3)+'.tif')
    return dict(tiles=len(entries), dem=sorted(dem), cover=sorted(cover), west='GLCNMO 2013 NW')


def build(args, spec, entries):
    sys.path.insert(0, str(args.root/'tools'))
    import terrain_detail as td
    if args.compact:
        from repack_surfaces import pack
        from mesh_stream import unpack
    td.SPEC = spec
    if not args.cache:
        args.cache = args.output/'cover-cache'
    if not args.cache.is_dir():
        args.cache.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    src = td.Sources(args)
    rows, replace = [], []
    for x, y, s, res, label in entries:
        alt, forest, classes = src.patch(x, y, s)
        blob, meta = td.surface(alt, forest, classes, x, y, s)
        if args.compact:
            candidate = pack(blob, meta[6])
            if unpack(candidate) != unpack(blob):
                raise ValueError(f'Surface changed during compression at {x},{y}')
            blob = candidate
            meta[-1] = len(blob)
        key = f'{x:g}_{y:g}_{s:g}'
        (args.output/(key+'.bin')).write_bytes(blob)
        if (x, y, s) == ((-103, 19, .25) if args.routes else (-80, 21.5, .5)):
            replace.append('mesh_'+key)
        rows.append(meta)
    write(args.output/'index.json', rows)
    write(args.output/'replace.json', replace)
    print(len(rows), 'tiles,', sum(r[6] for r in rows), 'vertices,', sum(r[7] for r in rows), 'bytes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    subset = parser.add_mutually_exclusive_group()
    subset.add_argument('--areas', choices=AREAS, nargs='+', default=list(AREAS))
    subset.add_argument('--routes', action='store_true', help='Rebuild the Mexican route additions')
    subset.add_argument('--references', action='store_true', help='Rebuild the 15 American reference insets')
    parser.add_argument('--selection', type=Path, help='Optional pre-upgrade registration delta')
    parser.add_argument('--list-inputs', action='store_true', help='List source filenames and exit')
    parser.add_argument('--compact', action='store_true', help='Use tools/repack_surfaces.py on each tile')
    for arg in ('dem', 'extra', 'cover', 'west', 'cache', 'output'):
        parser.add_argument('--'+arg, type=Path)
    args = parser.parse_args()
    spec = read(args.root/'data/terrain-detail.json')
    entries = select(spec, args.areas, args.selection, args.routes, args.references)
    required = inputs(spec, entries)
    if args.list_inputs:
        print(json.dumps(required, ensure_ascii=False, indent=2))
        return
    if not args.dem or not args.output or not args.west or required['cover'] and not args.cover:
        parser.error('Provide --dem, --west, --output and --cover if listed by --list-inputs')
    build(args, spec, entries)


if __name__ == '__main__':
    main()
