"""Check arrows painted on the repeated sections of the east voyage."""
import json
import math
import os

from playwright.sync_api import sync_playwright

from guides import jump
from reader_check import ROOT, open_map

# Keys are zero-based path indices. Visit numbers are the ones in the UI.
VISITS = {5: (5, 36), 13: (31, 34), 14: (32, 33), 15: (32, 33), 19: (34, 35),
          22: (36, 37), 23: (36, 37), 6: (7, 37)}
GUIDE = json.loads((ROOT / 'data/guides.json').read_bytes())['routes'][27]
# Capture the direction of the white chevrons in trail() near the screen
# centre. Read their actual canvas transform, independently of the planner.
TRACE = """window.__atlasProbe=fn=>window.readAtlas=fn;
const ctx=CanvasRenderingContext2D.prototype,clear=ctx.clearRect,stroke=ctx.stroke;
let angles=[];
ctx.clearRect=function(...args){
 if(this.canvas.id==='ink')angles=[];
 return clear.apply(this,args);
};
ctx.stroke=function(...args){
 if(this.canvas.id==='ink'&&this.lineWidth===2.25&&this.strokeStyle==='#ffffff'){
  const m=this.getTransform(),k=Math.hypot(m.a,m.b);
  if(Math.hypot(m.e/k-innerWidth/2,m.f/k-innerHeight/2)<125)angles.push([m.a/k,m.b/k]);
 }
 return stroke.apply(this,args);
};
window.currentArrows=()=>angles;"""


def verify(br, mobile):
    w, h = (390, 844) if mobile else (1100, 686)
    ctx = br.new_context(offline=True, reduced_motion='reduce', is_mobile=mobile,
                         has_touch=mobile, device_scale_factor=2 if mobile else 1)
    ctx.add_init_script(TRACE)
    errors = []
    ctx.on('weberror', lambda e: errors.append(str(e.error)))
    ctx.on('request', lambda r: errors.append(r.url) if r.url.startswith('http') else None)
    try:
        p = open_map(ctx, (ROOT / 'dist/aztec-immortal-map.html').as_uri(), w, h)
        assert {part['first'] for part in GUIDE['retraces']} == set(VISITS)
        count = 0
        for part in GUIDE['retraces']:
            j = part['first']
            q = GUIDE['path'][part['back'] if part.get('forward') else j]
            q = q[-part.get('points', len(q)):]
            # Look down a long interior reach, clear of the forks and badges.
            i = max(range(2, len(q)-2), key=lambda k: math.dist(q[k], q[k+1]))
            (a, b), (c, d) = q[i:i+2]
            x, y = (a+c)/2, (b+d)/2
            u, v = (c-a)*math.cos(math.radians(y)), b-d
            length = math.hypot(u, v)
            signs = (1, 1) if part.get('forward') else (1, -1)
            for stop, sign in zip(VISITS[j], signs):
                s = jump(p, f'#route=28&stop={stop}&small=1&view={x:.6f},{y:.6f},15.5')
                assert s['leg'] == stop-1 and not s['failures']
                assert abs(s['view']['z']-15.5) < .01 and abs(s['view']['x']-x) < .00001
                arrows = p.evaluate('currentArrows()')
                along = [sign*(u*dx+v*dy)/length for dx, dy in arrows]
                # Allow curvature within the 125-pixel window.
                assert along and min(along) > math.cos(math.radians(20)), (j, stop, along)
                count += len(arrows)
                if j == 13 and mobile:
                    out = ROOT / 'qa/retraces'
                    out.mkdir(parents=True, exist_ok=True)
                    p.screenshot(path=out / f'phone-direction-{stop}.png', scale='css')
        assert not errors, errors
        print(w, h, len(VISITS)*2, 'visits,', count, 'arrows aligned')
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for mobile in (False, True):
            br = pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(
                headless=True, channel=os.getenv('CHANNEL') or None, args=['--disable-background-networking'])
            try:
                verify(br, mobile)
            finally:
                br.close()
