"""Check the real browser's river visibility, contact and search behavior."""
from pathlib import Path
import os,sys,json
from playwright.sync_api import sync_playwright

html=(Path(sys.argv[1])/'dist/aztec-immortal-map.html').resolve().as_uri()
out=Path(sys.argv[2])
out.mkdir(exist_ok=True)
# The first three samples lie on the corrected reach away from either large water body.
foci=[[117.8988,31.548],[117.9643,31.4602],[118.0611,31.4236]]
scenes=[('low',118.04,31.49,5.979),('transition',118.04,31.49,5.98),
        ('before',118.04,31.49,6.839),('on',118.04,31.49,6.84),
        ('full',118.045,31.497,9.25),('lake',117.841,31.5925,13.18),
        ('mouth',118.3032,31.4228,13.18),('bend',118.274,31.376,11.58)]
def run(b,phone):
    w,h=(390,844) if phone else (980,680)
    prefix='phone'if phone else 'desktop'
    ctx=b.new_context(viewport=dict(width=w,height=h),has_touch=phone,is_mobile=phone,
        device_scale_factor=2 if phone else 1,offline=True,reduced_motion='reduce')
    try:
        p=ctx.new_page()
        p.add_init_script('window.__atlasProbe=g=>window.readAtlas=g')
        failures=[];logs=[]
        p.on('pageerror',lambda e:failures.append(str(e)))
        p.on('request',lambda r:failures.append(r.url) if r.url.startswith(('http:','https:'))else None)
        for k,x,y,z in scenes:
            for era in ('1495','modern') if k in ('full','lake','mouth')else ('1495',):
                url=f'#view={x},{y},{z}&era={era}'
                if p.url=='about:blank':p.goto(html+url,timeout=45000)
                else:p.evaluate("s=>location.hash=s",url)
                p.wait_for_function("""s=>{if(!window.readAtlas)return false;const a=readAtlas();
                    return a.ready&&a.modern===s[2]&&Math.abs(a.view.z-s[0])<.0002&&Math.abs(a.view.x-s[1])<.0001}""",
                    arg=[z,x,era=='modern'],timeout=12000)
                p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))')
                q=foci
                if k=='lake':q=[[117.8408,31.5925],[117.8415,31.5925]]
                if k=='mouth':q=[[118.3015,31.4217],[118.3032,31.4228]]
                if k=='bend':q=[[118.2623,31.3775]]
                state=p.evaluate("""q=>{const a=readAtlas(q);return{names:a.readings.map(r=>r[0]),labels:a.labels.map(t=>t[1]),errors:a.failures}}""",q)
                assert not state['errors'],state
                names=state['names']
                if k=='lake':assert '巢湖' in names[0] and '河道' in names[1],(url,names)
                elif z>=6.84:assert all('河道' in n for n in names),(url,names)
                else:assert all('河道' not in n for n in names),(url,names)
                if k=='full':assert '裕溪河' in state['labels'],(url,state)
                logs.append(dict(camera=url,**state))
                if k not in ('low','transition'):p.screenshot(path=out/f'{prefix}-{k}-{era}.png',scale='css')
        for query in ('裕溪河','濡须水','运漕河','巢湖','太湖','杭州西湖','东钱湖','洞庭湖','鄱阳湖'):
            p.locator('#search').fill(query)
            matches=p.locator('#drawer [data-landmark]').all_text_contents()
            assert any((query if query not in ('濡须水','运漕河')else '裕溪河')in title for title in matches),(query,matches)
        assert not failures,failures
        print(prefix,len(logs),'views, 9 search terms and both ends OK')
        (out/(prefix+'.json')).write_bytes((json.dumps(logs,ensure_ascii=False,indent=1)+'\n').encode())
    finally:ctx.close()

with sync_playwright() as pw:
    b=pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
    try:
        for phone in [True,False]:run(b,phone)
    finally:
        b.close()
        assert not b.is_connected()
        print('Browser disconnected.')
