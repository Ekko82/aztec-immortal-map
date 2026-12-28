"""Exercise all verified downstream traces, their framing and detour restoration."""
from reader_check import *
import json, math
from io import BytesIO
from PIL import Image

REACHES=json.loads((ROOT/'data/downstream.json').read_bytes())
NAMES={r['id']:r for r in json.loads((ROOT/'data/landmarks.json').read_bytes())}
SITES=json.loads((ROOT/'data/story.json').read_bytes())['P']
OUT=ROOT/'qa'/'scenes'


def full_extent(s,key):
    v,frame=s['view'],s['frame']
    unit=256*2**v['z']/360
    for x,y in REACHES[key]['coords']:
        px=s['width']/2+(x/1e4-v['x'])*unit
        py=s['height']/2+(v['y']-math.degrees(math.asinh(math.tan(math.radians(y/1e4)))))*unit
        assert frame['left']<=px<=frame['left']+frame['w'] and frame['top']<=py<=frame['top']+frame['h'],(key,px,py,frame)


def verify(br,phone):
    errs=[]
    ctx=br.new_context(has_touch=True,is_mobile=phone,device_scale_factor=2 if phone else 1,reduced_motion='reduce')
    ctx.add_init_script('window.__atlasProbe=read=>window.readAtlas=read')
    ctx.add_init_script("Object.defineProperty(navigator,'clipboard',{value:undefined})")
    ctx.route('**/*',serve)
    ctx.on('weberror',lambda e:errs.append(str(e.error)))
    try:
        p=open_map(ctx,WEB+'#route=29&stop=7',390 if phone else 1280,844 if phone else 752)
        p.set_default_timeout(7000)
        OUT.mkdir(exist_ok=True,parents=True)
        drawer=p.locator('#drawer')
        checked=0
        for spot in SITES:
            if not spot.get('landmarks'):continue
            idx=spot['index']
            p.goto(WEB+'#route=29&stop=7&place='+str(idx+1))
            p.wait_for_function('k=>readAtlas().states.selected===k',arg=idx)
            initial=ready(p)
            for key in spot['landmarks'][1:]:
                selector='.localGeo [data-landmark="'+key+'"]'
                assert p.locator(selector).inner_text()==NAMES[key]['name']
                card=tap(p,selector)
                assert card['states']['landmark']==key
                if not (card['modern'] and spot.get('ancient')):
                    assert drawer.locator(f'button[data-spot="{idx}"]').count(), (idx,key)
                if idx==195:
                    card=tap(p,'#drawer [data-do=traceRiver]')
                    full_extent(card,key)
                    if key=='rio-madre-vieja' and phone:
                        p.screenshot(path=OUT/'lake-trace-phone.png',scale='css')
                        foot=p.locator('#foot').bounding_box()
                        assert foot and foot['y']+foot['height']<=drawer.bounding_box()['y']
                back=tap(p,'#drawer [data-do=geoBack]')
                assert progress(back)==(28,6,idx)
                check_view(initial,back)
                checked+=1
        print('Checked',checked,'links from places to landmarks and back',flush=True)
        expected=sum(len(p['landmarks'])-1 for p in SITES if p.get('landmarks'))
        assert checked==expected and checked>=51
        tap(p,'#travel [data-do=resume]')
        for key,data in REACHES.items():
            name=NAMES[key]
            assert data['coords'][0]==[round(name['lon']*1e4),round(name['lat']*1e4)]
            p.locator('#search').fill(name['en'])
            first=tap(p,'#drawer [data-landmark="'+key+'"]')
            assert first['states']['landmark']==key and not first['states']['downstream']
            s=tap(p,'#drawer [data-do=traceRiver]')
            assert s['states']['downstream'] and data['end'] in drawer.inner_text()
            assert progress(s)==(28,6,-1)
            full_extent(s,key)
            assert drawer.evaluate('(d)=>d.scrollWidth<=d.clientWidth+1')
            if key in ['rio-madre-vieja','rio-san-pedro','macal-river','belize-river']:
                target=OUT/(key+('-phone' if phone else '')+'.png')
                pic=p.screenshot(path=target,scale='css')
                pixels=Image.open(BytesIO(pic)).convert('RGB')
                left,top=s['frame']['left'],s['frame']['top']
                area=pixels.crop((left,top,left+s['frame']['w'],top+s['frame']['h']))
                colors=area.getcolors(area.width*area.height)
                assert sum(n for n,(r,g,b) in colors if r<25 and abs(g-110)<12 and abs(b-124)<12)>18,key
            for a in ['reachEnd','reachStart','reachFit']:
                z=tap(p,'#drawer [data-do='+a+']')
                assert z['states']['downstream'] and progress(z)==(28,6,-1)
            check_view(s,z)
            if 'into' in data:
                z=tap(p,'#drawer [data-do=intoRiver]')
                assert z['states']['landmark']==data['into']
                assert z['states']['downstream']==(data['into'] in REACHES)
                if not z['states']['downstream']:continue
                full_extent(z,data['into'])
            z=tap(p,'#drawer [data-do=traceRiver]')
            assert not z['states']['downstream']
        p.goto(WEB+'#route=29&stop=7&landmark=rio-madre-vieja&downstream=1')
        p.wait_for_function("readAtlas().states.downstream && readAtlas().states.landmark==='rio-madre-vieja'")
        s=ready(p)
        full_extent(s,'rio-madre-vieja')
        url=copy_link(p)
        assert 'downstream=1' in url
        tap(p,'#drawer [data-do=save]')
        tap(p,'#drawer [data-do=close]')
        for i in range(3):
            assert progress(tap(p,'#drawer [data-do=resume]'))==(28,6,147)
            if i==2:break
            if i==0:
                tap(p,'#share')
                z=tap(p,'#drawer [data-do=restore]')
            else:
                p.goto(url)
                p.wait_for_function('readAtlas().states.downstream')
                z=ready(p)
            assert z['states']['downstream']
            check_view(s,z)
        assert not errs,errs
        print('phone' if phone else 'desktop',len(REACHES),'rivers, extents, pixels, confluences, share, save and resume passed')
    finally:
        ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for engine in [pw.chromium,pw.webkit]:
            br=engine.launch(headless=True,**({'channel':os.environ.get('CHANNEL') or None} if engine==pw.chromium else {}))
            try:verify(br,engine==pw.webkit)
            finally:br.close()
