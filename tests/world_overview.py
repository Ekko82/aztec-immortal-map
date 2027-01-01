"""Website worlds and their source-data fallback. Uses the same locked-down
reader as global_cache.py, including a fresh storage partition on every test."""
import os

from playwright.sync_api import sync_playwright
from guides import jump
from reader_check import ROOT, WEB, ready, serve
from zoom_cache import remember, compare


def test(browser, width, height, side, broken=False):
    phone = width < 760
    ctx = browser.new_context(
        viewport=dict(width=width, height=height), is_mobile=phone, has_touch=phone,
        device_scale_factor=2 if phone else 1, service_workers='block', reduced_motion='reduce',
    )
    errors, urls = [], []
    try:
        def route(r):
            u = r.request.url
            if '/data/' in u:
                urls.append(u)
            if broken and '/overview' in u:
                size = (ROOT / u.split(WEB)[1].split('?')[0]).stat().st_size
                return r.fulfill(body=b'x' * size, content_type='application/octet-stream')
            return serve(r)

        ctx.route('**/*', route)
        ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
            Object.defineProperty(navigator,'connection',{value:{effectiveType:'4g',saveData:true}});
        """)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)[:160]))
        page.on('console', lambda m: errors.append(m.text[:160]) if m.type == 'error' else None)
        page.goto(WEB + '#view=179.9,0,0')
        world = ready(page)
        print(width, 'fallback' if broken else 'sheet', len(urls), 'requests,', world['surfaceBuilds'], 'terrain builds', flush=True)
        assert sum(f'/overview{side}-' in u for u in urls) == 1, urls[:3]
        assert sorted(world['lod']) == ([3.2, 25.6] if side == 2560 else [3.2])
        if broken:
            assert len(urls) > 1 and world['surfaceBuilds'] > 0
        else:
            assert len(urls) == 1 and not world['surfaceBuilds']
            assert not world['pixels'], world['pixels']
        remember(page)
        old = len(urls)
        jump(page, '#view=-61,25,0')
        again = jump(page, '#view=179.9,0,0')
        assert compare(page, world, again)[0] == 0 and len(urls) == old
        if not broken:
            # The cached image must not be used to classify land or water.
            page.keyboard.press('d')
            depth = ready(page)
            assert depth['soundings'] and depth['surfaceBuilds'] == 0 and len(urls) > old
            sample = 'readAtlas([[12,23],[-155,5]]).readings'
            page.evaluate(sample)
            ready(page)
            land, ocean = page.evaluate(sample)
            assert '陆地' in land[0] and '海深' in ocean[0], (land, ocean)
            page.keyboard.press('d')
            ready(page)
            close = jump(page, '#view=-99.16,19.43,10')
            assert max(close['lod']) > 3.2
            old = len(urls)
            back = jump(page, '#view=179.9,0,0')
            assert compare(page, world, back)[0] == 0 and len(urls) == old
        assert not errors, errors
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for phone in (True, False):
            browser = pw.webkit.launch() if phone else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                size = (390, 844, 1024) if phone else (1440, 890, 2048)
                for broken in (False, True):
                    test(browser, *size, broken)
                if not phone:
                    test(browser, 2552, 1274, 2560)
            finally:
                browser.close()
                assert not browser.is_connected()
