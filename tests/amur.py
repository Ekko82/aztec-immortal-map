"""Follow active Amur reaches, then optionally check the island and rivers-only views."""
from pathlib import Path
import sys,os,math
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import assets,jread,INDEX,DATA
from vectors import decode,SCALES

def connected():
    keys={'rworld_0_0'}|{'river_'+k for k,(w,s,e,n) in jread(DATA/'river-extents.json').items()
                        if e>=122 and w<=142 and s<=55 and n>=42}
    rows={'river':[],'rworld':[]}
    for name,b in assets({k:v for k,v in jread(INDEX).items()if any(n in keys for n,q in v)}):
        if name not in keys:continue
        kind=name.split('_')[0]
        rows[kind].extend(decode(b))
    for z in range(3,11):
        kind='rworld' if z<6 else 'river'
        scale=SCALES[kind]
        links=defaultdict(set)
        for t,p in rows[kind]:
            if t%100>z or not(120*scale<p[0][0]<145*scale and 38*scale<p[0][1]<58*scale):continue
            for xy in p[1:]:
                links[xy].add(p[0]);links[p[0]].add(xy)
        def node(x,y):
            return (round(x*scale),round(y*scale))
        sea=node(*( (140.7355,53.1315) if z<6 else (140.7357,53.1313)))
        seen=set()
        todo=[sea]
        while todo:
            u=todo.pop()
            if u not in seen:
                seen.add(u);todo.extend(links[u]-seen)
        targets=[(127.5982,50.2361),(126.5489,45.7560),(136.8615,50.0875),
                 (140.1757,51.8091),(139.7113,52.9499)]
        if z>=4:targets.extend([(127.7211,50.3282),(136.9465,50.2139)])
        if z>=5:targets.extend([(139.6785,52.9239),(126.5322,43.8096)])
        if z>=6:targets.append((137.0161,50.0732))
        if z>=8:targets.append((137.0624,50.2111))
        for x,y in targets:
            assert node(x,y)in seen,(kind,z,x,y)
    print('River-only graph connects at all levels 3–10.')

def browser(shots):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:
            ctx=b.new_context(viewport={'width':920,'height':625},offline=True,reduced_motion='reduce')
            p=ctx.new_page()
            p.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
            errors=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            src=(ROOT/'dist/aztec-immortal-map.html').as_uri()
            def jump(z):
                h=f'#view=136.9979,50.1984,{z}&era=1495'
                if p.url=='about:blank':p.goto(src+h,timeout=40000)
                else:p.evaluate('h=>location.hash=h',h)
                p.wait_for_function('z=>window.readAtlas && readAtlas().ready && Math.abs(readAtlas().view.z-z)<.0001',arg=z)
            def click(q):
                p.evaluate('q=>document.querySelector(q).click()',q)
                p.wait_for_function('readAtlas().ready')
            def toggle():
                click('#layers')
                click('#drawer [data-switch=waters]')
                click('#drawer [data-do=close]')
            def check(z,water):
                state=p.evaluate('''()=>{const a=readAtlas([[136.9979,50.1984]]),c=document.querySelector('#map');
                  return [a.states.layers.waters,a.readings[0][0],a.failures,[...c.getContext('2d').getImageData(c.width/2-1,c.height/2-1,3,3).data]]}''')
                active,name,failures,pixels=state
                assert not failures and active==water,(z,state[:3])
                if not water:
                    assert '河道' in name,(z,name)
                    assert max(pixels[i+2]-pixels[i] for i in range(0,len(pixels),4))>8,(z,pixels)
                elif z>=9:assert '河道' not in name,(z,name)
                if shots: p.screenshot(path=shots/f'{z:g}-{"lake" if water else "river"}.png')
            jump(10.2);check(10.2,True);toggle()
            for z in (3.4,3.84,4.84,5.269,5.27,5.979,5.98,7.83,7.84,9.5,10.2,12.0):
                jump(z);check(z,False)
            toggle();check(12.0,True)
            assert not errors,errors
            print('Layer toggles, island and 12 zoom probes passed.')
            ctx.close()
        finally:b.close();assert not b.is_connected();print('Browser disconnected.')

if __name__=='__main__':
    connected()
    if '--browser' in sys.argv:
        out=Path(sys.argv[-1]) if sys.argv[-1]!='--browser'else None
        if out:out.mkdir(exist_ok=True,parents=True)
        browser(out)
