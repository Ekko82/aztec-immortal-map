"""Measure what the geographic canvas actually shows during gestures.

Use the built page with all requests served from the working tree. Sampling
pixels belongs to this regression test only. Do not time the instrumented page.
"""
import os
from playwright.sync_api import sync_playwright
from reader_check import WEB, ready, serve
from zoom_cache import WHEEL, remember, compare

OBSERVE = """() => {
 const p = CanvasRenderingContext2D.prototype;
 const fill = p.fillRect, draw = p.drawImage;
 let composites = 0, dirty = true;
 p.fillRect = function(...args) {
   // The water base covers the complete geographic surface, which can
   // also be an off-screen canvas with a small drag margin.
   if (args[0]===0 && args[1]===0 && args[2]>=innerWidth &&
       ['#c9f0f5','#a5d6f7'].includes(this.fillStyle)) composites++;
   if (this.canvas.id==='map') dirty=true;
   return fill.apply(this,args);
 };
 p.drawImage = function(...args) {
   if (this.canvas.id==='map') dirty=true;
   return draw.apply(this,args);
 };
 const a = document.createElement('canvas');
 a.width=a.height=64;
 const c=a.getContext('2d',{willReadFrequently:true});
 const samples=[];
 function measure(){
   if (dirty) {
     const map=document.querySelector('#map');
     dirty=false;
     // The centre remains land for the whole short drag at both cameras.
     c.drawImage(map,map.width*.2,map.height*.2,map.width*.6,map.height*.6,0,0,64,64);
     const count=new Set(new Uint32Array(c.getImageData(0,0,64,64).data.buffer)).size;
     samples.push(count);
   }
 }
 function tick(){measure();requestAnimationFrame(tick)}
 tick();
 window.framesSeen=()=>{measure();return {samples,composites}};
}"""


def check(browser, phone):
    ctx = browser.new_context(
        viewport={'width':390,'height':844} if phone else {'width':1440,'height':890},
        device_scale_factor=2 if phone else 1, is_mobile=phone, has_touch=phone,
        service_workers='block', reduced_motion='no-preference',
    )
    errors, requests = [], []
    try:
        ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
            Object.defineProperty(navigator,'connection',{value:{effectiveType:'4g'}});""")
        ctx.route('**/*', serve)
        p = ctx.new_page()
        p.on('pageerror', lambda e: errors.append(str(e)[:160]))
        p.on('request', lambda r: requests.append(r.url) if r.url.startswith('http') else None)
        p.goto(WEB + ('#view=-89.65,17.44,8.5' if phone else ''))
        first = ready(p)
        remember(p)
        p.wait_for_timeout(4400)
        p.evaluate(OBSERVE)
        mark = len(requests)
        for i in range(3):
            start = p.evaluate('framesSeen().composites')
            for sign in (1, -1):
                # A single late frame used to commit an intermediate zoom
                # between two wheel events, even with both endpoints cached.
                _, peak = p.evaluate(WHEEL, [sign, 10, 48, 7 if i == 2 else None])
                if i == 2:
                    assert peak >= 140, peak
                end = ready(p)
            assert compare(p, first, end)[2] < .1
            count = p.evaluate('framesSeen().composites') - start
            if i == 0:
                assert count > 0, 'Expected to see the first wide view drawn'
                after = len(requests)
            else:
                assert count == 0 and len(requests) == after, (count, requests[after:])
        p.evaluate("framesSeen().samples.length=0")
        width, height = p.viewport_size.values()
        for sign in (1,-1):
            x, y = width/2-60*sign, height/2+30*sign
            p.mouse.move(x,y)
            p.mouse.down()
            p.mouse.move(x+120*sign, y-60*sign, steps=14)
            p.wait_for_timeout(180)
            p.mouse.up()
            ready(p)
        values = p.evaluate('framesSeen().samples')
        # A missing neighbouring tile used to flatten most or all of the
        # frame. Leave room for renderer and interpolation differences.
        assert len(values) >= 2 and min(values) > .5*max(values), values
        assert not errors and all(r.startswith(WEB) for r in requests), errors
        print('mobile' if phone else 'desktop', 'repeated composites', count,
              'drag colours', min(values), max(values), 'new requests', len(requests)-mark)
    finally:
        ctx.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        for phone in (False,True):
            b = pw.webkit.launch() if phone else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                check(b, phone)
            finally:
                b.close()
            assert not b.is_connected()
