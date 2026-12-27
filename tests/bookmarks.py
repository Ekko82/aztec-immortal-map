"""Persistent bookmarks must distinguish ordinary places from repeated visits."""
from reader_check import ROOT, WEB, serve, ready, open_map, tap, progress
import os
from playwright.sync_api import sync_playwright

LOCAL=(ROOT/'dist/aztec-immortal-map.html').as_uri()
OUTPUT=ROOT/'qa'/'reader'
OUTPUT.mkdir(exist_ok=True,parents=True)
KEY='aztec-reader-bookmarks-v1'


def run(br,mobile=False):
    errors=[]
    ctx=br.new_context(viewport={'width':390,'height':844},is_mobile=mobile,has_touch=True,
                       reduced_motion='reduce',device_scale_factor=2,offline=not mobile)
    ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
    if mobile:ctx.route('**/*',serve)
    ctx.on('weberror',lambda e:errors.append(str(e.error)))
    try:
        p=open_map(ctx,WEB if mobile else LOCAL,width=390 if mobile else 320,height=844 if mobile else 568)
        p.set_default_timeout(8000)
        def query(name):
            p.locator('#search').fill(name)
            ready(p)
        def mark(key):
            el='[data-bookmark="'+key+'"]'
            tap(p,el)
            assert p.locator(el).first.get_attribute('aria-pressed')=='true'
        def show():
            tap(p,'[data-open=menu]')
            tap(p,'#drawer [data-open=bookmarks]')
            assert p.locator('#drawer').evaluate('d=>d.scrollWidth<=d.clientWidth+1')

        query('835')
        mark('c-835')
        query('尾村')
        tap(p,'#drawer [data-spot="147"]')
        mark('p-147')
        query('尾村')
        for leg in (4,6):
            tap(p,f'#drawer [data-visit="28,{leg}"]')
            mark('r-28-'+str(leg)+'-147')
            assert progress(ready(p))==(28,leg,147)
            if leg==4:query('尾村')
        keys=p.evaluate('k=>JSON.parse(localStorage.getItem(k))',KEY)
        assert keys==['r-28-6-147','r-28-4-147','p-147','c-835'],keys
        assert 'bookmarks' not in ready(p)['states']
        p.reload(timeout=40000)
        ready(p)
        show()
        assert p.locator('.bookmarks>div').count()==4
        p.screenshot(path=OUTPUT/('bookmarks-'+('phone' if mobile else 'small')+'.png'),scale='css')
        for leg in (6,4):
            assert progress(tap(p,f'.bookmarks [data-visit="28,{leg}"]'))==(28,leg,147)
            show()
        tap(p,'.bookmarks [data-chapter="835"]')
        assert p.locator('#search').input_value()=='第 835 章'
        tap(p,'#drawer [data-do=close]')
        tap(p,'#erase')
        tap(p,'#drawer [data-open=bookmarks]')
        tap(p,'.bookmarks [data-bookmark="r-28-4-147"]')
        assert p.locator('.bookmarks>div').count()==3
        assert not p.locator('.bookmarks [data-visit="28,4"]').count()
        assert progress(tap(p,'.bookmarks [data-visit="28,6"]'))==(28,6,147)
        # Bookmarked places are detours from a live journey, like nearby places.
        tap(p,'[data-do=next]')
        trip=progress(ready(p))
        show()
        assert progress(tap(p,'.bookmarks [data-spot="147"]'))==(*trip[:2],147)
        assert progress(tap(p,'[data-do=resume]'))==trip
        # Browsers may block local persistence. Explain the scope and stay usable.
        p.evaluate("()=>{Storage.prototype.setItem=()=>{throw new DOMException('blocked','SecurityError')}}")
        query('1184')
        mark('c-1184')
        show()
        assert '仅本次打开有效' in p.locator('#drawer').inner_text()
        assert p.locator('.bookmarks [data-chapter="1184"]').count()==1
        assert not errors,errors
        print('WebKit' if mobile else 'Offline desktop','passed four bookmarks, two visits, removal, detour, restore and denied storage',flush=True)
    finally:ctx.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        for engine in [pw.chromium,pw.webkit]:
            br=engine.launch(headless=True,**({'channel':os.environ.get('CHANNEL') or None} if engine==pw.chromium else {}))
            try:run(br,engine==pw.webkit)
            finally:br.close()
