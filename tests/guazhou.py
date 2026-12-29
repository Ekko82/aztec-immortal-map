"""Verify the two Guazhou schematic contacts, not a reconstructed riverbank."""
import math, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build import DATA, assets, jread
from vectors import SCALES, decode

def merc(y):
    return math.degrees(math.asinh(math.tan(math.radians(y))))

def geometry():
    basin = jread(DATA/'huanghuai.json')
    route, = [p for t, _, _, p in basin['lines'] if t == 'canal' and p[-1] == 'guazhou']
    assert route[0] == 'pu' and [119.44, 32.4] in route
    stations = [basin['junctions'][p] if isinstance(p, str) else p for p in route]
    assert all(b[1] < a[1] for a, b in zip(stations, stations[1:]))
    assert max(x for x, y in stations if y < 32.4) < 119.45
    targets = {'river_110_30_3': 'guazhou', 'rworld_0_0': 'guazhouWorld'}
    index = jread(DATA/'pack-index.json')
    groups = {k:v for k,v in index.items() if any(n in targets for n,_ in v)}
    for key, body in assets(groups):
        if key not in targets: continue
        x,y = basin['junctions'][targets.pop(key)]
        scale = SCALES[key.split('_')[0]]
        assert x == 119.395
        spans = []
        for tag, path in decode(body):
            if tag != 1003: continue
            p = [(a/scale, b/scale) for a,b in path]
            for (a,b),(c,d) in zip(p,p[1:]):
                if min(a,c)<x<max(a,c) and 32.2<b<32.25:
                    spans.append(merc(b)+(merc(d)-merc(b))*(x-a)/(c-a))
        # Half a world-grid step would be ~0.01px. Test the actual centreline.
        assert len(spans) == 1 and abs(merc(y)-spans[0]) < 1e-6, (key, spans)
    assert not targets
    print('Both Yangtze levels meet the Guazhou schematic.')

def screen():
    from playwright.sync_api import sync_playwright
    problems = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:
            for w,h,dpr in ((920,625,1),(390,773,2)):
                ctx = browser.new_context(viewport=dict(width=w,height=h), device_scale_factor=dpr,
                    is_mobile=w<500,has_touch=w<500,offline=True,reduced_motion='reduce')
                p = ctx.new_page()
                p.on('pageerror', lambda e:problems.append(str(e)))
                p.on('request', lambda r:problems.append(r.url) if r.url.startswith(('http:','https:')) else None)
                p.add_init_script("""window.__atlasProbe=get=>window.readAtlas=get; window.arrows=[];
                    const proto=CanvasRenderingContext2D.prototype, stroke=proto.stroke;
                    proto.stroke=function(...a){
                      if(this.strokeStyle==='#9a5c13'){
                        const t=this.getTransform(),r=Math.hypot(t.a,t.b);
                        arrows.push([(t.e-this.canvas.width/2)/r,(t.f-this.canvas.height/2)/r,t.b/r]);
                      }
                      return stroke.apply(this,a)
                    }""")
                for z,era in [(3.64,'1495'),(3.65,'1495'),(5.14,'1495'),(5.15,'1495'),(5.979,'1495'),(5.98,'1495'),
                              (8,'1495'),(10.2,'1492'),(10.2,'1495&canal=0'),
                              (10.2,'1495&rivers=0'),(10.2,'modern')]:
                    link=f'#view=119.395,32.30,{z}&era={era}'
                    if p.url=='about:blank':
                        p.goto((ROOT/'dist/aztec-immortal-map.html').as_uri()+link,timeout=45000)
                    else:
                        p.evaluate('link=>{arrows.length=0;location.hash=link}', link)
                    p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))')
                    p.wait_for_function("z=>window.readAtlas&&readAtlas().ready&&Math.abs(readAtlas().view.z-z)<.001",arg=z)
                    reading, arrows, failures = p.evaluate("""()=>{
                      const a=readAtlas([[119.39,32.33]]);return [a.readings[0][0],arrows,a.failures]
                    }""")
                    visible = era in ('1492','1495') and z>=3.65
                    assert not failures and ('瓜洲' in reading)==visible, (w,link,reading)
                    if not visible:assert not arrows,(w,link,arrows)
                    elif z>=8:
                        k=256*2**z/360
                        local=[dy for x,y,dy in arrows if -.035<x/k<.06 and
                               merc(32.2368)<merc(32.30)-y/k<merc(32.4)]
                        assert local and max(local)<0,(w,z,arrows)
                print(w,'northbound arrows, historical levels, modern mode and switches passed.')
                ctx.close()
            assert not problems, problems
        finally:
            browser.close()
            assert not browser.is_connected()
            print('Browser disconnected.')

if __name__ == '__main__':
    geometry()
    if '--browser' in sys.argv: screen()
