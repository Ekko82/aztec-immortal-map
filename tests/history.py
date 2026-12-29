"""Check citations, Ming grain transport and the city guides.

Run python tests/history.py --browser after tools/build.py. All requests for
the online build are fulfilled locally. The two portable files use file://.
"""
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json
import os
import re

ROOT = Path(__file__).resolve().parents[1]


def read(key):
    return json.loads((ROOT / 'data' / (key+'.json')).read_bytes())


sites = read('story')['P']
terms = {t['name']: t for t in read('gazetteer')}
history = read('history')
cards, sources = history['cards'], history['sources']
canal = terms['京杭大运河']
palace = terms['紫禁城']


def verify():
    possible = {str(p['index']) for p in sites} | {t['id'] for t in terms.values()}
    assert set(cards) <= possible
    assert all(str(p['index']) in cards for p in sites)
    assert set(sources) == {k for card in cards.values() for k in card['refs']}
    for k, (title, url) in sources.items():
        u = urlsplit(url)
        assert title and u.scheme == 'https' and u.hostname and not u.username, k
    for k, row in cards.items():
        assert row['where'].strip() and row['region'] and row['refs'], k
        assert len(row['refs']) == len(set(row['refs'])), k
        for reign, year, text, ref in row['events']:
            assert year and text and ref in row['refs'], (k, year, ref)
    for i, role in ((608, '京师'), (536, '留都'), (731, '朝廷驻地'), (732, '王城')):
        assert sites[i]['seat'] == role and sites[i]['kind'] == 'k'
    assert sites[478]['t'] == '满泾卫' and '满境卫' in sites[478]['aliases'].split()
    for k in ['239','478']:
        assert any(e[:2] == ['永乐十年','1412年'] for e in cards[k]['events'])
    assert sites[394]['t'] == '沈阳中卫'
    assert any('1657' in e[1] and '奉天' in e[2] for e in cards['394']['events'])
    for i in (262,393):
        assert {'1405年','1406年'} <= {e[1] for e in cards[str(i)]['events'] if '马市' in e[2]}
    assert terms['奉天殿']['site'] != terms['奉天门']['site']
    assert terms['南京龙江船厂']['site'] != terms['南京龙江宝船厂']['site']
    views = {k: ids for k, _, _, ids in palace['views']}
    assert len(set(views['gates'])) == 9 and 769 in views['gates']
    assert len(set(views['base'])) == 6 and '永定门' not in [sites[i]['t'] for i in views['axis']]
    for i in views['gates']:
        assert any(e[1] == '1449年' for e in cards[str(i)]['events'])
    for i in (501,505,544,549,684):
        assert sites[i]['periodLabel'] != sites[i]['t']
    assert sites[695]['co'] != sites[732]['co']
    assert sites[731]['co'] != sites[220]['co']
    assert sites[796]['sea'] and terms['内浦诸部']['anchors'] == [796]
    # Edges store their control points southbound. Only freight uses their
    # reverse. Do not treat contemporary Tonghui River as a viable last leg.
    water = read('huanghuai')
    keys = water['junctions']
    legs = [row for row in water['lines'] if row[0] in ('shared','canal','haul')]
    north = {path[-1]: (path[0], kind, path) for kind, _, _, path in legs}
    assert len(north) == len(legs)
    path = ['beiGuo']
    while path[-1] in north:
        end, kind, segments = north.pop(path[-1])
        assert (kind == 'haul') == (path[-1] == 'zhangjiawan')
        assert all(t in keys for t in segments if type(t) is str)
        path.append(end)
    assert not north
    assert path == ['beiGuo','wuxi','jingkou','guazhou','pu','qingkou','suqian','xuzhou',
                    'jining','linqing','zhijiao','zhangjiawan','chaoyang'], path
    assert keys['chaoyang'] == sites[769]['co']
    city = read('beijing')
    assert set(city['refs']) <= sources.keys()
    assert set(views['gates']) <= {i for i in city['wall'] if isinstance(i,int)}
    flow = dict(city['ways'])
    assert 821 in flow['玉河'] and 822 in flow['玉河']
    assert flow['玉河'][-1] == flow['南护城河入通惠河'][0]
    assert flow['南护城河入通惠河'][-1] == 768 and keys['datong'] == sites[768]['co']
    def inside(i, ring):
        x,y = sites[i]['co']
        return sum((a>y)!=(b>y) and x < u + (v-u)*(y-a)/(b-a)
                   for (u,a),(v,b) in zip(ring, ring[1:]+ring[:1])) % 2
    lakes = dict(city['lakes'])
    assert inside(820, lakes['积水潭一带']) and inside(825, lakes['西湖（瓮山泊）'])
    assert inside(823,lakes['太液池']) and inside(823,dict(city['islands'])['琼华岛'])
    kyoto,nanjing = read('city-water')
    for group in kyoto,nanjing:
        assert set(group['refs']) <= sources.keys()
    gates = {817,818,837,838,839,840,841,842,843,844}
    assert gates | {836} <= set(i for i in nanjing['wall'] if isinstance(i,int))
    perimeter = [sites[i]['co'] if isinstance(i,int) else i for i in nanjing['wall']]
    assert nanjing['axis'] == [839,536] and inside(536,perimeter)
    assert inside(846,perimeter) and all(not inside(i,perimeter) for i in (815,819,845))
    assert inside(845,nanjing['lake']) and any(inside(845,r) for r in nanjing['islands'])
    qin = {name: path for name,path,_ in nanjing['lines']}
    assert qin['溧水河'][-1] == qin['句容河'][-1] == qin['秦淮河'][0]
    assert qin['秦淮河'][-1] == qin['内秦淮河'][0] == qin['外秦淮河'][0]
    assert qin['内秦淮河'][-1] in qin['外秦淮河'] and 836 in qin['内秦淮河']
    assert read('guides')['routes'][4]['path'][0][0] == sites[220]['co']
    assert not terms['京师盔甲厂'].get('mapLabel')
    for i in (769,803,839,840):
        assert sites[sites[i]['twin']]['twin'] == i
    assert any(kind == 'shared' and 'xiapi' in pts for kind, _, _, pts in water['lines'])
    assert any(kind == 'tributary' and pts[-1] == 'xiapi' for kind, _, _, pts in water['lines'])
    assert any(kind == 'traceOld' and pts[0] == 'datong' and pts[-1] == 'zhangjiawan'
               for kind, _, _, pts in water['lines'])
    assert '1528' in str(cards[terms['通惠河']['id']]['events'])
    parts = canal['legs']
    assert len(parts) == 6 and parts[0]['points'][0] == 733 and parts[-1]['points'][-1] == 608
    assert all(a['points'][-1] == b['points'][0] for a,b in zip(parts,parts[1:]))
    print(len(sites),'markers,',len(cards),'cards,',sum(len(c['events']) for c in cards.values()),
          'source-linked dates,',len(legs),'connected freight sections')


def browser_tests():
    from playwright.sync_api import sync_playwright
    from reader_check import WEB, serve, ready, open_map, progress
    from guides import jump, enter
    from routes import validate_labels

    def exercise(p, mobile):
        def press(selector):
            el = p.locator(selector).first
            el.tap() if mobile else el.click()
            return ready(p)

        def query(q):
            p.locator('#search').fill(q)
            return ready(p)

        def guide(expected):
            s = ready(p)
            validate_labels(s)
            assert s['pane'] == 'figure'
            missing = set(expected) - {label[0] for label in s['labels']}
            assert not missing, (s['states']['compare'], missing)
            assert p.locator('#drawer').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
            return s

        query('奉天')
        rows = p.locator('#drawer .homonyms .item').all_inner_texts()
        assert len(rows) == 3 and all(any(t in r for r in rows) for t in ('沈阳中卫','奉天门','奉天殿'))
        assert enter(p,'满境卫')['selection'] == '满泾卫'
        press('#travel [data-chron="478"]')
        assert '永乐十年' in p.locator('#travel .chronicle').inner_text()
        assert '1412年' in p.locator('#travel .chronicle').inner_text()
        assert p.locator('#travel .sources[open]').count() == 0
        press('#travel .citeMark')
        assert p.locator('#travel .sources[open] li.cited a').get_attribute('href') == sources[cards['478']['events'][0][3]][1]
        for q in ('永乐十年','永乐10年','公元1412年','史料 1412'):
            query(q)
            assert p.locator('#drawer .chronList [data-spot="478"]').count(), q
        for q,i in [('满泾卫 永乐十年',478),('史料 1412 满境卫',478),
                    ('顺治14年 奉天',394),('洪熙元年 北京端门',806),
                    ('長享2年 室町殿',782),('応仁元年 百々橋',850),
                    ('史料 1458 三亚',696),('应永32年 四条室町',852)]:
            query(q)
            assert p.locator('#drawer .chronList [data-spot]').first.get_attribute('data-spot')==str(i),q
        query('1412')
        assert not p.locator('#drawer .chronList').count() and '1412' in p.locator('#drawer').inner_text()
        enter(p,'史料')
        zones = p.locator('#archiveZone option').all_text_contents()
        assert set(zones) == {c['region'] for c in cards.values()}
        for name in zones:
            p.locator('#archiveZone').select_option(label=name)
            assert p.locator('#drawer .chronList .item').count() == sum(c['region']==name for c in cards.values()), name
            assert p.locator('#drawer').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        p.locator('#archiveZone').select_option(label='日本与琉球')
        press('#drawer [data-spot="731"]')
        assert press('#travel [data-do=previousPlace]')['pane'] == 'records'
        assert p.locator('#archiveZone').input_value() == '日本与琉球'
        for i in (608,536,731,732,394,36,35,380,385,796,549):
            s = jump(p, '#place='+str(i+1))
            label = sites[i].get('periodLabel') or sites[i].get('label') or sites[i]['t']
            assert [i, label] in [l[:2] for l in s['labels']], (i,label)
            assert p.locator('#travel .hist').get_attribute('data-history') == str(i)
            assert p.locator('#travel .sources li a').count() == len(cards[str(i)]['refs'])
            assert not p.locator('#travel .placeCompare[open]').count()
            assert p.locator('#travel article').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        s = jump(p, '#place=550&era=modern')
        assert s['modern'] and [549,'札幌'] in [l[:2] for l in s['labels']]
        assert p.locator('#travel .placeCompare[open]').count() == 1
        jump(p, '#place=609&era=1495')
        press('#travel [data-figure="'+palace['id']+'"]')
        for part, _, _, ids in palace['views']:
            press(f'.guideHeader [data-viewtheme="{part}"]')
            assert guide(ids)['states']['compare'] == part
        assert press('.guideHeader [data-viewtheme="gates"]')['states']['compare'] == 'gates'
        key = palace['id']+':gates'
        press(f'#drawer [data-bookmark="{key}"]')
        assert p.locator(f'#drawer [data-bookmark="{key}"]').get_attribute('aria-pressed') == 'true'
        assert press('#drawer .figPlaces [data-spot="769"]')['selection'] == '朝阳门'
        assert press('#travel [data-do=previousPlace]')['states']['compare'] == 'gates'
        start = jump(p, '#route=28&stop=18')
        enter(p, '京杭大运河')
        assert p.locator('.canalSteps button').count() == 6
        guide(canal['anchors'])
        for leg in canal['legs']:
            part = leg['key']
            press(f'.guideHeader [data-viewtheme="{part}"]')
            s = guide(leg['points'])
            assert not s['modern'] and s['states']['compare'] == part
            assert s['states']['layers']['canal'] and s['states']['layers']['streams']
        press('#drawer .canalPoints [data-spot="765"]')
        assert press('#travel [data-do=previousPlace]')['states']['compare'] == 'jing'
        assert progress(press('#drawer [data-do=resume]')) == progress(start)
        assert enter(p,'沂河')['states']['compare'] == 'huangsi'
        assert enter(p,'京师水系')['states']['compare'] == 'water'
        assert enter(p,'金川门')['states']['compare'] == 'north'
        assert enter(p,'南京奉天殿')['states']['compare'] == 'avenue'
        assert enter(p,'室町小路')['states']['compare'] == 'duel'
        assert '一条戻桥' in p.locator('.streetGuide').inner_text()
        for city in ('室町时代的京都','南京城垣与秦淮河'):
            term = terms[city]
            enter(p,city)
            for key, _, _, ids in term['views']:
                press(f'.guideHeader [data-viewtheme="{key}"]')
                assert guide(ids)['states']['compare'] == key
        for i,expect in ((825,'西湖'),(820,'积水潭'),(845,'湖中岛屿')):
            jump(p,'#place='+str(i+1))
            press('#travel [data-do=probePlace]')
            assert expect in p.locator('#depthName').inner_text(), (i,p.locator('#depthBox').inner_text())
            p.keyboard.press('Escape')
            ready(p)

    with sync_playwright() as pw:
        for engine, device, url, width, height in (
            ('chromium','desktop', WEB, 1320,820),
            ('webkit','phone', (ROOT/'dist/aztec-immortal-map-lite.html').as_uri(), 390,844),
            ('chromium','desktop', (ROOT/'dist/aztec-immortal-map.html').as_uri(), 1220,750)
        ):
            mobile = device=='phone'
            launch = {} if mobile else dict(channel=os.getenv('CHANNEL') or None,
                                            args=['--disable-background-networking','--no-first-run'])
            b = getattr(pw,engine).launch(headless=True, **launch)
            try:
                c = b.new_context(offline=True, has_touch=mobile, is_mobile=mobile,
                                  service_workers='block', reduced_motion='reduce')
                if url==WEB:
                    c.route('**/*', serve)
                errors,external = [],[]
                c.on('weberror',lambda e: errors.append(str(e.error)))
                if url!=WEB:
                    c.on('request',lambda r: external.append(r.url) if r.url.startswith(('http:','https:')) else None)
                c.add_init_script('window.__atlasProbe=get=>{window.readAtlas=get}')
                c.set_default_timeout(8500)
                page = open_map(c,url,width,height)
                exercise(page,mobile)
                assert not errors and not external, (errors[:3],external[:3])
                print('PASS',engine,device,width,'web' if url==WEB else url.split('/')[-1])
            finally:
                for c in b.contexts:
                    c.close()
                b.close()
            assert not b.is_connected()


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--browser',action='store_true')
    verify()
    if args.parse_args().browser:
        browser_tests()
