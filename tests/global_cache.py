"""Return to an earlier view, to the world and to Equal Earth without rebuilding them."""
import math
import os
import sys

from playwright.sync_api import sync_playwright

from frame_stability import OBSERVE
from guides import jump
from reader_check import ROOT, WEB, ready, serve
from zoom_cache import compare, remember


def exercise(browser, phone, edition):
    width, height = (390, 844) if phone else (1440, 890)
    offline = edition != 'web'
    context = browser.new_context(
        viewport=dict(width=width, height=height), is_mobile=phone, has_touch=phone,
        device_scale_factor=2 if phone else 1, service_workers='block', offline=offline,
    )
    try:
        url = WEB
        if offline:
            suffix = '-lite' if edition == 'lite' else ''
            url = (ROOT / 'dist' / ('aztec-immortal-map' + suffix + '.html')).as_uri()
        else:
            context.route('**/*', serve)
        context.add_init_script("""window.__atlasProbe = f => window.readAtlas = f;
            Object.defineProperty(navigator, 'connection', {value: {effectiveType:'4g',saveData:true}});
        """)
        errors, requests = [], []
        page = context.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:180]))
        page.on('request', lambda r: requests.append(r.url) if r.url.startswith('http') else None)
        page.goto(url)
        ready(page)
        page.evaluate("""() => {
            const p = CanvasRenderingContext2D.prototype, paint = p.fillRect;
            window.draws = 0;
            p.fillRect = function(x, y, w, h) {
                if (!x && !y && w >= innerWidth && ['#a5d6f7','#c9f0f5'].includes(this.fillStyle)) draws++;
                return paint.apply(this, arguments);
            };
        }""")

        def mark():
            return len(requests), ready(page)['surfaceBuilds'], page.evaluate('draws')

        def storage():
            return page.evaluate('readAtlas([],true).storage')

        def click(selector):
            page.locator(selector).click()
            return ready(page)

        # Rapid clicks used to outrun the timer that packed the last stop.
        home = ready(page)
        floor = math.log2(width / 256)
        count = math.ceil(home['view']['z'] - floor)
        remember(page)
        for _ in range(count):
            world = click('#minus')
        assert abs(world['view']['z'] - floor) < 1e-6
        page.wait_for_function('readAtlas([],true).storage.archived > 0')
        data = storage()
        assert data['worldBytes'] and 0 < data['historyBytes'] <= (12 if phone else 20) * 1048576, data
        assert data['views'] <= (10 if phone else 14)
        start = mark()
        # Going back to the book and then to the map must keep the same views.
        page.evaluate("""() => {
            Object.defineProperty(document, 'hidden', {configurable:true,value:true});
            document.dispatchEvent(new Event('visibilitychange'));
            delete document.hidden;
            document.dispatchEvent(new Event('visibilitychange'));
        }""")
        back = jump(page, '#area=mexico')
        assert compare(page, home, back)[0] == 0
        for _ in range(count):
            click('#minus')
        current = mark()
        assert current == start, (start, current, storage())
        remember(page)
        for lon in (179.9, -179.9, 0):
            jump(page, f'#view={lon},0,0')
        jump(page, '#area=mexico&t=2')
        for _ in range(count):
            again = click('#minus')
        assert compare(page, world, again)[0] == 0
        assert mark() == start, (start, mark())
        assert click('#earthPill')['earth']['mode'] == 'equal'
        assert not click('[data-earth=back]')['earth']
        assert storage()['earthBytes']
        after = mark()
        click('#earthPill')
        assert compare(page, world, click('[data-earth=back]'))[0] == 0
        assert mark() == after, (after, mark())

        # After a switch to the book, the individual tiles can be gone.
        # The first drag must keep the relief visible, including mid-gesture.
        jump(page, '#area=mexico&t=3')
        page.evaluate(OBSERVE)
        x, y = width // 2 - 30, height // 2
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x+44, y+14, steps=9)
        page.wait_for_timeout(80)
        page.mouse.move(x+93, y+19, steps=8)
        page.mouse.up()
        ready(page)
        samples = page.evaluate('framesSeen().samples')
        assert len(samples) >= 2 and min(samples) > .5*max(samples), samples
        jump(page, '#area=world')
        remember(page)

        # A different layer must render its own pixels. Returning at a new
        # viewport size must still yield a full-resolution world.
        click('#layers')
        click('[data-base=plain]')
        assert page.evaluate("""() => {
            const c = document.querySelector('#map');
            const b = c.getContext('2d').getImageData(0,0,c.width,c.height).data;
            return b.some((x,i)=>Math.abs(x-reference.data[i])>30);
        }""")
        click('[data-base=terrain]')
        page.set_viewport_size(dict(width=height, height=width))
        page.wait_for_function('w=>readAtlas().width===w', arg=height)
        jump(page, '#area=world')
        assert page.evaluate("""() => {
            const c=document.getElementById('map');
            return !c.style.transform && c.width===Math.round(innerWidth*devicePixelRatio) &&
                c.height===Math.round(innerHeight*devicePixelRatio);
        }""")
        assert not errors, errors
        assert (not requests if offline else all(u.startswith(WEB) for u in requests))
        print(edition, 'phone' if phone else 'desktop', count, 'steps, warm returns 0 requests / 0 relief builds / 0 composites', data, flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for phone in (True, False):
            browser = pw.webkit.launch() if phone else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                for edition in (['web'] if '--quick' in sys.argv else ['web','lite','full']):
                    exercise(browser, phone, edition)
            finally:
                browser.close()
                assert not browser.is_connected()
