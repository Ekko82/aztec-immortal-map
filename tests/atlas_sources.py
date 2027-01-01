"""Offline navigation, sources and chapter links in the regional atlas."""
import json
import math
import os
import sys

from playwright.sync_api import sync_playwright
from guides import by_id, enter, figures, jump, places, visible
from reader_check import ROOT, WEB, check_view, open_map, progress, ready, serve, tap

terms = json.loads((ROOT / 'data/gazetteer.json').read_bytes())
linked = {t['name']: t for t in terms if t.get('mapGuide')}
regional = [f for f in figures if f.get('source')]
for t in linked.values():
    f = by_id[t['mapGuide']]
    assert f.get('source') and (not t.get('mapPart') or
        any(v[0] == t['mapPart'] for v in f['compareViews'])), t['name']

def check_shelf(p):
    assert enter(p, '剧情图集')['pane'] == 'figures'
    for area in ['加勒比海', '东北亚', '中美洲', '北太平洋', '全部']:
        tap(p, f'#drawer [data-atlaszone="{area}"]')
        rows = p.locator('#drawer [data-figure]:visible').evaluate_all('bs=>bs.map(b=>b.dataset.figure)')
        expected = {f['id'] for f in figures if area == '全部' or area ==
                    f.get('zone', '加勒比海' if f['id'] in ('landfall', 'cuba') else '中美洲')}
        assert set(rows) == expected and len(rows) == len(expected), (area, expected ^ set(rows))

def check_links(p):
    for q, name, guide, part in [
        ('狭湾部', '西湾部', 'carib-bays', 'feb'),
        ('山间新营', '帕姆斯谷口南面的山寨', 'red-pass', 'ridge'),
        ('北路小道', '北路小道', 'red-pass', 'paths'),
        ('西南部落', '西南特科斯部落', 'southwest-coast', 'peoples'),
        ('峡湾部', '峡湾部', 'carib-bays', 'ambush'),
        ('白丘大河', '白丘大河', 'gulf-rivers', 'white'),
        ('避风小岛', '避风小岛', 'ancestor-chain', 'haven'),
        ('哈尼大河', '哈尼大河', 'cuba-bahamas', 'middle'),
    ]:
        t = linked[name]
        p.locator('#search').fill(q)
        target = f'#drawer [data-figure="{guide}"][data-part="{part}"]'
        p.locator(target).first.wait_for()
        state = enter(p, q)
        assert state['states']['figure'] == t['id'], (q, state['states']['figure'], state['selection'])
        if not t.get('chapters'):
            assert '章次待核' in p.locator('#drawer').inner_text()
            assert not p.locator('#drawer .chapters').count()
        state = tap(p, target)['states']
        assert (state['figure'], state['compare']) == (guide, part), state
        assert p.locator('#drawer .guideRelated [data-figure="'+t['id']+'"]').count()
    for q, idx in [('神启树', 17), ('射鸦城', 324), ('狐丘城', 324)]:
        assert enter(p, q)['selection'] == places[idx]['t'], q
    for n, key in [(975, 'gulf-rivers'), (257, 'time-workshops'), (1742, 'zoque-coast'),
                   (378, 'red-pass'), (397, 'southwest-coast')]:
        target = f'#drawer .atlasChapter [data-figure="{key}"]'
        p.locator('#search').fill(f'第{n}章')
        p.locator(target).wait_for()
        state = enter(p, str(n))
        assert state['states']['figure'] == 'chapter-'+str(n), (n, state['pane'], state['states']['figure'])
        assert tap(p, target)['states']['figure'] == key

def check_ports(p):
    total = 0
    for key in ['coast-counts', 'north-counts']:
        jump(p, '#figure='+key)
        values = p.locator('#drawer .portTable tbody tr').evaluate_all(
            'rs=>rs.map(r=>[+r.querySelector("button").dataset.spot,...[...r.querySelectorAll("td")].map(x=>+x.textContent)])')
        assert values == by_id[key]['portCounts']['rows']
        total += sum(len(r)-1 for r in values)
        if key == 'north-counts':
            assert values[0] == [28, 700, 1600]
            assert tap(p, '#drawer .portTable [data-spot="28"]')['selection'] == '鲸港'
            assert tap(p, '#travel [data-do=previousPlace]')['states']['figure'] == key
    assert total == 28

def check_ring(p, i):
    # Tap the gold centre itself, independently of its clickable name.
    state = ready(p)
    cam = state['view']
    lon, lat = places[i]['co']
    unit = 256 * 2 ** cam['z'] / 360
    x = state['width']/2 + (lon-cam['x']) * unit
    y = state['height']/2 + (cam['y']-math.degrees(math.asinh(math.tan(math.radians(lat))))) * unit
    p.touchscreen.tap(x, y)
    p.wait_for_function("()=>!readAtlas().states.figure", timeout=3500)
    actual = ready(p)['states']['selected']
    assert actual == i, (i, actual, state['width'])
    back = tap(p, '#travel [data-do=previousPlace]')
    assert back['states']['figure'] == state['states']['figure']
    check_view(state, back)

def author_maps(p):
    # Reading the annotated plate leaves the interactive itinerary off.
    s = enter(p, '开原返程')
    assert s['states']['figure'] == 'kaiyuan-return' and progress(s) == (-1, -1, -1)
    assert {262, 872, 263, 896, 244, 243} <= {a[0] for a in s['labels']}
    check_ring(p, 872)
    check_ring(p, 263)
    assert p.locator('#drawer [data-landmark]').count() == 4
    before = tap(p, '#drawer [data-viewtheme="mouths"]')
    assert before['states']['compare'] == 'mouths'
    assert tap(p, '#drawer [data-landmark="usun"]')['pane'] == 'landmark'
    after = tap(p, '#drawer [data-do=geoBack]')
    assert after['states']['compare'] == 'mouths'
    check_view(before, after)
    assert progress(tap(p, '#drawer .guideTrip')) == (3, -1, -1)
    stops = [262, 872, 263, 896, 248, 264, 244, 243, 219]
    for n, i in enumerate(stops):
        s = jump(p, f'#route=4&stop={n+1}&edition=4')
        assert progress(s) == (3, n, i), (n, progress(s))
    assert progress(jump(p, '#route=4&stop=4&edition=3')) == (3, 5, 264)
    assert enter(p, '哈尔滨买马地')['selection'] == places[896]['t']
    assert enter(p, '祭江')['states']['figure'] == linked['三江口祭江']['id']
    assert progress(tap(p, '#drawer [data-visit="3,6"]')) == (3, 6, 244)
    s = jump(p, '#figure=maya-highlands')
    other = tap(p, '#drawer [data-viewtheme="other"]')
    check_view(s, other)
    for i, local, alternate in [(386, '白石之城', '萨库莱乌城'), (323, '旧苇城', '乌塔特兰城'),
                                 (573, '玉米城', '伊希姆切城')]:
        assert [a[1] for a in s['labels'] if a[0] == i] == [local]
        assert [a[1] for a in other['labels'] if a[0] == i] == [alternate]
    lake = tap(p, '#drawer [data-viewtheme="lake"]')
    check_ring(p, 195)
    x, y = next(a[2:4] for a in lake['labels'] if a[1] == '大水城')
    p.touchscreen.tap(x, y)
    p.wait_for_function('id=>readAtlas().states.figure===id', arg=linked['大水城']['id'])
    assert ready(p)['pane'] == 'figure'
    assert enter(p, '联盟远征军')['states']['figure'] == linked['联盟远征军']['id']
    s = tap(p, '#drawer [data-figure="zoque-coast"][data-part="army"]')
    assert s['states']['compare'] == 'army'
    assert progress(s) == (-1, -1, -1)

def check_regions(p):
    views = 0
    for f in regional:
        for v in f.get('compareViews', [['base']]):
            part = v[0]
            jump(p, '#figure='+f['id']+'&compare='+part)
            s = visible(p, {**f, 'points': v[3] if len(v) > 3 else f['points']})
            assert part == 'base' or s['states']['compare'] == part
            captions = {name for _, name in f.get('areaNames', {}).get(part, [])}
            if captions:
                labels = {a[1]: a[2:4] for a in s['labels'] if a[1] in captions}
                assert set(labels) == captions, (f['id'], part, captions - labels.keys())
                assert p.evaluate("pts=>pts.every(pt=>document.elementFromPoint(...pt)?.id==='ink')",
                                  list(labels.values())), (f['id'], part)
            assert f['source'] in p.locator('#drawer').text_content()
            assert not p.locator('#drawer a[href*="740823477"]').count()
            expected = {t['id'] for t in linked.values() if t['mapGuide'] == f['id'] and
                        (part == 'base' or not t.get('mapPart') or t['mapPart'] == part)}
            ids = p.locator('#drawer .guideRelated [data-figure]').evaluate_all('bs=>bs.map(b=>b.dataset.figure)')
            assert set(ids) == expected, (f['id'], part, expected ^ set(ids))
            views += 1
    return views

def run():
    lite = (ROOT/'dist/aztec-immortal-map-lite.html').as_uri()
    full = (ROOT/'dist/aztec-immortal-map.html').as_uri()
    with sync_playwright() as pw:
        for engine, w, h, url in [('chromium', 1320, 824, WEB), ('webkit', 390, 844, lite), ('webkit', 320, 568, full)]:
            br = pw.webkit.launch() if engine == 'webkit' else pw.chromium.launch(
                channel=os.getenv('CHANNEL') or None, args=['--disable-background-networking'])
            errors = []
            try:
                ctx = br.new_context(offline=True, has_touch=True, is_mobile=engine == 'webkit',
                                     reduced_motion='reduce', service_workers='block')
                ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else serve(r))
                ctx.set_default_timeout(8500)
                ctx.add_init_script('window.__atlasProbe=fn=>window.readAtlas=fn;')
                ctx.on('weberror', lambda e: errors.append(str(e.error)))
                p = open_map(ctx, url, w, h)
                author_maps(p)
                check_shelf(p)
                check_links(p)
                check_ports(p)
                n = 0 if '--quick' in sys.argv else check_regions(p)
                assert not errors, errors[:2]
                print(engine, w, 'author maps, shelf, terms, chapters, 12 ports and', n, 'regional views passed')
                p.close()
                ctx.close()
            finally:
                br.close()
            assert not br.is_connected()

if __name__ == '__main__':
    run()
