"""Check both Liao directions, estuaries and optional browser layer switches."""
from pathlib import Path
from collections import defaultdict
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from build import ROOT,DATA,INDEX,assets,jread
from vectors import decode,SCALES

def check():
    keys={'rworld_0_0','river_120_35_3','river_120_40_3','river_120_40_8',
          'river_110_20_3','river_115_25_3'}
    packs={k:v for k,v in jread(INDEX).items()if any(n in keys for n,size in v)}
    raw={k:b for k,b in assets(packs) if k in keys}
    meta={kind+'_'+'_'.join(map(str,q[:-2])):q[-2:]for kind in ('river','rworld')
          for q in jread(DATA/'mobile'/kind/'index.json')}
    rows={k:list(decode(b)) for k,b in raw.items()}
    for k,b in raw.items():
        assert meta[k]==[len(b),sum(len(p)for t,p in rows[k])],k
    for key in ['rworld_0_0','river_120_40_3']:
        fine=key.startswith('river')
        scale=SCALES[key.split('_')[0]]
        def node(x,y):
            return round(x*scale),round(y*scale)
        old,=[p for t,p in rows[key]if t==3004]
        assert old[0]==node(122.6403,41.3416)
        assert old[-1]==(node(122.393,41.001)if fine else node(122.0965,40.7905))
        for modern in (False,True):
            links=defaultdict(set)
            for tag,p in rows[key]:
                if tag>=2000 and modern or tag%200>=100 and not modern:continue
                if tag%100>(6 if fine else 4):continue
                if not(121*scale<p[0][0]<124*scale and 40*scale<p[0][1]<43*scale):continue
                links[p[0]].add(p[-1])
            trail=[node(122.6472,41.3474)]
            while links[trail[-1]]:
                next_point,=links[trail[-1]]
                assert next_point not in trail
                trail.append(next_point)
            assert old[0]in trail
            east=node(122.0953,40.7912)if fine else node(122.0965,40.7905)
            west=node(121.8487,40.9846)if fine else node(121.81,40.9355)
            assert trail[-1]==(west if modern else east),(modern,key,trail[-1])
        assert any(p[-1]==(node(124.3601,39.9903)if fine else node(124.337,39.95))
                   for t,p in rows[key]if t==805)
    assert any(p[-1]==(1212504,409427)for t,p in rows['river_120_40_8']if t==608)
    south=rows['river_110_20_3']+rows['river_115_25_3']
    for pt in [(1147040,237391),(1138114,230938),(1187178,297263),(1191956,295037)]:
        assert sum(pt in p for t,p in south)==2,pt
    for pt in [(1136190,229641),(1201380,301962),(1195199,260706)]:
        assert any(pt in (p[0],p[-1])for t,p in south),pt
    print('Lower Liao in both eras and at both levels, Yalu, Xiaoling, Dong, Min and Qiantang passed.')

def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright()as pw:
        b=pw.chromium.launch(channel=os.environ.get('CHANNEL')or None,headless=True)
        try:
            ctx=b.new_context(viewport={'width':920,'height':625},offline=True,reduced_motion='reduce')
            p=ctx.new_page()
            p.add_init_script('window.__atlasProbe=get=>window.readAtlas=get')
            errors=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            def show(z,era,off=False):
                h=f'#view=122.32,41.19,{z}&era={era}'+('&rivers=0'if off else'')
                if p.url=='about:blank':
                    p.goto((ROOT/'dist/aztec-immortal-map.html').as_uri()+h,timeout=45000)
                else:p.evaluate('async h=>{location.hash=h;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))}',h)
                p.wait_for_function('window.readAtlas&&readAtlas().ready')
                a=p.evaluate('''()=>{let a=readAtlas([[122.4128,41.1807],[122.1607,41.1925]]);
                    return [a.view.z,a.modern,a.states.layers.streams,a.failures,a.readings.map(r=>r[0])]}''')
                assert a[:4]==[z,era=='modern',not off,[]],a
                names=' '.join(a[-1])
                assert '塔巴斯科'not in names,a
                if off:assert '辽河'not in names,a
                elif era=='modern':assert '现代入海方向'in names and '辽河故道'not in names,a
                else:assert '辽河故道'in names and '现代入海方向'not in names,a
            for z in (5.269,5.27,5.979,5.98,8.8,10.5):
                show(z,'1495')
                show(z,'modern')
            show(8.8,'1492')
            show(8.8,'1492',True)
            show(8.8,'modern',True)
            assert not errors,errors
            ctx.close()
            print('Liao readouts and river toggles passed.')
        finally:b.close();assert not b.is_connected();print('Browser disconnected.')

if __name__=='__main__':
    check()
    if '--browser'in sys.argv:browser()
