"""Check settled visits, not animation frames. Serve only local build artifacts."""
import os
from playwright.sync_api import sync_playwright

from guides import jump
from reader_check import WEB, ready, serve
from zoom_cache import compare, remember

# Include a long jump at almost the same zoom (Maya -> Seattle) and a
# date-line crossing. Not every visit changes the zoom by a whole step.
VIEWS = [
    '-99.134,19.431,11.4', '126.565,43.84,9.61', '-89.65,17.44,8.5',
    '-122.35,47.61,8.4', '123.76,42.12,8.8', '-84.51,45.2,6.81',
    '-76.44,19.88,7.8', '-174.44,52.19,7.5', '135.76,35,9.5',
    '-91.13,14.7,10.12', '179.8,52,7.6', '-100.63,17.28,9.2',
]
PROBE = """window.__atlasProbe=f=>window.readAtlas=f;
Object.defineProperty(navigator,'connection',{value:{effectiveType:'4g',saveData:true}});
window.composites=window.restores=window.archives=0;
const ctx=CanvasRenderingContext2D.prototype, fill=ctx.fillRect, put=ctx.putImageData;
ctx.fillRect=function(x,y,w,h){
 if(x===0 && y===0 && w>=innerWidth && ['#a5d6f7','#c9f0f5'].includes(this.fillStyle)) composites++;
 return fill.apply(this,arguments);
};
ctx.putImageData=function(image){
 if(image.width*image.height>=900000) restores++;
 return put.apply(this,arguments);
};
const post=Worker.prototype.postMessage;
Worker.prototype.postMessage=function(m){
 if(m?.bytes instanceof Uint8ClampedArray && !m.b) archives++;
 return post.apply(this,arguments);
};"""


def bounded(p):
    p.wait_for_function('!readAtlas([],true).storage.packing')
    state = p.evaluate('readAtlas([],true)')
    s = state['storage']
    limits = s['limits']
    assert s['hot'] <= limits['count'] and s['views'] <= limits['stops'], s
    assert s['hotBytes'] <= limits['hot'] * 1048576, s
    assert s['historyBytes'] <= limits['frames'] * 1048576, s
    assert state['terrainWorkers'] <= (1 if limits['count'] <= 3 else 2)
    return s


def exercise(browser, phone, low=False, tablet=False):
    w, h = (744, 1133) if tablet else (390, 844) if phone else (1440, 890)
    ctx = browser.new_context(viewport=dict(width=w, height=h), device_scale_factor=2 if phone else 1,
                              is_mobile=phone, has_touch=phone, service_workers='block')
    errors, requests = [], []
    try:
        ctx.route('**/*', serve)
        ctx.add_init_script(PROBE + ("Object.defineProperty(navigator,'deviceMemory',{value:2});" if low else ''))
        p = ctx.new_page()
        p.on('pageerror', lambda e: errors.append(str(e)[:140]))
        p.on('request', lambda r: requests.append(r.url) if r.url.startswith('http') else None)
        p.goto(WEB)
        ready(p)

        def counts():
            return [len(requests)] + p.evaluate('[readAtlas().surfaceBuilds,composites,restores,archives]')

        def visit(i):
            return jump(p, '#view=' + VIEWS[i])

        if tablet:
            # Four frames at 2x exceed the byte budget despite fitting
            # the visit count. The one cold stop must not evict its peers.
            for turn in range(4):
                before = counts()
                for i in range(4):
                    visit(i)
                    stats = bounded(p)
                if turn >= 2:
                    after = counts()
                    assert stats['hot'] == 3 and after[3] - before[3] == 1, stats
                    assert after[:3] == before[:3] and after[4] == before[4]
            assert not errors
            print('Tablet, 4 visits with room for 3 canvases, 1 restore and no repacking per lap')
            return

        start = visit(0)
        remember(p)
        for i in range(1, len(VIEWS)):
            visit(i)
        stats = bounded(p)
        assert stats['archived'] and counts()[-1] > 0, stats
        if low:
            assert stats['limits']['tiles'] <= 36 and stats['views'] < len(VIEWS)
        else:
            before = counts()
            assert compare(p, start, visit(0))[0] == 0
            for i in range(1, len(VIEWS)):
                visit(i)
            assert counts()[:3] == before[:3], (before, counts(), stats)

        # A repeated pair should return to the hot set. A scan of cold
        # images must not defeat the frame limit by promoting every visit.
        for _ in range(3):
            visit(0)
            visit(1)
        bounded(p)
        before = counts()
        for _ in range(5):
            visit(0)
            visit(1)
        final = bounded(p)
        assert before == counts(), (before, counts(), final)
        if phone:
            p.set_viewport_size(dict(width=h, height=w))
            p.wait_for_function('w=>readAtlas().width===w', arg=h)
            ready(p)
            assert bounded(p)['limits'] == stats['limits']
        assert not errors and all(url.startswith(WEB) for url in requests), errors
        print(browser.browser_type.name, 'low' if low else 'phone' if phone else 'desktop',
              'second tour' if not low else 'bounded eviction', stats['views'], 'views, 10 hot returns, no work repeated', flush=True)
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for engine in (pw.chromium, pw.webkit):
            b = engine.launch(**({'channel': os.getenv('CHANNEL') or None} if engine is pw.chromium else {}))
            try:
                exercise(b, True)
                if engine is pw.chromium:
                    exercise(b, False)
                    exercise(b, True, low=True)
                    exercise(b, True, tablet=True)
            finally:
                b.close()
                assert not b.is_connected()
