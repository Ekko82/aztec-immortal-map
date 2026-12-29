"""Real navigation and bookmark transfer. Run after tools/build.py."""
from pathlib import Path
import json, os
from playwright.sync_api import sync_playwright
from reader_check import ROOT, WEB, serve, ready, open_map, tap, progress
from guides import jump

LOCAL=(ROOT/'dist/aztec-immortal-map-lite.html').as_uri()
OUT=ROOT/'qa'/'reader'
OUT.mkdir(parents=True,exist_ok=True)
KEY='aztec-reader-bookmarks-v1'


def check(engine,phone):
    b=engine.launch(headless=True,**({} if phone else {'channel':os.getenv('CHANNEL') or None,
                            'args':['--disable-background-networking']}))
    size=(390,844) if phone else (1296,800)
    device='webkit' if phone else 'edge'
    errors=[]
    def fresh():
        ctx=b.new_context(is_mobile=phone,has_touch=True,offline=True,accept_downloads=True,
              device_scale_factor=2 if phone else 1,reduced_motion='reduce',service_workers='block')
        if phone:ctx.route('**/*',serve)
        ctx.on('weberror',lambda e:errors.append(str(e.error)))
        ctx.add_init_script("""window.__atlasProbe=f=>window.readAtlas=f;
          Object.defineProperty(navigator,'clipboard',{value:undefined});""")
        page=open_map(ctx,WEB if phone else LOCAL,*size)
        page.set_default_timeout(6800)
        return page
    try:
        p=fresh()
        def press(sel):return tap(p,sel)
        def click(key):return press(f'[data-do="{key}"]:visible')
        def mark(key):
            press(f'[data-bookmark="{key}"]:visible')
            assert p.locator(f'[data-bookmark="{key}"]:visible').get_attribute('aria-pressed')=='true'
        def shot(name):
            ready(p)
            assert p.locator('#drawer').evaluate('d=>d.scrollWidth<=d.clientWidth+1')
            p.screenshot(path=OUT/(name+'-'+device+'.png'),scale='css')
        def menu():
            press('[data-open="menu"]')
            press('#drawer [data-open="bookmarks"]')
        def query(text):
            p.locator('#search').fill(text)
            return ready(p)
        def enter(text):
            query(text)
            p.locator('#search').press('Enter')
            return ready(p)
        def put(content):
            p.locator('input#importMarks').set_input_files(dict(name='marks.json',mimeType='application/json',buffer=content))
            p.locator('.bookmarkActions output:visible').wait_for()
        for chapter in ['835','第八百三十五章','第８３５章']:
            s=enter(chapter)
            assert s['states']['figure']=='chapter-835' and s['states']['route']==-1
        press('[data-viewtheme=scene2]')
        mark('m-835-0-2')
        assert '重返玛雅' in p.locator('[data-viewtheme][aria-pressed=true]').inner_text()
        s=enter('1423')
        assert s['pane']=='search' and len(p.locator('.chapterParts button').all())==2
        press('[data-figure=chapter-1423-2]')
        mark('m-1423-2-1')
        assert enter('552')['pane']=='search'
        assert enter('1800')['pane']=='search'
        query('1518');s=press('#find')
        assert s['states']['figure']=='chapter-1518'
        assert p.locator('.chapterPoints [data-spot="292"]').count()==1
        press('[data-viewtheme=scene2]')
        assert p.locator('.chapterPoints [data-spot="531"]').count()==1
        assert p.locator('#toast').is_hidden()
        shot('barcelona')
        s=enter('第1475章 福余卫')
        assert s['states']['selected']==479 and s['states']['route']==-1,s['selection']
        assert press('[data-do="previousPlace"]')['states']['chapter']==1475
        query('港')
        target=p.locator('#drawer [data-spot]').nth(9)
        target.scroll_into_view_if_needed()
        pos=p.locator('#drawer').evaluate('d=>d.scrollTop')
        assert pos>0
        target.tap()
        press('[data-do="previousPlace"]')
        assert p.locator('#search').input_value()=='港'
        assert abs(p.locator('#drawer').evaluate('d=>d.scrollTop')-pos)<=2
        click('close')
        # Both directions of a voyage use the same port.
        jump(p,'#route=28&stop=26');trip=progress(ready(p))
        assert trip==(27,25,296)
        mark('r-27-25-296')
        query('第 1475 章 · 自己摘下的句子');mark('c-1475')
        p.locator('#drawer').evaluate('d=>d.scrollTop=120')
        press('#share')
        assert '1475' in p.locator('.fileInfo').inner_text()
        click('save')
        click('copyLink')
        url=p.locator('#manualLink').input_value()
        assert 'chapter=1475' in url and 'stop=26' in url and '句子' not in url and '%' not in url
        s=click('close')
        assert s['pane']=='search' and p.locator('#drawer').evaluate('d=>d.scrollTop')>60
        click('close')
        click('endRoute')
        press('#share')
        s=click('restore')
        assert s['pane']=='search' and progress(s)==trip and s['states']['chapter']==1475
        assert p.locator('#search').input_value()=='第 1475 章'
        jump(p,'#area=mexico');jump(p,'#'+url.split('#')[1])
        s=ready(p)
        assert progress(s)==trip and s['pane']=='search' and s['states']['chapter']==1475
        click('close')
        assert progress(ready(p))==trip
        jump(p,'#landmark=rio-madre-vieja')
        mark('l-rio-madre-vieja')
        click('traceRiver');mark('w-rio-madre-vieja')
        menu()
        assert p.locator('.bookmarks>div').count()==6
        shot('marks')
        with p.expect_download() as event:click('exportMarks')
        dl=event.value
        content=Path(dl.path()).read_bytes()
        dl.delete()
        assert b'http' not in content and b'cam' not in content and len(content)<512
        obj=json.loads(content)
        assert obj['bookmarks']==p.evaluate('k=>JSON.parse(localStorage[k])',KEY)
        assert not errors,errors
        p.context.close()
        p=fresh()
        jump(p,'#place=479');mark('p-478');menu()
        assert p.locator('#toast').is_hidden()
        put(content)
        p.locator('.bookmarks [data-bookmark="m-835-0-2"]').wait_for()
        assert p.locator('.bookmarks>div').count()==7
        shot('imported')
        click('close');menu();put(content)
        assert '重复 6 条' in p.locator('.bookmarkActions output').inner_text()
        assert p.locator('.bookmarks>div').count()==7
        click('close');menu();put(b'{bad')
        assert '无法读取' in p.locator('.bookmarkActions output').inner_text()
        click('close');menu()
        malformed=['p-1" onclick="alert(1)','w-constructor','m-835-0-99','c-0',None,{},'r-27-25-298','l-x','p-478']
        put(json.dumps(dict(obj,bookmarks=malformed)).encode())
        assert '无法识别 8 条' in p.locator('.bookmarkActions output').inner_text()
        assert p.locator('.bookmarks>div').count()==7
        s=press('.bookmarks [data-figure=chapter-835]')
        assert s['states']['compare']=='scene2'
        menu();s=press('.bookmarks [data-figure=chapter-1423-2]')
        assert '定金与书册' in p.locator('#drawer h1').inner_text()
        menu();s=press('.bookmarks [data-trace]')
        assert s['states']['downstream']
        menu();s=press('.bookmarks [data-visit="27,25"]')
        assert progress(s)==trip
        menu();s=press('.bookmarks [data-chapter="1475"]')
        assert s['states']['chapter']==1475 and progress(s)==trip
        assert not errors,errors
        p.context.close()
        print(device,'PASS',len(content),'byte transfer, scene, river, same-number stories, chapter save/share and return',flush=True)
    finally:b.close()

if __name__=='__main__':
    with sync_playwright() as pw:
        check(pw.chromium,False)
        check(pw.webkit,True)
