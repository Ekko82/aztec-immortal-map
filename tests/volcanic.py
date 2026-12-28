"""Test a local single-file edition. Never opens a listener or external URL."""
import argparse,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parent
lakes={q.get('basin'):q for q in json.loads((here.parent/'data/landmarks.json').read_bytes())}
names=[lakes[i] for i in range(919,927)]
scenes=[
    ('changbai',128.058,42.02,11.24,[0],[]),
    ('fuji',138.739,35.473,10.11,[1,2,3,4,5],[(138.74432,35.5144),(138.89673,35.42427)]),
    ('shoji',138.6085,35.491,13,[2],[]),
    ('toya',140.86,42.601,10.96,[6],[(140.85472,42.60123),(140.83975,42.59117)]),
    ('shikotsu',141.335,42.754,10.9,[7],[])]
def run(browser,html,out,phone):
    width,height=(390,773) if phone else (1000,690)
    ctx=browser.new_context(viewport=dict(width=width,height=height),device_scale_factor=2 if phone else 1,
           is_mobile=phone,has_touch=phone,offline=True,reduced_motion='reduce')
    try:
        problems=[];logs=[]
        page=ctx.new_page()
        page.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
        page.on('pageerror',lambda e:problems.append(str(e)))
        page.on('request',lambda r:problems.append(r.url) if r.url.startswith(('http:','https:')) else None)
        for scene,x,y,z,ids,islands in scenes:
            if phone and scene=='fuji':z=9.72
            if phone and scene=='toya':z=10.67
            sample=[[names[i]['lon'],names[i]['lat']]for i in ids]+islands
            for year in ('1495','modern'):
                url=f'#view={x},{y},{z}&era={year}'
                if page.url=='about:blank':page.goto(html+url,timeout=45000)
                else:page.evaluate('url=>location.hash=url',url)
                page.wait_for_function("""arg=>{if(!window.readAtlas)return false;
                    const s=readAtlas();return s.ready && s.modern===arg[2]
                     && Math.abs(s.view.z-arg[1])<.001 && Math.abs(s.view.x-arg[0])<.001}""",arg=[x,z,year=='modern'],timeout=13000)
                page.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))')
                state=page.evaluate("""sample=>{const s=readAtlas(sample);
                     return {readings:s.readings,labels:s.labels.map(t=>t[1]),failures:s.failures,mode:s.modern}}""",sample)
                assert not state['failures'],state
                for i,r in zip(ids,state['readings']):
                    assert names[i]['name'] in r[0] and '岸距示意' in r[1],(url,i,r)
                for r in state['readings'][len(ids):]:
                    assert '陆地' in r[0],(url,r)
                stem=('phone'if phone else 'desktop')+'-'+scene+'-'+year
                logs.append(dict(scene=stem,hash=url,**state))
                page.screenshot(path=out/(stem+'.png'),scale='css')
        assert not problems,problems
        print(width,'px:',len(logs),'scenes, both eras, lake samples and islands OK.')
        (out/('phone.json' if phone else 'desktop.json')).write_text(json.dumps(logs,ensure_ascii=False,indent=1),encoding='utf8')
    finally:
        ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    opt=parser.parse_args()
    opt.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:
            for phone in (False,True):run(b,(here.parent/'dist/aztec-immortal-map.html').resolve().as_uri(),opt.out,phone)
        finally:
            b.close()
            assert not b.is_connected()
            print('Browser disconnected.')
