"""Exercise the public name directory, independently of any reading copy.

Run python tests/names.py for cross-links. Add --browser for UI checks.
These tests use the local HTML and local packets only.
"""
from pathlib import Path
from collections import Counter
import json, re, sys, os
ROOT=Path(__file__).resolve().parents[1]
def read(file):
    return json.loads((ROOT/'data'/(file+'.json')).read_bytes())
STORY=read('story')
P,R=STORY['P'],STORY['routes']
terms=read('gazetteer')
lex={t['id']:t for t in terms}
by_name={t['name']:t['id'] for t in terms}
mentions=read('mentions')
reading=read('reading')

def numbers(text):
    for a,b in re.findall(r'(\d+)(?:[-–](\d+))?',text):
        assert 1<=int(a)<=int(b or a)<=STORY['version'],text
        yield from range(int(a),int(b or a)+1)

def verify():
    entries=read('ming')['entries']
    guides={f['id']:f for f in read('author-views')}
    assert len(lex)==len(terms)==len(by_name)
    names=Counter([p['t'] for p in P]+list(by_name))
    assert all(n==1 for n in names.values()),[k for k,n in names.items() if n>1]
    for t in terms:
        assert re.fullmatch(r'term-[0-9a-f]{10}',t['id']) and 'co' not in t
        assert sum(map(bool,(t['anchors'],t.get('unlocated'),t.get('mingArea'))))==1,t['name']
        if 'mingArea' in t:
            ref=entries[t['mingArea']]
            assert ref['term']==t['id'] and ref['name']==t['name'] and ref['co']
            assert '虚线' in t['basisNote']
        if t.get('unlocated'):
            assert '地望待考' in t['type'] and not t.get('labels')
        assert all(isinstance(i,int) and 0<=i<len(P) for i in t['anchors'])
        assert len(t['anchors'])==len(set(t['anchors']))
        assert t['name'] and t['note'] and t['region'] and t['type'], t
        if 'mapGuide' in t:
            assert t['mapGuide'] in guides,t
            if 'mapPart' in t:
                assert t['mapPart'] in {v[0] for v in guides[t['mapGuide']]['compareViews']},t
        if t['chapters']:
            assert list(numbers(t['chapters'])),t
        else:
            # No inferred chapter or point for a caption documented only on a map.
            assert t.get('mapGuide') in guides and 'site' not in t and t['id'] not in mentions,t
            assert t['anchors'] or t.get('unlocated'),t
        if 'encounters' in t:
            visits=t['encounters']
            assert visits[0]['key']=='base' and len({x['key'] for x in visits})==len(visits)
            r=R[t['route']-1];j=t['stop']-1
            assert t['anchors']==[r['pts'][j]]
            assert list(numbers(t['chapters']))==[n for x in visits for n in numbers(x['chapters'])]
            assert set(numbers(t['chapters']))<=set(numbers(r['episodes'][j][0]))
            for e in visits:
                assert 0<=e['other']<len(P) and e['text'] and list(numbers(e['refs']))
                assert set(e['keys'].split())<=set(t['aliases'].split())
    def lookup(k):
        if k in lex:return lex[k]
        assert str(int(k))==str(k) and 0<=int(k)<len(P)
        return P[int(k)]
    for j,p in enumerate(P):
        assert p['index']==j and -180<=p['co'][0]<=180 and -85<p['co'][1]<85,p['t']
        assert p['basis'] and p['v'] and p['info'] and p['geo']
    for c in STORY['clues']:
        assert len(c) in (6,7,8) and 0<c[0]<=c[1]<=STORY['version'],c[:3]
        assert all(isinstance(i,int) and 0<=i<len(P)for i in c[4])
        if len(c)==8:assert all(k in lex for k in c[7])
    chapters=set();hits=0
    for k,ns in mentions.items():
        lookup(k)
        ids=list(numbers(ns))
        assert ids and sorted(set(ids))==ids and ids[-1]<=1760
        chapters.update(ids);hits+=len(ids)
    for k,items in reading['aliases'].items():
        seen=set()
        for w,ns in items:
            assert w in lookup(k)['aliases'].split(), (k,w)
            ids=set(numbers(ns))
            assert ids and not seen&ids and ids<=set(numbers(mentions[k]))
            seen.update(ids)
    assert sorted(map(int,reading['parts']))==[551,787,788,1132,1423]
    for n,parts in reading['parts'].items():
        assert len(parts)==2
        for j,(title,keys) in enumerate(parts,1):
            assert title and any(type(k)==int for k in keys)
            primary,note=reading['partFocus'][n+'-'+str(j)]
            assert primary and len(primary)==len(set(primary)) and note
            assert all(type(i)==int and 0<=i<len(P) for i in primary)
            assert all(int(n) in numbers(mentions[str(k)])for k in keys)
    for pid,yes,no in [(478,[1461],[]),(479,[1475,1476],[]),(655,[1192,1195],[]),
                       (528,[1157,1158],[]),(320,[1506],[567,1647]),(324,[1207],[]),
                       (46,[614,629,697],[506,617]),(111,[506,617],[614,629,697,825,969]),
                       (327,[3,4],[434,850]),(462,[1537,1538,1539],[]),
                       (44,[1204],[1207]),(31,[],[1601]),(187,[],[1007]),
                       (36,[],[630,975]),(137,[630,975],[]),(61,[244,246],[245])]:
        chapters_for_pin=set(numbers(mentions.get(str(pid),'')))
        assert set(yes)<=chapters_for_pin and not set(no)&chapters_for_pin,(pid,chapters_for_pin)
    print(len(P),'mapped entries,',len(lex),'unmapped entries,',len(chapters),'numbered chapters with name mentions,',hits,'pairs')
    print(len(STORY['clues']),'notes and',sum(map(len,reading['aliases'].values())),'alternate forms')

def search_all(p):
    # Use the real result DOM. Restrict the batch to a few queries per frame.
    direct=[[x['t'],'spot',str(x['index'])] for x in P]+[[t['name'],'figure',t['id']] for t in terms]
    bad=[];slow=[];times=[]
    check="""qs=>{
     const input=document.querySelector('#search'), drawer=document.querySelector('#drawer');
     const failures=[],timing=[];
     for(const [q,type,key]of qs){
       const start=performance.now();
       input.value=q;
       input.dispatchEvent(new Event('input',{bubbles:true}));
       const rows=[...drawer.querySelectorAll('[data-spot],[data-figure],[data-landmark],[data-district],[data-area],[data-route]')];
       timing.push(performance.now()-start);
       const i=rows.findIndex(b=>b.dataset[type]===key);
       if(i<0)failures.push([q,key,i,rows[0]?.innerText]);
       else if(i>0)failures.push([q,key,i,rows[0]?.innerText.slice(0,24)]);
     }
     return [failures,timing];
    }"""
    for offset in range(0,len(direct),40):
        failed,tt=p.evaluate(check,direct[offset:offset+40])
        bad.extend(f for f in failed if f[2]<0)
        slow.extend(f for f in failed if f[2]>0)
        times.extend(tt)
    print('Search',len(direct),'missing',len(bad),'other first',len(slow),'p95 ms',round(sorted(times)[int(len(times)*.95)],1),flush=True)
    if slow:print('Other first',slow[:18],flush=True)
    assert not bad,bad[:10]
    # Dedicated layer entries may intentionally be ranked before a homonym.
    forms=[[name,'spot' if k.isdecimal() else 'figure',k] for k,values in reading['aliases'].items() for name,_ in values]
    for x in [*P,*terms]:
        key=['spot',str(x['index'])] if 'index' in x else ['figure',x['id']]
        forms.extend([[w,*key] for w in x.get('aliases','').split() if len(w)>1 and re.search(r'[一-鿿]',w)])
    forms=list(dict.fromkeys(tuple(v) for v in forms))
    for offset in range(0,len(forms),40):
        failed,_=p.evaluate(check,forms[offset:offset+40])
        assert not any(r[2]<0 for r in failed),[r for r in failed if r[2]<0][:4]
    print('Found',len(forms),'alias and name pairs')
    return slow

def read_all(p):
    # Open all articles and verify their anchors without making an external request.
    rows=[[k,t['name'],t['anchors']+([t['encounters'][0]['other']] if 'encounters' in t else [])]
          for k,t in lex.items()]
    for at in range(0,len(rows),24):
        wrong=p.evaluate("""rows=>{
          const input=document.querySelector('#search'), drawer=document.querySelector('#drawer'),bad=[];
          for(const [k,title,anchors] of rows){
            input.value=title;input.dispatchEvent(new Event('input',{bubbles:true}));
            drawer.querySelector('[data-figure="'+k+'"]').click();
            const now=drawer.querySelector('h1')?.textContent;
            const ids=[...drawer.querySelectorAll('article [data-spot]')].map(b=>+b.dataset.spot);
            if(now!==title||String(ids)!==String(anchors)||!drawer.querySelector('article .basisNote')||
               drawer.scrollWidth>drawer.clientWidth+1||[...drawer.querySelectorAll('svg')].some(e=>e.clientWidth>44))bad.push([k,now,title,ids]);
          }
          return bad;
        }""",rows[at:at+24])
        assert not wrong,wrong[:5]
    print('Opened',len(rows),'region and reference cards')

def browser():
    from reader_check import WEB,serve,ready,open_map,tap,progress,copy_link
    from guides import jump,enter
    from playwright.sync_api import sync_playwright
    local=(ROOT/'dist/aztec-immortal-map.html').as_uri()
    with sync_playwright() as pw:
        for mobile in [False,True]:
            engine=pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(channel=os.environ.get('CHANNEL')or None,headless=True,args=['--disable-background-networking'])
            try:
                ctx=engine.new_context(offline=True,is_mobile=mobile,has_touch=True,device_scale_factor=2 if mobile else 1,reduced_motion='reduce',service_workers='block')
                ctx.set_default_timeout(7000)
                ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;Object.defineProperty(navigator,'clipboard',{value:undefined})")
                logs=[];packs=[]
                ctx.on('weberror',lambda e:logs.append(str(e.error)))
                ctx.on('console',lambda e:logs.append(e.text[:145])if e.type=='error' else None)
                def record(r):
                    u=r.request.url
                    if '/overlays/'in u:packs.append(u)
                    serve(r)
                if mobile:ctx.route('**/*',record)
                else:ctx.on('request',lambda q:logs.append(q.url[:120])if q.url.startswith(('https:','http:')) else None)
                w,h=(390,844)if mobile else (1320,826)
                p=open_map(ctx,WEB if mobile else local,w,h)
                assert not packs
                warnings=search_all(p)
                read_all(p)
                ready(p)
                check_interactions(p,ready,jump,tap,enter,progress,copy_link)
                if mobile:assert sum('/tracks-' in u for u in packs)==1,packs
                assert not logs,logs[:6]
                ctx.close()
                print('PASS',w,h,'terms, repeated chapters, detours, migrated links')
            finally:
                engine.close()
            assert not engine.is_connected()


def check_interactions(p,ready,jump,tap,enter,progress,copy_link):
    for q,attr,name,number in (
            ('死亡大陆','data-figure="term-563dc9f990"','冰雪半岛','1249'),
            ('寒沼大部落','data-spot="215"','北余寒沼部','1295'),
            ('北岛诸部','data-figure="term-789de5c977"','北岛阿伊努','1252')):
        p.locator('#search').fill(q)
        label=p.locator(f'#drawer .item[{attr}]').first.inner_text()
        assert all(w in label for w in (q,name,number)),label
    # The same river mouth was used on three occasions. Search and share
    # each separately, without replacing an unrelated active trip.
    market=by_name['尻别川口的金符交易']
    for query,part,phrase in [('交易金符和工匠','base','松下铁助'),('金符','base','羊蹄山'),
                              ('工匠','base','四块金符'),('蛎崎光广','base','义广'),('獨臂鐵匠','smith','铁田宗义'),
                              ('铁田宗义','smith','二十斤黄金'),('81 名工匠','party','1489')]:
        s=enter(p,query)
        assert s['states']['figure']==market and s['states']['compare']==part,(query,s['states'])
        assert phrase in p.locator('.encounterText').inner_text()
    here=s['view']
    for part,number in [('base',1315),('smith',1421),('party',1489)]:
        s=tap(p,'[data-viewtheme="'+part+'"]')
        assert s['view']==here and s['states']['compare']==part
        assert p.locator('.encounterText [data-spot]').evaluate_all(
            'rows=>rows.map(el=>+el.dataset.spot)')==[228,{'base':665,'smith':227,'party':235}[part]]
        assert p.locator('.encounterText [data-chapter="%d"]'%number).count()==1
    tap(p,'.guideHeader [data-do=copyLink]')
    u=p.locator('#manualLink:visible').input_value()
    assert 'figure='+market in u and 'compare=party' in u,u
    s=tap(p,'#drawer [data-visit="4,8"]')
    assert progress(s)==(4,8,228)
    if s['width']==390:
        bar=p.locator('#foot').bounding_box()
        x,y=bar['x'],bar['y']
        for _,name,_,_,(l,t,r,b),_ in s['labels']:
            assert min(x+bar['width'],r)<=max(x,l) or min(y+bar['height'],b)<=max(y,t),name
    s=jump(p,'#route=29&stop=7&figure='+market+'&compare=smith')
    assert s['states']['compare']=='smith' and progress(s)[:2]==(28,6)
    assert progress(tap(p,'#drawer [data-do=resume]'))==(28,6,147)
    for n,part in [(1315,'base'),(1421,'smith'),(1489,'party')]:
        jump(p,'#figure=chapter-'+str(n))
        s=tap(p,'#drawer [data-figure="'+market+'"]')
        assert s['states']['compare']==part,(n,s['states'])
    jump(p,'#figure=chapter-1487')
    assert p.locator('.chapterPoints [data-spot="313"]').count()==1
    assert not p.locator('#drawer [data-spot="228"]').count()
    for query in ('尤卡坦','奴儿干','埃卡布','里斯本'):
        p.locator('#search').fill(query)
        tabs=p.locator('.findBar button')
        assert tabs.count()>1,query
        for j in reversed(range(tabs.count())):
            tabs.nth(j).tap()
            visible=p.evaluate("""()=>{
              const active=document.activeElement,drawer=document.querySelector('#drawer');
              const y=active.getBoundingClientRect().top;
              return active.matches('.item,.chapterRef') && y>=drawer.querySelector('.panelTop').getBoundingClientRect().bottom-1 &&
                y<drawer.getBoundingClientRect().bottom;
            }""")
            assert visible,(query,j)
    p.locator('#search').fill('亚卡塔斯')
    assert p.locator('#drawer .termRow').count()>=2
    assert p.locator('#drawer').inner_text().count('书中地名 · 查方位')==1
    assert '风之宫' in p.locator('#drawer .termRow').first.inner_text()
    for label,i in [('滿涇衛',478),('福餘衛',479),('哈兒蠻衛',239),
                    ('金湾城入海口',453),('N55，W131',199),('N47°，E143°',217)]:
        s=enter(p,label)
        assert progress(s)[2]==i,(label,progress(s),s.get('selection'))
    for query,kind,key in [('第1475章 福余卫','spot','479'),('第1552章 牛满河','figure',by_name['牛满河']),
                           ('第1703章 怀远堂','figure',by_name['怀远堂']),
                           ('第557章 树蛇宫殿','figure',by_name['树蛇宫殿']),
                           ('第716章 云蛇神庙','figure',by_name['云蛇神庙']),
                           ('第226章 羽蛇群岛','figure',by_name['羽蛇群岛'])]:
        p.locator('#search').fill(query)
        assert p.locator(f'#drawer [data-{kind}="{key}"]').count()==1,query
        assert p.locator('#drawer .item').first.get_attribute('data-'+kind)==key,query
    for title in ['羽蛇群岛','雨雾之地']:
        p.locator('#search').fill(title)
        before=ready(p)
        p.locator(f'#drawer [data-figure="{by_name[title]}"]').first.click()
        after=ready(p)
        assert before['view']==after['view'],title
        assert '没有足够依据' in p.locator('article .basisNote').inner_text()
        assert p.locator('#drawer [data-fitfig], #drawer article [data-spot]').count()==0
    for pair,ids in [('满泾卫和哈儿蛮卫',[478,239]),('哈儿蛮卫、满泾卫',[239,478])]:
        p.locator('#search').fill(pair)
        assert p.locator('#drawer .item[data-spot]').evaluate_all("rs=>rs.map(r=>+r.dataset.spot)")==ids,pair
    for sysname,label in [('牛满河土鲁亭山卫','土鲁亭山卫'),('恨古河朵儿必河卫','朵儿必河卫'),
                          ('兩顆衛印','两枚卫印与开原贡单'),('莲华王院本堂','三十三间堂')]:
        assert enter(p,sysname)['states']['figure']==by_name[label],sysname
    # A homonym is not a second name for the Pánuco settlement.
    p.locator('#search').fill('水塔城')
    assert '读音相近' in p.locator('#drawer').inner_text() and p.locator('#drawer [data-spot="133"]').count()==1
    assert enter(p,'買馬')['states']['figure']=='horses'
    assert p.locator('.readingSteps button').count()==6
    for j,label in [(2,'商议去福余卫'),(5,'黑河边谈买马')]:
        s=tap(p,'.readingSteps [data-figure="horses-%d"]'%j)
        assert s['states']['figure']=='horses-'+str(j)
        assert label in p.locator('#drawer').inner_text()
        assert p.locator('.readingSteps svg').evaluate_all('ss=>ss.every(e=>e.clientWidth<=25)')
    for n,step in [(1461,1),(1475,2),(1548,3),(1558,5),(1568,6)]:
        jump(p,'#figure=chapter-'+str(n))
        dst='horses-'+str(step)
        s=tap(p,'.chapterPoints [data-figure="'+dst+'"]')
        assert s['states']['figure']==dst
    for n,items in reading['parts'].items():
        jump(p,'#chapter='+n)
        assert p.locator('.chapterParts button').count()==2,n
        for j,(title,keys) in enumerate(items,1):
            key='chapter-'+n+'-'+str(j)
            s=tap(p,'.chapterParts [data-figure="'+key+'"]')
            assert s['states']['figure']==key
            pts=p.locator('article .chapterPoints [data-spot]').evaluate_all("els=>els.map(e=>+e.dataset.spot)")
            primary,note=reading['partFocus'][n+'-'+str(j)]
            assert pts==primary,(key,pts,primary)
            other=p.locator('article .chapterAside [data-spot]').evaluate_all("els=>els.map(e=>+e.dataset.spot)")
            assert other==[i for i in keys if type(i)==int and i not in pts],(key,other,keys)
            assert p.locator('article .compareNote').inner_text()==note
            if n=='1423':assert pts==[228] and 731 in other and 220 not in other  # Kyoto, not the Kamo River stop
            if n=='1132':assert (266 in pts)==(j==2)
            assert title in p.locator('#drawer h1').inner_text()
    jump(p,'#figure=chapter-1461')
    assert '神威大学（钦聪灿）' in p.locator('#drawer').inner_text()
    key=by_name['忽里平寨']
    s=jump(p,'#route=29&stop=7&figure='+key)
    assert s['states']['figure']==key and progress(s)[:2]==(28,6)
    tap(p,'#drawer [data-bookmark="'+key+'"]')
    assert p.locator('#drawer [data-bookmark="'+key+'"]').get_attribute('aria-pressed')=='true'
    tap(p,'.guideHeader [data-do=copyLink]')
    u=p.locator('#manualLink:visible').input_value()
    assert 'figure='+key in u and 'stop=7' in u,u
    s=tap(p,'#drawer [data-do=resume]')
    assert progress(s)==(28,6,147),progress(s)
    for route,old,i,place in [(8,9,9,273),(8,10,11,274),(9,1,1,275),(9,10,11,284),(9,11,14,285),(9,18,21,274)]:
        s=jump(p,'#route=%s&stop=%s'%(route,old))
        assert progress(s)==(route-1,i,place),progress(s)
    for route,j in [(8,9),(8,11),(9,1),(9,13),(9,14)]:
        s=jump(p,'#route=%s&stop=%s&edition=3'%(route,j))
        assert progress(s)==(route-1,j-1,R[route-1]['pts'][j-1]),progress(s)
        u=copy_link(p)
        assert 'edition=3' in u and 'stop='+str(j) in u,u

if __name__=='__main__':
    verify()
    if '--browser' in sys.argv:
        browser()
