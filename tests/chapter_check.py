"""After building both editions, run python tests/chapter_check.py. No network."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright
import reader_check as reader
from reader_check import WEB, open_map, progress, ready, tap

ROOT = reader.ROOT
STORY = json.loads((ROOT / 'data/story.json').read_bytes())
FILE = (ROOT / 'dist/aztec-immortal-map.html').as_uri()

def chapter(p, n, web=False):
    if web:
        url = WEB + '#chapter=' + str(n)
        if p.url != url:
            p.goto(url)
    else:
        p.locator('#search').fill(f'第 {n} 章')
    p.locator(f'#drawer[data-pane=search] h1:text-is("第 {n} 章")').wait_for()
    ready(p)
    drawer = p.locator('#drawer')
    assert drawer.evaluate('el=>el.scrollWidth<=el.clientWidth+1'), n
    for a, b, title, *_ in STORY['clues']:
        if a <= n <= b:
            assert title in drawer.inner_text(), (n, title)

def check_chapters(p, web):
    # These anchor visits must survive additional places or clues in a chapter.
    for n, route, stops in [(835, 27, range(22,30)), (1439, 28, [1,9,10,11]),
                            (1132, 28, [0,1,3]), (1791, None, []), (1792, None, []), (1793, None, []), (1794, None, []), (1795, None, [])]:
        chapter(p, n, web)
        found = p.locator('.chapterStops [data-visit]').evaluate_all('xs=>xs.map(x=>x.dataset.visit)')
        assert all(f'{route},{i}' in found for i in stops), (n, found)
        tap(p, '.chapterNav [data-do=copyChapter]')
        expected = WEB + '#chapter=' + str(n)
        value = p.locator('#manualLink:visible').input_value() if web else p.evaluate('window.copied')
        assert value == expected, value
        if n == 835:
            # 728–742、835 names this chapter explicitly. 833–839 only spans it.
            assert not p.locator('.chapterStops [data-visit="27,22"] small').count()
            assert p.locator('.chapterStops [data-visit="27,29"] small').inner_text() == '跨章'
            s = tap(p, '#drawer [data-route="27"][data-start="23"]')
            assert progress(s) == (27,23,271)
        elif n == 1439:
            assert progress(tap(p, '.chapterStops [data-visit="28,11"]')) == (28,11,307)
        elif n == 1132:
            assert p.locator('#drawer .inset h2').count() >= 2
        elif n == STORY['version']:
            assert p.locator('.chapterNav button').last.is_disabled()
            assert '暂不落点' in p.locator('#drawer').inner_text()
            assert p.locator('#drawer [data-spot]').count()==0
    prev = int(p.locator('.chapterNav button').first.get_attribute('data-chapter'))
    tap(p, '.chapterNav button')
    assert prev == 1794 and p.locator('.chapterNav [data-chapter="1795"]').count()
    tap(p, '.chapterNav [data-chapter="1795"]')
    assert p.locator('#search').input_value() == '第 1795 章'

def check_visits(p):
    chapter(p, 1184)
    fifth, seventh = (28,4,147), (28,6,147)
    assert progress(tap(p, '#drawer [data-route="28"][data-start="4"]')) == fifth
    # Both the clue buttons and ordinary place rows must honor the chosen chapter.
    for selector in ['.inset [data-spot="147"]','button.item[data-spot="147"]']:
        for n, visit in [(1202,seventh), (1184,fifth)]:
            tap(p, f'#travel .chapters .chapterRef[data-chapter="{n}"]')
            s = tap(p, '#drawer ' + selector)
            assert progress(s) == visit, (selector,n,progress(s))
    tap(p, '#travel .chapters [data-chapter="1202"].chapterRef')
    assert progress(tap(p, '.chapterStops [data-visit="28,6"]')) == seventh
    tap(p, '#search')
    tap(p, '#drawer [data-chapter="1202"]')
    assert p.locator('#search').input_value() == '第 1202 章'
    for visit in [fifth,seventh]:
        p.locator('#search').fill('尾村')
        s = tap(p, f'.chapterStops [data-visit="28,{visit[1]}"]')
        assert progress(s) == visit, progress(s)

def check_legacy(p):
    # Model a v1790 save in this origin. The older key must remain untouched.
    key = 'aztec-reader-1790'
    old = json.dumps(dict(ready(p)['states'], version=1790))
    p.evaluate('([k,v])=>localStorage.setItem(k,v)', [key,old])
    assert progress(tap(p, '#travel [data-do=next]'))[:2] == (28,7)
    tap(p, '#share')
    assert progress(tap(p, '#drawer [data-do=restore]')) == (28,6,147)
    tap(p, '#share')
    tap(p, '#drawer [data-do=save]')
    assert p.evaluate('k=>localStorage.getItem(k)', key) == old
    assert p.evaluate('k=>!!localStorage.getItem(k)', 'aztec-reader-' + str(STORY['version']))

def run():
    routes = STORY['routes']
    assert (len(STORY['P']),len(routes),sum(len(r['pts']) for r in routes)) == (478,29,290)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv('CHANNEL') or None, headless=True,
                                     args=['--disable-background-networking','--no-first-run'])
        try:
            for web in [True,False]:
                ctx = browser.new_context(offline=True, has_touch=True, is_mobile=True,
                                          reduced_motion='reduce', service_workers='block')
                ctx.set_default_timeout(6000)
                if web:
                    ctx.route('**/*', reader.serve)
                # Exercise fallback and successful copy without touching the system clipboard.
                clip = 'undefined' if web else '{writeText:async v=>window.copied=v}'
                ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;"
                                    "Object.defineProperty(navigator,'clipboard',{value:" + clip + "})")
                p = open_map(ctx, WEB+'#chapter=835' if web else FILE, 360 if web else 320, 720)
                assert ready(p)['states']['version'] == STORY['version']
                check_chapters(p, web)
                check_visits(p)
                check_legacy(p)
                ctx.close()
                print('PASS', STORY['version'], 'web' if web else 'offline', 'chapters, visits and legacy save')
        finally:
            for ctx in browser.contexts:
                ctx.close()
            browser.close()
        assert not browser.is_connected()

if __name__ == '__main__':
    run()
