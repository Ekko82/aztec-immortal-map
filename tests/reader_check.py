"""Run python tests/reader_check.py from the repository after building the map.
No server or external requests. The web edition is served from the local build.
"""
from pathlib import Path
from urllib.parse import urlsplit
import os
import re
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = 'https://ekko82.github.io/aztec-immortal-map/'

def serve(route):
    url = route.request.url
    if url.startswith('blob:'):
        return route.continue_()  # The page's embedded terrain worker.
    path = urlsplit(url.removeprefix(WEB)).path or 'index.html'
    if url.startswith(WEB) and (path == 'index.html' or re.fullmatch(r'data/(?:packs|overlays)/[a-z0-9-]+\.bin', path)):
        route.fulfill(path=ROOT / path)
    else:
        route.abort()

def ready(p):
    p.wait_for_function('window.readAtlas && readAtlas().ready', timeout=40000)
    s = p.evaluate('readAtlas()')
    assert not s['failures'], s['failures'][:3]
    return s

def open_map(ctx, url, width=390, height=844):
    p = ctx.new_page()
    p.set_viewport_size({'width': width, 'height': height})
    p.goto(url, timeout=40000)
    ready(p)
    return p

def tap(p, selector):
    p.locator(selector).first.tap()
    return ready(p)

def progress(s):
    a = s['states']
    return a['route'], a['leg'], a['selected']

def copy_link(p):
    tap(p, '#share')
    tap(p, '#drawer [data-do=copyLink]')
    url = p.locator('#manualLink:visible').input_value()
    assert url.startswith(WEB + '#') and 'view=' in url
    return url

def check_view(source, target):
    a, b = source['view'], target['view']
    assert all(abs(a[k]-b[k]) <= tol for k,tol in [('x',.0001),('y',.0001),('z',.001)]), (a,b)

def check_nearby(ctx):
    p = open_map(ctx, WEB + '#route=29&stop=7')
    # Tail Village is visited twice. A detour from visit 7 must never return to 5.
    start = (28, 6, 147)
    detour = (28, 6, 148)
    assert progress(ready(p)) == start
    s = tap(p, '.nearby button:has-text("石刻城")')
    assert progress(s) == detour, progress(s)
    tap(p, '#share')
    tap(p, '#drawer [data-do=save]')
    tap(p, '#drawer [data-do=close]')
    assert progress(tap(p, '[data-do=previousPlace]')) == start
    assert progress(tap(p, '[data-do=next]')) != start
    tap(p, '#share')
    s = tap(p, '#drawer [data-do=restore]')
    assert progress(s) == detour, progress(s)
    assert progress(tap(p, '#travel [data-do=resume]')) == start
    p.close()
    print('PASS nearby place, back, save, restore and resume at stop 7')

def check_link(ctx):
    p = open_map(ctx, WEB + '#route=29&stop=3')
    s = ready(p)
    assert progress(s) == (28, 2, 53)
    assert all(abs(x-y) < 2 for x, y in zip(s['chosen'], (s['frame']['cx'], s['frame']['cy'])))
    source = tap(p, '.top [data-area=kingdom]')
    assert source['view']['x'] < -100 and source['leg'] == 2
    url = copy_link(p)
    p.close()
    p = open_map(ctx, url)
    target = ready(p)
    check_view(source, target)
    assert progress(target)[:2] == (28, 2)
    assert progress(tap(p, '#travel [data-do=resume]')) == (28, 2, 53)
    p.close()
    print('PASS bare stop centered and shared view preserved away from the route')

def check_district(ctx):
    def check_card(p, s):
        assert s['pane'] == 'district' and s.get('inspected') == 'feather', (s['pane'], s.get('inspected'))
        assert s['states']['layers']['clans'] and progress(s)[:2] == (28, 2)
        assert '尾羽' in p.locator('#drawer').inner_text()
        check_view(source, s)

    def resume(p):
        s = tap(p, '#drawer [data-do=resume]')
        assert not s['pane'] and progress(s) == (28, 2, 53), (s['pane'], progress(s))
        assert p.evaluate('xy=>document.elementFromPoint(...xy)?.id', s['chosen']) == 'ink', s['chosen']

    p = open_map(ctx, WEB + '#route=29&stop=3&layers=clans')
    tap(p, '.top [data-open=territories]')
    initial = tap(p, '#drawer [data-district=feather]')
    # A custom zoom distinguishes a saved view from a fresh auto-fit.
    source = pair(p, (195, 230), (195, 230), 125)
    assert source['view']['z'] > initial['view']['z'] + .9, source['view']
    url = copy_link(p)
    assert 'district=feather' in url and 'layers=clans' in url, url
    tap(p, '#drawer [data-do=save]')
    check_card(p, tap(p, '#drawer [data-do=close]'))
    resume(p)
    assert progress(tap(p, '#travel [data-do=next]'))[:2] == (28, 3)
    tap(p, '#share')
    check_card(p, tap(p, '#drawer [data-do=restore]'))
    resume(p)
    p.close()
    p = open_map(ctx, url)
    check_card(p, ready(p))
    resume(p)
    p.close()
    print('PASS district card, view and resume at stop 3 after restore and reopening link')

def check_rotation(ctx):
    p = open_map(ctx, WEB + '#route=29&stop=3', 667, 375)
    before = tap(p, '#plus')
    p.set_viewport_size({'width':375, 'height':667})
    p.wait_for_function('readAtlas().width===375 && readAtlas().height===667')
    s = ready(p)
    assert progress(s) == progress(before)
    assert p.evaluate('xy=>document.elementFromPoint(...xy)?.id', s['chosen']) == 'ink', s['chosen']
    p.close()
    print('PASS the selected pin remains visible after zoom and rotation')

def station(p):
    q = next(t for t in ready(p)['stations'] if t['i'] == 2)
    return round(q['ax']), round(q['ay'])

def center(p, selector):
    b = p.locator(selector).first.bounding_box()
    return round(b['x'] + b['width']/2), round(b['y'] + b['height']/2)

def pair(p, first, second, gap):
    # Virtual time keeps the second tap inside the old 250–300 ms race even on slow CI.
    p.clock.pause_at(p.evaluate('Date.now()/1000') + 2)
    try:
        p.touchscreen.tap(*first)
        p.clock.run_for(gap)
        p.touchscreen.tap(*second)
        p.clock.run_for(400)
    finally:
        p.clock.resume()
    return ready(p)

def check_taps(ctx):
    p = open_map(ctx, WEB + '#route=29')
    start = (28, -1, -1)
    s = pair(p, station(p), center(p, '#share'), 110)
    assert s['pane'] == 'share' and progress(s) == start, (s['pane'], progress(s))
    tap(p, '#drawer [data-do=close]')
    tap(p, '#ruler')
    s = pair(p, station(p), center(p, '#endMeasure'), 110)
    assert not s['measure'] and progress(s) == start, progress(s)
    print('PASS a pending tap cannot dismiss share or change a stop after measurement')
    pt = station(p)
    zoom = s['view']['z']
    s = pair(p, pt, pt, 270)
    assert progress(s) == start and abs(s['view']['z']-zoom-1) < .001, (progress(s),zoom,s['view'])
    p.close()
    print('PASS 270 ms double tap zooms once without entering a stop')

def run():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('CHANNEL') or None, headless=True,
                                     args=['--disable-background-networking','--no-first-run'])
        try:
            ctx = browser.new_context(offline=True, has_touch=True, is_mobile=True,
                                      reduced_motion='reduce', service_workers='block')
            ctx.route('**/*', serve)
            ctx.set_default_timeout(8000)
            ctx.add_init_script("""window.__atlasProbe=get=>{window.readAtlas=get};
                                   Object.defineProperty(navigator,'clipboard',{value:undefined})""")
            check_nearby(ctx)
            check_link(ctx)
            check_rotation(ctx)
            ctx.clock.install()
            check_district(ctx)
            check_taps(ctx)
        finally:
            for ctx in browser.contexts:
                ctx.close()
            browser.close()
        assert not browser.is_connected()

if __name__ == '__main__':
    run()
