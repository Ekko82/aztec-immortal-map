"""Search and tap the reference layer independently of story and district pins."""
from reader_check import *
from routes import validate_labels
import json

FEATURES=json.loads((ROOT/'data/landmarks.json').read_bytes())
OUT=ROOT/'qa'/'scenes'
OUT.mkdir(exist_ok=True,parents=True)


def run(br,phone):
    errors=[]
    ctx=br.new_context(is_mobile=phone,has_touch=True,device_scale_factor=2 if phone else 1,
                       reduced_motion='reduce')
    ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    ctx.add_init_script("Object.defineProperty(navigator,'clipboard',{value:undefined})")
    ctx.route('**/*',serve)
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    try:
        p=open_map(ctx,WEB+'#area=hardy',390 if phone else 1190,844 if phone else 750)
        p.set_default_timeout(10000)
        if not phone:
            assert '奥威基诺湖' in [t[1] for t in ready(p)['labels']]
        # Position labels with the same collision handling as the rest of the map.
        for i,f in enumerate(FEATURES):
            p.locator('#search').fill(f['en'])
            key=f['id']
            q='#drawer [data-landmark="'+key+'"]'
            assert p.locator(q).count(),key
            s=tap(p,q)
            d=p.locator('#drawer')
            assert s['states']['landmark']==key and s['pane']=='landmark' and f['note'] in d.inner_text(),key
            assert s['modern']==bool(f.get('modern')) and not s['states']['layers']['modern'],key
            assert d.locator('a').first.get_attribute('href')==f['source']
            assert d.evaluate('e=>e.scrollWidth<=e.clientWidth+1'),key
            validate_labels(s)
            labels={t[1]:t[2:4] for t in s['labels']}
            if f['name'] not in labels:
                print('Hidden by higher priority label',key,flush=True)
            else:
                x,y=labels[f['name']]
                assert p.evaluate('([x,y])=>document.elementFromPoint(x,y)?.id', [x,y])=='ink',(key,x,y,s['frame'])
            if key in ['owikeno-lake','rio-san-pedro','st-marys-river','rio-nahualate','straits-of-mackinac','miles-lake','eyak-lake','sheridan-glacier']:
                p.screenshot(path=OUT/(key+('-phone' if phone else '')+'.png'),scale='css')
            if f.get('basin'):
                tap(p,'#drawer [data-do=lakeShape]')
                title=p.locator('#depthName').inner_text()
                expected='水面出现频率' if key in ('lake-poyang','lake-dongting') else '岸距示意'
                assert f['name'] in title and '米' not in title and expected in p.locator('#depthNote').inner_text(),(key,title)
                result=tap(p,'#depthBox [data-do=endDepth]')
                assert result['pane']=='landmark' and result['states']['landmark']==key
        # Turn the reference text off without removing any of the story names.
        p.goto(WEB+'#area=peten')
        p.wait_for_function("readAtlas().pane==='' && Math.abs(readAtlas().view.x+89.7)<1")
        s=ready(p)
        assert not s['modern'],'Temporary switch escaped the reference card'
        before={t[1]:t[2:4] for t in s['labels']}
        names=set(f['name'] for f in FEATURES)&before.keys()
        p.screenshot(path=OUT/('peten-links'+('-phone' if phone else '')+'.png'),scale='css')
        assert len(names)>=(3 if phone else 8),(s['view'],before)
        tap(p,'#layers')
        tap(p,'[data-switch=landmarks]')
        ss=tap(p,'#drawer [data-do=close]')
        after={t[1]:t[2:4] for t in ss['labels']}
        assert not names.intersection(after) and all(after.get(t)==pt for t,pt in before.items() if t not in names)
        tap(p,'#layers')
        tap(p,'[data-switch=landmarks]')
        tap(p,'#drawer [data-do=close]')
        for name in sorted(names):
            x,y=before[name]
            if p.evaluate('([x,y])=>document.elementFromPoint(x,y)?.id', [x,y])=='ink':break
        p.touchscreen.tap(x,y)
        p.locator('#drawer[data-pane=landmark]').wait_for()
        assert p.locator('#drawer h1').inner_text()==name
        # Linked detour to a river on a different continent does not lose stop 7.
        p.goto(WEB+'#route=29&stop=7')
        p.wait_for_function('readAtlas().leg===6')
        ready(p)
        p.locator('#search').fill('万诺克河')
        s=tap(p,'#drawer [data-landmark="wannock-river"]')
        assert progress(s)==(28,6,-1)
        link=copy_link(p)
        assert 'landmark=wannock-river' in link
        tap(p,'#drawer [data-do=save]')
        tap(p,'#drawer [data-do=close]')
        assert p.locator('#drawer h1').inner_text()=='万诺克河'
        assert progress(tap(p,'#drawer [data-do=resume]'))==(28,6,147)
        tap(p,'#share')
        s=tap(p,'#drawer [data-do=restore]')
        assert s['states']['landmark']=='wannock-river' and progress(s)==(28,6,-1)
        p.goto(link)
        p.wait_for_function('readAtlas().states.landmark==="wannock-river"')
        assert progress(tap(p,'#drawer [data-do=resume]'))==(28,6,147)
        tap(p,'#layers')
        tap(p,'[data-switch=modern]')
        tap(p,'#drawer [data-do=close]')
        p.locator('#search').fill('迈尔斯湖')
        tap(p,'#drawer [data-landmark="miles-lake"]')
        s=tap(p,'#drawer [data-do=close]')
        assert s['modern'] and s['states']['layers']['modern']
        assert not errors,errors
        print('Phone' if phone else 'Desktop',len(FEATURES),'references,',len(names),'Petén names, toggle, touch, save, link and resume passed',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for engine in [pw.chromium,pw.webkit]:
            br=engine.launch(headless=True,**({'channel':os.environ.get('CHANNEL') or None} if engine==pw.chromium else {}))
            try:run(br,engine==pw.webkit)
            finally:br.close()
