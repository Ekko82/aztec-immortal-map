"""After building index.html, run python tests/rotation.py. No server required."""
import json
import math
import os
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, copy_link, open_map, progress, ready, serve, tap

RIVER = 'rio-san-pedro'
LANDMARK = next(f for f in json.loads((ROOT/'data/landmarks.json').read_bytes()) if f['id']==RIVER)
START = LANDMARK['lon'], LANDMARK['lat']
REACH = json.loads((ROOT/'data/downstream.json').read_bytes())[RIVER]
END = [n/1e4 for n in REACH['coords'][-1]]
FEATHER = next(f['at'] for f in json.loads((ROOT/'data/territories.json').read_bytes())['features']
               if f['id']=='feather')


def merc(lat):
    return math.degrees(math.asinh(math.tan(math.radians(lat))))


def visible(p, s, point=None):
    """A coordinate can fall inside the canvas and still be under a card or tool."""
    if point is None:
        x, y = s['chosen']
    else:
        v = s['view']
        k = 256*2**v['z']/360
        x = s['width']/2 + (point[0]-v['x'])*k
        y = s['height']/2 + (v['y']-merc(point[1]))*k
    hit = p.evaluate('xy=>document.elementFromPoint(...xy)?.id', [x,y])
    assert hit == 'ink', (s['width'],s['height'],s['pane'],x,y,hit)


def check_landscape(ctx):
    p = open_map(ctx, WEB+'#landmark='+RIVER, 667, 375)
    visible(p, ready(p), START)
    s = tap(p, '#drawer [data-do=traceRiver]')
    visible(p, s, START)
    visible(p, s, END)
    labels = [q[4] for q in s['labels'] if q[1] == REACH['end']]
    assert labels, REACH['end']
    card = p.locator('#drawer').bounding_box()
    for x1,y1,x2,y2 in labels:
        assert x1 >= card['x']+card['width'] or y2 <= card['y'] or y1 >= card['y']+card['height'], (card,labels)
    visible(p, tap(p, '#drawer [data-do=reachEnd]'), END)
    tap(p, '#drawer [data-do=close]')
    tap(p, '.top [data-open=menu]')
    tap(p, '#drawer [data-open=territories]')
    visible(p, tap(p, '#drawer [data-district=feather]'), FEATHER)
    p.close()


def check_return(ctx):
    # Both a nearby story site and a river card can lead back to a saved camera.
    for link, detour, back, expected in [
        ('#route=29&stop=7', '.nearby [data-spot="148"]', 'previousPlace', (28,6,147)),
        ('#place=172', '.localGeo [data-landmark="rio-cuautitlan"]', 'geoBack', (-1,-1,171)),
    ]:
        p = open_map(ctx, WEB+link, 667, 375)
        before = ready(p)
        tap(p, detour)
        p.set_viewport_size({'width':375,'height':667})
        p.wait_for_function('readAtlas().width===375 && readAtlas().height===667')
        s = tap(p, f'[data-do="{back}"]')
        assert progress(s)==expected and abs(s['view']['z']-before['view']['z'])<.001
        visible(p, s)
        p.close()


def check_shared(ctx):
    for link, point, pane in [
        ('#landmark='+RIVER, START, 'landmark'),
        ('#district=feather&layers=clans,polities', FEATHER, 'district'),
    ]:
        p = open_map(ctx, WEB+link, 390, 844)
        before = ready(p)
        visible(p, before, point)
        url = copy_link(p)
        assert 'free=1' not in url, url
        p.close()
        for w,h in [(844,390),(320,568)]:
            p = open_map(ctx, url, w, h)
            s = ready(p)
            assert s['pane']==pane and abs(s['view']['z']-before['view']['z'])<=.001
            visible(p, s, point)
            p.close()


def check_free(ctx):
    # An intentionally displaced view must survive opening and sharing again.
    for pane, key in [('landmark',RIVER),('district','feather')]:
        p = open_map(ctx, WEB+f'#{pane}={key}&view=-92,16,8&free=1', 320, 568)
        s = ready(p)
        assert s['pane']==pane and s['states'][pane]==key
        assert all(abs(s['view'][k]-n)<.0001 for k,n in [('x',-92),('y',merc(16)),('z',8)]), s['view']
        assert parse_qs(urlsplit(copy_link(p)).fragment).get('free')==['1']
        p.close()


def run():
    with sync_playwright() as pw:
        for engine in [pw.chromium,pw.webkit]:
            opts = {'channel':os.getenv('CHANNEL') or None} if engine==pw.chromium else {}
            br = engine.launch(headless=True, **opts)
            try:
                ctx = br.new_context(offline=True,is_mobile=True,has_touch=True,device_scale_factor=2,
                                     reduced_motion='reduce',service_workers='block')
                ctx.route('**/*', serve)
                ctx.set_default_timeout(8000)
                ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
                    Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                check_landscape(ctx)
                check_return(ctx)
                check_shared(ctx)
                check_free(ctx)
                print(engine.name,'passed river label, rotation, return and shared views',flush=True)
            finally:
                for ctx in br.contexts:
                    ctx.close()
                br.close()


if __name__=='__main__':
    run()
