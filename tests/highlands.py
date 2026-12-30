"""Check river display levels, upstream snaps, plateau query and karst subpaths.

python tests/highlands.py             # inspect installed data, no network
python tests/highlands.py --browser   # also run local Edge and WebKit
"""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import os
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build import INDEX, DATA, assets, jread
from vectors import decode
from huanghuai import river_variants
from river_visibility import SINKS

# The four tributary junctions and four rejoined main stems. Coordinates
# on the detailed integer grid are not string matches between place names.
JOINS=[(24094,488164),(1090682,344691),(1018022,266053),(1079305,352688),
       (131823,514736),(18101,449123),(993973,281205),(1097291,329264)]


def points(d):
    x=y=0
    for dx,dy in zip(d[::2],d[1::2]):
        x+=dx
        y+=dy
        yield (x,y)


def check():
    rules=jread(DATA/'river-visibility.json')
    karst=jread(DATA/'karst-runoff.json')
    details=jread(INDEX)
    modern=river_variants(details, assets, jread(DATA/'huanghuai.json'))
    count=Counter()
    old={}
    ends=defaultdict(list)
    touched={}
    for label,step,scale in [('river',598,10000),('rworld',0,2000)]:
        nodes=defaultdict(list)
        for key,raw in assets({k:v for k,v in details.items() if k.startswith(label+'-')}):
            for idx,(tag,path) in enumerate(decode(raw)):
                if idx in modern.get(key,()):tag+=100
                level=tag%100
                base=max(step,level*100-16 if level>3 else 0)
                past,now,code=rules.get(key,{}).get(str(idx),(0,0,0))
                r=(base,None if tag%200>=100 else max(base,past),
                    None if tag>=2000 else max(base,now))
                for x,y in (path[0],path[-1]):
                    nodes[(-x if x==180*scale else x,y)].append(r)
                if label=='river':
                    for pt in JOINS:
                        if pt in path: ends[pt].append((key,idx,pt in (path[0],path[-1])))
                if code:
                    assert label=='river' and code in SINKS
                    count[code]+=1
                    old[key,idx]=(code,max(r[1],r[2]),path)
                if past or now or code:
                    assert (key,str(idx)) not in touched
                    touched[key,str(idx)]=code
                if idx in karst.get(key,[]) and (past or now):
                    count['karst']+=1
                    count['visible']+=int(max(past,now)<=1200)
        # If two connected segments were visible at the same time, the
        # component rule must never delay one beyond the other's appearance.
        for pt,arcs in nodes.items():
            for a,b in combinations(arcs,2):
                for era in [1,2]:
                    if a[era] is None or b[era] is None:continue
                    base=max(a[0],b[0])
                    if label=='rworld' and base>=598:continue
                    assert max(base,a[era])==max(base,b[era]),(pt,label,a,b,era)
        print(label,len(nodes),'nodes, simultaneous visibility at all joins')
    assert len(touched)==sum(map(len,rules.values()))
    assert count['karst']==20 and count['visible']==16
    for code,(_,_,n) in SINKS.items():assert count[code]==n
    assert all(len(ends[p])>=2 and sum(x[2] for x in ends[p])>=2 for p in JOINS),ends
    vertices=defaultdict(lambda:2000)
    sources=set()
    terminals=set()
    for code,z,ps in old.values():
        sources.add((code,ps[0]))
        terminals.add((code,ps[-1]))
        for point in ps:
            vertices[code,point]=min(vertices[code,point],z)
    heads=[(n,z,list(points(d))) for n,z,d in jread(DATA/'plateau-heads.json')]
    original=vertices.copy()
    for n,z,line in heads:
        assert z>=984 and len(set(line))==len(line)
        vertices[n,line[0]]=min(vertices[n,line[0]],z)
    for n,z,line in heads:
        assert vertices[n,line[-1]]<=z,(n,z,line[-1])
    ends={(n,line[-1]) for n,z,line in heads}
    assert len(sources-terminals)==72 and len(ends & (sources-terminals))==69
    assert len(ends & set(original) - sources - terminals)==67
    assert rules['river_-105_20_3']['84']==[684,684,1]
    assert len(jread(DATA/'plateau.json'))==14
    print(len(old),'basin lines,',len(heads),'upstream additions and 8 surveyed junctions passed')


def run_browser(br,mobile):
    from reader_check import open_map, ready, tap, serve, WEB
    from guides import jump, enter
    ctx=br.new_context(offline=True,is_mobile=mobile,has_touch=True,
                       reduced_motion='reduce',device_scale_factor=2 if mobile else 1)
    errors=[]
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    ctx.route('**/*',serve)
    try:
        p=open_map(ctx,WEB+'#area=salinas',*((390,844) if mobile else (1220,762)))
        p.set_default_timeout(6000)
        def read(pt):
            return p.evaluate('pt=>readAtlas([pt]).readings[0]',pt)
        def teal_at_center():
            # Check actual paint inside a 16 CSS px square. Include a dash gap.
            return p.evaluate("""()=>{
                const a=document.querySelector('#map'), n=Math.round(8*a.width/innerWidth);
                const bytes=a.getContext('2d').getImageData(a.width/2-n,a.height/2-n,2*n,2*n).data;
                let count=0;
                for(let i=0;i<bytes.length;i+=4){
                    const r=bytes[i],g=bytes[i+1],b=bytes[i+2];
                    if(g-r>35 && b>=g && r<165)count++;
                }
                return count;
            }""")
        tap(p,'#panLegend')
        assert p.locator('#drawer [data-landmark]').count()==16
        assert tap(p,'#drawer [data-trace]')['states']['downstream']
        jump(p,'#place=467')
        assert ready(p)['view']['z']>8.85
        assert not p.locator('#panLegend').is_visible()
        assert enter(p,'瓜吉利渔步')['states']['selected']==466
        tap(p,'.panGuide [data-trace]')
        assert ready(p)['states']['downstream']
        assert '埃尔阿格里托' in p.locator('#drawer').inner_text()
        tap(p,'#drawer [data-do=geoBack]')
        assert ready(p)['states']['selected']==466
        tap(p,'.panGuide [data-area=salinas]')
        for x,y,z,words in [(-102.3921,22.9504,10,'间歇汇流'),
                           (-102.4132,22.8974,11,'间歇汇流'),
                           (-102.4196,22.8988,13,'间歇汇流'),
                           (-102.1625,23.31998,12,'圣克拉拉盐湖'),
                           (-102.27056,23.17764,12,'埃尔阿格里托'),
                           (-102.73742,23.23739,11,'圣安娜湖')]:
            jump(p,f'#view={x},{y},{z}')
            title,note=read([x,y])
            assert words in title,(words,title,note)
            if z==13:assert teal_at_center()>0,(x,y)
            if '水面' in title:assert '频率' in note and '水深不详' in note
        for feature in [r for r in jread(DATA/'landmarks.json') if r.get('salt') and r['salt']!=8]:
            jump(p,'#landmark='+feature['id'])
            text=read([feature['lon'],feature['lat']])[0]
            assert feature['name'] in text,(feature['id'],text)
        jump(p,'#view=-102.46341,22.73479,12')
        assert '水库' not in read([-102.46341,22.73479])[0]
        # Test inside the individual gated features, away from shared ends.
        for x,y in [(-88.5924,19.5896),(-88.6663,20.2604)]:
            counts=[]
            for layer in ['', '&runoff=1','']:
                jump(p,f'#view={x},{y},12'+layer)
                title=read([x,y])[0]
                assert ('推测汇流线' in title)==bool(layer),(x,y,title,layer)
                counts.append(teal_at_center())
            assert counts[0]==counts[2]<counts[1],(x,y,counts)
        for x,y in JOINS:
            jump(p,f'#view={x/1e4},{y/1e4},11')
            title=read([x/1e4,y/1e4])[0]
            assert '河道' in title,(x,y,title)
        assert not errors,errors
        print('mobile' if mobile else 'desktop','plateau, weather-dependent rivers, 14 pans and 8 joins passed')
    finally:
        ctx.close()


if __name__=='__main__':
    check()
    if '--browser' in sys.argv:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            for mobile in (False,True):
                br=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.environ.get('CHANNEL','msedge'))
                try:run_browser(br,mobile)
                finally:br.close()
                assert not br.is_connected()
