"""Name-based and manual spherical ruler, including date line and mobile layout."""
import math, os, json
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, open_map, tap, ready, copy_link, progress, serve
from guides import jump
OUT=ROOT/'qa'/'ruler'
OUT.mkdir(parents=True,exist_ok=True)
LOCAL=(ROOT/'dist/aztec-immortal-map-lite.html').as_uri()
P=json.loads((ROOT/'data'/'story.json').read_text('utf8'))['P']


def expected(points):
    # Independent law of cosines, using the map's mean Earth radius.
    def km(a,b):
        la,pa,lb,pb=map(math.radians,a+b)
        return 6371.0088*math.acos(math.sin(pa)*math.sin(pb)+math.cos(pa)*math.cos(pb)*math.cos(la-lb))
    return sum(km(a,b) for a,b in zip(points,points[1:]))


def check(br,size,device):
    ctx=br.new_context(is_mobile=device!='desk',has_touch=True,offline=True,reduced_motion='reduce',
        device_scale_factor=1 if device=='desk' else 2,service_workers='block')
    if device!='desk':ctx.route('**/*',serve)
    errors=[]
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
      Object.defineProperty(navigator,'clipboard',{value:undefined});""")
    try:
        page=open_map(ctx,(LOCAL if device=='desk' else WEB)+'#place=36',*size)
        page.set_default_timeout(6200)
        def press(selector):return tap(page,selector)
        def do(key):return press('[data-do="'+key+'"]:visible')
        def search(name):
            press('#searchMeasure')
            page.locator('#search').fill(name)
            page.locator('#search').press('Enter')
            return ready(page)
        def shot(name):
            ready(page)
            page.screenshot(path=OUT/(name+'-'+device+'.jpg'),quality=95,scale='css')
        def verify(s,ids):
            pts=[P[i]['co'] for i in ids]
            assert s['measure'] and s['states']['taps']==pts,(s['states']['taps'],pts)
            text=page.locator('#distance b').inner_text()
            total=float(text.split(' ')[1].replace(',',''))
            assert abs(expected(pts)-total)<=.051,(total,expected(pts))
            assert page.locator('#meter').evaluate("""m=>m.clientWidth>=m.scrollWidth-1 &&
              [...m.querySelectorAll('button')].every(b=>{
                const r=b.getBoundingClientRect();
                return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
              })""")
            print(device,ids,text,flush=True)
        do('fromHere')
        assert ready(page)['states']['taps']==[P[35]['co']]
        press('#searchMeasure')
        shot('choose')
        press('[data-endpoint="36"]')
        shot('capitals')
        s=ready(page)
        verify(s,[35,36])
        s=search('埃卡布港')
        verify(s,[35,36,296])
        shot('three')
        assert '3 点' in page.locator('#distance').inner_text()
        press('#distance')
        shot('breakdown')
        rows=page.locator('.measureBreakdown .item')
        assert len(rows.all())==3 and '湖中都城' in rows.nth(1).inner_text()
        assert '256.8' in rows.nth(1).inner_text() and '1,536.6' in page.locator('#drawer').inner_text()
        press('[data-pinpoint="1"]')
        assert abs(ready(page)['view']['x']-P[36]['co'][0])<.4
        press('#fitMeasure')
        verify(press('#undo'),[35,36])
        press('#resetMeasure')
        assert not ready(page)['states']['taps']
        search('神贝渔港')
        s=search('神雪母港')
        shot('pacific')
        verify(s,[197,209])
        assert abs(s['view']['x'])>140
        url=copy_link(page)
        assert 'measure=198,210' in url
        do('save');do('close')
        press('#endMeasure')
        assert not ready(page)['measure']
        press('#share')
        verify(do('restore'),[197,209])
        jump(page,'#area=valley')
        verify(jump(page,'#'+url.split('#')[1]),[197,209])
        verify(press('#fitMeasure'),[197,209])
        page.touchscreen.tap(152,202)
        page.wait_for_function('readAtlas().states.taps?.length===3')
        assert 'measure=' not in copy_link(page)
        do('close')
        press('#endMeasure')
        s=jump(page,'#route=28&stop=26&measure=36,37')
        verify(s,[35,36])
        assert progress(s)==(27,25,296)
        s=press('#endMeasure')
        assert progress(s)==(27,25,296) and not s['measure']
        assert progress(do('next'))[:2]==(27,26)
        assert not jump(page,'#area=mexico&measure=-1')['measure']
        assert not errors,errors
    finally:ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for engine,sizes in [(pw.chromium,[((1366,800),'desk')]),(pw.webkit,[((390,844),'phone'),((320,568),'mini')])]:
            b=engine.launch(headless=True,**({'channel':os.getenv('CHANNEL') or None} if engine==pw.chromium else {}))
            try:
                for size,device in sizes:check(b,size,device)
            finally:b.close()
    print('PASS offline, web, 3 viewports, great-circle distances, named links and saved progress')
