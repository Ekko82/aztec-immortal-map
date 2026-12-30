"""Exercise partial delivery of the public site and choices before the first paint."""
import json,os,re,threading
from web import QA,ROOT,Silent,ready,server,sync_playwright

class Staged(Silent):
    gates=[threading.Event() for _ in range(3)]
    def copyfile(self,src,out):
        if self.path!='/':return super().copyfile(src,out)
        buf=src.read()
        start=0
        for key,gate in zip(['lookups','briefs','data'],self.gates):
            end=buf.index(('<script type="application/x-atlas-deflate" id="'+key+'">').encode())
            out.write(buf[start:end]);out.flush()
            gate.wait(timeout=55)
            start=end
        out.write(buf[start:])

def chapter_records(p):
    """The partial reader must keep the complete map's chapter references."""
    read=lambda name:json.loads((ROOT/'data'/(name+'.json')).read_bytes())
    story,terms,mentions=map(read,('story','gazetteer','mentions'))
    expected=[set() for _ in range(story['version']+1)]
    for row in story['P']+terms:
        site='index' in row
        key=str(row['index']) if site else row['id']
        ref='place='+str(int(key)+1) if site else 'figure='+key
        for text in [row['n' if site else 'chapters'],mentions.get(key,'')]:
            for a,b in re.findall(r'(\d+)(?:[-–](\d+))?',text):
                for n in range(int(a),int(b or a)+1):expected[n].add(ref)
    for a in range(1,len(expected),100):
        b=min(len(expected),a+100)
        rows=p.evaluate("""([a,b])=>{
            const r=document.querySelector('#reader-start'),box=r.querySelector('input'),out=[];
            for(let n=a;n<b;n++){
                box.value=String(n);box.dispatchEvent(new Event('input'));
                out.push([...r.querySelectorAll('[data-record]')].map(e=>e.dataset.record)
                    .filter(k=>k.startsWith('place=')||k.startsWith('figure=term-')));
            }
            return out;
        }""",[a,b])
        for n,records in enumerate(rows,a):
            assert set(records)==expected[n] and len(records)==len(expected[n]),(n,expected[n]^set(records))
    print('Complete preview lists for',len(expected)-1,'chapter numbers,',sum(map(len,expected)),'references')

def previews(br,url,mobile):
    mode='phone' if mobile else 'desktop'
    link='#route=29&stop=7&layers=clans,polities'
    p=br.new_page(viewport=dict(width=390,height=844) if mobile else dict(width=1280,height=786),
        is_mobile=mobile,has_touch=mobile,device_scale_factor=2 if mobile else 1,reduced_motion='reduce')
    p.set_default_timeout(9000)
    p.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    names,notes,rest=Staged.gates
    for g in Staged.gates:g.clear()
    root=p.locator('#reader-start')
    query=root.locator('input')
    def pick(selector):
        item=root.locator(selector)
        x,y=item.evaluate("""e=>{
          e.scrollIntoView({block:'nearest'});
          const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
          if(!e.contains(document.elementFromPoint(x,y)))throw Error('Inaccessible '+e.outerHTML);
          return [x,y];
        }""")
        if mobile:p.touchscreen.tap(x,y)
        else:p.mouse.click(x,y)
    def shot(label):
        p.screenshot(path=QA/f'early-{mode}-{label}.png',scale='css',timeout=6000)
    def check_link(value):
        assert p.evaluate('location.hash')==value,p.evaluate('location.hash')
    def change(value):
        p.evaluate("""h=>new Promise(done=>{
          addEventListener('hashchange',()=>done(),{once:true});location.hash=h;
        })""",value)
        check_link(value)
    try:
        p.goto(url+link,wait_until='commit')
        p.wait_for_function("document.querySelector('#reader-start')?.hidden===false",polling=60)
        query.fill('滿涇衛')
        query.press('Enter')
        check_link(link)
        assert not root.locator('[data-record]').count()
        names.set()
        p.wait_for_function("document.querySelector('[data-record]')?.dataset.record==='place=479'",polling=60)
        query.press('Enter')
        assert '满径卫（满泾卫）'==root.locator('[data-name]').inner_text()
        assert '括号内为小说名' in root.locator('[data-ref]').inner_text()
        assert '正在读取' in root.locator('[data-story]').inner_text()
        notes.set()
        p.wait_for_function("document.getElementById('briefs')?.decoded && !document.querySelector('[data-story]').textContent.includes('正在读取')",polling=60)
        assert '1461' in root.locator('[data-when]').inner_text()
        shot('name')
        pick('[data-return]');check_link(link)
        for text,idx,title in [('抚顺',872,'抚顺城'),('开原卫',263,'三万卫（开原卫）'),
                               ('1687 抚顺',260,'抚顺关'),('1330 抚顺',872,'抚顺城'),
                               ('吉林造船厂',873,'吉林造船厂'),('1697 吉林船厂',873,'吉林造船厂'),
                               ('吉林船厂',873,'吉林造船厂'),('海西乌拉布',264,'海西乌拉部'),
                               ('阿什哈达',874,'阿什哈达摩崖')]:
            query.fill(text)
            result=root.locator('[data-record]').first
            assert result.get_attribute('data-record')=='place='+str(idx) and title in result.inner_text(),text
        for text,target in [('1551 图鲁庭山卫','term-2d5b27a152'),('多尔必和卫 第一千五百五十一章','term-935837756d'),('河内 第1524章','term-6315612c4f')]:
            query.fill(text)
            assert root.locator('[data-record]').first.get_attribute('data-record').startswith('figure='+target),text
            query.press('Enter')
            assert p.evaluate("new URLSearchParams(location.hash.slice(1)).get('figure')")==target,text
            pick('[data-return]');check_link(link)
        for key,part,phrase in [('交易金符和工匠',None,'尻别川口'),('独臂铁匠','smith','铁田宗义'),('81 名工匠','party','1489')]:
            query.fill(key)
            assert '尻别川口的金符交易' in root.locator('[data-record]').first.inner_text()
            query.press('Enter')
            assert phrase in root.locator('[data-story]').inner_text()
            q=p.evaluate("Object.fromEntries(new URLSearchParams(location.hash.slice(1)))")
            assert q.get('compare')==part and q.get('route')=='29' and q.get('stop')=='7',q
            pick('[data-return]');check_link(link)
        query.fill('尾村')
        query.press('Enter')
        check_link(link)
        assert root.locator('[data-visit]').count()==3
        assert root.locator('[data-record="place=148"]').count()==1
        assert root.locator('[data-results] button').evaluate_all('bs=>bs.every(b=>b.scrollWidth<=b.clientWidth+1)')
        shot('visits')
        for q,selector,primary,chapter in (
                ('死亡大陆','figure=term-563dc9f990','冰雪半岛','1249'),
                ('寒沼大部落','place=216','北余寒沼部','1295')):
            query.fill(q)
            label=root.locator(f'[data-record="{selector}"]').inner_text()
            assert all(word in label for word in (q,primary,chapter)),label
        query.fill('')
        pick('[data-begin]');pick('[data-next]')
        r=root.locator('[data-trip]')
        for value in ('27','28'):
            r.evaluate("(e,v)=>{e.value=v;e.dispatchEvent(new Event('change'))}",value)
        assert root.locator('[data-stop]').input_value()=='7'
        pick('[data-cancel]');check_link(link)
        for term,idx in [('西山',410),('神高山',409),('红湖',178),('哈兒蠻衛',240)]:
            query.fill(term);query.press('Enter')
            assert p.evaluate("new URLSearchParams(location.hash.slice(1)).get('place')")==str(idx),term
            pick('[data-return]');check_link(link)
        for value,place in [('“滿涇衛”',479),('福余卫 买马',480),('第1475章 福余卫',480)]:
            query.fill(value)
            assert root.locator(f'[data-record="place={place}"]').count()==1,value
            query.press('Enter')
            assert p.evaluate("new URLSearchParams(location.hash.slice(1)).get('place')")==str(place),value
            pick('[data-return]');check_link(link)
        for value in ('满泾卫和哈儿蛮卫','哈儿蛮卫、满泾卫'):
            query.fill(value);query.press('Enter');check_link(link)
            assert root.locator('[data-record="place=479"],[data-record="place=240"]').count()==2
        for value in ('牛满河土鲁亭山卫','恨古河朵儿必河卫','兩顆衛印','莲华王院本堂','抚夷堂','树蛇宫殿','玛雅之地','羽蛇群岛','云蛇神庙'):
            query.fill(value)
            assert root.locator('[data-record^="figure=term-"]').count()>=1,value
        for value,expected in [('医学所',['王国医学所','联盟医学所']),('天竺',['天竺','杭州天竺寺']),
                               ('北湾部',['北湾部','北河湾部']),('工匠大营',['王都工匠大营','都城工匠大营','京师盔甲厂'])]:
            query.fill(value);query.press('Enter');check_link(link)
            results=root.locator('[data-record]')
            assert [results.nth(j).inner_text().splitlines()[0] for j in range(len(expected))]==expected
        for term,record in [('多尔必和卫','term-935837756d'),('图鲁庭山卫','term-2d5b27a152'),('兴安岭诸卫所','term-1e619b5fb0'),('西北海岸诸部族','term-b7dee31e7c')]:
            query.fill(term)
            assert root.locator('[data-record="figure='+record+'"]').count()==1
            query.press('Enter')
            frag=p.evaluate("Object.fromEntries(new URLSearchParams(location.hash.slice(1)))")
            assert frag['figure']==record and frag['route']=='29' and frag['stop']=='7',frag
            if term in ('兴安岭诸卫所','西北海岸诸部族'):assert frag['compare']=='names'
            pick('[data-return]');check_link(link)
        for value,expected in [('西湾航路','gulf'),('阿拉斯加航路','alaska')]:
            query.fill(value);query.press('Enter')
            assert p.evaluate("new URLSearchParams(location.hash.slice(1)).get('compare')")==expected
            pick('[data-return]');check_link(link)
        for number in ('551','787','788','1132','1423'):
            query.fill(number);query.press('Enter');check_link(link)
            assert root.locator('[data-record^="figure=chapter-"]').count()==2
        shot('parts')
        pick('[data-record="figure=chapter-1423-2"]')
        assert '尻别川口' in root.locator('[data-story]').inner_text()
        pick('[data-return]');check_link(link)
        query.fill('買馬的地方');query.press('Enter')
        assert '祖瓦罗买马'==root.locator('[data-name]').inner_text()
        pick('[data-return]');check_link(link)
        query.fill('金河')
        assert root.locator('[data-record^="figure=term-"]').count()>=2
        query.fill('神双姊岛')
        assert root.locator('[data-visit]').count()==2
        assert root.locator('[data-record="figure=term-b256533fa4"]').count()==1
        change('#place=479')
        assert root.locator('[data-name]').inner_text()=='满径卫（满泾卫）'
        assert '括号内为小说名' in root.locator('[data-ref]').inner_text()
        assert root.locator('[data-return]').is_hidden()
        query.fill('福余卫')
        assert root.locator('[data-preview]').is_hidden()
        query.fill('')
        assert root.locator('[data-preview]').is_visible()
        for h,title in [('#figure=horses','祖瓦罗买马'),('#landmark=owikeno-lake','奥威基诺湖'),
                       ('#figure=term-b256533fa4','神双姊岛'),('#place=480','福余卫')]:
            change(h)
            assert root.locator('[data-name]').inner_text()==title
            assert root.locator('section').evaluate('e=>e.scrollWidth<=e.clientWidth')
        for n,title in [(1461,'满泾卫'),(1475,'福余卫'),(1558,'黑河')]:
            change('#figure=chapter-'+str(n))
            assert title in root.locator('[data-name]').inner_text()
        shot('reading')
        for n,title in [(1799,'兄弟情义'),(1800,'朝廷')]:
            change('#chapter='+str(n))
            assert title in root.locator('[data-name]').inner_text()
            assert '章名线索' in root.locator('[data-ref]').inner_text()
        change(link)
        query.fill('835');query.press('Enter')
        assert p.evaluate('location.hash').startswith('#figure=chapter-835')
        pick('[data-return]');check_link(link)
        query.fill('第一千八百章')
        query.press('Enter')
        assert '京城' in root.locator('[data-story]').inner_text()
        assert 'chapter=1800' in p.evaluate("location.hash")
        pick('[data-return]');check_link(link)
        change('#figure=horses-5')
        assert '忽里平寨' in root.locator('[data-story]').inner_text()
        change('#route=9&stop=14&edition=3')
        query.fill('奥利诺科河口');query.press('Enter')
        check_link('#route=9&stop=14&edition=3')
        change(link)
        if not mobile:
            # Type all canonical names through the actual preview controls.
            counts,missing=p.evaluate("""()=>{
                const src=document.getElementById('lookups').decoded;
                const box=document.querySelector('#reader-start input'),missing=[];
                const counts=[];
                for(const key of ['P','gazetteer','landmarks']){
                    let total=0;
                    for(const [i,row] of src[key].entries()){
                        const frag=key==='P'?'place='+(i+1):key==='gazetteer'?'figure='+row.id:'landmark='+row.id;
                        box.value=row.t||row.name;box.dispatchEvent(new Event('input'));
                        if(!document.querySelector('[data-record="'+frag+'"]'))missing.push([frag,box.value]);
                        total++;
                    }
                    counts.push(total);
                }
                return [counts,missing];
            }""")
            print('exact records',counts,'missing',len(missing),missing[:8],flush=True)
            assert not missing
            chapter_records(p)
        query.fill('福餘衛')
        pick('[data-record="place=480"]')
        assert '哈尔滨' in root.locator('[data-preview]').inner_text()
        assert not p.evaluate('!!window.readAtlas')
        rest.set()
        s=ready(p)
        assert s['selection']=='福余卫' and s['leg']==6 and s['states']['route']==28
        assert all(s['states']['layers'][k] for k in ['clans','polities'])
        p.locator('[data-do=resume]:visible').first.click()
        p.wait_for_function("readAtlas().selection==='尾村' && readAtlas().leg===6")
        assert ready(p)['selection']=='尾村'
        assert not errors,errors
        print(mode,'partial name input, changing choices, repeated chapters, direct links and resume OK',flush=True)
    except Exception:
        print('errors',errors,'location',p.evaluate('location.hash'),flush=True)
        if root.count():print(root.locator('section').inner_text()[:355],flush=True)
        raise
    finally:
        for g in Staged.gates:g.set()
        p.context.close()

def last_click(br,url):
    p=br.new_page(reduced_motion='reduce')
    try:
        # The first map state was read but the preview is still visible.
        p.add_init_script("""window.__atlasProbe=f=>{
          window.readAtlas=f;
          const box=document.querySelector('#reader-start input');
          box.value='神双姊岛';box.dispatchEvent(new Event('input'));
          document.querySelector('[data-record="figure=term-b256533fa4"]').click();
        }""")
        p.goto(url+'#route=8&stop=9&layers=polities')
        s=ready(p)
        assert s['leg']==9 and s['states']['figure']=='term-b256533fa4' and s['states']['layers']['polities']
        p.locator('[data-do=resume]:visible').first.click()
        p.wait_for_function("readAtlas().selection==='大水湾' && readAtlas().leg===9")
        assert ready(p)['selection']=='大水湾'
        print('last click and pre-1.5 station numbering OK')
    finally:p.context.close()

if __name__=='__main__':
    os.environ['PW_TEST_SCREENSHOT_NO_FONTS_READY']='1'
    with server(ROOT,Staged) as url,sync_playwright() as pw:
        for mobile in [False,True]:
            br=pw.webkit.launch(headless=True) if mobile else pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
            try:
                previews(br,url,mobile)
                last_click(br,url)
            finally:br.close()
