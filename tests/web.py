"""Test the web edition on loopback, including a download then full offline use."""
import os,sys,threading,contextlib,time,functools,json
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from hashlib import sha256
import re
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
QA=ROOT/'qa'
QA.mkdir(exist_ok=True)

class Silent(SimpleHTTPRequestHandler):
    def log_message(self,*a):pass
class MapServer(ThreadingHTTPServer):
    # WebKit may open six simultaneous connections plus a pre-connect.
    # The Python 3.13 default queue holds only five on loopback.
    request_queue_size=32

@contextlib.contextmanager
def server(root,handler=Silent):
    with MapServer(('127.0.0.1',0),functools.partial(handler,directory=str(root))) as srv:
        th=threading.Thread(target=srv.serve_forever,daemon=True)
        th.start()
        try:yield 'http://127.0.0.1:%d/'%srv.server_port
        finally:srv.shutdown();th.join()
def ready(page,timeout=60000):
    page.wait_for_function("window.readAtlas && readAtlas().ready",timeout=timeout)
    state=page.evaluate('readAtlas()')
    assert not state['failures'],state['failures'][:5]
    return state
def blocks(path):
    # The web index refers to mesh and river keys by their ordinal in two
    # arrays. Exercise the real JS expansion and match every portable block.
    from portable import encoded_blocks
    result={}
    for key,body in encoded_blocks(path):
        assert key not in result,key
        result[key]=sha256(body.encode('utf-16-le')).digest()
    assert result
    return result

def test(engine,web,compact,quick=False):
    engine_name='webkit' if compact else 'chromium'
    errors=[]
    ctx=engine.new_context(viewport={'width':390,'height':844} if compact else {'width':1440,'height':876},
        reduced_motion='reduce',is_mobile=compact,has_touch=compact,device_scale_factor=2 if compact else 1,accept_downloads=True)
    ctx.add_init_script('window.__atlasProbe=read=>{window.readAtlas=read}')
    page=ctx.new_page()
    page.set_default_timeout(10000)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:errors.append(e.text[:220]) if e.type=='error' else None)
    urls=[]
    page.on('request',lambda q:urls.append(q.url))
    page.on('requestfailed',lambda q:print(engine_name,'failed',q.url.rsplit('/',1)[-1],q.failure,flush=True))
    def goto(q=''):
        t=time.perf_counter()
        page.goto(web+q,timeout=60000)
        # WebKit may deliver hashchange after goto() has finished.
        if q=='#area=valley':
            page.wait_for_function('window.readAtlas && Math.abs(readAtlas().view.x + 99)<.5')
        if q.startswith('#route=28'):
            page.wait_for_function('window.readAtlas && readAtlas().leg===2')
        if q=='#area=maya':
            page.wait_for_function('window.readAtlas && Math.abs(readAtlas().view.x+89.8)<1')
        if errors:raise AssertionError(errors[:4])
        state=ready(page)
        perf=page.evaluate("""()=>[...performance.getEntriesByType('navigation'),...performance.getEntriesByType('resource')].map(r=>[r.name.split('/').pop(),r.transferSize,r.encodedBodySize])""")
        print(engine_name,q or 'home',len(state['labels']),'labels',state['tiles'],'terrain tiles',round(time.perf_counter()-t,2),'s,',len(perf),'requests,',sum(v[-1] for v in perf),'bytes',flush=True)
        return state
    try:
        s=goto()
        assert s['states']['route']==-1 and not s['stations']
        assert all(u.startswith((web,'data:','blob:')) for u in urls)
        assert s['tiles']>0
        assert s['workersOK'] and (compact or s['terrainWorkers']>0), 'Terrain worker failed at startup'
        if compact:
            index=json.loads((ROOT/'data/pack-index.json').read_bytes())
            initial=set(json.loads((ROOT/'data/initial-keys.json').read_bytes()))
            packs=[Path(u).stem for u in urls if '/data/packs/' in u]
            assert 0<len(packs)<=6 and len(set(packs))==len(packs),packs
            assert all(k in initial for g in packs for k,_ in index[g]),packs
            size=(ROOT/'index.html').stat().st_size+sum(n for g in packs for _,n in index[g])
            assert size<3000000,size
        page.screenshot(path=QA/(engine_name+'-start.png'),scale='css')
        s=goto('#area=valley')
        assert s['states']['route']==-1 and abs(s['view']['x']+99)<.5
        # Compact overviews decode tiny tiles locally. Detailed relief must run off-thread.
        assert s['workersOK'] and s['terrainWorkers']>0, 'Detailed terrain worker failed'
        page.screenshot(path=QA/(engine_name+'-valley.png'),scale='css')
        s=goto('#route=28&stop=3')
        assert s['states']['route']==27 and s['leg']==2
        page.screenshot(path=QA/(engine_name+'-east.png'),scale='css')
        if compact:
            # A direct link must select its own region before fetching detail.
            urls.clear()
            far=goto('?start=liao#area=liao')
            assert abs(far['view']['x']-123.782)<1 and far['tiles']
            requested={Path(u).stem for u in urls if '/data/packs/' in u}
            assert requested and not requested.intersection(packs),requested
            assert page.locator('script[id^="first_mesh_"],script[id^="first_river_"]').count()==0
            s=goto('#route=28&stop=3')
            assert s['states']['route']==27 and s['leg']==2
        if quick:return
        page.evaluate("document.querySelector('[data-open=share]').click()")
        assert page.locator('[data-do=copyLink]').count()==1
        page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined});document.querySelector('[data-do=copyLink]').click()")
        link=page.locator('#manualLink').input_value()
        assert link.startswith('https://ekko82.github.io/aztec-immortal-map/#route=28&stop=3')
        goto('#area=maya')
        restored=goto('#'+link.split('#')[-1])
        assert s['leg']==restored['leg'] and s['states']['selected']==restored['states']['selected']
        if not compact:
            page.evaluate("document.querySelector('[data-open=share]').click()")
            with page.expect_download(timeout=90000) as dl:
                page.locator('[data-do=html]').click()
            local=QA/'saved.html'
            dl.value.save_as(local)
            backup=blocks(local)
            original=blocks(ROOT/'dist/aztec-immortal-map.html')
            assert original==backup, [k for k in set(original)|set(backup) if original.get(k)!=backup.get(k)][:15]
            print('web backup',local.stat().st_size,len(backup),'matched data blocks',flush=True)
            urls.clear()
            ctx.set_offline(True)
            page.goto(local.as_uri(),timeout=40000)
            fixed=ready(page)
            assert fixed['states']['route']==27 and fixed['leg']==2
            assert not any(u.startswith(('https:','http:')) for u in urls),urls[:2]
            assert page.locator('#packs').count()==0
            page.locator('[data-do=next]').first.click()
            assert ready(page)['leg']==3
            # The saved trip remains embedded even on an excursion via a local link.
            page.goto(local.as_uri()+'#figure=clans&compare=clans')
            page.wait_for_function("readAtlas().states.compare==='clans'")
            assert ready(page)['states']['figure']=='clans'
            assert '1494' in page.locator('.guideHeader .panelTop small').inner_text()
            page.goto(local.as_uri()+'#area=huanghuai&era=1492')
            page.wait_for_selector('#waterYears [data-year="1492"][aria-pressed=true]')
            assert ready(page)['view']['x']>110
            page.goto(local.as_uri())
            page.wait_for_function("readAtlas().leg===2")
            assert ready(page)['states']['route']==27
            assert not any(u.startswith(('https:','http:')) for u in urls)
        assert not errors,errors[:3]
    finally:
        if errors:print(errors[:4])
        ctx.close()

if __name__=='__main__':
    quick='--quick' in sys.argv
    with server(ROOT) as web,sync_playwright() as browser:
        for compact in [False,True]:
            br=browser.webkit.launch(headless=True) if compact else browser.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True,args=['--disable-background-networking','--no-first-run'])
            try:test(br,web,compact,quick)
            finally:br.close()
