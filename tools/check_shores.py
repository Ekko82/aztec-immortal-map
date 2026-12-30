"""Check pin positions against the reader's own land and water vectors.

Run python tools/check_shores.py [--table] [--json path] with NumPy and
Shapely 2 (GEOS >= 3.10). No browser, network or extra map data is needed.
Report unexpected water, stale exceptions and lost reference islands with
status 1. A near shore or a low-zoom difference is informational.
"""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import argparse
import json
import math
import numpy as np
import shapely as sh

from build import DATA, INDEX, assets, jread
from vectors import SCALES, decode

# Each permission is tied to the stable ID, spelling and expected surface.
# A port or a water-related name alone must not hide an incorrectly placed pin.
SEA = {
    29: ('西雅图大海湾', '普吉特湾北口的航行水域'),
    32: ('叶草部外海', '海上遭遇地点，未标村址'),
    177: ('红湖', '沿海潟湖，与外海相通'),
    178: ('大虾湖', '沿海潟湖，与外海相通'),
    184: ('纳帕河', '河流下游的感潮水面'),
    216: ('宗谷海峡', '北海道和桦太岛之间的航道'),
    218: ('桦太河口', '黑龙江汇入海湾的出口'),
    275: ('奥利诺科河口', '三角洲外缘的河口水面'),
    285: ('亚马逊河口', '马拉若岛东北外海'),
    293: ('诸圣湾', '湾内水域，未标萨尔瓦多城'),
    294: ('一月的河湾', '瓜纳巴拉湾的海面'),
    295: ('巴西南探折返点', '折返发生在沿海航线上'),
    352: ('刚果河口', '索约附近的河口'),
    399: ('猫鹰河口', '特科卢特拉河入海处'),
    400: ('红林河口', '托纳拉河入海处'),
    421: ('船队冲滩处', '青年岛西北岸外的冲滩方向，村落另标'),
    449: ('平沙河入海口', '科利帕河入海处'),
    453: ('土坯河入海口', '哈马帕河入海处'),
    454: ('隐蛇河入海口', '夸察夸尔科斯河入海处'),
    455: ('红河入海口', '多斯博卡斯附近入海处'),
    502: ('千岛大海湾', '威廉王子湾航行水域'),
    509: ('哈罗海峡', '加拿大与美国之间的海峡'),
    517: ('塔霍湾', '特茹河的河口湾'),
    524: ('安普夸河', '河流下游的河口湾'),
    553: ('格兰德河', '美墨边界的河口'),
    564: ('波通吉河', '纳塔尔附近的河口'),
    572: ('玉石湾', '大苏尔近岸海湾'),
    574: ('瓜达尔基维尔河口', '汇入大西洋的河口'),
    577: ('白令海峡', '亚洲和北美之间的海峡'),
    588: ('罗基尔河', '塞拉利昂沿海的河口水面'),
    605: ('阿拉斯加湾', '海湾北部的外海'),
    652: ('马六甲海峡', '海峡中段，港市另标'),
    653: ('夏拉利河', '格雷斯港上游的河口水面'),
    796: ('内浦湾', '渡岛半岛以东的海湾，参照点不代表沿岸村址'),
    882: ('莫罗湾泻湖', '以莫罗湾国家河口项目的研究区指示相通的湾内水域，黑蛇港仅以此作方位参照'),
}
CUBA_BAYS = {
    273: ('大水湾', '尼佩湾内的交战水域，铁湾镇另标'),
    528: ('小水湾', '贝恩斯湾内水面，狭口通向外海'),
}
# These seven of the original forty sea hits must now stay on land.
RESTORED = {
    511: ('图雷德金矿', '道格拉斯岛矿址，核对局部岸线'),
    515: ('埃尔米纳堡', '海边城堡，核对局部岸线'),
    521: ('好望角', '以岬角标牌附近陆地辨位'),
    525: ('安诺本岛', '岛内中心，未标泊船位置'),
    568: ('满剌加', '港市城区，海峡另标'),
    632: ('汤加', '借汤加塔布岛指示群岛方位'),
    651: ('维尔京群岛', '借托尔托拉岛指示群岛方位'),
    858: ('旅顺口关', '按详图岸线核对旅顺口的陆上参照地，关址待考'),
}
LAKES = {
    163: ('帕茨夸罗湖', '普雷佩查湖区的湖面'),
    164: ('奎采奥湖', '湖面随季节变化'),
    165: ('查帕拉湖', '勒曼河下游的湖面'),
    171: ('特斯科科湖', '墨西哥盆地古湖，今湖岸已变'),
    172: ('松潘戈湖', '墨西哥盆地北部湖面'),
    173: ('哈尔托坎湖', '墨西哥盆地古湖，今湖岸已变'),
    174: ('索奇米尔科湖', '墨西哥盆地南部湖面'),
    175: ('查尔科湖', '墨西哥盆地古湖，今湖岸已变'),
    180: ('华盛顿湖', '西雅图东部湖面'),
    186: ('太浩湖', '内华达山脉湖面'),
    187: ('大盐湖（犹他）', '犹他州内流湖'),
    188: ('苏必利尔湖', '北美五大湖湖面'),
    189: ('密歇根湖', '北美五大湖湖面'),
    190: ('休伦湖', '北美五大湖湖面'),
    191: ('伊利湖', '北美五大湖湖面'),
    192: ('安大略湖', '北美五大湖湖面'),
    193: ('的的喀喀湖', '安第斯高原湖面'),
    194: ('尼加拉瓜湖', '尼加拉瓜湖面'),
    195: ('阿蒂特兰湖', '危地马拉高原湖面'),
    196: ('伊察湖', '佩滕湖区的湖面'),
    221: ('琵琶湖', '滋贺县湖面'),
    351: ('祭湖', '卡特马科湖面'),
    671: ('青海子', '大兴凯湖主湖面，非湖岸营地'),
    363: ('锡拉温湖', '米却肯州湖面'),
}
# Present-day comparison, independent of the historical map.
MODERN_ONLY = {
    13: ('南方造船司', '后世英菲耶尼略水库淹没范围'),
    92: ('渊河口村', '后世英菲耶尼略水库淹没范围'),
    166: ('尤里里亚湖', '现代水面受引水工程影响'),
    176: ('战士湖', '今比森特·格雷罗水库'),
    179: ('盐湖', '湖面随水位变动'),
    391: ('大盐海', '现代索尔顿海水面'),
}
ANCIENT_ONLY = {171, 173, 175}
SURFACE = {'sea': '海', 'lake': '内水', 'land': '陆'}

def segments(xy, cuts):
    # The 5-degree block edges and the 180-degree meridian close rings.
    # They are not shorelines and must not affect clearance.
    ix = np.flatnonzero(cuts)
    return [sh.LineString(xy[a+1:b+1])
            for a, b in zip([-1, *ix], [*ix, len(xy)-1]) if b > a+1]


def rounded(xy, cuts, limit):
    """Trace src/geo.js bankCurve in north-positive Web Mercator.

    Use twelve chords per quadratic. At the largest limit, the error
    is below 0.53 m, substantially smaller than one encoded coast unit.
    """
    a, b = xy[:-1], xy[1:]
    v, u = a-b, np.roll(b, -1, axis=0)-b
    m, n = np.hypot(*v.T), np.hypot(*u.T)
    d = np.minimum(.42*np.minimum(m, n), limit)
    turn = np.abs(v[:, 0]*u[:, 1]-v[:, 1]*u[:, 0])
    ok = (d > 0) & (turn >= m*n*.035) & ~cuts & ~np.roll(cuts, -1)
    steps = 12
    lengths = 1 + steps*ok.astype(np.int64)
    end = np.cumsum(lengths)
    out = np.empty((int(end[-1])+2, 2))
    split = np.zeros(len(out)-1, bool)
    out[0] = out[-1] = (xy[0]+xy[1])/2
    out[end] = b
    split[end-lengths] = cuts
    split[-1] = cuts[0]
    before = v[ok]*(d[ok]/m[ok])[:, None]
    after = u[ok]*(d[ok]/n[ok])[:, None]
    for k in range(steps+1):
        t = k/steps
        out[end[ok]-steps+k] = b[ok]+before*(1-t)**2+after*t*t
    return sh.Polygon(out), segments(out, split)


class Layer:
    def __init__(self, name):
        self.name = name
        self.limit = .00135 if name == 'coast' else 0 if name in ('world', 3) else .00021
        self.raw, self.polys, self.lines, self.parent = [], [], [], []

    def add(self, kind, coords):
        a = np.asarray(coords, dtype=np.int64)
        if len(a) < 4 or not np.array_equal(a[0], a[-1]):
            raise ValueError(f'Open {kind} ring')
        scale = SCALES[kind]
        same = a[:-1] == a[1:]
        if kind == 'coast':
            cuts = (same & (a[:-1] % (5*scale) == 0)).any(axis=1)
        elif kind == 'world':
            cuts = same[:, 0] & (np.abs(a[:-1, 0]) == 180*scale)
        else:
            cuts = np.zeros(len(a)-1, bool)
        xy = a / scale
        xy[:, 1] = np.degrees(np.arcsinh(np.tan(np.radians(xy[:, 1]))))
        for line in segments(xy, cuts):
            if line.length:
                self.lines.append(line)
                self.parent.append(len(self.raw))
        self.raw.append((xy, cuts))
        self.polys.append(sh.Polygon(xy))

    def prepare(self):
        self.rings = sh.STRtree(self.polys)
        self.edges = sh.STRtree(self.lines)

    @lru_cache(maxsize=18)
    def curve(self, i):
        return rounded(*self.raw[i], self.limit)

    def contains(self, point, fine=False):
        # All rings in the same layer have even-odd fill, including holes.
        inside = False
        for i in self.rings.query(point):
            ring = self.curve(i)[0] if fine else self.polys[i]
            if ring.intersects(point):
                if ring.touches(point):
                    return True
                inside = not inside
        return inside

    def sample(self, p):
        # Check the opposite copy when close to the date line.
        copies = [p]
        if abs(p.x) > 120:
            copies.append(sh.Point(p.x-math.copysign(360, p.x), p.y))
        dist, q = min(((z.distance(self.lines[self.edges.nearest(z)]), z)
                       for z in copies), key=lambda a: a[0])
        raw = self.contains(p)
        # Quadratic rounding deviates at most limit/2 from a vertex.
        hit = self.contains(p, True) if dist <= self.limit*.51 and self.limit else raw
        if self.limit:
            close = self.edges.query(q, predicate='dwithin', distance=dist+self.limit+1e-11)
            dist = min(q.distance(line) for i in {self.parent[j] for j in close}
                       for line in self.curve(i)[1])
        return hit, raw, dist


def layers():
    data = {k: Layer(k) for k in ('world', 'coast', 0, 1, 2, 3, 4)}
    index = {a: v for a, v in jread(INDEX).items()
             if a.split('-')[0] in ('coast', 'world', 'water')}
    for key, blob in assets(index):
        kind = key.split('_')[0]
        for tag, coords in decode(blob):
            data[tag if kind == 'water' else kind].add(kind, coords)
    for layer in data.values():
        layer.prepare()
    return data


def classify(data, pin):
    x, y = pin['co']
    point = sh.Point(x, math.degrees(math.asinh(math.tan(math.radians(y)))))
    hits = {k: layer.sample(point) for k, layer in data.items()}

    def surface(coast='coast', tags=(0, 1, 3), col=0):
        if not hits[coast][col]:
            return 'sea'
        return 'lake' if any(hits[t][col] for t in tags) else 'land'

    angle = min(hits[k][2] for k in ('coast', 0, 1, 3))
    # Local scale only for near-shore clearance, not for navigation.
    metres = angle*111195*math.cos(math.radians(y))
    z = max(5.27, pin.get('target', 10))
    return dict(base=surface(), straight=surface(col=1), modern=surface(tags=(0, 2, 4)),
                overview=surface(coast='world'), near100=metres <= 100,
                clearance_m=round(metres, 1) if metres <= 1000 else None,
                target_px=round(angle*256*2**z/360, 2))

def check(i, pin, result):
    review = SEA | CUBA_BAYS | RESTORED | LAKES | MODERN_ONLY
    expected = 'sea' if i in SEA or i in CUBA_BAYS else 'lake' if i in LAKES else 'land'
    now = 'lake' if i in MODERN_ONLY else 'land' if i in ANCIENT_ONLY else expected
    issues = []
    if i in review and review[i][0] != pin['t']:
        issues.append('编号与核查记录的名称不符')
    if result['overview'] != expected:
        issues.append('概览图应为'+SURFACE[expected])
    if result['base'] != expected:
        issues.append('历史图应为'+SURFACE[expected] if i in review else '新增落水地点，需核查')
    if result['modern'] != now and result['modern'] != result['base']:
        issues.append('现代图应为'+SURFACE[now])
    if now != expected and result['modern'] == result['base'] == expected:
        issues.append('历史图与现代图差异消失')
    return issues


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--json', type=Path, help='write all classified pins as UTF-8 JSON')
    p.add_argument('--table', action='store_true', help='print explanations for reviewed pins')
    args = p.parse_args()
    pins = jread(DATA/'story.json')['P']
    data = layers()
    groups = {'海岸与航道': SEA | RESTORED, '古巴海湾': CUBA_BAYS, '历史图内水': LAKES, '仅现代图内水': MODERN_ONLY}
    review = SEA | CUBA_BAYS | RESTORED | LAKES | MODERN_ONLY
    rows, issues = [], []
    for i, pin in enumerate(pins):
        result = classify(data, pin)
        warnings = check(i, pin, result)
        if pin.get('index', i) != i:
            warnings.append('地点编号与数组位置不符')
        row = dict(id=i, name=pin['t'], co=pin['co'], **result,
                   reason=review[i][1] if i in review else '', warnings=warnings)
        rows.append(row)
        issues.extend(f"P{i} {pin['t']} {w}" for w in warnings)
    for i, (name, _) in review.items():
        if i >= len(rows):
            issues.append(f'P{i} {name} 缺失')
    counts = {k: dict(Counter(r[k] for r in rows)) for k in ('base', 'modern', 'overview')}
    near = [r['id'] for r in rows if r['near100']]
    rounded_changes = [r['id'] for r in rows if r['straight'] != r['base']]
    if args.json:
        report = dict(total=len(rows), counts=counts, near100=near,
                      rounded_changes=rounded_changes, issues=issues, pins=rows)
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(f"共 {len(rows)} 处，近岸 100 米内 {len(near)} 处，岸线圆角改变分类 {len(rounded_changes)} 处。")
    for k, name in [('base', '历史图'), ('modern', '现代图'), ('overview', '概览图')]:
        print(name, '  '.join(f'{v} {counts[k].get(a, 0)}' for a, v in SURFACE.items()))
    if args.table:
        for title, group in groups.items():
            print(f'\n{title}（{len(group)} 条）')
            print('编号\t名称\t历史图\t现代图\t核对依据')
            for i, (_, note) in sorted(group.items()):
                if i < len(rows):
                    r = rows[i]
                    print(f"P{i}\t{r['name']}\t{SURFACE[r['base']]}\t{SURFACE[r['modern']]}\t{note}")
    for message in issues:
        print('需核对', message)
    print(f'待核对 {len(issues)} 条。')
    return 1 if issues else 0


if __name__ == '__main__':
    raise SystemExit(main())
