"""Browse dated entries on the offline atlas and a network-isolated phone."""
import json, os
from reader_check import WEB, ROOT, serve, ready, open_map, tap, progress
from playwright.sync_api import sync_playwright

def read(name):
    return json.loads((ROOT/'data'/f'{name}.json').read_bytes())

years=read('chronology')
routes=read('story')['routes']

def check(p):
    drawer=p.locator('#drawer')
    search=p.locator('#search')
    def within():
        assert drawer.evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    # Test display and chapter disambiguation without taking over the current trip.
    tap(p,'.top [data-open="routes"]')
    tap(p,'#drawer [data-annual]')
    assert not drawer.locator('[aria-label=上一年]').is_enabled()
    tap(p,'#drawer [aria-label=下一年]')
    assert drawer.locator('#routeYear').input_value()=='1482'
    drawer.locator('#routeYear').select_option('1489')
    assert drawer.locator('.annals button').count()==len(years['1489'])
    assert progress(ready(p))[0]<0
    tap(p,'#drawer [data-visit="27,14"]')
    expected=(27,14,routes[27]['pts'][14])
    assert progress(ready(p))==expected
    for query in ['年表','1495年','１４９５ 年']:
        search.fill(query)
        assert drawer.locator('#routeYear').count()==1
        if query!='年表':assert drawer.locator('#routeYear').input_value()=='1495'
        within()
    tap(p,'#drawer [aria-label=上一年]')
    assert search.input_value()=='1494年'
    assert progress(ready(p))==expected
    tap(p,'#drawer [data-family="-1"]')
    assert drawer.locator('.filters button').count()==8
    assert progress(ready(p))==expected
    search.fill('1490年')
    at_bay=tap(p,'#drawer .annals [data-spot="48"]')
    assert progress(at_bay)==(27,14,48)
    search.fill('1495')
    assert drawer.locator('h1').inner_text()=='第 1495 章'
    for missing,near in [(552,551),(790,787),(791,788),(1133,1132)]:
        for k in [1,2]:
            search.fill(str(missing))
            assert not drawer.locator('[data-chapter-map]').count()
            f=f'chapter-{near}-{k}'
            s=tap(p,f'.chapterParts button[data-figure="{f}"]')
            assert s['states']['figure']==f
            assert progress(s)[:2]==expected[:2],progress(s)
    assert progress(tap(p,'#drawer [data-do=resume]'))==expected
    for year,entries in years.items():
        assert [int(t[0].split('–')[0])for t in entries]==sorted(int(t[0].split('–')[0])for t in entries)
        for n,(month,label,k,j) in enumerate(entries):
            search.fill(year+'年')
            if not n:
                within()
                assert drawer.locator('.annals button').count()==len(entries)
            item=drawer.locator('.annals button').nth(n)
            assert label in item.inner_text()
            item.tap()
            s=ready(p)
            if k=='p':assert progress(s)[2]==j,(label,progress(s))
            elif k=='c':assert s['states']['figure']=='chapter-'+str(j),(label,s['states']['figure'])
            else:assert progress(s)==(k,j,routes[k]['pts'][j]),(label,progress(s))
            within()
    search.fill('1497年')
    assert not drawer.locator('[aria-label=下一年]').is_enabled()
    # A year outside the plot can still have historical events.
    search.fill('1500年')
    ready(p)
    assert '史料 · 1500 年' in drawer.inner_text() and '明应九年' in drawer.inner_text()
    search.fill('2100年')
    assert '目前选录' in drawer.inner_text()
    print(len(years),'years,',sum(map(len,years.values())),'events, four gaps and year/chapter searches passed')

if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            br=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL')or None,args=['--disable-background-networking'])
            try:
                ctx=br.new_context(offline=True,has_touch=True,is_mobile=mobile,device_scale_factor=2 if mobile else 1,reduced_motion='reduce',service_workers='block')
                ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
                ctx.set_default_timeout(8000)
                errors=[]
                ctx.on('weberror',lambda e:errors.append(str(e.error)))
                ctx.on('console',lambda e:errors.append(e.text[:160]) if e.type=='error' else None)
                if mobile:ctx.route('**/*',serve)
                else:ctx.on('request',lambda r:errors.append('unexpected network') if r.url.startswith(('https:','http:')) else None)
                p=open_map(ctx,WEB if mobile else (ROOT/'dist/aztec-immortal-map.html').as_uri(),*( (320,568) if mobile else (1280,800) ))
                check(p)
                assert not errors,errors[:3]
                ctx.close()
            finally:br.close()
            assert not br.is_connected()
