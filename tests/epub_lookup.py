"""Check opt-in local chapter lookup. No book or excerpt is part of this test."""
import io, os, sys, zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from reader_check import ready,open_map,progress

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'qa'/'book-lookup'
LITE=ROOT/'dist'/'aztec-immortal-map-lite.html'
TEST_NAME='谷北无名渡'
SENTINEL='OfflineSentinel42'

def fake(mode='test'):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('META-INF/container.xml','<container><rootfiles><rootfile full-path="text/b.opf"/></rootfiles></container>')
        if mode=='locked':z.writestr('META-INF/encryption.xml','')
        if mode!='broken':
            z.writestr('text/b.opf','<package xmlns="urn:pkg"><manifest>'+''.join(
                f'<item id="n{n}" href="{n}.html" media-type="application/xhtml+xml"/>' for n in range(5))+
                '</manifest><spine>'+''.join(f'<itemref idref="n{n}"/>' for n in [2,0,4,1,3])+'</spine></package>')
            for i,t in enumerate(['第一千五百五十一章','第１２章','12章','后记','第 1475 章']):
                src=(f'<html><head><title>{t}</title></head><body><p>{SENTINEL}</p><img src="https://example.invalid/lookup.png"/>'+
                     '<script>window.leak=true</script>'+(TEST_NAME if i<4 else '由福餘衛前往無名古渡')+'</body></html>')
                z.writestr(f'text/{i}.html',src)
    return dict(name='fixture.epub',mimeType='application/epub+zip',buffer=stream.getvalue())

def pick(p,item):
    with p.expect_file_chooser() as chooser:
        p.locator('[data-do=pickEpub]').click()
    chooser.value.set_files(item)
    p.wait_for_function("()=>document.querySelector('.epubLookup')?.textContent.match(/篇编号|未能/)",timeout=12000 if isinstance(item,dict) else 60000)
    return p.locator('.epubLookup').first.inner_text()

def hits(p,q):
    p.locator('#search').fill(q)
    return p.locator('.epubLookup [data-chapter]').evaluate_all('bs=>bs.map(b=>+b.dataset.chapter)')

def run(ctx,mobile,source):
    p=open_map(ctx,LITE.as_uri()+'#route=29&stop=7&edition=3',390 if mobile else 1240,844 if mobile else 804)
    p.set_default_timeout(9500)
    search=p.locator('#search')
    search.click()
    assert not p.locator('[data-do=forgetEpub]').count()
    for case in ['locked','broken']:
        assert '未能' in pick(p,fake(case))
    assert '4 篇编号' in pick(p,fake())
    assert not p.evaluate('window.leak') and not hits(p,'leak')
    assert hits(p,'福余卫')==[1475]
    assert hits(p,'由福余卫前往无名古渡')==[1475]
    assert '福余卫' in p.locator('.suggestedNames').inner_text()
    assert hits(p,TEST_NAME)==[12,1551]
    assert SENTINEL not in p.locator('body').inner_text()
    assert p.evaluate("s=>!JSON.stringify(localStorage).includes(s)&&!location.hash.includes(s)",SENTINEL)
    OUT.mkdir(parents=True,exist_ok=True)
    label='mobile' if mobile else 'desktop'
    p.screenshot(path=OUT/f'local-{label}.jpg',quality=92,scale='css')
    assert not p.locator('#drawer .empty').count()
    if not mobile:
        p.locator('#share').click()
        assert TEST_NAME not in p.locator('#drawer').inner_text()
        with p.expect_download(timeout=20000) as saved:
            p.locator('#drawer [data-do="html"]').click()
        snapshot=saved.value.path().read_bytes().decode('utf-16')
        assert all(token not in snapshot for token in [SENTINEL,TEST_NAME,'fixture.epub'])
        assert 'function readEpub' in snapshot
        saved.value.delete()
        search.click()
        assert hits(p,TEST_NAME)==[12,1551]
    p.locator('.epubLookup [data-chapter="1551"]').click()
    assert progress(ready(p))[:2]==(28,6)
    assert p.locator('#search').input_value()=='第 1551 章'
    search.fill('')
    p.locator('[data-do=forgetEpub]').click()
    assert not hits(p,TEST_NAME)
    print('PASS',label,'no network, fixture, repeated chapter, old spelling, navigation and clearing',flush=True)
    if source:
        search.fill('')
        summary=pick(p,source)
        assert '篇编号' in summary,summary
        print('Private input count',summary.splitlines()[0],flush=True)
        for name,expected in [('土鲁亭山卫',1551),('朵儿必河卫',1551),('福余卫',1475),('矮山卫所',1551),('将作少府',111),('三方五湖',1408),('湖中河口县',1546),('开原府库',1694),('钦甘巴特矿场',390),('黑石山矿区',1437)]:
            result=hits(p,name)
            assert expected in result,(name,expected,result)
        assert not hits(p,'图鲁庭山卫')
        search.fill('')
        p.locator('[data-do=forgetEpub]').click()
        assert not hits(p,'矮山卫所')
        print('PASS actual local chapter lookup on',label,flush=True)
    p.close()

def main(source=None):
    assert b'function readEpub' not in (ROOT/'index.html').read_bytes()
    with sync_playwright() as pw:
        for mobile in [False,True]:
            browser=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.getenv('CHANNEL') or None)
            try:
                ctx=browser.new_context(offline=True,service_workers='block',has_touch=True,is_mobile=mobile,reduced_motion='reduce')
                ctx.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
                events=[]
                ctx.on('request',lambda r:events.append('remote') if r.url.startswith(('http:','https:')) else None)
                ctx.on('weberror',lambda e:events.append(str(e.error)[:85]))
                run(ctx,mobile,source)
                assert not events,events
                ctx.close()
            finally:
                browser.close()
            assert not browser.is_connected()

if __name__=='__main__':main(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None)
