"""Check the offline atlas and release the test browser on success or failure."""
from pathlib import Path
import argparse,json,os
from playwright.sync_api import sync_playwright
SCENES=[
 ('original',120.2,33.4,7.02,[]),
 ('tai',120.22,31.218,9.23,[(120.128,31.228,'太湖'),(120.260,31.124,'陆地'),(120.29084,31.02825,'陆地'),(120.28187,31.2475,'陆地')]),
 ('chaohu',117.55,31.573,9.9,[(117.55,31.573,'巢湖'),(117.439,31.56596,'陆地')]),
 ('xihu',120.1425,30.247,12.67,[(120.146,30.246,'杭州西湖'),(120.138,30.254,'陆地'),(120.1408,30.241,('杭州西湖','陆地')),(120.131,30.246,('陆地','杭州西湖'))]),
 ('dongqian',121.657,29.77,11.9,[(121.654,29.753,'东钱湖')]),
 ('dongting',113.1276,29.4628,8.15,[]),
 ('poyang',116.2144,29.7813,8.15,[])]
def run(browser,html,out,phone):
    w,h=(390,844)if phone else(1050,700)
    ctx=browser.new_context(viewport=dict(width=w,height=h),device_scale_factor=2 if phone else 1,
           is_mobile=phone,has_touch=phone,offline=True,reduced_motion='reduce')
    prefix='phone'if phone else 'desktop'
    try:
        errors=[];logs=[]
        p=ctx.new_page()
        p.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('request',lambda r:errors.append(r.url) if r.url.startswith(('http:','https:')) else None)
        for scene,x,y,z,samples in SCENES:
            for era in ('1495','modern'):
                link=f'#view={x},{y},{z}&era={era}'
                if p.url=='about:blank':p.goto(html+link,timeout=45000)
                else:p.evaluate('url=>location.hash=url',link)
                p.wait_for_function("""arg=>{if(!window.readAtlas)return false;const s=readAtlas();
                    return s.ready&&s.modern===arg[2]&&Math.abs(s.view.z-arg[1])<.001&&Math.abs(s.view.x-arg[0])<.001}""",
                    arg=[x,z,era=='modern'],timeout=15000)
                p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))')
                state=p.evaluate("""samples=>{const a=readAtlas(samples);return{
                    labels:a.labels.map(t=>t[1]),readings:a.readings,failures:a.failures}}""",[[u,v]for u,v,t in samples])
                assert not state['failures'],state
                for sample,reading in zip(samples,state['readings']):
                    exp=sample[2]
                    if isinstance(exp,tuple):exp=exp[era=='modern']
                    assert exp in reading[0],(w,link,sample,reading)
                    if exp!='陆地':assert '岸距示意' in reading[1],reading
                stem=f'{prefix}-{scene}-{era}'
                logs.append(dict(scene=stem,link=link,**state))
                p.screenshot(path=out/(stem+'.png'),scale='css')
                if scene in ('original','dongting','poyang'):
                    print(stem,[s for s in state['labels']if '湖' in s],flush=True)
        assert not errors,errors
        print(w,'px:',len(logs),'views. Island and period checks passed.')
        (out/(prefix+'.json')).write_text(json.dumps(logs,ensure_ascii=False,indent=1),encoding='utf8')
    finally:ctx.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('atlas',type=Path)
    parser.add_argument('out',type=Path)
    opt=parser.parse_args()
    opt.out.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:
            for phone in (True,False):run(b,(opt.atlas/'dist/aztec-immortal-map.html').resolve().as_uri(),opt.out,phone)
        finally:
            b.close()
            assert not b.is_connected()
            print('Browser disconnected.')
