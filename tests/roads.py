"""Check the three road views, chapter links and lake comparisons in the reader."""
import json
import os

from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, serve, ready, open_map, tap, copy_link, progress, check_view
from guides import jump, enter, visible, figures, roads
from routes import validate_labels

later = json.loads((ROOT / 'data/kingdom-roads.json').read_bytes())
traces = json.loads((ROOT / 'data/kingdom-paths.json').read_bytes())
base = figures[0]
network, apa = [{**base, 'points': v[3]} for v in base['compareViews'][1:]]
assert len(later) == len(traces) == 10 and {r['id'] for r in later} == set(traces)
assert {r['id'] for r in later if r.get('historical')} == {'port'}
assert all(r['surface'] == [[3, 5], [2]] for r in later[:3])
assert later[4]['surface'] == [[0]]
assert [g[0] for g in later[5]['surface']] == [2, 1, 2]
assert len(roads) == 4

def tab(p, name):
    return tap(p, '#drawer [data-viewtheme="' + name + '"]')

def check_roads(p):
    assert enter(p, '多级道路')['states']['compare'] == 'network'
    s = visible(p, network)
    assert p.locator('.roadList [data-road]').count() == len(later)
    assert not any(t[1].endswith(' 里') for t in s['labels'])
    for i, r in enumerate(later, len(roads)):
        s = tap(p, '#drawer [data-road="%d"]' % i)
        validate_labels(s)
        assert s['states']['road'] == i and s['states']['compare'] == 'network'
        assert p.locator('.roadNote strong').inner_text() == r['name']
        assert p.locator('.roadNote p').inner_text() == r['note']
        assert p.locator('.roadNote .chapterRef').all_text_contents() == r['chapter'].split('、')
        assert p.locator('.roadNote .chapters svg').bounding_box()['width'] <= 18
        assert p.locator('#drawer').evaluate('e => e.scrollWidth <= e.clientWidth + 1')
        if r['id'] == 'north':
            assert sorted(t[1] for t in s['labels'] if '级' in t[1]) == ['一级土路', '二级', '二级']
    tap(p, '#drawer [data-fitfig]')
    assert not p.locator('.roadNote').count()
    visible(p, network)
    tab(p, 'base')
    visible(p, base)
    assert p.locator('.roadList [data-road]').count() == 4
    tab(p, 'apa')
    s = visible(p, apa)
    assert p.locator('.roadList [data-road]').count() == 3
    for i, r in enumerate(later[:3], len(roads)):
        x, y = next(t[2:4] for t in s['labels'] if t[1] == '往'+r['toward'])
        p.touchscreen.tap(x, y)
        p.locator('.roadNote').wait_for()
        state = ready(p)['states']
        assert state['road'] == i and state['compare'] == 'network', state
        tab(p, 'apa')
        s = visible(p, apa)
    return copy_link(p)

def chapters(p):
    for n, road in [(667, None), (762, 1), (767, 13), (901, 9), (905, 9), (912, 9),
                    (1225, None), (1226, 7), (1227, 7), (1282, 10), (1285, 12)]:
        jump(p, '#chapter=' + str(n))
        s = tap(p, '#drawer .inset [data-figure=roads]')['states']
        assert s['figure'] == 'roads' and s.get('road') == road, (n, s)
        assert s['compare'] == ('base' if n <= 762 else 'apa' if n == 1225 else 'network')
    s = tap(p, '.roadNote [data-chapter="1285"]')
    assert s['pane'] == 'search' and p.locator('#drawer .inset [data-focusroad=post]').count()
    assert enter(p, '三级石道')['states']['compare'] == 'apa'
    assert enter(p, '驿站')['states']['road'] == 9
    jump(p, '#place=39')
    assert tap(p, '#travel [data-part=apa]')['states']['compare'] == 'apa'

def layers_and_progress(ctx, p, w, h):
    start = jump(p, '#view=-102.35,19.09,11.6&county=1')
    tap(p, '#layers')
    tap(p, '#drawer [data-switch=grades]')
    on = tap(p, '#drawer [data-do=close]')
    assert on['states']['layers']['grades'] and not on['states']['layers']['county']
    check_view(start, on)
    url = copy_link(p)
    assert 'grades=1' in url and 'county=1' not in url
    q = open_map(ctx, url, w, h)
    assert ready(q)['states']['layers']['grades']
    tap(q, '#layers')
    tap(q, '#drawer [data-switch=grades]')
    off = tap(q, '#drawer [data-do=close]')
    assert not off['states']['layers']['grades']
    check_view(on, off)
    q.close()
    focus = jump(p, '#route=28&stop=35&figure=roads&compare=network&road=10')
    assert progress(focus) == (27, 34, -1) and focus['states']['road'] == 9
    url = copy_link(p)
    assert 'compare=network' in url and 'road=10' in url
    q = open_map(ctx, url, w, h)
    check_view(focus, ready(q))
    assert ready(q)['states']['road'] == 9
    assert progress(tap(q, '#drawer [data-spot="35"]')) == (27, 34, 35)
    back = tap(q, '#travel [data-do=previousPlace]')
    assert back['states']['road'] == 9
    check_view(focus, back)
    assert progress(tap(q, '#drawer [data-do=resume]')) == (27, 34, 133)  # Water Otter, stop 35
    q.close()

def lakes(ctx, p, w, h):
    story = jump(p, '#place=164&lake=story')
    assert not story['modern']
    button = '#travel [data-do=valleyWater]'
    now = tap(p, button)
    assert now['modern']
    check_view(story, now)
    url = copy_link(p)
    assert 'lake=modern' in url and 'place=164' in url
    q = open_map(ctx, url, w, h)
    assert ready(q)['modern']
    check_view(now, ready(q))
    assert not tap(q, button)['modern']
    q.close()
    jump(p, '#figure=roads&compare=network&era=modern')
    assert p.locator('.roadList [data-road]').count() == 9
    assert not p.locator('.roadList [data-road="13"]').count()
    s = tap(p, '.roadEra [data-focusroad=port]')
    assert not s['modern'] and s['states']['road'] == 13
    for lon, lat, era in [(-101.65812, 19.54535, 'modern'), (-101.06851, 19.94764, 'modern'),
                          (-100.99688, 19.92546, '1495')]:
        jump(p, f'#view={lon},{lat},15.2&era={era}')
        def reading():
            return p.evaluate('co => readAtlas([co]).readings[0][0]', [lon, lat])
        assert reading() == '这里是陆地'
        for expected in ['河道', '这里是陆地']:
            tap(p, '#layers')
            tap(p, '#drawer [data-switch=waters]')
            tap(p, '#drawer [data-do=close]')
            assert reading().startswith(expected), reading()
    assert jump(p, '#place=165&lake=modern')['modern']
    assert not jump(p, '#area=capital')['modern']
    for place, title in [(164, '帕茨夸罗湖'), (165, '奎采奥湖'), (166, '查帕拉湖'),
                         (167, '尤里里亚湖'), (168, '英菲耶尼略水库')]:
        s = jump(p, f'#place={place}&lake=story')
        if place != 166:
            now = tap(p, button)
            assert now['modern']
            check_view(s, now)
        assert '深浅' in p.locator('#travel [data-do=probePlace]').inner_text()
        depth = tap(p, '#travel [data-do=probePlace]')
        assert depth['soundings'] and p.locator('#depthName').inner_text().startswith(title)
        assert '仅限湖内比较' in p.locator('#depthNote').inner_text()
        assert not p.locator('#depthMark').evaluate('''e => {
            const {top, left, right, bottom} = e.getBoundingClientRect()
            return readAtlas().labels.some(t => {
                const [x, y, u, v] = t[4]
                return x < right && u > left && y < bottom && v > top
            })
        }''')

def run():
    with sync_playwright() as pw:
        for engine, w, h in [(pw.chromium, 1320, 815), (pw.webkit, 390, 844)]:
            mobile = engine == pw.webkit
            browser = engine.launch(headless=True, **({} if mobile else {'channel': os.getenv('CHANNEL') or None}))
            try:
                errors = []
                ctx = browser.new_context(offline=True, is_mobile=mobile, has_touch=True,
                                          device_scale_factor=2 if mobile else 1,
                                          reduced_motion='reduce', service_workers='block')
                ctx.route('**/*', serve)
                ctx.set_default_timeout(7000)
                ctx.add_init_script("""window.__atlasProbe=fn=>window.readAtlas=fn;
                    Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                ctx.on('weberror', lambda e: errors.append(str(e.error)))
                p = open_map(ctx, WEB, w, h)
                link = check_roads(p)
                if not mobile:
                    desktop_link = link
                else:
                    q = open_map(ctx, desktop_link, w, h)
                    assert 'screen=' in desktop_link
                    for width, height in [(320, 568), (844, 390), (390, 844)]:
                        q.set_viewport_size({'width': width, 'height': height})
                        q.wait_for_function('w => readAtlas().width === w', arg=width)
                        assert len([t for t in visible(q, apa)['labels'] if t[1].startswith('往')]) == 3
                    q.close()
                print(engine.name, '14 road cards and three branch signs passed', flush=True)
                chapters(p)
                layers_and_progress(ctx, p, w, h)
                lakes(ctx, p, w, h)
                assert not errors, errors
                ctx.close()
                print(engine.name, 'chapters, overlay, sharing, resuming and lake islands passed', flush=True)
            finally:
                browser.close()

if __name__ == '__main__':
    run()
