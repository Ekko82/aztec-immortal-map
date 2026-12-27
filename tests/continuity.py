"""Exercise reader transitions where a place, a visit and a guide are different."""
import json
import os
import re
from collections import defaultdict

from playwright.sync_api import sync_playwright

from guides import jump
from reader_check import ROOT, WEB, check_view, copy_link, open_map, progress, ready, serve, tap


def check_chapters(ctx, page):
    # Use the actual pre-reader without waiting for the rest of index.html.
    first = ctx.new_page()
    first.route(WEB+'preview', lambda r: r.fulfill(
        content_type='text/html; charset=utf-8',
        body=(ROOT/'index.html').read_bytes().split(b'<script type="application/x-atlas-deflate" id="data">')[0]))
    first.goto(WEB+'preview')
    chapters = defaultdict(list)
    for route, trip in enumerate(json.loads((ROOT/'data/story.json').read_bytes())['routes']):
        for step, (span, *_) in enumerate(trip['episodes']):
            for a, b in re.findall(r'(\d+)(?:[–-](\d+))?', span):
                for n in range(int(a), int(b or a)+1):
                    # The first call on the return voyage takes priority in 835.
                    score = 0 if (n, route, step) == (835, 27, 23) else 2 if b else 1
                    chapters[n].append((score, route, step))
    expected = {str(n): list(min(rows)[1:]) for n, rows in chapters.items()}
    for p, early in [(first, True), (page, False)]:
        hits = p.evaluate("""([queries,early])=>{
            const input=document.querySelector(early?'#reader-start input':'#search');
            return Object.fromEntries(queries.map(n=>{
                input.value=n;input.dispatchEvent(new Event('input',{bubbles:true}));
                const b=document.querySelector(early?'#reader-start [data-results] [data-visit]':'#drawer [data-route]');
                return [n,!b?null:early?b.dataset.visit.split(',').map(Number):[+b.dataset.route,+b.dataset.start]];
            }));
        }""", [list(expected), early])
        assert hits == expected, [(n, hits[n], v) for n, v in expected.items() if hits[n] != v][:5]
    first.close()
    print('Consistent pre-reader and map results for', len(expected), 'chapters')


def check_search(ctx, p, width, height):
    for name, route, leg in [('阿达克岛', 1, 9), ('开原老城', 2, 24), ('Adak', 1, 9)]:
        p.locator('#search').fill(name)
        first = p.locator(f'#drawer [data-route="{route}"]').first
        assert first.get_attribute('data-start') == str(leg), name
        first.tap()
        assert progress(ready(p))[:2] == (route, leg)
    p.locator('#search').fill('神双姊岛')
    assert p.locator('#drawer [data-visit]').evaluate_all('xs=>xs.map(x=>x.dataset.visit)') == ['1,10', '1,11']
    jump(p, '#route=28&stop=17')
    assert p.locator('#travel [data-bookmark="r-27-16-296"]').count() == 1
    # This chapter mentions the same port, but this call belongs to a different trip.
    p.locator('#search').fill('1358')
    tap(p, '#drawer button.item[data-spot="296"]')
    ordinary = '#travel [data-bookmark="p-296"]'
    assert p.locator(ordinary).count() == 1 and not p.locator('#travel .episode').count()
    tap(p, ordinary)
    link = copy_link(p)
    q = open_map(ctx, link, width, height)
    assert progress(ready(q)) == (27, 16, 296)
    assert q.locator(ordinary).count() == 1 and not q.locator('#travel .episode').count()
    tap(q, '#travel [data-do=resume]')
    assert '664' in q.locator('#travel .episode').inner_text()
    tap(q, '[data-open=menu]')
    tap(q, '#drawer [data-open=bookmarks]')
    tap(q, '#drawer [data-spot="296"]')
    assert q.locator(ordinary).get_attribute('aria-pressed') == 'true'
    tap(q, ordinary)
    tap(q, '#travel [data-do=previousPlace]')
    assert '664' in q.locator('#travel .episode').inner_text()
    q.close()


def check_back(p):
    for h, selector in [
            ('figure=clans&compare=clans', '[data-spot="296"]'),
            ('figure=roads&road=3', '[data-spot="39"]'),
            ('district=feather', '[data-spot]'),
            ('landmark=owikeno-lake', '[data-spot]')]:
        source = jump(p, '#'+h)
        button = p.locator('#drawer '+selector).first
        button.scroll_into_view_if_needed()
        offset = p.locator('#drawer').evaluate('d=>d.scrollTop')
        button.tap()
        ready(p)
        target = tap(p, '#travel [data-do=previousPlace]')
        assert target['pane'] == source['pane']
        for key in ('figure', 'road', 'compare', 'district', 'landmark'):
            assert target['states'].get(key) == source['states'].get(key), (h, key)
        check_view(source, target)
        assert abs(p.locator('#drawer').evaluate('d=>d.scrollTop')-offset) <= 1
        p.keyboard.press('m')
        hidden = ready(p)
        assert hidden['districts'] or not target['districts']
        assert p.locator('#drawer').is_hidden()
        assert tap(p, '#leaveQuiet')['pane'] == source['pane']
    jump(p, '#route=28&stop=18')
    tap(p, '#travel [data-figure=landfall]')
    tap(p, '#drawer [data-spot="421"]')
    assert tap(p, '#travel [data-do=previousPlace]')['states']['figure'] == 'landfall'
    assert progress(tap(p, '#drawer [data-do=resume]')) == (27, 17, 151)


def check_view_and_water(ctx, p, width, height):
    p.locator('#ink').focus()
    for _ in range(9):
        p.keyboard.press('ArrowRight')
    source = ready(p)
    assert source['chosen'][0] < 0
    q = open_map(ctx, copy_link(p), width, height)
    check_view(source, ready(q))
    here = tap(q, '#locate')
    assert progress(here) == (27, 17, 151) and 0 < here['chosen'][0] < width
    q.close()
    for w, h in [(width, height), (676, 350)]:
        p.set_viewport_size(dict(width=w, height=h))
        ready(p)
        p.locator('#search').fill('黄河')
        tap(p, '#drawer [data-waters=all]')
        before = tap(p, '#waterYears [data-year="1492"]')
        assert not before['modern'] and before['states']['layers']['breach']
        now = tap(p, '#waterYears [data-year="modern"]')
        assert now['modern'] and now['view'] == before['view']
        back = tap(p, '#waterYears [data-year="1495"]')
        assert not back['modern'] and back['view'] == before['view']
        assert progress(tap(p, '#travel [data-do=resume]')) == (27, 17, 151)


def check_basemap(p):
    # Closing a temporary modern comparison must repaint water, even with
    # the same camera and no manual change to the layer switches.
    before = jump(p, '#landmark=lake-tokun')
    assert before['modern']
    canvas = p.locator('#map')
    canvas.evaluate('c=>{window.modernSample=c.toDataURL()}')
    after = tap(p, '#drawer [data-do=close]')
    assert not after['modern'] and before['view'] == after['view']
    assert canvas.evaluate('c=>c.toDataURL() !== window.modernSample')
    p.evaluate('delete window.modernSample')
    # Islands formerly omitted by the area threshold left holes in the shelf.
    for x, y in [(-163.07950, -79.78850), (-67.96949, -79.1525)]:
        jump(p, f'#view={x},{y},9')
        assert '陆地' in p.evaluate('q=>readAtlas([q]).readings[0][0]', [x, y])


def run():
    with sync_playwright() as pw:
        for mobile, w, h in [(False, 1250, 780), (True, 390, 844)]:
            b = pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(
                headless=True, channel=os.getenv('CHANNEL') or None, args=['--disable-background-networking'])
            try:
                ctx = b.new_context(offline=True, has_touch=True, is_mobile=mobile,
                                    reduced_motion='reduce', service_workers='block')
                ctx.route('**/*', serve)
                ctx.set_default_timeout(8000)
                ctx.add_init_script("""window.__atlasProbe=r=>window.readAtlas=r;
                    Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                errors = []
                ctx.on('weberror', lambda e: errors.append(str(e.error)))
                p = open_map(ctx, WEB, w, h)
                if not mobile:
                    check_chapters(ctx, p)
                check_search(ctx, p, w, h)
                check_back(p)
                check_view_and_water(ctx, p, w, h)
                check_basemap(p)
                assert not errors, errors
                print(w, h, 'aliases, bookmark, guide, pan, years, resume and basemaps OK')
                ctx.close()
            finally:
                b.close()


if __name__ == '__main__':
    run()
