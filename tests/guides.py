"""Walk through the author's guide, its story links and the Huang–Huai comparison.
The browser sees the public URL, fulfilled strictly from the working tree.
"""
import os
import json
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, serve, ready, open_map, tap, copy_link, progress
from routes import validate_labels

figures=json.loads((ROOT/'data/author-views.json').read_bytes())
places=json.loads((ROOT/'data/story.json').read_bytes())['P']
roads=json.loads((ROOT/'data/county-roads.json').read_bytes())
junctions=json.loads((ROOT/'data/huanghuai.json').read_bytes())['junctions']
by_id={f['id']:f for f in figures}
assert len(figures)==len(by_id)
original=set(["roads","alliance","balsas","river-road","four","portage","mixtec","totonac","gold-bay","trade","crow","coast","lowlands","ruins","clans","landfall","cuba"])
assert {f['id'] for f in figures if not f.get('source')}==original
assert all(f['zone'] in ('中美洲','北太平洋','加勒比海','东北亚') for f in figures if f.get('source'))
assert len(roads)==4
assert all(q['path'][0]==places[q['stops'][0]]['co'] and
           q['path'][-1]==places[q['stops'][-1]]['co'] for q in roads)

def enter(p, text):
    p.locator('#search').fill(text)
    p.locator('#search').press('Enter')
    return ready(p)

def jump(p,fragment):
    p.evaluate("""h=>new Promise(done=>{
      if(location.hash===h){done(true);return}
      window.addEventListener('hashchange',()=>done(true),{once:true});
      location.hash=h
    })""",fragment)
    return ready(p)

def visible(p,fig):
    s=ready(p)
    assert s['pane']=='figure' and s['states']['figure']==fig['id'],(fig['id'],s['pane'])
    validate_labels(s)
    names={e[0]:e[2:4] for e in s['labels']}
    missing=set(fig['points'])-names.keys()
    assert not missing,(fig['id'],missing,s['view'])
    hits=p.evaluate("pts=>pts.map(xy=>document.elementFromPoint(...xy)?.id)",
                    [names[i] for i in fig['points']])
    assert set(hits)=={'ink'},(fig['id'],hits)
    assert p.locator('#drawer').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    return s

def island_guides(ctx,p,w,h):
    # Names in the author's July map and subsequent story sites are distinct.
    f=by_id['cuba']
    assert f['id']=='cuba'
    island=[i for name,ids in f['sections'][:3] for i in ids]
    assert len(island)==len(set(island))==26
    assert island+[151]==f['points'] and not {158,272}.intersection(island)
    assert {places[i]['t'] for i in island} >= {'棕湾部','棕丘部','巴亚莫部','瓜塔部','林脊部','湖鸟部','原鸟部'}
    assert f['names']['151']=='尤卡木部' and not places[next(i for i in island if places[i]['t']=='巴亚莫部')]['n']
    assert enter(p,'古巴')['states']['figure']=='cuba'
    for v in f['compareViews']:
        key=v[0]
        ids=v[3] if len(v)>3 else f['points']
        tap(p,'#drawer [data-viewtheme="'+key+'"]')
        s=visible(p,{**f,'points':ids})
        assert s['states']['compare']==key
        assert set(map(int,p.locator('#drawer [data-spot]').evaluate_all('bs=>bs.map(b=>b.dataset.spot)')))==set(ids)
        if key=='islands':
            link=copy_link(p)
            assert 'figure=cuba' in link and 'compare=islands' in link
            tap(p,'#drawer [data-do=close]')
            q=open_map(ctx,link,w,h)
            assert visible(q,{**f,'points':ids})['states']['compare']==key
            q.close()
        if key=='mines':
            i=next(i for i in ids if places[i]['t']=='红镍土矿')
            assert tap(p,f'#drawer [data-spot="{i}"]')['selection']=='红镍土矿'
            back=tap(p,'#travel [data-do=previousPlace]')
            assert back['states']['compare']==key
            visible(p,{**f,'points':ids})
    jump(p,'#route=28&stop=18')
    tap(p,'#travel [data-figure=landfall]')
    s=tap(p,'#drawer [data-viewtheme=crossing]')
    assert s['states']['compare']=='crossing'
    visible(p,{**by_id['landfall'],'points':by_id['landfall']['compareViews'][1][3]})
    assert progress(tap(p,'#drawer [data-do=resume]'))==(27,17,151)
    jump(p,'#place=134')
    s=tap(p,'#travel [data-landmark=laguna-marland]')
    assert s['modern'] and not s['states']['layers']['modern']
    s=tap(p,'#drawer [data-do=geoBack]')
    assert s['selection']=='水獭城' and not s['modern']
    jump(p,'#figure=lowlands')
    a=tap(p,'#drawer [data-viewtheme=peoples]')
    assert a['districts'] and not a['states']['layers']['peoples']
    s=tap(p,'#drawer [data-viewtheme=base]')
    assert not s['districts'] and a['view']==s['view']

def guides(ctx,w,h):
    p=open_map(ctx,WEB,w,h)
    assert enter(p,'作者地图')['pane']=='figures'
    assert p.locator('#drawer [data-figure]').count()==len(figures)
    assert '740823477262483473' in p.locator('#drawer a').first.get_attribute('href')
    tap(p,'#drawer [data-figure=roads]')
    s=visible(p,figures[0])
    miles=[t for t in s['labels'] if t[1].endswith(' 里')]
    assert sorted(t[1] for t in miles)==['120 里','150 里','150 里','170 里']
    x,y=next(t[2:4] for t in miles if t[1]=='120 里')
    p.touchscreen.tap(x,y)
    p.locator('.roadNote').wait_for()
    assert p.locator('.roadNote').inner_text()==roads[1]['note']
    focus=ready(p)['view']
    url=copy_link(p)
    assert 'road=2' in url,url
    tap(p,'#drawer [data-do=close]')
    assert p.locator('.roadNote').inner_text()==roads[1]['note']
    q=open_map(ctx,url,w,h)
    assert ready(q)['states']['road']==1 and abs(ready(q)['view']['z']-focus['z'])<.001
    assert q.locator('.roadNote').inner_text()==roads[1]['note']
    q.close()
    for i,q in enumerate(roads):
        tap(p,f'#drawer [data-road="{i}"]')
        assert p.locator('#drawer .roadNote').inner_text()==q['note']
        assert p.locator('#drawer [data-fitfig]').evaluate("""b=>{
          const r=b.getBoundingClientRect();
          return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }""")
    tap(p,'#drawer [data-fitfig]')
    visible(p,figures[0])
    shared=copy_link(p)
    assert 'figure=roads' in shared and 'screen=' in shared,shared
    tap(p,'#drawer [data-do=close]')
    for i,f in enumerate(figures):
        if i:tap(p,'#drawer [aria-label="下一幅"]')
        s=visible(p,f)
        assert progress(s)==(-1,-1,-1)
        assert len(s['stations'])==0
    jump(p,'#figure=cuba')
    tap(p,'#drawer [aria-label="上一幅"]')
    visible(p,by_id['landfall'])
    s=tap(p,'#drawer [data-route="27"][data-start="17"]')
    assert progress(s)==(27,17,151),progress(s)
    assert p.locator('.episode').is_visible()
    # Look across the strait, then resume the same call instead of adding a stop.
    tap(p,'#travel [data-figure=landfall]')
    s=tap(p,'#drawer [data-spot="421"]')
    assert progress(s)==(27,17,421),progress(s)
    s=tap(p,'#travel [data-do=resume]')
    assert progress(s)==(27,17,151)
    s=tap(p,'#travel [data-do=next]')
    assert s['leg']==18
    jump(p,'#figure=clans')
    affiliation=lambda i:p.locator(f'.figurePairs [data-spot="{i}"] b').inner_text()
    subtitle=p.locator('.guideHeader .panelTop small')
    assert '1489' in subtitle.inner_text()
    assert affiliation(296)==affiliation(56)=='埃卡布'
    assert '1492' in p.locator('#drawer [data-route="28"]').inner_text()
    s=tap(p,'#drawer [data-viewtheme=polities]')
    assert '历史政区' in subtitle.inner_text() and '1489' not in subtitle.inner_text()
    assert affiliation(296)=='埃卡布' and affiliation(56)=='库萨米尔'
    assert s['states']['compare']=='polities' and not s['states']['layers']['polities']
    visible(p,by_id['clans'])
    view=s['view']
    s=tap(p,'#drawer [data-viewtheme=clans]')
    assert '1494' in subtitle.inner_text() and '1489' not in subtitle.inner_text()
    assert s['states']['compare']=='clans' and s['view']==view
    assert affiliation(296)=='伊希' and affiliation(56)=='燕岛' and affiliation(145)=='王室'
    assert len(s['districts']) and not s['states']['layers']['clans']
    assert 'compare=clans' in copy_link(p)
    tap(p,'#drawer [data-do=close]')
    s=tap(p,'#drawer [data-viewtheme=base]')
    assert '1489' in subtitle.inner_text()
    assert s['view']==view and not s['districts']
    assert affiliation(145)=='希乌' and affiliation(296)=='埃卡布'
    jump(p,'#figure=gold-bay')
    s=tap(p,'#drawer [data-chapter="704"]')
    assert s['pane']=='search' and '蛇湖村' in p.locator('#drawer').inner_text()
    jump(p,'#chapter=654')
    assert '草树城' in p.locator('#drawer').inner_text()
    jump(p,'#chapter=1794')
    assert '李文彬' in p.locator('#drawer').inner_text()
    island_guides(ctx,p,w,h)
    p.close()
    return shared

def basin(ctx,w,h):
    p=open_map(ctx,WEB+'#area=huanghuai&era=1495',w,h)
    start=ready(p)['view']
    def reading(points):
        return [q[0] for q in p.evaluate('q=>readAtlas(q).readings',points)]
    def era(year):
        s=tap(p,'#waterYears [data-year="'+year+'"]')
        assert s['view']==start and s['modern']==(year=='modern')
        assert p.locator('#waterYears [aria-pressed=true]').get_attribute('data-year')==year
        return s
    a=reading([junctions[k] for k in ['guide','mouth','zhangqiu']])
    assert '黄' in a[0] or '归德' in a[0],a
    era('1492')
    b=reading([junctions[k] for k in ['guide','zhangqiu']])
    assert b[0]!=a[0] and b[1]!=a[2],(a,b)
    era('modern')
    c=reading([junctions['mouth']])
    assert a[1]!=c[0],(a,c)
    era('1495')
    tap(p,'#waterYears [data-open=huang]')
    assert not tap(p,'#drawer [data-switch=canal]')['states']['layers']['canal']
    tap(p,'#drawer [data-do=close]')
    link=copy_link(p)
    assert 'canal=0' in link and 'era=1495' in link
    tap(p,'#drawer [data-do=close]')
    s=enter(p,'云梯关')
    assert 119.3<s['view']['x']<120.4 and not s['modern'],s['view']
    s=jump(p,'#view=117.4,33.6,5.6&era=modern')
    assert '淮河' in reading([[118.7418,33.0948]])[0]
    s=jump(p,'#area=valley')
    assert not s['modern'] and s['states']['layers']['canal']
    s=jump(p,'#area=world')
    validate_labels(s)
    assert abs(256*2**s['view']['z']-w)<1
    if h>w:
        assert '南极洲' in [t[1] for t in s['labels']]
        assert '北美洲' in [t[1] for t in s['labels']]
        assert 'view=' in copy_link(p)
        tap(p,'#drawer [data-do=close]')
        for k in ('mexico','pacific','huanghuai'):
            if k!='mexico':
                tap(p,'.top [data-open=regions]')
                tap(p,'#drawer [data-area=world]')
            s=tap(p,'#worldGuide [data-area="'+k+'"]')
            assert s['view']['z']>2 and not p.locator('#worldGuide').is_visible()
    jump(p,'#view=179.9,-79.79,4.1')
    a=reading([[179.96,-80],[-179.96,-80],[179.96,-84.7],[-179.96,-84.7]])
    assert all('冰架' in t for t in a[:2]) and all('陆地' in t for t in a[2:]),a
    p.close()

def run():
    links=[]
    with sync_playwright() as pw:
        for engine,w,h in [('chromium',1176,760),('webkit',390,844)]:
            br=pw.webkit.launch(headless=True) if engine=='webkit' else pw.chromium.launch(
                headless=True,channel=os.getenv('CHANNEL') or None,args=['--disable-background-networking'])
            errors=[]
            try:
                ctx=br.new_context(offline=True,is_mobile=engine=='webkit',has_touch=True,
                                   device_scale_factor=2 if w<760 else 1,
                                   reduced_motion='reduce',service_workers='block')
                ctx.route('**/*',serve)
                ctx.set_default_timeout(8000)
                ctx.add_init_script("""window.__atlasProbe=fn=>window.readAtlas=fn;
                    Object.defineProperty(navigator,'clipboard',{value:undefined})""")
                ctx.on('weberror',lambda e:errors.append(str(e.error)))
                links.append(guides(ctx,w,h))
                print(engine,len(figures),'guides,',sum(len(f['points']) for f in figures),'labels, four roads, chapter search, resume passed')
                if w<760:
                    p=open_map(ctx,links[0],w,h)
                    visible(p,figures[0])
                    p.set_viewport_size({'width':844,'height':390})
                    p.wait_for_function('readAtlas().width===844')
                    visible(p,figures[0])
                    p.set_viewport_size({'width':320,'height':568})
                    p.wait_for_function('readAtlas().width===320')
                    for layer in ['base','clans','polities']:
                        jump(p,'#figure=clans&compare='+layer)
                        visible(p,by_id['clans'])
                    jump(p,'#figure=cuba')
                    visible(p,by_id['cuba'])
                    p.close()
                    print(engine,'cross-screen sharing, rotation and compact guide passed')
                basin(ctx,w,h)
                print(engine,'three periods, fixed view, routes, search and shared layers passed')
                assert not errors,errors
                ctx.close()
            finally:
                br.close()
            assert not br.is_connected()

if __name__=='__main__':run()
