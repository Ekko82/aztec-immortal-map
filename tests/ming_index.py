"""Ming gazetteer, the actual tribute detour and the chapter 1672 UI.
python tests/ming_index.py --browser   (Chromium/Edge, WebKit, no live requests)
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(key):
    return json.loads((ROOT/'data'/(key+'.json')).read_bytes())


DOC = read('ming')
ENTRIES = DOC['entries']
STORY = read('story')
PLACES = STORY['P']
FUTI = 'term-e17d4cefe4'


def count_table():
    assert {k[0] for k in ENTRIES} == set(DOC['books'])
    groups = Counter(v['kind'] for k,v in ENTRIES.items() if k.startswith('n') and k!='nx-ula')
    assert groups == {'卫':384, '千户所':24, '站':7, '地面':7, '都司':1, '寨':1},groups
    assert len({ENTRIES['nw'+str(i)]['name'] for i in range(1,385)}) == 380
    offices = Counter(k[0] for k in ENTRIES if re.fullmatch('[hbj][0-9]+',k))
    assert offices == dict(h=392, b=949, j=52)
    assert sum(bool(re.match('[hbj]c',k)) for k in ENTRIES) == 57
    assert sum(bool(re.match('[hbj]x',k)) for k in ENTRIES) == 24
    geography = [k for k in ENTRIES if re.fullmatch(r'd4[0-6]-\d+(?:-\d+)?',k)]
    assert len(geography)==2014
    assert sum(ENTRIES[k]['kind']=='县' for k in geography)==1173
    assert [(k,ENTRIES[k]['name']) for k in ['d41-165','d41-166','d41-167']] == [
        ('d41-165','三万卫'),('d41-166','辽海卫'),('d41-167','安乐州')]
    assert all(ENTRIES[k]['p']==262 and ENTRIES[k]['area']=='辽东' for k in ('d41-165','d41-166','d41-167'))
    # The Fushun guard office was in the town. The gate east of it is
    # the story stop, which keeps the original position in the itinerary.
    for key in ('d41-161-a6','b521'):
        assert ENTRIES[key]['p']==871 and not ENTRIES[key].get('related')
    # The three passages identify a river. The local yard is an indirect locator.
    for key in ('c9-p872','f174-p872','f332-p872'):
        r=ENTRIES[key]
        assert r['name']=='松花江' and r['p']==872 and r['related']
    mention=read('mentions')
    assert 'term-b8d4a09321' not in mention and mention['872']=='1330,1465,1470-1471,1473-1474,1651,1676,1693,1696-1697,1699-1701'
    # The author's return map changes transport at the shipyard. The
    # cliff inscription remains a geographical reference only.
    assert [(j,r['pts'].index(872)) for j,r in enumerate(STORY['routes']) if 872 in r['pts']]==[(3,1)]
    assert not any(873 in r['pts'] for r in STORY['routes'])
    assert STORY['routes'][3]['transfer'][0]==872
    assert ENTRIES['d41-161-a17']['p']==259
    assert PLACES[871]['co'][0] < PLACES[259]['co'][0]
    assert STORY['routes'][2]['pts'][21]==259 and 871 not in STORY['routes'][2]['pts']
    assert ENTRIES['d46-116'].get('p') is None and ENTRIES['d46-116']['parent']=='d46-113'
    assert ENTRIES['d42-285']['p']==687 and '兴城' not in ENTRIES['b962'].get('alias','')
    assert ENTRIES['d40-23']['unit']=='顺天府 · 通州'
    assert ENTRIES['d41-219']['unit']=='平阳府 · 蒲州'
    assert ENTRIES['d46-239']['unit']=='平越军民府'
    assert ENTRIES['d42-290']['early']==ENTRIES['d45-332']['early']=='尚未复置'
    assert ENTRIES['nw150']['name']=='兀剌卫' and ENTRIES['nw288']['name']=='兀剌河卫'
    assert ENTRIES['nw154']['p']==478 and PLACES[478]['periodLabel']==ENTRIES['nw154']['name']=='满径卫'
    terms = {g['id']:g for g in read('gazetteer')}
    assert terms['term-b8d4a09321']['anchors']==[872,873]
    counts = Counter()
    for k,r in ENTRIES.items():
        assert r['name'].strip() and r['refs'] and all(DOC['sources'][i][1].startswith(('https://','http://')) for i in r['refs']),k
        assert all(len(e)==4 and e[3] in r['refs'] for e in r.get('events',[])),k
        years=[ev[1] for ev in r.get('events',[]) if re.fullmatch('[0-9]{4}年',ev[1])]
        assert years==sorted(years),(k,years)
        if 'p' in r:
            assert 0<=r['p']<len(PLACES) and PLACES[r['p']]['index']==r['p'],k
        if 'term' in r:
            assert r['term'] in terms,k
        if 'co' in r:
            lon,lat = r['co']
            assert 70<lon<180 and 12<lat<75 and r.get('now'),k
        loc = r
        visited = {k}
        while 'parent' in loc and not ('p' in loc and loc.get('related')):
            key = loc['parent']
            assert key not in visited,(k,key)
            visited.add(key)
            loc = ENTRIES[key]
        hint = (k.startswith('n') or k=='d41-163') if 'co' in r else r.get('related')
        counts['text' if 'p' not in loc and 'co' not in loc else
               'nearby' if len(visited)>1 or hint else 'regional'] += 1
    print('Indexed',len(ENTRIES),'entries,',dict(counts))
    assert ENTRIES['nw160']['name']=='弗提卫' and ENTRIES['nw160']['p']==853
    assert ENTRIES['nw160']['year']=='1412年'
    assert {'1409年','1412年','1414年'}<={e[1] for e in read('history')['cards']['853']['events']}
    assert read('mentions')['853']=='1671-1676'
    assert 853 in terms[FUTI]['anchors']
    chapter = read('reading')['scenes']['1672']
    assert len(chapter)==3 and chapter[1][2]==[245,264,853]
    assert any(n<=1672<=m and 853 in ids for n,m,_,_,ids,*_ in STORY['clues'])
    assert 853 not in STORY['routes'][2]['pts']
    paths = read('guides')['routes']
    assert PLACES[245]['co'] in paths[2]['path'][0]
    assert paths[3]['path'][0].count(PLACES[264]['co'])==1
    assert all(seg[-1]!=PLACES[264]['co'] for seg in paths[3]['access'])


def search_names(p):
    # Use the production input handler, including title collisions, not a
    # second implementation of the search index. 40 results on the first page.
    by_name = defaultdict(list)
    for k,row in ENTRIES.items():
        by_name[row['name']].append(k)
    rows = list(by_name.items())
    for j in range(0,len(rows),50):
        missing = p.evaluate("""batch=>{
            const q=document.querySelector('#search'),d=document.querySelector('#drawer'),errors=[];
            for(const [name,ids] of batch){
              q.value='明史 '+name;
              q.dispatchEvent(new Event('input',{bubbles:true}));
              const hits=new Set(Array.from(d.querySelectorAll('[data-ming]'),el=>el.dataset.ming));
              for(const id of ids)if(!hits.has(id))errors.push([name,id,hits.size]);
            }
            return errors
        }""",rows[j:j+50])
        assert not missing,missing[:8]
    print(len(rows),'titles,',len(ENTRIES),'search results verified')


def check_ui(p,mob,site):
    from guides import jump
    from reader_check import ready,progress,copy_link,tap
    from routes import validate_labels
    q = p.locator('#search')
    panel = p.locator('#drawer')
    for query,n in [('弗提卫',853),('弗提衛',853),('松花江口的弗提卫',853),('满境卫',478),('满泾卫',478),('福余卫',479)]:
        q.fill(query)
        e=panel.locator('[data-spot],[data-figure],[data-ming]').first
        assert e.get_attribute('data-spot')==str(n),(query,e.inner_text())
    for query,idx,title in [
        ('吉林船厂',872,'吉林造船厂'),('吉林市造船厂',872,'吉林造船厂'),
        ('吉林造船厂',872,'吉林造船厂'),('温德河口',872,'吉林造船厂'),
        ('1697 吉林船厂',872,'吉林造船厂'),('刘清题刻',873,'阿什哈达摩崖'),
        ('吉林乌拉',263,'海西乌拉部'),
        ('抚顺',871,'抚顺城'),('抚顺所',871,'抚顺城'),('撫順千戶所',871,'抚顺城'),
        ('抚顺市',871,'抚顺城'),('1330 抚顺',871,'抚顺城'),('抚顺马市',259,'抚顺关'),
        ('1687 抚顺',259,'抚顺关'),('开原卫',262,'三万卫（开原卫）'),
        ('三万卫',262,'三万卫（开原卫）'),('開原',262,'三万卫（开原卫）'),
        ('满泾卫',478,'满径卫（满泾卫）')]:
        q.fill(query)
        e=panel.locator('[data-spot],[data-figure],[data-ming],[data-route]').first
        assert e.get_attribute('data-spot')==str(idx) and title in e.inner_text(), (query,e.inner_text())
    for query in ('1672 弗提卫','第1672章 弗提卫','弗提卫 第1672章','1672'):
        q.fill(query)
        assert panel.locator('[data-spot="853"]').count(),query
    tap(p,'[data-chapter-map="1672"]')
    for j,ids in enumerate(([245],[245,264,853],[853,248,263,252])):
        if j:tap(p,f'.chapterHead [data-viewtheme="scene{j+1}"]')
        assert panel.locator('.chapterPoints [data-spot]').evaluate_all('a=>a.map(x=>+x.dataset.spot)')==ids
        validate_labels(ready(p))
    s=tap(p,'.chapterPoints [data-spot="853"]')
    assert s['selection']=='弗提卫' and abs(s['view']['x']-131.94)<1.8
    assert p.locator('.hist:visible').count()
    s=tap(p,'[data-ming=nw160]')
    assert s['ming']=='nw160'
    text=panel.inner_text()
    assert '1412' in text and '1409' in text and '1414' in text and '大屯' in text,text
    assert panel.locator('.msSource a[href^="https:"]').count()>=4
    assert panel.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    for query,key in [('明史 弗提卫 1409年','nw160'),('明史 三万卫 洪武20年','d41-165'),
                      ('明史 三万卫 1387','d41-165'),('明史 京师 永乐十九年','d40-9'),
                      ('明史 河渠志 清江浦','r85-p748'),('明史 列传 鸦鹘关','f259-p253')]:
        q.fill(query)
        assert panel.locator(f'[data-ming="{key}"]').count(),query
    q.fill('明史·辽东都司')
    assert panel.locator('[data-ming=d41-165]').count()
    tap(p,'[data-ming=d41-165]')
    assert '三万卫' in panel.locator('h1').inner_text() and panel.locator('[data-ming=d41-166]').count()
    tap(p,'[data-ms-back]')
    assert q.input_value()=='明史·辽东都司'
    before=ready(p)
    q.fill('明史 兀剌河卫')
    after=tap(p,'[data-ming=nw288]')
    assert after['view']==before['view'] and '地望待考' in panel.inner_text()
    s=jump(p,'#ming=d40-23')
    assert s['ming']=='d40-23' and '通州' in panel.inner_text() and '参照' in panel.inner_text()
    q.fill('明史')
    s=tap(p,'[data-ms-pan]')
    assert s['pane']!='search'
    s=jump(p,'#view=118,34,6&mnames=1')
    validate_labels(s)
    names={t[1] for t in s['labels']}
    assert len([n for n in names if n.endswith('府')])>=2,names
    if site:assert 'mnames=1' in copy_link(p)
    s=jump(p,'#route=3&stop=8')
    assert progress(s)==(2,7,245),progress(s)
    q.fill('明史 弗提卫')
    s=tap(p,'[data-ming=nw160]')
    assert progress(s)==(2,7,-1) and s['ming']=='nw160',progress(s)
    if site:
        link=copy_link(p)
        assert all(w in link for w in ('route=3','stop=8','ming=nw160')),link
        jump(p,'#place=1')
        s=jump(p,'#'+link.split('#')[1])
        assert progress(s)==(2,7,-1) and s['ming']=='nw160',progress(s)
    s=tap(p,'#drawer [data-do=close]')
    assert progress(s)[:2]==(2,7) and not s['ming']
    s=jump(p,'#place=854')
    assert s['selection']=='弗提卫'
    validate_labels(s)
    q.fill('明史 吉林造船厂')
    assert {e.get_attribute('data-ming') for e in panel.locator('[data-ming]').all()}=={'c9-p872','f174-p872','f332-p872'}
    s=tap(p,'[data-ming=f174-p872]')
    assert {'吉林造船厂','阿什哈达摩崖','温德河','松花江吉林段'} <= {t[1] for t in s['labels']}
    validate_labels(s)
    s=jump(p,'#figure=term-b8d4a09321')
    assert {'吉林造船厂','阿什哈达摩崖'} <= {t[1] for t in s['labels']}
    s=jump(p,'#place=873')
    assert s['selection']=='吉林造船厂'
    assert tap(p,'#travel .signal [data-spot="873"]')['selection']=='阿什哈达摩崖'
    assert tap(p,'#travel .signal [data-spot="872"]')['selection']=='吉林造船厂'
    for fragment,expected in [
        ('#place=263',{262:'三万卫（开原卫）'}),
        ('#place=479',{478:'满径卫（满泾卫）'}),
        ('#place=264',{263:'海西乌拉部',872:'吉林造船厂'}),
        ('#place=873',{872:'吉林造船厂',873:'阿什哈达摩崖',263:'海西乌拉部'}),
        ('#place=872',{871:'抚顺城',259:'抚顺关'})]:
        s=jump(p,fragment)
        assert expected.items()<=dict(x[:2] for x in s['labels']).items(),fragment
        assert next(iter(expected.values()))==p.locator('#travel .spot h1').first.inner_text()
        validate_labels(s)
    s=tap(p,'#travel .signal [data-spot="259"]')
    assert s['selection']=='抚顺关'
    s=jump(p,'#route=3&stop=22')
    assert progress(s)==(2,21,259)
    s=tap(p,'#travel .signal [data-spot="871"]')
    assert progress(s)==(2,21,871),progress(s)
    assert progress(tap(p,'#travel [data-do=previousPlace]'))==(2,21,259)
    # Start from the crowded regional view, not just the yard's own close-up.
    pair={263:'海西乌拉部',872:'吉林造船厂'}
    for z in (5.4,6.5,8.08,8.4,8.8,10):
        s=jump(p,f'#view=126.55,43.84,{z}')
        labels={i:(name,x,y) for i,name,x,y in validate_labels(s)}
        assert all(labels.get(i,(None,))[0]==name for i,name in pair.items()),z
        if z in (6.5,8.4):
            for idx in (872,263):
                p.touchscreen.tap(*labels[idx][1:])
                # Single taps wait for the double-tap window to close.
                p.wait_for_function('i=>readAtlas().states.selected===i',arg=idx)
                assert ready(p)['selection']==pair[idx],(z,idx)
                jump(p,'#place=854')
                s=jump(p,f'#view=126.55,43.84,{z}')
    q.fill('海西乌拉布')
    s=tap(p,'#drawer [data-spot="263"]')
    assert s['selection']==pair[263] and pair.items()<=dict(t[:2] for t in s['labels']).items()
    shortcut='#travel .signal [data-spot="872"]'
    assert p.locator(shortcut).evaluate('e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}')
    assert tap(p,shortcut)['selection']==pair[872]
    assert tap(p,'#travel [data-do=previousPlace]')['selection']==pair[263]
    step=STORY['routes'][3]['pts'].index(263)
    s=jump(p,f'#route=4&stop={step+1}&edition=4')
    assert progress(s)==(3,step,263)
    assert progress(tap(p,shortcut))==(3,step,872)
    assert progress(tap(p,'#travel [data-do=previousPlace]'))==(3,step,263)
    if not mob and not site:search_names(p)
    print('PASS', 'phone' if mob else 'desktop','web' if site else 'offline')


def browser():
    import os
    from playwright.sync_api import sync_playwright
    from reader_check import serve,WEB,open_map,ready,tap
    from guides import jump
    with sync_playwright() as pw:
        for mob in (False,True):
            engine=pw.webkit.launch(headless=True) if mob else pw.chromium.launch(
                channel=os.getenv('CHANNEL') or None,headless=True,args=['--disable-background-networking'])
            try:
                for site in (True,False):
                    errors=[];requests=[]
                    ctx=engine.new_context(offline=True,has_touch=True,is_mobile=mob,device_scale_factor=2 if mob else 1,
                                           service_workers='block',reduced_motion='reduce')
                    try:
                        ctx.add_init_script("window.__atlasProbe=f=>window.readAtlas=f;Object.defineProperty(navigator,'clipboard',{value:undefined})")
                        ctx.set_default_timeout(8000)
                        ctx.on('weberror',lambda err:errors.append(str(err.error)))
                        fail='ming' if site else None
                        def respond(route):
                            u=route.request.url
                            if u.startswith(('http:','https:')):requests.append(u)
                            if fail and '/overlays/'+fail+'-' in u:return route.abort()
                            serve(route)
                        if site:ctx.route('**/*',respond)
                        else:ctx.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http:','https:')) else None)
                        edition='aztec-immortal-map'+('-lite' if mob else '')+'.html'
                        p=open_map(ctx,WEB if site else (ROOT/'dist'/edition).as_uri(),*((390,844) if mob else (1280,790)))
                        if site:
                            assert not any('/overlays/history-' in x or '/overlays/ming-' in x for x in requests)
                            jump(p,'#ming=nw160')
                            p.locator('[data-retry-history]').first.wait_for()
                            jump(p,'#ming=nw154')
                            fail=False
                            tap(p,'[data-retry-history]')
                            p.locator('.msSource').wait_for()
                            assert p.locator('#drawer h1').inner_text()=='满径卫'
                            assert any('/overlays/ming-' in x for x in requests)
                            assert not any('/overlays/history-' in x for x in requests)
                            fail='history'
                            jump(p,'#place=854')
                            p.locator('[data-retry-history="history"]').first.wait_for()
                            jump(p,'#place=479')
                            fail=None
                            tap(p,'[data-retry-history="history"]')
                            p.locator('.hist[data-history="478"] .histTop').first.wait_for()
                            assert any('/overlays/history-' in x for x in requests)
                        check_ui(p,mob,site)
                        assert not errors,errors
                        assert all(site and x.startswith(WEB) for x in requests),requests[:2]
                    finally:ctx.close()
            finally:
                engine.close()
                assert not engine.is_connected()


if __name__=='__main__':
    count_table()
    if '--browser' in sys.argv:browser()
