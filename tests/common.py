from pathlib import Path
import time,json,sys,os,contextlib
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
VECTOR=True
OUTPUT=ROOT/('qa/mobile' if VECTOR else 'qa')
OUTPUT.mkdir(exist_ok=True,parents=True)
D=json.loads((ROOT/'data/story.json').read_bytes())
FILE=ROOT/'dist/aztec-immortal-map.html'
events=[]
def log(*args):
    print(*args,flush=True)
def ready(page,timeout=35000):
    page.wait_for_function("window.readAtlas && readAtlas().ready",timeout=timeout)
def state(page):
    return page.evaluate("readAtlas()")
def press(page,selector,wait=True):
    page.locator(selector).first.click(timeout=5000)
    if wait:ready(page)
def js_press(page,selector,wait=True):
    page.evaluate("(q)=>{let x=document.querySelector(q); if(!x||x.disabled)throw Error(q);x.click()}",selector)
    if wait:ready(page)
def shot(p,name,full=True):
    ready(p)
    if full:p.screenshot(path=OUTPUT/(name+'.png'),animations='disabled')
    else:p.locator('#ink').screenshot(path=OUTPUT/(name+'.png'))
def visit(p,key):
    if not p.locator('.chip[data-area="'+key+'"]').count():
        js_press(p,'[data-open="regions"]',False)
        js_press(p,'#drawer [data-area="'+key+'"]')
    else:js_press(p,'.chip[data-area="'+key+'"]')
def timing(p,label):
    s=state(p)
    log(label, [round(i,2) for i in s['view'].values()],'lod',s['lod'],len(s['labels']),'labels',round(s['pixels']*4/1048576),'MiB',s['failures'][:3])
@contextlib.contextmanager
def browser():
    with sync_playwright() as proc:
        br=proc.chromium.launch(channel=os.environ.get('CHANNEL') or None,headless=True,timeout=30000,
                 args=['--disable-background-networking','--no-first-run'])
        log('Chromium',br.version)
        try:yield br
        finally:br.close()
def openmap(br,width=1376,height=828,touch=False,dpr=1,reduce=True,offline=True,src=FILE):
    c=br.new_context(viewport={'width':width,'height':height},offline=offline,device_scale_factor=dpr,
                  reduced_motion='reduce' if reduce else 'no-preference',has_touch=touch,is_mobile=touch,accept_downloads=True)
    page=c.new_page()
    page.set_default_timeout(7000)
    page.add_init_script('window.__atlasProbe = (get)=>{window.readAtlas=get}')
    def problem(kind,msg):
        events.append([kind,str(msg)[:460]])
        log(kind,str(msg)[:245])
    page.on('pageerror',lambda e:problem('pageerror',str(e)+' '+str(e.stack or '')[:220]))
    page.on('console',lambda e:problem(e.type,e.text) if e.type in ['error','warning'] else None)
    page.on('request',lambda r:problem('network',r.url.split('?')[0]) if offline and r.url.startswith(('https:','http:')) else None)
    start=time.perf_counter()
    page.goto(src.as_uri(),timeout=40000)
    ready(page)
    log('Load', round(time.perf_counter()-start,2),'s',width,height)
    return page
