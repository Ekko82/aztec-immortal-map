"""Walk the tap-to-expand station groups of every long voyage on mobile."""
from playwright.sync_api import sync_playwright
from reader_check import WEB, serve, open_map, ready, tap, progress
from guides import jump
from common import D


def walk(browser,w,h):
    ctx=browser.new_context(has_touch=True,is_mobile=True,device_scale_factor=2,
                            offline=True,reduced_motion='reduce',service_workers='block')
    errors=[]
    ctx.on('weberror',lambda err:errors.append(str(err.error)))
    ctx.route('**/*',serve)
    ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f")
    count=0
    try:
        page=open_map(ctx,WEB,w,h)
        trips=[str(i+1) for i,r in enumerate(D['routes']) if len(r['pts'])>=18]
        for key in trips+['28&stop=26&overview=1']:
            s=jump(page,'#route='+key)
            rid,leg,_=initial=progress(s)
            route=D['routes'][rid]
            assert set(t['i'] for t in s['stations'])==set(range(len(route['pts'])))
            groups={tuple(t['range']) for t in s['stations'] if 'range' in t}
            assert groups and all(t['found'] for t in s['stations'])
            for a,b in sorted(groups):
                assert not a<=leg<=b and not a<=route.get('turn',-1)<b
                pin=next(t for t in s['stations'] if t['i']==a)
                page.touchscreen.tap(pin['ax'],pin['ay'])
                page.wait_for_function('z=>readAtlas().view.z>z',arg=s['view']['z'])
                close=ready(page)
                assert progress(close)==initial,(w,h,key,initial,progress(close))
                active=[t for t in close['stations'] if a<=t['i']<=b and t['found'] and 'range' not in t]
                assert sorted(t['i'] for t in active)==list(range(a,b+1)),(w,h,key,a,b)
                assert page.evaluate("items=>items.every(t=>document.elementFromPoint(t.ax,t.ay)?.id==='ink')",active)
                s=tap(page,'#travel [data-do=overview]')
                assert progress(s)==initial
                assert {tuple(t['range']) for t in s['stations'] if 'range' in t}==groups
                count+=1
        assert not errors,errors
        print(w,h,count,'groups, every expanded station accessible, return visit preserved',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        br=pw.webkit.launch(headless=True)
        try:
            for size in [(320,568),(390,844),(667,375)]:walk(br,*size)
        finally:br.close()
