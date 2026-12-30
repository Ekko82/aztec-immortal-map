"""Extract verified lower reaches from the atlas's unpacked detail rivers.

python tools/downstream.py work/mobile data/downstream.json

Input: atlas river and coast tiles, both already at 1e-4 degrees. Only
explicitly reviewed chains are supported. The direction of an arbitrary
packed line is NOT a reliable indicator of river flow. See downstream.md.
Data: HydroSHEDS v2.0 RIV (North America), WorldCover and SWORD v17c
(Shanghai), CC BY 4.0. See SOURCES.md for geometry and shore credits.
"""
import argparse
import json
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from vectors import decode, SCALES


# Each entry fixes the untrimmed terminal vertex and the reviewed sequence
# of rows (zero based) in each detail tile. Never guess a branch by width.
JUNCTION = (-890799,171763)
SPECS = {
    'yesqueno': (
        '埃尔阿格里托西南 · 追踪止于此处', '从瓜基利余部东侧沿雨沟往北。墨西哥统计与地理研究所 2020 年的湿地调查记载，雨水流向埃尔阿格里托。河网模型到该洼地附近便与调查记载有出入，所以只追到西南侧的汇合点。这里没有可以一路通海的常流水道。',
        (-1022965,231657), {'-104_22_8':[126,118]},
        '', 'https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/702825197568.pdf#page=27'),
    'rio-usumacinta': (
        '弗龙特拉以北 · 格里哈尔瓦河口内侧', '沿乌苏马辛塔河北下，过峡谷后接纳圣佩德罗河，再经三汊口一带与格里哈尔瓦河汇合。末段止于现代河口内侧，湿地分汊与沙洲会移动。',
        (-926815,185731), {'-95_15_3':[152,151,193,192,191,248,249,250,142,137,121,124,122,120,118,119,34,31,30,28,17,15]},
        '', 'https://www.imta.gob.mx/potamologia/images/stories/pdf/RioscostaToledo-INE.pdf#page=29'),
    'rio-nahualate': (
        '太平洋沿岸', '河道穿过低地潮沟，沿图中干流追到最外侧的海岸交点。河口沙洲和水道会移动。',
        (-915364,140442), {'-92_14_8':[134,155,156,162,169,171,188,202],'-95_10_3':[10,11]},
        '', 'https://insivumeh.gob.gt/wp-content/uploads/2022/12/Estaciones_Hidrologicas_INSIVUMEH_2025.pdf#page=1'),
    'rio-madre-vieja': (
        '太平洋沿岸', '从帕图卢尔附近向西南下行。这条河与阿蒂特兰湖分属不同流域。',
        (-914343,140031), {'-92_14_8':[140,142,157,163,183,189,203]},
        '', 'https://portal.segeplan.gob.gt/segeplan/wp-content/uploads/2022/05/500_PDD_ESCUINTLA.pdf#page=73'),
    'rio-coyolate': (
        '太平洋沿岸', '沿马德雷别哈河以东的独立河道南下，在沿海平原转向西南。',
        (-913079,139522), {'-92_14_8':[153,184,191,197,200,208,213]},
        '', 'https://portal.segeplan.gob.gt/segeplan/wp-content/uploads/2022/05/500_PDD_ESCUINTLA.pdf#page=73'),
    'rio-achiguate': (
        '太平洋沿岸', '经埃斯昆特拉省南部的平原，追到河道与外侧海岸的交点。近岸水道随沙洲变化。',
        (-909088,139117), {'-92_14_8':[198,226],'-92_12_8':[12]},
        '', 'https://portal.segeplan.gob.gt/segeplan/wp-content/uploads/2022/05/500_PDD_ESCUINTLA.pdf#page=73'),
    'belize-river': (
        '加勒比海沿岸', '从两支流汇合后的干流出发，沿下游弯道到伯利兹城以北的河口。',
        (-882366,175343), {'-90_15_3':[43,40,42,41]},
        '', 'https://www.agm.gov.bz/uploads/laws/63bdc04dbefa6_Cap_09_Representation_of_the_People_Act.pdf#page=59'),
    'mopan-river': (
        '与马卡尔河的汇流口', '莫潘河是西支，在布兰奇茅斯与马卡尔河汇成伯利兹河。',
        (-890799,171763), {'-90_15_3':[48]},
        'belize-river', 'https://gpd.gov.bz/wp-content/uploads/2023/11/GSB30900SMIGEO-Geology-and-Carbonate-Hydrogeochemistry-of-the-Lower-Mopan-and-Macal-River-Valleys-Belize-Smith-Jennifer-R..pdf#page=74'),
    'macal-river': (
        '与莫潘河的汇流口', '马卡尔河是东支，经圣伊格纳西奥，在布兰奇茅斯与莫潘河汇成伯利兹河。',
        (-890799,171763), {'-90_16_8':[113,71]},
        'belize-river', 'https://gpd.gov.bz/wp-content/uploads/2023/11/GSB30900SMIGEO-Geology-and-Carbonate-Hydrogeochemistry-of-the-Lower-Mopan-and-Macal-River-Valleys-Belize-Smith-Jennifer-R..pdf#page=74'),
    'rio-hondo': (
        '切图马尔湾', '沿伯利兹与墨西哥交界的河道向海湾下行，止于图中主河口。',
        (-883188,184866), {'-90_15_3':[37,26,25,22,21]},
        '', 'https://siturq.gob.mx/inveratur'),
    'rio-san-pedro': (
        '乌苏马辛塔河汇流口', '由佩滕向西进入墨西哥，止于圣佩德罗河汇入乌苏马辛塔河的位置。',
        (-914262,177590), {'-95_15_3':[145,147,148,144,143,141,139,135,134,136,138]},
        '', 'https://sigagis.conagua.gob.mx/gas1/Edos_Acuiferos_18/chiapas/DR_0701.pdf#page=8'),
    'rio-coahuayana': (
        '太平洋沿岸', '标注在近海河段，离海岸很近。沿现有水道追到科利马与米却肯交界的河口。',
        (-1037375,186856), {'-105_15_3':[81]},
        '', 'https://admiweb.col.gob.mx/archivos_prensa/banco_img/file_5a184c7e9f19a_memoria_colima_OET_Estatal.pdf#page=75'),
    'rio-candelaria': (
        '特尔米诺斯潟湖水系', '坎佩切下游分布着相连的潟湖，追踪止于图中入潟湖的岸线。',
        (-912462,186092), {'-95_15_3':[48,47,45,44,43,37]},
        '', 'https://seproci.campeche.gob.mx/rio-candelaria/'),
    'new-river': (
        '科罗萨尔湾', '新河向北流入海湾，与邻近的翁多河各有河口。这里示意图上的出海位置。',
        (-883982,183679), {'-90_18_8':[176]},
        '', 'https://wimp.nms.gov.bz/WIMPv2.0/file_uploader/files/climate_change/Coasta_Zone_Report_June2008.pdf#page=16'),
}


def shoreline_cut(path, coast):
    """Find the last non-collinear intersection in the river mouth tile.

    Only the new end vertex is rounded. It lies on the final retained
    source segment, never on a new segment drawn toward a gazetteer point.
    """
    for i in range(len(path)-2, -1, -1):
        (x,y),(u,v) = path[i:i+2]
        x0,x1 = sorted((x,u))
        y0,y1 = sorted((y,v))
        best = None
        for ring in coast:
            for (a,b),(c,d) in zip(ring,ring[1:]):
                if min(a,c)>x1 or max(a,c)<x0 or min(b,d)>y1 or max(b,d)<y0:
                    continue
                den = (u-x)*(d-b) - (v-y)*(c-a)
                if not den:
                    continue
                t = Fraction((a-x)*(d-b) - (b-y)*(c-a),den)
                h = Fraction((a-x)*(v-y) - (b-y)*(u-x),den)
                if 0 <= t <= 1 and 0 <= h <= 1 and (best is None or t>best):
                    best = t
                    bank = a,b,c,d
        if best is not None:
            # Stay on the incoming side of the bank when rounding a cut.
            # Ordinary tie-to-even put the Achiguate endpoint in the sea.
            a,b,c,d = bank
            def side(px,py):
                return (px-a)*(d-b) - (py-b)*(c-a)
            px,py = x+(u-x)*best,y+(v-y)*best
            X,Y = px.__floor__(),py.__floor__()
            corners = [(X+i,Y+j) for i in (0,1) for j in (0,1)]
            incoming = (pt for pt in corners if side(*pt)*side(x,y)>=0)
            end = min(incoming,key=lambda pt: ((pt[0]-px)**2+(pt[1]-py)**2,abs(side(*pt))))
            return path[:i+1] + ([] if end==path[i] else [end])
    raise ValueError('No coastline intersection in the reviewed tile')


def shanghai_reaches(features, rows):
    """Split the reviewed, upstream-ordered Taihu line at the modern confluence."""
    marks = {a['id']: a for a in features}
    key, lower = 'wusong', 'huangpu-lower'
    def anchor(k):
        f = marks[k]
        return round(f['lon']*10000), round(f['lat']*10000)
    start, join = anchor(key), anchor(lower)
    line, = [row[::-1] for tag, row in rows if tag == 806 and
             row[0] == (1214994, 313656) and row[-1] == (1205795, 311638)]
    if line.count(start) != 1 or line.count(join) != 1 or line.index(start) >= line.index(join):
        raise ValueError('Expected the two label vertices in downstream order')
    mid = line.index(join)
    return {
        key: dict(end='黄浦江 · 今外白渡桥附近', into=lower, coords=line[line.index(start):mid+1],
                  breaks=[], source=marks[key]['source'], geometry='https://doi.org/10.5281/zenodo.7254221',
                  note='从苏州以东沿吴淞江进入上海。苏州河在外白渡桥附近注入黄浦江，接下来可以顺黄浦江到吴淞口。弘治年间另有分流，这里追踪的是现代水系。'),
        lower: dict(end='吴淞口 · 汇入长江', into='yangtze-mouth', coords=line[mid:],
                    breaks=[], source=marks[lower]['source'], geometry='https://doi.org/10.5281/zenodo.23870877',
                    note='从吴淞江与黄浦江交汇处顺流到吴淞口。最后一点接在底图的长江南岸，河口沙洲和江岸随时间移动。')
    }


def build(tiles, features):
    if SCALES['river'] != 10000 or SCALES['coast'] != 10000:
        raise ValueError('Unexpected coordinate grid')

    @lru_cache(maxsize=None)
    def lines(layer, tile):
        return list(decode((tiles/layer/(tile+'.bin')).read_bytes()))

    def follow(start, steps):
        points,turns = [],[]
        for tile,rows in steps.items():
            for row in rows:
                tag,p = lines('river',tile)[row]
                if tag >= 2000 or tag%200 >= 100:
                    raise ValueError('Historic or modern-only diversion')
                if not points:
                    if p.count(start)!=1:
                        raise ValueError('Missing or ambiguous label vertex')
                    points = p[p.index(start):]
                else:
                    if p[0]!=points[-1]:
                        raise ValueError('No shared endpoint at '+tile+' / '+str(row))
                    turns.append(len(points)-1)
                    points.extend(p[1:])
        return points,turns

    labels = {a['id']:(round(a['lon']*10000),round(a['lat']*10000)) for a in features}
    # Both tributaries end at the very same Branch Mouth vertex. This
    # separate proof of continuity to the Belize label is not drawn.
    link,_ = follow(JUNCTION,{'-90_15_3':[47,46,45,43]})
    if labels['belize-river'] not in link:
        raise ValueError('Belize trunk no longer connects to its label')

    output = {}
    for key,(end,note,terminal,steps,into,source) in SPECS.items():
        coords,turns = follow(labels[key],steps)
        if coords[-1]!=terminal:
            raise ValueError('Terminal check failed for '+key)
        if into:
            if coords[-1]!=JUNCTION or into!='belize-river':
                raise ValueError('Unverified receiving river')
        elif key=='rio-usumacinta':
            # This atlas coast includes the tidal channel far inland. The
            # final river vertex, in the lower estuary, precedes the open gulf.
            if (-914262,177590) not in coords or labels['rio-grijalva'] not in coords:
                raise ValueError('Missing Usumacinta confluence')
        elif key not in ('rio-san-pedro','yesqueno'):
            x,y = terminal
            tile = f'{x//50000*5}_{y//50000*5}'
            coast = [p for tag,p in lines('coast',tile) if tag==0]
            coords = shoreline_cut(coords,coast)
            turns = [i for i in turns if i<len(coords)-1]
        if len(coords)<2 or len(set(coords))!=len(coords):
            raise ValueError('Degenerate or repeated node in '+key)
        output[key] = dict(end=end,note=note,coords=coords,breaks=turns,source=source)
        if key=='yesqueno':
            output[key]['intermittent'] = True
        if into:
            output[key]['into'] = into
    output.update(shanghai_reaches(features,lines('river','120_30_3')))
    from amur_traces import amur_reaches
    output.update(amur_reaches(features,lines))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tiles',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--landmarks',type=Path,
                        default=Path(__file__).resolve().parents[1]/'data/landmarks.json')
    args = parser.parse_args()
    paths = build(args.tiles,json.loads(args.landmarks.read_bytes()))
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(paths,ensure_ascii=False,separators=(',',':'))+'\n',
                           encoding='utf8',newline='\n')
    print(len(paths),'rivers,',sum(len(p['coords']) for p in paths.values()),'vertices')


if __name__=='__main__':
    main()
