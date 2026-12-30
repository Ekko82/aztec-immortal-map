"""Geometry, interactions and offline checks for the world overview.

python tests/projection.py
"""
from math import cos, pi, sinh, atan
from urllib.parse import urlsplit
import os

from playwright.sync_api import sync_playwright
from guides import jump
from reader_check import ROOT, WEB, serve, open_map, ready, progress, tap


def geometry(page):
    # Independent control point from the published EPSG method 1078 example.
    source=(ROOT/'src/projection.js').read_text('utf8')
    page.evaluate("""()=>{
      const rad=Math.PI/180,clamp=(t,lo,hi)=>Math.max(lo,Math.min(hi,t)),
       wrap=x=>((x+180)%360+360)%360-180,latOf=y=>Math.atan(Math.sinh(y*rad))/rad,
       merc=lat=>Math.asinh(Math.tan(clamp(lat,-85.05112878,85.05112878)*rad))/rad;
      """+source+"""
      const v={proj:earthProjection(true),scale:6371007.181,cx:0,cy:0,lon:-90};
      const [a,b]=globeXY(v,[-117-11/60-48.349/3600,34+3/60+27.169/3600]);
      if(Math.abs(a+2390749.042)>.01||Math.abs(b+4242849.758)>.01)throw Error('EPSG control point');
      const area=pts=>Math.abs(pts.slice(1).reduce((s,[x,y],i)=>s+x*pts[i][1]-y*pts[i][0],0)/2);
      for(const km of [100,200,500,1000]){
       const [n,s]=[72,0].map(lat=>area(groundCircle(-42,lat,km).map(q=>globeXY(v,q))));
       if(Math.abs(n/s-1)>.0001)throw Error('Equal radius areas: '+km);
      }
      for(const equal of [true,false]){
       v.proj=earthProjection(equal);
       for(const lon of [-179.93,-42,8,135]){
        v.lon=lon;
        for(let x=-180;x<180;x+=3)for(let y=-85;y<=85;y+=2){
         const p=globePoint(v,...globeXY(v,[x,y]));
         if(!p||Math.abs(wrap(p[0]-x))+Math.abs(p[1]-y)>1e-6)
           throw Error('Inverse failed at '+[x,y]);
        }
       }
       if(globePoint(v,v.scale*v.proj.half+10,0)||globePoint(v,0,v.scale*v.proj.top+10))throw Error('Outside');
      }
    }""")


def scale(s):
    cam=s['view']
    return 40030.23*cos(atan(sinh(cam['y']*pi/180)))/(256*2**cam['z'])


def exercise(br,mobile,offline):
    ctx=br.new_context(has_touch=True,is_mobile=mobile,reduced_motion='reduce',
                       device_scale_factor=2 if mobile else 1,offline=offline)
    errors=[]
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;Object.defineProperty(navigator,'clipboard',{value:undefined})")
    requests=[]
    ctx.on('request',lambda r:requests.append(r.url) if r.url.startswith('http') else None)
    if not offline:
        ctx.route('**/*',serve)
    width,height=(390,844) if mobile else (1220,762)
    file='aztec-immortal-map'+('-lite' if mobile else '')+'.html'
    url=(ROOT/'dist'/file).as_uri() if offline else WEB
    try:
        p=open_map(ctx,url+'#area=earth',width,height)
        p.set_default_timeout(8000)
        def button(key):
            return tap(p,'#earth [data-earth="'+key+'"]')
        def project(point):
            return p.evaluate('pt=>readAtlas([pt]).earth.xy[0]',point)
        def layout():
            visible=p.locator('#earth button:visible,#earth select:visible')
            bad=visible.evaluate_all("""items=>items.filter(el=>{
             const b=el.getBoundingClientRect();
             return b.left<-1||b.top<-1||b.right>innerWidth+1||b.bottom>innerHeight+1||
              !el.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
            }).map(e=>e.outerHTML.slice(0,80))""")
            assert not bad,bad
        assert ready(p)['earth']['ready']
        assert ready(p)['earth']['mode']=='equal'
        layout()
        if not offline:geometry(p)
        button('circles')
        assert ready(p)['earth']['km']==500
        assert abs(project([-42,0])[0]-width/2)<1
        p.select_option('#earthKm','200')
        assert ready(p)['earth']['km']==200
        layout()
        a=project([-42,72])[1]
        assert button('mercator')['earth']['mode']=='mercator'
        assert abs(a-project([-42,72])[1])>5
        # Same parallel distance in Mercator appears stretched by sec(latitude).
        x,y=project([-42,72])
        east=project([-41,72])[0]-x
        south=project([-41,0])[0]-x
        assert abs(south/east-1)<.0001
        button('equal')
        button('plus')
        assert ready(p)['earth']['mag']>1
        button('home')
        assert ready(p)['earth']['mag']==1
        x,y=project([-42,0])
        p.mouse.move(x,y);p.mouse.down();p.mouse.move(x+50,y,steps=4);p.mouse.up()
        assert abs(ready(p)['earth']['lon']+42)>5
        button('pacific')
        assert ready(p)['earth']['lon']==-175
        for lon,lat in [(179,12),(-179,-12)]:
            x,y=project([lon,lat]); p.touchscreen.tap(x,y)
            point=ready(p)['earth']['point']
            assert point and max(abs(lon-point[0]),abs(lat-point[1]))<1.2,point
        button('share')
        link=p.locator('#earthUrl').input_value()
        assert '&earth=equal' in link
        assert button('back')['earth'] is None
        restored=jump(p,'#'+urlsplit(link).fragment)
        assert restored['earth']['point'] and restored['earth']['lon']==-175
        restored=button('enter')
        assert not restored['earth'] and abs(scale(restored)-1)<.001
        detail=jump(p,'#area=earth&meridian=-98&north=.5&magnify=8')['earth']
        assert detail['ready'] and detail['detail']>3
        sites={s['index']:s for s in detail['sites']}
        assert {35,36}<=sites.keys(),list(sites)
        a,b=sites[35]['rect'],sites[36]['rect']
        assert a[2]<=b[0] or b[2]<=a[0] or a[3]<=b[1] or b[3]<=a[1]
        p.touchscreen.tap((b[0]+b[2])/2,(b[1]+b[3])/2)
        picked=ready(p)
        assert picked['earth'] is None and picked['states']['selected']==36
        s=jump(p,'#route=29&stop=7')
        before=progress(s)
        tap(p,'[data-open=regions]')
        tap(p,'#drawer [data-area=earth]')
        button('asia')
        assert ready(p)['earth']['lon']==75
        assert progress(button('back'))==before
        s=jump(p,'#view=-48,54,6.3')
        tap(p,'#layers')
        tap(p,'#drawer [data-switch=steady]')
        tap(p,'#drawer [data-do=close]')
        p.locator('#ink').focus()
        p.keyboard.press('ArrowUp')
        moved=ready(p)
        assert abs(moved['view']['y']-s['view']['y'])>1
        assert abs(scale(moved)/scale(s)-1)<.001
        p.mouse.move(width*.47,height*.45);p.mouse.down()
        p.mouse.move(width*.41,height*.62,steps=5);p.mouse.up()
        assert abs(scale(ready(p))/scale(s)-1)<.001
        jump(p,'#area=earth&radius=100&meridian=-42')
        if mobile:
            for w,h in [(320,568),(844,390),(390,844)]:
                p.set_viewport_size({'width':w,'height':h})
                p.wait_for_function('w=>readAtlas().width===w',arg=w)
                ready(p);layout()
        if not mobile and not offline:
            with p.expect_download(timeout=15000) as dl:
                button('png')
            assert dl.value.suggested_filename.endswith('.png')
            assert dl.value.path().stat().st_size>100000
            dl.value.delete()
        p.keyboard.press('Escape')
        p.wait_for_function('!readAtlas().earth')
        assert ready(p)['earth'] is None
        assert not errors,errors
        if offline:assert not requests,requests[:3]
        print(('Mobile' if mobile else 'Desktop'),('offline' if offline else 'web'),
              'projection, pan, scale lock, share, return and controls passed')
    finally:
        ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for mobile in (False,True):
            b=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.environ.get('CHANNEL','msedge'))
            try:
                for offline in (False,True):
                    exercise(b,mobile,offline)
            finally:
                b.close()
            assert not b.is_connected()
