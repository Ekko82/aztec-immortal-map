"""Check East China packets and optional offline browser views after building."""
from pathlib import Path
import json,math,sys,os
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import DATA,MOBILE,assets,jread
from vectors import decode,SCALES
from huanghuai import river_variants

def vectors():
    index=jread(DATA/'pack-index.json')
    targets={'river_'+key+'_3' for key in ('100_25','110_20','110_25','110_30','110_35','115_25','115_30','115_35','120_30')}|{'rworld_0_0'}
    groups={k:v for k,v in index.items() if any(n in targets for n,s in v)}
    ext=jread(DATA/'river-extents.json')
    basin=jread(DATA/'huanghuai.json')
    modes=river_variants(index,assets,basin)
    assert sorted(map(len,modes.values()))==[1,1,4]
    meta={kind+'_'+'_'.join(map(str,r[:-2])):r[-2:] for kind in ('river','rworld')
          for r in jread(MOBILE/kind/'index.json')}
    nodes={'rworld':[],'river':[]}
    for key,b in assets(groups):
        if key not in targets:continue
        kind,tile=key.split('_',1)
        scale=SCALES[kind]
        rows=list(decode(b))
        if key=='river_120_30_3':
            from downstream import shanghai_reaches
            route=shanghai_reaches(jread(DATA/'landmarks.json'),rows)
            shared=jread(DATA/'downstream.json')
            for k,row in route.items():
                assert shared[k]==json.loads(json.dumps(row)), k
            assert shared['wusong']['coords'][-1]==shared['huangpu-lower']['coords'][0]
            assert shared['huangpu-lower']['coords'][-1]==[1214994,313656]
        assert meta[key]==[len(b),sum(len(p) for tag,p in rows)],key
        if kind=='river':
            x,y=zip(*(pt for t,p in rows for pt in p))
            assert ext[tile]==[v/scale for v in [min(x),min(y),max(x),max(y)]],key
        for i,(tag,p) in enumerate(rows):
            nodes[kind].append(({(x/scale,y/scale)for x,y in p},i in modes.get(key,())))
    checked=0
    for kind,joints in {
        'river':[(114.2916,30.5648,3),(119.7188,32.2966,2),(115.5852,32.4243,2),
                 (117.7636,33.0541,2),(118.7405,33.0949,2),(118.8413,33.0932,2),
                 (114.8308,35.0198,2),(112.7203,29.7328,2),(116.2135,29.7614,2),(113.1411,29.4533,3),
                 (113.0754,22.7693,2),(112.982,23.0403,2),(110.0974,23.404,3)],
        'rworld':[(114.2915,30.565,3),(114.831,35.02,2),(112.7205,29.733,2),
                  (116.2135,29.7615,2),(113.141,29.4535,3),(113.0755,22.7695,2),(112.982,23.0405,2)]
    }.items():
        checked+=len(joints)
        for x,y,count in joints:
            assert sum((x,y)in p for p,_ in nodes[kind])==count,(kind,x,y)
    assert basin['upper'][0]==(113.7205,32.416)
    assert basin['upper'][-1]==basin['turn'][0]==basin['today'][0]
    assert basin['turn'][-1]==tuple(basin['junctions']['huai'])
    assert basin['today'][-1]==(119.7188,32.2966)
    assert sum((119.7188,32.2966)in p and modern for p,modern in nodes['river'])==1
    print(f'Vector sizes, extents, era flags and {checked} junctions passed.')

def screen():
    from playwright.sync_api import sync_playwright
    html=(ROOT/'dist/aztec-immortal-map.html').as_uri()
    problems=[]
    with sync_playwright() as s:
        b=s.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
        try:
            for w,h,dpr in [(920,625,1),(390,773,2)]:
                ctx=b.new_context(viewport={'width':w,'height':h},offline=True,reduced_motion='reduce',
                    device_scale_factor=dpr,is_mobile=w<500,has_touch=w<500)
                p=ctx.new_page()
                p.add_init_script("window.__atlasProbe = get=>window.readAtlas=get")
                p.on('pageerror',lambda e:problems.append(str(e)))
                p.on('request',lambda r:problems.append(r.url) if r.url.startswith(('http:','https:'))else None)
                def jump(z,year='1495',options=''):
                    url=f'#view=117.1,33.7,{z}&era={year}'+options
                    if p.url=='about:blank':p.goto(html+url,timeout=45000)
                    else:p.evaluate("""async h=>{location.hash=h;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))) }""",url)
                    p.wait_for_function("window.readAtlas && readAtlas().ready",timeout=25000)
                    state=p.evaluate("""()=>{let a=readAtlas();return [a.view.z,a.modern,a.states.layers.streams,a.states.layers.canal,a.failures]}""")
                    assert state==[z,year=='modern','rivers=0' not in options,'canal=0' not in options,[]],state
                def pixels():
                    return p.evaluate("""()=>{let c=document.getElementById('map'),a=readAtlas(),v=a.view;
                        let m=t=>Math.asinh(Math.tan(t*Math.PI/180))*180/Math.PI,k=256*2**v.z/360,d=c.width/a.width;
                        return [[114.8308,35.0198],[116.5214,32.5012],[119.7188,32.2966],[120.0555,31.9603]].map(([x,y])=>{
                        let u=c.width/2+(x-v.x)*k*d,w=c.height/2+(v.y-m(y))*k*d;
                        return [...c.getContext('2d').getImageData(Math.floor(u)-2*d,Math.floor(w)-2*d,4*d+1,4*d+1).data]})}""")
                worst=255
                for z in (math.log2(w/256),2.83,2.84,4.41,5.269,5.27,5.979,5.98):
                    jump(z,'modern')
                    a=pixels()
                    jump(z,'modern','&rivers=0')
                    scores=[max(abs(j-k)for j,k in zip(r,q)) for r,q in zip(a,pixels())]
                    assert min(scores)>4,(w,z,scores)
                    worst=min(worst,min(scores))
                def names():
                    return p.evaluate("""()=>readAtlas([[119.7,34.10],[116,36.06],[118.7418,33.0948]]).readings.map(r=>r[0])""")
                jump(6.4)
                old=names()
                jump(6.4,'1492')
                flood=names()
                jump(6.4,'1495','&canal=0')
                hidden=names()
                jump(5.6,'modern')
                now=names()
                assert old[0]==flood[0]==hidden[0]!=now[0] and '洪水' in flood[1] and '淮河' in now[2],(old,flood,hidden,now)
                print(f'{w}×{h} DPR {dpr}: minimum local colour change {worst}; era and layer switches passed.')
                ctx.close()
            assert not problems,problems
        finally:
            b.close()
            assert not b.is_connected()
            print('Browser disconnected.')

if __name__=='__main__':
    vectors()
    if '--browser' in sys.argv:screen()
