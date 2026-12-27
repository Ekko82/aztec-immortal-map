"""Keep the main HTML stream open while a reader navigates the early itinerary."""
import os,threading
from web import QA, ROOT, server, Silent, sync_playwright, ready

class Partial(Silent):
    advance=threading.Event()
    release=threading.Event()
    def copyfile(self,src,out):
        if self.path!='/':return super().copyfile(src,out)
        buf=src.read()
        first=buf.index(b'<script type="application/x-atlas-deflate" id="data">')
        middle=buf.index(b'<script type="application/x-atlas-first"')
        tail=buf.index(b'<script id="logic">')
        for start,end,event in [(0,first,None),(first,middle,self.advance),(middle,tail,self.release)]:
            out.write(buf[start:end]);out.flush()
            if event:event.wait(timeout=25)
        out.write(buf[tail:])

def early(br,url,phone):
    tag='phone' if phone else 'desktop'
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
          const r=el.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
          if(el.disabled||document.elementFromPoint(x,y)!==el)throw Error('Unavailable button');
          return [x,y];
        }""")
        p.touchscreen.tap(x,y)
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:errors.append(m.text[:100]) if m.type=='error' else None)
    try:
        Partial.advance.clear();Partial.release.clear()
        p.goto(url+('#route=29&stop=5&layers=clans,polities' if phone else ''),wait_until='commit')
        p.wait_for_function("document.getElementById('entry-meter')?.position>0",polling=100)
        part=p.evaluate("document.getElementById('entry-meter').position")
        assert 0<part<1 and not p.evaluate('!!window.readAtlas')
        p.screenshot(path=QA/f'entry-{tag}.png',scale='css',timeout=6000)
        press('[data-begin]')
        s=p.locator('#reader-start select')
        assert s.input_value()==('4' if phone else '0')
        if not phone:s.select_option('4')
        press('[data-next]')
        assert '石刻城' in p.locator('#reader-start article p').inner_text()
        press('[data-next]')
        assert '尾村' in p.locator('#reader-start article p').inner_text()
        p.screenshot(path=QA/f'entry-{tag}-read.png',scale='css',timeout=6000)
        assert p.locator('#reader-start section').evaluate('e=>e.scrollWidth<=e.clientWidth')
        assert not p.evaluate('!!window.readAtlas')
        Partial.advance.set()
        p.wait_for_function("document.getElementById('entry-meter').position===1",polling=100)
        Partial.release.set()
        state=ready(p)
        assert state['states']['route']==28 and state['leg']==6 and state['selection']=='尾村'
        assert state['states']['layers']['clans'] and state['states']['layers']['polities']==phone
        assert not p.locator('#reader-start').count() and not errors,errors
        assert '回营议兵' in p.locator('#travel').inner_text()
        print(tag,'stream',round(100*part,1),'to 100%, preselected stop 7 restored; no errors',flush=True)
    except Exception:
        print(tag,'start status',errors,p.evaluate("""[document.readyState,document.body?.children.length,document.getElementById('reader-start')?.hidden,document.getElementById('entry-meter')?.position,document.querySelector('output')?.textContent,[...document.scripts].slice(-3).map(s=>[s.id,s.textContent.length])]"""),flush=True)
        raise
    finally:
        Partial.advance.set();Partial.release.set()
        p.context.close()
if __name__=='__main__':
    # This page has system fonts only. WebKit keeps document.fonts.ready
    # pending until the test releases the final section of the response.
    os.environ['PW_TEST_SCREENSHOT_NO_FONTS_READY']='1'
    with server(ROOT,Partial) as url,sync_playwright() as pw:
        for phone in [False,True]:
            br=pw.webkit.launch(headless=True) if phone else pw.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True)
            try:early(br,url,phone)
            finally:br.close()
