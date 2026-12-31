"""Check compact terrain storage, reactivation and background tabs after a build."""
import os

from playwright.sync_api import sync_playwright

from reader_check import WEB, ready, serve
from zoom_cache import WHEEL, compare, remember


def storage(page):
    return page.evaluate("""() => {
        const s = readAtlas([], true);
        return {...s.storage, raw: s.pixels * 4, builds: s.surfaceBuilds};
    }""")


def exercise(browser, phone):
    context = browser.new_context(
        viewport=dict(width=390, height=844) if phone else dict(width=1440, height=890),
        is_mobile=phone, has_touch=phone, device_scale_factor=2 if phone else 1,
        service_workers='block', reduced_motion='no-preference',
    )
    try:
        context.route('**/*', serve)
        context.add_init_script("""window.__atlasProbe = f => window.readAtlas = f;
            Object.defineProperty(navigator, 'connection', {value: {effectiveType: '4g'}});
        """)
        page = context.new_page()
        errors, requests = [], []
        page.on('pageerror', lambda e: errors.append(str(e)[:130]))
        page.on('request', lambda r: requests.append(r.url) if r.url.startswith('http') else None)
        page.goto(WEB)
        first = ready(page)
        remember(page)
        page.wait_for_function('readAtlas([],true).storage.parked > 0')
        page.wait_for_function('readAtlas().terrainWorkers === 0')
        warm = storage(page)
        assert warm['parked'] and warm['bytes'] < warm['raw'], warm
        start = len(requests)
        # Simulate a rejected allocation during the first wake, not the
        # initial map load. A refused context must not poison the cache.
        page.evaluate("""() => {
            const prototype = HTMLCanvasElement.prototype;
            const original = prototype.getContext;
            window.refused = 0;
            prototype.getContext = function(...args) {
                if (!this.isConnected && this.rims && this.width >= 128) {
                    prototype.getContext = original;
                    window.refused++;
                    return null;
                }
                return original.apply(this, args);
            };
        }""")
        for i in range(2):
            page.evaluate(WHEEL, [-1, 10, 48])
            close = ready(page)
            assert close['view']['z'] > first['view']['z'] + 1
            if not i:
                assert page.evaluate('window.refused') == 1
            page.evaluate(WHEEL, [1, 10, 48])
            assert compare(page, first, ready(page))[2] < .1
            if i:
                break
            active = storage(page)
            # The off-screen neighbour should cool down when reading stops.
            page.wait_for_function("""n => {
                const saved = readAtlas([], true).storage;
                return !saved.cooling && saved.parked > n;
            }""", arg=active['parked'])
            parked = storage(page)
            assert parked['bytes'] < active['bytes'], (parked, active)
            # Switching to the book must keep the next zoom available. Use
            # visibility events here so the same check runs in WebKit.
            page.evaluate("""() => {
                Object.defineProperty(document, 'hidden', {configurable:true, value:true});
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            hidden = storage(page)
            assert hidden['parked'] == parked['parked'] and hidden['bytes'] <= parked['bytes']
            page.evaluate("""() => {
                delete document.hidden;
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
            assert compare(page, first, ready(page))[2] < .1
        assert len(requests) == start, requests[start:]
        assert storage(page)['builds'] == warm['builds'], (warm, storage(page))
        assert not errors, errors
        print('Mobile' if phone else 'Desktop', 'initial cache', warm, 'after reading', parked,
              'background', hidden, flush=True)
    finally:
        context.close()


if __name__ == '__main__':
    with sync_playwright() as p:
        for mobile in (False, True):
            b = p.webkit.launch() if mobile else p.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                exercise(b, mobile)
            finally:
                b.close()
            assert not b.is_connected()
