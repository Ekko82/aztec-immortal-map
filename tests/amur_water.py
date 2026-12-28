"""Read the Amur channel polygons, adjacent lake shapes and real sounding popups."""
from pathlib import Path
import json,os,sys
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
RIVER=[(136.9,50.0755),(136.8674,50.095),(140.,51.68)]
LAKES=[(136.4732,49.906),(137.3418,50.3111),(140.2868,51.6442),(140.50,51.858),
       (139.7276,53.4421),(136.6392,52.0165),(139.7868,52.0756),(136.5288,51.4599)]
ISLAND=(136.9979,50.1984)
JOINS=[(132.5314,47.7132),(139.7113,52.9499),(127.5982,50.2361),(126.5489,45.756)]
output=Path(sys.argv[1]) if len(sys.argv)>1 else None
original='--baseline'in sys.argv
if output:output.mkdir(exist_ok=True,parents=True)
report={}

def run(page,w,h,dpr):
    base=(ROOT/'dist/aztec-immortal-map.html').as_uri()
    failures=[]
    page.on('pageerror',lambda e:failures.append(str(e)))
    page.on('request',lambda req:failures.append(req.url)if req.url.startswith(('http:','https:'))else None)
    page.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
    def jump(point,z,era='1495'):
        link=f'#view={point[0]},{point[1]},{z}&era={era}'
        if page.url=='about:blank':page.goto(base+link,timeout=45000)
        else:page.evaluate('async h=>{location.hash=h;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))}',link)
        page.wait_for_function('args=>window.readAtlas&&readAtlas().ready&&Math.abs(readAtlas().view.z-args[0])<.001&&readAtlas().modern===args[1]',arg=[z,era=='modern'])
    def probes(coords):
        return page.evaluate('''coords=>{const a=readAtlas(coords),c=document.querySelector('#map');
          return {query:a.readings,colour:[...c.getContext('2d').getImageData(c.width/2,c.height/2,1,1).data],failures:a.failures}}''',coords)
    def wait():
        page.wait_for_function('readAtlas().ready')
    def sounding(name,q,z,era='1495'):
        jump(q,z,era)
        if page.locator('#depthBox').is_hidden():page.keyboard.press('d')
        page.locator('#depthBox').wait_for(state='visible',timeout=4000)
        wait()
        data=probes([q])
        if w<500:page.touchscreen.tap(w/2,h/2)
        else:page.mouse.click(w/2,h/2)
        page.wait_for_function('''()=>!document.getElementById('depthMark').hidden&&
            !/点选陆地|读取|正在/.test(document.getElementById('depthName').textContent)''',timeout=4500)
        wait()
        data['name']=page.locator('#depthName').inner_text()
        data['note']=page.locator('#depthNote').inner_text()
        print(w,name,data['name'],data['colour'],flush=True)
        if output:page.screenshot(path=output/f'{w}-{name}.png')
        page.keyboard.press('d')
        wait()
        report[f'{w}-{name}']=data
        assert not data['failures'],data
        return data
    for key,q,era in [('gur',RIVER[0],'1495'),('kizi',RIVER[2],'modern'),('lake',LAKES[0],'1495'),('island',ISLAND,'1495')]:
        data=sounding(key,q,12.1 if key=='gur'else 10.2,era)
        if original:continue
        if key in ('gur','kizi'):
            assert data['colour'][:3]==[141,210,237] and '暂无河深数据'in data['name'] and '湖泊'not in data['name'],data
        elif key=='lake':assert '湖泊'in data['name'] and data['colour'][:3]!=[141,210,237],data
        else:assert '陆地'in data['name'] and data['colour'][:3]!=[141,210,237],data
    if original:return
    for z in [5.269,5.27,5.979,5.98,8.9]:
        jump((138.55,51.36),z)
        for q in RIVER+LAKES:
            if z>5.98:jump(q,z)
            d=probes([q])
            name,note=d['query'][0]
            if q in RIVER:assert '黑龙江'in name and '暂无河深'in name,(z,q,d)
            else:assert '湖泊'in name,(z,q,d)
    for q in JOINS:
        jump(q,10.1)
        d=probes([q])
        assert '河道'in d['query'][0][0] and not d['failures'],(q,d)
    assert not failures,failures

with sync_playwright()as pw:
    b=pw.chromium.launch(channel=os.environ.get('CHANNEL')or None,headless=True)
    try:
        for w,h,dpr in [(920,624,1),(390,774,2)]:
            ctx=b.new_context(viewport={'width':w,'height':h},offline=True,reduced_motion='reduce',
                              device_scale_factor=dpr,is_mobile=w<500,has_touch=w<500)
            try:run(ctx.new_page(),w,h,dpr)
            finally:ctx.close()
        print('Channel and lake probes passed.')
    finally:b.close();assert not b.is_connected();print('Browser disconnected.')
if output:(output/'soundings.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
