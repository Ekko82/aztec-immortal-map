"""A flight should only have to build the terrain at the destination.

Uses the shipped web page with local data. Timings are diagnostic, never a
fixed device-speed requirement. Run after tools/build.py.
"""
import os
from time import perf_counter

from playwright.sync_api import sync_playwright

from reader_check import WEB, ready, serve

STOPS = ('capital', 'maya', 'liao', 'seattle', 'mexico')
GO = """key => {
    document.querySelector('[data-open=regions]').click();
    document.querySelector('[data-area="' + key + '"]').click();
}"""


def hold_and_resume(page):
    """A long finger drag must catch up while held, without losing capture."""
    cd = page.context.new_cdp_session(page)
    try:
        def touch(event, *pos):
            points = [dict(x=pos[0], y=pos[1], id=1, force=.5)] if pos else []
            cd.send('Input.dispatchTouchEvent', dict(type=event, touchPoints=points))

        page.wait_for_function('document.getElementById("sample").width > 0')
        page.evaluate("""() => {
            window.swatch = () => document.getElementById('sample').toDataURL();
            window.beforeDrag = swatch();
        }""")
        touch('touchStart', 340, 260)
        for i in range(1, 11):
            touch('touchMove', 340 - 27 * i, 260 + 42 * i)
        page.wait_for_function('readAtlas().view.x > -98 && readAtlas().ready')
        first = ready(page)
        assert first['tiles'] and not page.locator('#map').evaluate('c => c.style.transform')
        page.wait_for_function('swatch() !== beforeDrag')
        touch('touchMove', 115, 630)
        page.wait_for_function('x => readAtlas().view.x < x - .1 && readAtlas().ready',
                               arg=first['view']['x'])
        second = ready(page)
        touch('touchEnd')
        end = ready(page)
        assert second['tiles'] and end['view'] == second['view']
    finally:
        cd.detach()


def follow(browser, phone, animate):
    ctx = browser.new_context(
        viewport=dict(width=390, height=844) if phone else dict(width=1440, height=890),
        device_scale_factor=2 if phone else 1, is_mobile=phone, has_touch=phone,
        reduced_motion='no-preference' if animate else 'reduce', service_workers='block',
    )
    try:
        ctx.route('**/*', serve)
        ctx.add_init_script("""window.__atlasProbe = f => window.readAtlas = f;
            Object.defineProperty(navigator, 'connection', {value:{effectiveType:'4g'}});
        """)
        page = ctx.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)[:180]))
        page.goto(WEB)
        first = ready(page)
        placed = []
        start = perf_counter()
        for key in STOPS:
            page.evaluate(GO, key)
            s = ready(page)
            assert s['tiles'] and not errors, (key, errors)
            assert s['terrainWorkers'] <= (1 if phone else 2)
            placed.append((s['view'], s['centerSource'], [row[:2] for row in s['labels']]))
        elapsed = round(1000 * (perf_counter() - start))
        built = s['surfaceBuilds'] - first['surfaceBuilds']
        print(browser.browser_type.name, 'phone' if phone else 'desktop',
              'animated' if animate else 'instant', built, 'tiles in', elapsed, 'ms', flush=True)
        if animate:
            # Change course before arrival. The last selection must win.
            page.evaluate(GO, 'liao')
            page.wait_for_timeout(95)
            page.evaluate(GO, 'maya')
            s = ready(page)
            assert s['view'] == placed[1][0] and s['centerSource'] == placed[1][1]
            assert not s['failures'] and not errors, errors
            if phone and browser.browser_type.name == 'chromium':
                page.evaluate(GO, 'mexico')
                ready(page)
                hold_and_resume(page)
                assert not errors, errors
        return placed, built
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for engine in (pw.chromium, pw.webkit):
            browser = engine.launch(**({'channel': os.getenv('CHANNEL') or None}
                                       if engine == pw.chromium else {}))
            try:
                for mobile in ((True, False) if engine == pw.chromium else (True,)):
                    views, reference = follow(browser, mobile, False)
                    moved, cost = follow(browser, mobile, True)
                    assert moved == views, [k for k, a, b in zip(STOPS, moved, views) if a != b]
                    assert cost <= reference, (cost, reference)
            finally:
                browser.close()
            assert not browser.is_connected()
