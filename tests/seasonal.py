"""Yangtze lakes, seasonal colour, real islands and layer changes."""
import os
from guides import jump
from reader_check import WEB, ROOT, serve, sync_playwright, open_map, tap
from routes import validate_labels

# Field readings selected from the original JRC v1.5 windows.
PROBES = {
    '洞庭湖': [(112.918,29.28), (112.8889,29.2499), (112.9851,29.2974),
             (112.5671,28.867), (112.3826,28.9606), (113.01,29.36)],
    '鄱阳湖': [(116.44,29.15), (116.2789,29.1524), (116.2601,29.0586),
             (116.1406,29.496), (116.1196,29.21), (116.351,28.9549)]
}
LEVELS=('常见水面','水面涨落区','季节淹水区')


def run(browser, mobile):
    issues=[]
    with browser.new_context(is_mobile=mobile,has_touch=True,offline=True,
            device_scale_factor=2 if mobile else 1,reduced_motion='reduce') as ctx:
        ctx.set_default_timeout(10000)
        ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f")
        ctx.on('weberror',lambda e:issues.append(str(e.error)))
        if mobile:ctx.route('**/*',serve)
        else:ctx.on('request',lambda q:issues.append(q.url) if q.url.startswith('http') else None)
        p=open_map(ctx, WEB if mobile else (ROOT/'dist/aztec-immortal-map.html').as_uri(),
                   390 if mobile else 1280, 844 if mobile else 800)

        def pixel():
            return p.evaluate("""()=>{
                const c=document.querySelector('#map');
                return [...c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data];
            }""")

        def toggle(key):
            tap(p,'#layers')
            tap(p,'#drawer [data-switch='+key+']')
            tap(p,'#drawer [data-do=close]')
            return pixel()

        for title,points in PROBES.items():
            p.locator('#search').fill(title)
            assert p.locator('#drawer [data-landmark]').first.inner_text().startswith(title+'\n')
            tap(p,'#drawer [data-landmark]')
            assert p.locator('[data-do=lakeShape]').inner_text().strip()=='查水面涨落'
            tap(p,'[data-do=lakeShape]')
            assert title+' · '+LEVELS[0]==p.locator('#depthName').inner_text()
            assert '出现频率' in p.locator('#depthNote').inner_text()
            tap(p,'#depthBox [data-do=endDepth]')
            for era in ('1495','modern'):
                x,y=points[0]
                state=jump(p,f'#view={x},{y},9.77&era={era}')
                validate_labels(state)
                assert state['modern']==(era=='modern')
                r=p.evaluate('pts=>readAtlas(pts).readings',points)
                for i,(name,note) in enumerate(r):
                    if i<3:
                        assert name==title+' · '+LEVELS[i] and '水深' in note and '米' not in name,(title,i,r)
                    else:
                        assert '陆地' in name,(title,i,name,note)
                start=pixel()
                assert start[2]-start[0]>50,start
                # Without rivers the main arms must disappear with the lake layer.
                toggle('streams')
                dry=toggle('waters')
                assert dry[2]-dry[0]<20,(dry,start)
                assert '陆地' in p.evaluate('p=>readAtlas([p]).readings[0][0]',points[0])
                toggle('waters')
                back=toggle('streams')
                assert max(abs(a-b)for a,b in zip(start,back))<3,(start,back)
                plain=toggle('bathymetry')
                assert plain[2]-plain[0]>40 and plain!=start,(plain,start)
                toggle('bathymetry')
            print(title,'mobile' if mobile else 'desktop','both eras, 12 readings, colour and layer switches passed',flush=True)
        assert not issues,issues[:3]


if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            b=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL'))
            try:run(b,mobile)
            finally:
                b.close()
                assert not b.is_connected()
