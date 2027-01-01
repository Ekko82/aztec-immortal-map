"""Keep the main HTML stream open while a reader navigates the early itinerary."""
import os,threading
from web import QA, ROOT, server, Silent, sync_playwright, ready

class Partial(Silent):
    advance=threading.Event()
    release=threading.Event()
    terrain=threading.Event()
    def copyfile(self,src,out):
        if self.path!='/':return super().copyfile(src,out)
        buf=src.read()
        first=buf.index(b'<script type="application/x-atlas-deflate" id="data">')
        middle=buf.index(b'<script type="application/x-atlas-deflate" id="packs">')
        tail=buf.index(b'<script id="logic">')
        tiles=buf.index(b'<script type="application/x-atlas-first"')
        for start,end,event in [(0,first,None),(first,middle,self.advance),(middle,tail,self.release),(tail,tiles,self.terrain)]:
            out.write(buf[start:end]);out.flush()
            if event:event.wait(timeout=25)
        out.write(buf[tiles:])

def check_picker(p,press):
    # Compare the actual controls with every route in the shared record.
    assert p.evaluate("""()=>{
        const trips=JSON.parse(document.getElementById('shell').content.querySelector('#journeys').textContent);
        const root=document.getElementById('reader-start'),pick=root.querySelector('[data-trip]'),step=root.querySelector('[data-stop]');
        let count=0;
        for(const [i,[name,stops]] of trips.entries()){
            pick.value=String(i);pick.dispatchEvent(new Event('change'));
            if(pick.selectedOptions[0].text!==name||step.length!==stops.length)return false;
            if(root.querySelector('article p').textContent!==stops[0][2])return false;
            for(const [j,[place,ch,summary]] of stops.entries()){
                if((!ch&&!(i===3&&[1,3,6,7].includes(j)))||!summary||!step.options[j].text.includes(place))return false;
                count++;
            }
        }
        return pick.length===29&&count===309;
    }""")
    press('[data-cancel]')
    assert not p.evaluate('location.hash')
    def fragment(h):
        p.evaluate("""h=>new Promise(done=>{
          window.addEventListener('hashchange',()=>done(),{once:true});location.hash=h;
        })""",h)
        assert p.evaluate('location.hash')==h
    start=p.locator('#reader-start [data-begin]')
    for h in ['#place=53','#area=kingdom','#district=feather&route=29','#route=28&stop=999','#chapter=99999']:
        fragment(h)
        assert start.is_hidden(),h
    fragment('#chapter=835')
    press('[data-begin]')
    assert p.evaluate('location.hash')=='#route=28&stop=24'
    assert '渔湾部' in p.locator('#reader-start article p').inner_text()
    press('[data-cancel]')
    assert p.evaluate('location.hash')=='#chapter=835'
    fragment('#area=yucatan')
    assert '黑狼东征' in start.inner_text()
    fragment('')
    press('[data-begin]')

def handoff(br,url,phone):
    p=br.new_page(viewport=dict(width=320,height=568) if phone else dict(width=1280,height=786),
                  is_mobile=phone,has_touch=phone,reduced_motion='reduce')
    p.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    Partial.advance.clear();Partial.release.set();Partial.terrain.set()
    try:
        p.goto(url+'#area=liao',wait_until='commit')
        p.wait_for_function("document.getElementById('entry-meter')?.position>0",polling=100)
        q=p.locator('#reader-start input')
        q.fill('维雨')
        assert '地图就绪后会继续搜索' in p.locator('#reader-start [data-count]').inner_text()
        assert p.evaluate('location.hash')=='#area=liao'
        assert not p.evaluate('!!window.readAtlas')
        Partial.advance.set()
        s=ready(p)
        assert s['pane']=='search' and p.locator('#search').input_value()=='维雨'
        assert p.locator('#drawer [data-district="feather"]').count()
        assert abs(s['view']['x']-123.782)<1 and s['states']['route']==-1
        assert p.evaluate("location.hash==='#area=liao' && document.activeElement.id==='search'")
        assert not errors,errors
        print('phone' if phone else 'desktop','unfinished search continued, original region retained')
    finally:
        Partial.advance.set();p.context.close()

def early_lookup(p,press,tag,original):
    root=p.locator('#reader-start')
    query=root.locator('input')
    hits=root.locator('[data-results] [data-visit]')
    for term in ['第八百三十五章','835','８３５']:
        query.fill(term)
        assert hits.count()==8 and hits.first.get_attribute('data-visit')=='27,23'
        assert '返航' in hits.first.inner_text()
        assert p.evaluate('location.hash')==original
    p.screenshot(path=QA/f'entry-{tag}-lookup.png',scale='css',timeout=6000)
    query.press('Enter')
    # An already loaded chapter comes first. If it has not arrived yet,
    # leave the original link intact and focus a result for explicit selection.
    if p.evaluate('location.hash')!=original:
        assert p.evaluate('location.hash').startswith('#figure=chapter-835')
        press('[data-return]')
    assert p.evaluate('location.hash')==original
    query.fill('835')
    press('[data-results] [data-visit="27,23"]')
    assert p.evaluate('location.hash').startswith('#route=28&stop=24')
    press('[data-cancel]')
    assert p.evaluate('location.hash')==original
    query.fill('尾村')
    assert hits.evaluate_all('els=>els.map(x=>x.dataset.visit)')==['27,14','28,4','28,6']
    assert '1184' in hits.nth(1).inner_text() and '1202' in hits.nth(2).inner_text()
    assert root.locator('section').evaluate('e=>e.scrollWidth<=e.clientWidth')
    press('[data-results] [data-visit="28,6"]')
    assert p.evaluate('location.hash').startswith('#route=29&stop=7&layers=clans')
    assert '1202' in root.locator('.step-ch').inner_text()
    press('[data-cancel]')
    assert p.evaluate('location.hash')==original
    query.fill('1203')
    assert root.locator('[data-visit="28,6"]').count()==1
    query.fill('')
    assert root.locator('[data-begin]').is_visible()

def untouched(br,url):
    # Offering a chapter preview must not trade the reader's link for a route.
    p=br.new_page(reduced_motion='reduce')
    p.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    Partial.advance.clear();Partial.release.set();Partial.terrain.set()
    try:
        p.goto(url+'#chapter=835',wait_until='commit')
        p.wait_for_function("document.getElementById('entry-meter')?.position>0",polling=100)
        assert '渔湾部' in p.locator('#reader-start [data-begin]').inner_text()
        p.locator('#reader-start input').focus()
        Partial.advance.set()
        assert ready(p)['pane']=='search' and p.locator('#search').input_value()=='第 835 章'
        assert p.evaluate('location.hash')=='#chapter=835'
    finally:
        Partial.advance.set()
        p.context.close()

def early(br,url,phone,east=False):
    tag=('phone' if phone else 'desktop')+('-east' if east else '')
    link='#route=28&stop=26' if east else '#route=29&stop=5&layers=clans,polities' if phone else ''
    route,leg,place=(27,25,'埃卡布港') if east else (28,6,'尾村')
    p=br.new_page(viewport=dict(width=390,height=844) if phone else dict(width=1280,height=786),
                  is_mobile=phone,has_touch=phone,device_scale_factor=2 if phone else 1,reduced_motion='reduce')
    p.set_default_timeout(12000)
    p.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    errors=[]
    def press(selector):
        button=p.locator('#reader-start '+selector)
        if not phone:return button.click()
        # WebKit defers frames on this incomplete response. Dispatch a real
        # touch at the visible button after independently checking the target.
        x,y=button.evaluate("""el=>{
          el.scrollIntoView({block:'nearest'});
          const r=el.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
          if(el.disabled||!el.contains(document.elementFromPoint(x,y)))throw Error('Unavailable button');
          return [x,y];
        }""")
        p.touchscreen.tap(x,y)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text[:100]) if m.type=='error' else None)
    try:
        Partial.advance.clear();Partial.release.clear();Partial.terrain.clear()
        p.goto(url+link,wait_until='commit')
        p.wait_for_function("document.getElementById('entry-meter')?.position>0",polling=100)
        part=p.evaluate("document.getElementById('entry-meter').position")
        assert 0<part<1 and not p.evaluate('!!window.readAtlas')
        assert p.evaluate('location.hash')==link
        if phone:
            label=p.locator('#reader-start [data-begin]').inner_text()
            assert ('第 26 站 · 埃卡布港' if east else '第 5 站 · 尾村') in label,label
        if not east:p.screenshot(path=QA/f'entry-{tag}.png',scale='css',timeout=6000)
        if not east:early_lookup(p,press,tag,link)
        if east:
            p.locator('#reader-start input').fill('835')
            press('[data-results] [data-visit="27,25"]')
        else:press('[data-begin]')
        s=p.locator('#reader-start [data-stop]')
        assert p.locator('#reader-start [data-trip]').input_value()==str(route)
        assert s.input_value()==('25' if east else '4' if phone else '0')
        if east:
            assert '返航' in s.locator('option:checked').text_content()
            press('[data-back]')
            assert '哈瓦那部' in p.locator('#reader-start article p').inner_text()
        else:
            if not phone:
                check_picker(p,press)
                s.select_option('4')
            press('[data-next]')
            assert '石刻城' in p.locator('#reader-start article p').inner_text()
        press('[data-next]')
        assert place in p.locator('#reader-start article p').inner_text()
        p.screenshot(path=QA/f'entry-{tag}-read.png',scale='css',timeout=6000)
        assert p.locator('#reader-start section').evaluate('e=>e.scrollWidth<=e.clientWidth')
        assert not p.evaluate('!!window.readAtlas')
        Partial.advance.set()
        p.wait_for_function("document.getElementById('entry-meter').position===1",polling=100)
        Partial.release.set()
        p.wait_for_function("window.readAtlas && readAtlas().labels.length>0 && !document.getElementById('reader-start')",polling=80)
        early=p.evaluate("readAtlas()")
        assert not early['ready'] and early['leg']==leg and early['selection']==place
        assert p.evaluate("document.readyState==='loading' && document.querySelector('#atlas.receiving')!==null")
        if not east:p.screenshot(path=QA/f'entry-{tag}-interactive.png',scale='css',timeout=6000)
        def tap(sel):
            x,y=p.locator(sel).first.evaluate("""el=>{
              const r=el.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
              if(!el.contains(document.elementFromPoint(x,y)))throw Error('Obstructed '+el.outerHTML);
              return [x,y]
            }""")
            if phone:p.touchscreen.tap(x,y)
            else:p.mouse.click(x,y)
        tap('#travel [data-do=next]')
        p.wait_for_function('n=>readAtlas().leg===n',arg=leg+1,polling=80)
        tap('#travel [data-do=prev]')
        p.wait_for_function('n=>readAtlas().leg===n',arg=leg,polling=80)
        tap('#search')
        p.keyboard.insert_text('钦聪灿')
        p.wait_for_function("document.querySelector('#drawer [data-spot] b')?.textContent==='钦聪灿'",polling=80)
        tap('#drawer [data-do=close]')
        assert p.evaluate("n=>readAtlas().leg===n&&!readAtlas().ready",leg)
        # A real mouse drag also works with the mobile WebKit viewport.
        a=p.evaluate('readAtlas().view.x')
        x,y=(118,185) if phone else (760,264)
        p.mouse.move(x,y);p.mouse.down()
        p.mouse.move(x+42,y+14,steps=4);p.mouse.up()
        p.wait_for_function('start=>Math.abs(readAtlas().view.x-start)>.001',arg=a,polling=80)
        assert not p.evaluate('readAtlas().ready')
        Partial.terrain.set()
        state=ready(p)
        assert state['states']['route']==route and state['leg']==leg and state['selection']==place
        assert state['states']['layers']['clans']==(not east) and state['states']['layers']['polities']==(phone and not east)
        assert not p.locator('#reader-start').count() and not errors,errors
        assert ('返航' if east else '回营议兵') in p.locator('#travel').inner_text()
        print(tag,'stream',round(100*part,1),'to 100%, navigated, searched and dragged at',route+1,leg+1,place,flush=True)
    except Exception:
        print(tag,'start status',errors,p.evaluate("""[document.readyState,document.body?.children.length,document.getElementById('reader-start')?.hidden,document.getElementById('entry-meter')?.position,document.querySelector('output')?.textContent,[...document.scripts].slice(-3).map(s=>[s.id,s.textContent.length])]"""),flush=True)
        raise
    finally:
        Partial.advance.set();Partial.release.set();Partial.terrain.set()
        p.context.close()
if __name__=='__main__':
    # This page has system fonts only. WebKit keeps document.fonts.ready
    # pending until the test releases the final section of the response.
    os.environ['PW_TEST_SCREENSHOT_NO_FONTS_READY']='1'
    with server(ROOT,Partial) as url,sync_playwright() as pw:
        for phone in [False,True]:
            br=pw.webkit.launch(headless=True) if phone else pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
            try:
                early(br,url,phone)
                handoff(br,url,phone)
                if phone:early(br,url,phone,east=True)
                else:untouched(br,url)
            finally:br.close()
