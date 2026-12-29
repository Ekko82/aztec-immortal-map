"""Browser acceptance for the two hosted-only stages on intercept-only origins.

The browser never connects to the deployed counter. Optional in-process mock
can be replaced by a local callback during integration checks.
"""
import json, os, re, time, sys
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parents[1]
site='https://ekko82.github.io'
map_url=site+'/aztec-immortal-map/'
meter=re.search(r"const endpoint='([^']+)'",(base/'src/visits.js').read_text(encoding='utf8'))[1]
html=(base/'index.html').read_bytes()
assert html.count(meter.encode())==1 and b'id="site-usage"' in html
for path in (base/'dist').glob('aztec-immortal-map*.html'):
    with path.open('rb') as stream:wide=stream.read(2)==bytes((255,254))
    text=path.read_text(encoding='utf-16' if wide else 'utf-8')
    assert 'workers.dev' not in text and 'id="site-usage"' not in text
    del text

def check(browser,phone=False,kind='full',collector=None):
    user=kind not in ('automation',)
    raw=html
    if user: # change only the in-memory test fixture; no requests leave this context
        raw=raw.replace(b'navigator.webdriver||window.__atlasProbe||',b'')
        raw=raw.replace(b'|headless|lighthouse|codex/i.test(navigator.userAgent)',b'|lighthouse|codex/i.test(navigator.userAgent)')
    origin='https://map.invalid/' if kind=='mirror' else map_url
    seen=[];errors=[];calls=[]
    def intercept(route):
        r=route.request
        if r.url.startswith(('blob:', 'data:')):
            route.continue_();return
        if r.url==meter:
            hd=r.headers
            event=r.post_data
            calls.append(event)
            assert 'cookie' not in hd and 'referer' not in hd,hd.keys()
            assert r.method=='POST' and event in ('open','loaded','route','chapter','place','active'),(r.method,event)
            assert hd['content-type'].lower().startswith('text/plain') and hd.get('origin')==site,hd
            if kind=='lost': route.abort();return
            if collector:collector(event,hd['content-type'])
            seen.append(event)
            route.fulfill(status=204,body='',headers={'Access-Control-Allow-Origin':site,'Cache-Control':'no-store'});return
        if r.url.startswith(origin):
            key=urlsplit(r.url[len(origin):]).path
            if key in ('','index.html'):
                route.fulfill(body=raw,content_type='text/html;charset=utf-8');return
            if re.fullmatch(r'data/(packs|overlays)/[a-zA-Z0-9-]+\.bin',key):
                payload=(base/key).read_bytes()
                m=re.fullmatch(r'bytes=(\d+)-(\d+)',r.headers.get('range',''))
                hd={'Accept-Ranges':'bytes'}
                if m:
                    a,b=map(int,m.groups());hd['Content-Range']=f'bytes {a}-{b}/{len(payload)}'
                    payload=payload[a:b+1]
                route.fulfill(status=206 if m else 200,body=payload,headers=hd,content_type='application/octet-stream');return
        route.abort();errors.append('unexpected '+urlsplit(r.url).scheme+' '+urlsplit(r.url).netloc)
    def wait(signal):
        limit=time.monotonic()+(38 if signal=='active' else 8)
        while signal not in seen and time.monotonic()<limit:p.wait_for_timeout(90)
        assert signal in seen,(signal,seen,errors)
    with browser.new_context(viewport=dict(width=390,height=844) if phone else dict(width=1440,height=876),
           is_mobile=phone,has_touch=phone,reduced_motion='reduce',service_workers='block') as c:
        c.route('**/*',intercept)
        c.add_init_script('window.__atlasProbe=f=>window.readAtlas=f')
        if kind in ('dnt','gpc'):
            c.add_init_script("Object.defineProperty(navigator,'"+('doNotTrack' if kind=='dnt' else 'globalPrivacyControl')+"',{value:"+("'1'" if kind=='dnt' else "true")+"})")
        p=c.new_page()
        p.on('pageerror',lambda e:errors.append(str(e)[:120]))
        p.goto(origin+'#route=28&stop=3')
        p.wait_for_function("window.readAtlas && readAtlas().ready")
        assert not p.evaluate("readAtlas().failures")
        if kind=='full':
            wait('loaded');assert seen==['open','loaded'],(seen,errors)
        p.locator('#search').fill('满泾卫')
        p.locator('#drawer [data-spot]').first.click(timeout=7000)
        p.wait_for_function('readAtlas().ready')
        if kind=='full':
            wait('place')
            p.locator('#search').fill('第 835 章')
            wait('chapter')
            p.locator('#search').fill('第 835 章')
            p.locator('#drawer [data-visit]').first.click(timeout=7000)
            wait('route')
            assert 'active' not in seen
            wait('active')
            assert seen==['open','loaded','place','chapter','route','active'],seen
        else:
            p.wait_for_timeout(550)
            assert calls==(['open'] if kind=='lost' else []),(kind,calls)
        assert not errors,errors
        print('WebKit' if phone else 'Edge',kind,calls,'OK',flush=True)
    return seen

def run(collector=None):
    with sync_playwright() as pw:
        for mobile in (False,True):
            browser=pw.webkit.launch() if mobile else pw.chromium.launch(channel=os.environ.get('CHANNEL','chromium'),args=['--disable-background-networking'])
            try:
                for case in (['automation','dnt','gpc','mirror','lost','full'] if not mobile else ['lost','full']):
                    check(browser,mobile,case,collector if not mobile else None)
            finally: browser.close()
            assert not browser.is_connected()
if __name__=='__main__':run()
