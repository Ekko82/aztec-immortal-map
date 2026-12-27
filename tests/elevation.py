"""Check real card and map selections, with no network on the portable path."""
from common import *
from water import project
from web import server
import re

# Ranges around original COP-DEM samples at the pins. Allow the horizontal
# footprint of the resampled mesh, the TIN tolerance and rounded display.
SAMPLES = [
    (36, 2231, 15), (35, 2097, 15), (60, 2181, 25), (338, 5401, 65),
    (380, 255, 20), (385, 267, 15), (392, 28, 15),
    (402, 5451, 45), (403, 5916, 95), (54, 30, 10), (148, 8, 10)
]


def select(p, place):
    name=D['P'][place]['t']
    p.locator('#search').fill(name)
    press(p,f'#drawer [data-spot="{place}"]')
    assert state(p)['selection']==name


def probe(p, compact):
    for i,ref,tol in SAMPLES:
        name=D['P'][i]['t']
        select(p,i)
        press(p,'#travel [data-do=probePlace]')
        r=state(p)
        assert r['soundings'] and r['depthPoint']==D['P'][i]['co'] and not r['failures'],name
        title=p.locator('#depthName').inner_text()
        note=p.locator('#depthNote').inner_text()
        print(name,title,note,flush=True)
        assert '现代地表' in note and '最细' in note and '陆地' in title, (name,title,note)
        h=0 if '海平面' in title else int(re.search(r'-?[\d,]+',title)[0].replace(',',''))
        assert abs(h-ref)<=tol,(name,ref,h)
        if i in [60,380,402]:
            out=OUTPUT/f'height-{i}{"-phone" if compact else ""}.png'
            p.screenshot(path=out,scale='css')
        if i==36:
            # A normal map click must replace the manually selected pin.
            x,y=project(r,-99.087,19.44)
            if compact: p.touchscreen.tap(x,y)
            else: p.mouse.click(x,y)
            p.wait_for_function("!document.getElementById('depthName').innerText.includes('陆地')")
            ready(p)
            assert '古湖群' in p.locator('#depthName').inner_text(),p.locator('#depthBox').inner_text()
            assert '现代地表' not in p.locator('#depthNote').inner_text()
        press(p,'#depthBox [data-do=endDepth]')
        assert not state(p)['soundings'] and state(p)['selection']==name
    visit(p,'greatlakes')
    p.keyboard.press('d')
    ready(p)
    label,note=p.evaluate('readAtlas([[-85.15,44.65]]).readings[0]')
    assert '陆地' in label and '概览' in note,(label,note)
    p.keyboard.press('Escape')
    ready(p)
    print('Elevation samples, island-to-water switch, overview guard passed',flush=True)


if __name__=='__main__':
    with browser() as br:
        p=openmap(br,1280,768)
        try:probe(p,False)
        finally:p.context.close()
    with server(ROOT) as base,sync_playwright() as pw:
        br=pw.webkit.launch(headless=True)
        try:
            ctx=br.new_context(viewport={'width':390,'height':844},reduced_motion='reduce',
                               device_scale_factor=2,is_mobile=True,has_touch=True)
            p=ctx.new_page()
            p.set_default_timeout(10000)
            p.add_init_script('window.__atlasProbe=read=>{window.readAtlas=read}')
            p.on('pageerror',lambda e:events.append(str(e)))
            p.on('console',lambda m:events.append(m.text[:140]) if m.type=='error' else None)
            p.goto(base)
            ready(p)
            probe(p,True)
        finally:br.close()
    assert not events,events
